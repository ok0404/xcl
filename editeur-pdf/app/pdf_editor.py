"""Éditeur PDF — application de bureau locale et hors ligne.

Fusion, réorganisation par glisser-déposer, suppression de pages,
ajout de texte, de la date et d'une signature manuscrite conservée
pour les prochaines utilisations. L'original n'est jamais modifié :
l'enregistrement crée toujours une nouvelle copie.
"""

from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import pymupdf
from PIL import Image, ImageTk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pdf_core import DocumentPDF, DocumentVide  # noqa: E402

DOSSIER_CONFIG = os.path.join(os.path.expanduser("~"), ".config", "editeur-pdf")
FICHIER_SIGNATURE = os.path.join(DOSSIER_CONFIG, "signature.png")
LARGEUR_VIGNETTE = 120


# ===================================================================== boîtes

class BoiteTexte(tk.Toplevel):
    """Saisie du texte à ajouter (texte + taille)."""

    def __init__(self, maitre, taille_initiale: float):
        super().__init__(maitre)
        self.title("Ajouter du texte")
        self.resizable(False, False)
        self.transient(maitre)
        self.grab_set()
        self.resultat: tuple[str, float] | None = None

        ttk.Label(self, text="Texte à insérer :").grid(row=0, column=0, columnspan=2,
                                                       padx=10, pady=(12, 4), sticky="w")
        self.champ = ttk.Entry(self, width=40)
        self.champ.grid(row=1, column=0, columnspan=2, padx=10, pady=4)
        self.champ.focus_set()

        ttk.Label(self, text="Taille du texte :").grid(row=2, column=0, padx=10,
                                                       pady=(8, 12), sticky="e")
        self.taille = tk.DoubleVar(value=taille_initiale)
        tk.Spinbox(self, from_=6, to=72, textvariable=self.taille, width=5)\
            .grid(row=2, column=1, padx=(0, 10), pady=(8, 12), sticky="w")

        cadre = ttk.Frame(self)
        cadre.grid(row=3, column=0, columnspan=2, pady=(0, 12))
        ttk.Button(cadre, text="Placer sur la page", command=self.valider)\
            .pack(side="left", padx=6)
        ttk.Button(cadre, text="Annuler", command=self.destroy).pack(side="left", padx=6)

        self.bind("<Return>", lambda e: self.valider())
        self.bind("<Escape>", lambda e: self.destroy())

    def valider(self) -> None:
        texte = self.champ.get()
        if not texte.strip():
            messagebox.showwarning("Ajouter du texte", "Veuillez saisir un texte.",
                                   parent=self)
            return
        self.resultat = (texte, max(6.0, min(72.0, float(self.taille.get()))))
        self.destroy()


class BoiteSignature(tk.Toplevel):
    """Fenêtre où l'on dessine sa signature à la souris ou au stylet."""

    def __init__(self, maitre):
        super().__init__(maitre)
        self.title("Ma signature — dessinez avec la souris")
        self.resizable(False, False)
        self.transient(maitre)
        self.grab_set()
        self.resultat: Image.Image | None = None
        self.traces: list[list[tuple[int, int]]] = []

        cadre = tk.Frame(self, bd=1, relief="solid")
        cadre.pack(padx=12, pady=(12, 6))
        self.toile = tk.Canvas(cadre, width=460, height=180, bg="white",
                               cursor="pencil")
        self.toile.pack()
        self.toile.bind("<ButtonPress-1>", self.commencer)
        self.toile.bind("<B1-Motion>", self.tracer)

        ttk.Label(self, text="Dessinez votre signature dans le cadre blanc.",
                  ).pack(pady=(0, 4))

        boutons = ttk.Frame(self)
        boutons.pack(pady=(0, 12))
        ttk.Button(boutons, text="Effacer", command=self.effacer).pack(side="left",
                                                                       padx=6)
        ttk.Button(boutons, text="Enregistrer ma signature", command=self.enregistrer)\
            .pack(side="left", padx=6)

    def commencer(self, evenement) -> None:
        self.traces.append([(evenement.x, evenement.y)])

    def tracer(self, evenement) -> None:
        if not self.traces:
            self.traces.append([(evenement.x, evenement.y)])
            return
        trace = self.traces[-1]
        x0, y0 = trace[-1]
        self.toile.create_line(x0, y0, evenement.x, evenement.y, width=3,
                               capstyle="round", smooth=True)
        trace.append((evenement.x, evenement.y))

    def effacer(self) -> None:
        self.toile.delete("all")
        self.traces.clear()

    def enregistrer(self) -> None:
        if not self.traces:
            messagebox.showwarning("Signature", "Le cadre est vide : dessinez "
                                   "votre signature d'abord.", parent=self)
            return
        image = Image.new("RGBA", (460, 180), (0, 0, 0, 0))
        from PIL import ImageDraw
        dessin = ImageDraw.Draw(image)
        for trace in self.traces:
            if len(trace) > 1:
                dessin.line(trace, fill=(20, 20, 80, 255), width=5, joint="curve")
        self.resultat = image.crop(image.getbbox()).copy()
        self.destroy()


# ================================================================== fenêtre

class EditeurPDF(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Éditeur PDF")
        self.geometry("1150x720")
        self.minsize(880, 560)

        self.document = DocumentPDF()
        self.chemin_signature = FICHIER_SIGNATURE if os.path.isfile(FICHIER_SIGNATURE) \
            else None
        self.mode = "normal"          # normal | texte | date | signature
        self.page_courante = 0
        self.taille_texte = 12.0
        self._vignettes: list[ImageTk.PhotoImage] = []
        self._hauteurs: list[int] = []
        self._apercu: ImageTk.PhotoImage | None = None
        self._echelle = 1.0
        self._glisse_depuis: int | None = None
        self._ligne_glissement: int | None = None

        self._construire_menu()
        self._construire_barre_outils()
        self._construire_zone_centrale()
        self._construire_barre_etat()

        self.bind("<Delete>", lambda e: self.supprimer_page())
        self.protocol("WM_DELETE_WINDOW", self.fermer)

        if self.chemin_signature:
            self.statut("Signature enregistrée chargée. Ouvrez un PDF pour commencer.")
        else:
            self.statut("Bienvenue ! Ouvrez un PDF pour commencer (fichiers 100 % "
                        "locaux, aucune connexion requise).")

    # ------------------------------------------------------------ construction

    def _construire_menu(self) -> None:
        barre = tk.Menu(self)
        fichier = tk.Menu(barre, tearoff=0)
        fichier.add_command(label="Ouvrir des PDF…", accelerator="Ctrl+O",
                            command=self.ouvrir)
        fichier.add_command(label="Ajouter des PDF (fusionner)…",
                            command=self.ajouter)
        fichier.add_separator()
        fichier.add_command(label="Enregistrer une copie…", accelerator="Ctrl+S",
                            command=self.enregistrer_copie)
        fichier.add_separator()
        fichier.add_command(label="Quitter", command=self.fermer)
        edition = tk.Menu(barre, tearoff=0)
        edition.add_command(label="Annuler", accelerator="Ctrl+Z",
                            command=self.annuler)
        edition.add_command(label="Refaire", accelerator="Ctrl+Y", command=self.refaire)
        edition.add_separator()
        edition.add_command(label="Supprimer la page sélectionnée", accelerator="Suppr",
                            command=self.supprimer_page)
        aide = tk.Menu(barre, tearoff=0)
        aide.add_command(label="À propos", command=self.a_propos)
        barre.add_cascade(label="Fichier", menu=fichier)
        barre.add_cascade(label="Édition", menu=edition)
        barre.add_cascade(label="Aide", menu=aide)
        self.config(menu=barre)
        self.bind("<Control-o>", lambda e: self.ouvrir())
        self.bind("<Control-s>", lambda e: self.enregistrer_copie())
        self.bind("<Control-z>", lambda e: self.annuler())
        self.bind("<Control-y>", lambda e: self.refaire())

    def _construire_barre_outils(self) -> None:
        barre = ttk.Frame(self, padding=(8, 6))
        barre.pack(side="top", fill="x")
        boutons = [
            ("📂 Ouvrir", self.ouvrir),
            ("➕ Ajouter / fusionner", self.ajouter),
            ("↶ Annuler", self.annuler),
            ("↷ Refaire", self.refaire),
            ("🗑 Supprimer la page", self.supprimer_page),
            ("🅰 Ajouter du texte", self.demander_texte),
            ("📅 Insérer la date", self.preparer_date),
            ("✍ Créer ma signature", self.creer_signature),
            ("🖊 Signer", self.signer),
            ("💾 Enregistrer une copie", self.enregistrer_copie),
        ]
        for etiquette, commande in boutons:
            ttk.Button(barre, text=etiquette, command=commande).pack(side="left",
                                                                     padx=3)

    def _construire_zone_centrale(self) -> None:
        corps = ttk.Frame(self)
        corps.pack(side="top", fill="both", expand=True)

        panneau_vignettes = ttk.LabelFrame(corps, text=" Pages (glissez pour "
                                           "réorganiser) ", padding=4)
        panneau_vignettes.pack(side="left", fill="y", padx=(8, 4), pady=8)

        self.toile_vignettes = tk.Canvas(panneau_vignettes, width=LARGEUR_VIGNETTE + 30,
                                         highlightthickness=0)
        ascenseur = ttk.Scrollbar(panneau_vignettes, orient="vertical",
                                  command=self.toile_vignettes.yview)
        self.toile_vignettes.configure(yscrollcommand=ascenseur.set)
        ascenseur.pack(side="right", fill="y")
        self.toile_vignettes.pack(side="left", fill="both", expand=True)
        self.toile_vignettes.bind("<ButtonPress-1>", self._vignette_presse)
        self.toile_vignettes.bind("<B1-Motion>", self._vignette_glisse)
        self.toile_vignettes.bind("<ButtonRelease-1>", self._vignette_relachee)
        self.toile_vignettes.bind("<MouseWheel>", self._molette_vignettes)
        self.toile_vignettes.bind("<Button-4>", self._molette_vignettes)
        self.toile_vignettes.bind("<Button-5>", self._molette_vignettes)

        panneau_apercu = ttk.LabelFrame(corps, text=" Aperçu de la page ", padding=4)
        panneau_apercu.pack(side="left", fill="both", expand=True, padx=(4, 8), pady=8)

        self.toile_apercu = tk.Canvas(panneau_apercu, bg="#525659",
                                      highlightthickness=0)
        asc_ap = ttk.Scrollbar(panneau_apercu, orient="vertical",
                               command=self.toile_apercu.yview)
        asc_h = ttk.Scrollbar(panneau_apercu, orient="horizontal",
                              command=self.toile_apercu.xview)
        self.toile_apercu.configure(yscrollcommand=asc_ap.set, xscrollcommand=asc_h.set)
        asc_h.pack(side="bottom", fill="x")
        asc_ap.pack(side="right", fill="y")
        self.toile_apercu.pack(side="left", fill="both", expand=True)
        self.toile_apercu.bind("<ButtonPress-1>", self._clic_apercu)
        self.toile_apercu.bind("<B1-Motion>", self._clic_apercu)
        self.toile_apercu.bind("<ButtonRelease-1>", self._relache_apercu)

    def _construire_barre_etat(self) -> None:
        self.barre_etat = ttk.Label(self, relief="sunken", anchor="w", padding=(8, 3))
        self.barre_etat.pack(side="bottom", fill="x")

    # ------------------------------------------------------------------ état

    def statut(self, message: str) -> None:
        self.barre_etat.config(text=message)

    def _exiger_page(self) -> int:
        if self.document.nb_pages == 0:
            messagebox.showinfo("Éditeur PDF", "Ouvrez d'abord un PDF.")
            raise DocumentVide
        return min(self.page_courante, self.document.nb_pages - 1)

    def _apres_modification(self) -> None:
        self.page_courante = min(self.page_courante, self.document.nb_pages - 1)
        self.rafraichir()

    def rafraichir(self) -> None:
        self._dessiner_vignettes()
        self._dessiner_apercu()
        if self.mode == "normal":
            self.statut(f"{self.document.nb_pages} page(s) — "
                        f"{'modifications non enregistrées' if self.document.modifie else 'document initial'}")

    # ------------------------------------------------------------ fichiers

    def ouvrir(self) -> None:
        chemins = filedialog.askopenfilenames(
            title="Ouvrir un ou plusieurs PDF (ils seront fusionnés dans l'ordre)",
            filetypes=[("Fichiers PDF", "*.pdf"), ("Tous les fichiers", "*")])
        if not chemins:
            return
        try:
            self.document.ouvrir(list(chemins))
        except Exception as erreur:
            messagebox.showerror("Ouverture impossible", f"Erreur : {erreur}")
            return
        self.mode = "normal"
        self.page_courante = 0
        self.rafraichir()
        if len(chemins) > 1:
            self.statut(f"{len(chemins)} fichiers fusionnés — "
                        f"{self.document.nb_pages} pages. Glissez les vignettes pour "
                        "réorganiser.")

    def ajouter(self) -> None:
        try:
            self._exiger_page()
        except DocumentVide:
            self.ouvrir()
            return
        chemins = filedialog.askopenfilenames(
            title="PDF à ajouter à la fin du document",
            filetypes=[("Fichiers PDF", "*.pdf"), ("Tous les fichiers", "*")])
        if not chemins:
            return
        try:
            self.document.ajouter(list(chemins))
        except Exception as erreur:
            messagebox.showerror("Ajout impossible", f"Erreur : {erreur}")
            return
        self._apres_modification()
        self.statut(f"{len(chemins)} fichier(s) ajouté(s) à la fin.")

    def enregistrer_copie(self) -> None:
        try:
            self._exiger_page()
        except DocumentVide:
            return
        original = self.document.doc.name or "document.pdf"
        dossier = os.path.dirname(original)
        nom = os.path.splitext(os.path.basename(original))[0]
        chemin = filedialog.asksaveasfilename(
            title="Enregistrer une copie (l'original n'est pas modifié)",
            initialdir=dossier or os.path.expanduser("~"),
            initialfile=f"{nom} - copie.pdf",
            defaultextension=".pdf",
            filetypes=[("Fichiers PDF", "*.pdf")])
        if not chemin:
            return
        try:
            self.document.enregistrer_copie(chemin)
        except Exception as erreur:
            messagebox.showerror("Enregistrement impossible", f"Erreur : {erreur}")
            return
        self.statut(f"Copie enregistrée : {chemin} — l'original est intact.")

    def fermer(self) -> None:
        if self.document.modifie:
            reponse = messagebox.askyesnocancel(
                "Quitter", "Des modifications ne sont pas enregistrées.\n"
                "Enregistrer une copie avant de quitter ?")
            if reponse is None:
                return
            if reponse:
                self.enregistrer_copie()
        self.destroy()

    # ---------------------------------------------------------- annulation

    def annuler(self) -> None:
        try:
            self._exiger_page()
        except DocumentVide:
            return
        if self.document.annuler():
            self._apres_modification()
            self.statut("Dernière action annulée.")
        else:
            self.statut("Rien à annuler.")

    def refaire(self) -> None:
        try:
            self._exiger_page()
        except DocumentVide:
            return
        if self.document.refaire():
            self._apres_modification()
            self.statut("Action rétablie.")
        else:
            self.statut("Rien à rétablir.")

    # ------------------------------------------------------------ structure

    def supprimer_page(self) -> None:
        try:
            self._exiger_page()
        except DocumentVide:
            return
        if self.document.nb_pages == 1:
            messagebox.showwarning("Supprimer la page",
                                   "Impossible de supprimer la dernière page. "
                                   "Ouvrez un autre PDF ou quittez.")
            return
        numero = self.page_courante
        if not messagebox.askyesno("Supprimer la page",
                                   f"Supprimer la page {numero + 1} ?"):
            return
        self.document.supprimer_pages([numero])
        self._apres_modification()
        self.statut(f"Page {numero + 1} supprimée.")

    # -------------------------------------------------------- inscriptions

    def demander_texte(self) -> None:
        try:
            self._exiger_page()
        except DocumentVide:
            return
        boite = BoiteTexte(self, self.taille_texte)
        self.wait_window(boite)
        if boite.resultat:
            self._texte_en_attente = boite.resultat
            self.taille_texte = boite.resultat[1]
            self.mode = "texte"
            self.statut("Cliquez sur la page à l'endroit où placer le texte.")

    def preparer_date(self) -> None:
        try:
            self._exiger_page()
        except DocumentVide:
            return
        self.mode = "date"
        self.statut("Cliquez sur la page pour y insérer la date du jour.")

    def creer_signature(self) -> None:
        boite = BoiteSignature(self)
        self.wait_window(boite)
        if boite.resultat is None:
            return
        os.makedirs(DOSSIER_CONFIG, exist_ok=True)
        boite.resultat.save(FICHIER_SIGNATURE)
        self.chemin_signature = FICHIER_SIGNATURE
        self.statut("Signature enregistrée — elle sera proposée à chaque "
                    "utilisation. Cliquez « Signer » pour la placer.")

    def signer(self) -> None:
        try:
            self._exiger_page()
        except DocumentVide:
            return
        if not self.chemin_signature or not os.path.isfile(self.chemin_signature):
            self.creer_signature()
            if not self.chemin_signature:
                return
        self.mode = "signature"
        self.statut("Cliquez-glissez sur la page pour dessiner le rectangle où "
                    "placer votre signature.")

    def _clic_apercu(self, evenement) -> None:
        if self.mode == "normal" or self.document.nb_pages == 0:
            return
        self._debut_glisse = (evenement.x, evenement.y)

    def _relache_apercu(self, evenement) -> None:
        if self.mode == "normal" or self.document.nb_pages == 0:
            return
        debut = getattr(self, "_debut_glisse", None)
        if not debut:
            return
        self.toile_apercu.delete("rect_mode")
        try:
            page_num = self._exiger_page()
        except DocumentVide:
            return
        page = self.document.doc.load_page(page_num)
        x1, y1 = (debut[0] / self._echelle, debut[1] / self._echelle)
        x2, y2 = (evenement.x / self._echelle, evenement.y / self._echelle)
        try:
            if self.mode == "texte":
                texte, taille = self._texte_en_attente
                self.document.inserer_texte(page_num, x1, y1, texte, taille)
                self.statut(f"Texte ajouté page {page_num + 1}.")
            elif self.mode == "date":
                self.document.inserer_date(page_num, x1, y1, self.taille_texte)
                self.statut(f"Date ajoutée page {page_num + 1}.")
            elif self.mode == "signature":
                self.document.inserer_signature(page_num, x1, y1, x2, y2,
                                                self.chemin_signature)
                self.statut(f"Signature apposée page {page_num + 1}.")
        except Exception as erreur:
            messagebox.showerror("Action impossible", f"Erreur : {erreur}")
        else:
            self.mode = "normal"
            self._apres_modification()
        finally:
            self._debut_glisse = None

    # ------------------------------------------------------------- vignettes

    def _dessiner_vignettes(self) -> None:
        self.toile_vignettes.delete("all")
        self._vignettes.clear()
        self._hauteurs.clear()
        y = 8
        for numero in range(self.document.nb_pages):
            try:
                pixmap = self.document.pixmap_page(numero, LARGEUR_VIGNETTE)
            except Exception:
                continue
            image = Image.frombytes("RGB", (pixmap.width, pixmap.height),
                                    pixmap.samples)
            photo = ImageTk.PhotoImage(image)
            self._vignettes.append(photo)
            self._hauteurs.append(pixmap.height)
            cadre = ("#2a7fff" if numero == self.page_courante else "#c8c8c8")
            self.toile_vignettes.create_rectangle(4, y - 4, LARGEUR_VIGNETTE + 8,
                                                  y + pixmap.height + 4,
                                                  outline=cadre, width=2,
                                                  tags=(f"vig{numero}",))
            self.toile_vignettes.create_image(6, y, image=photo, anchor="nw",
                                              tags=(f"vig{numero}",))
            y += pixmap.height + 22
        self.toile_vignettes.configure(scrollregion=(0, 0, LARGEUR_VIGNETTE + 30, y))

    def _page_sous_souris(self, evenement) -> int | None:
        if len(self._hauteurs) != self.document.nb_pages:
            return None
        bas = 8
        for i, hauteur in enumerate(self._hauteurs):
            bas += hauteur + 22
            if evenement.y < bas:
                return i
        return None

    def _vignette_presse(self, evenement) -> None:
        numero = self._page_sous_souris(evenement)
        if numero is None:
            return
        self._glisse_depuis = numero
        self._selectionner_page(numero)

    def _vignette_glisse(self, evenement) -> None:
        if self._glisse_depuis is None:
            return
        numero = self._page_sous_souris(evenement)
        if numero is None or numero == self._ligne_glissement:
            return
        self.toile_vignettes.delete("ligne_insersion")
        y = self._sommet_vignette(numero) - 6
        self.toile_vignettes.create_line(
            2, y, LARGEUR_VIGNETTE + 12, y, fill="#ff6600", width=3,
            tags=("ligne_insersion",))
        self._ligne_glissement = numero

    def _vignette_relachee(self, evenement) -> None:
        depart = self._glisse_depuis
        arrivee = self._ligne_glissement
        self._glisse_depuis = None
        self._ligne_glissement = None
        self.toile_vignettes.delete("ligne_insersion")
        if depart is None or arrivee is None or depart == arrivee:
            return
        try:
            self.document.deplacer_page(depart, arrivee)
        except Exception as erreur:
            messagebox.showerror("Déplacement impossible", f"Erreur : {erreur}")
            return
        self.page_courante = arrivee
        self._apres_modification()
        self.statut(f"Page {depart + 1} déplacée vers la position {arrivee + 1}.")

    def _sommet_vignette(self, numero: int) -> int:
        y = 8
        for hauteur in self._hauteurs[:numero]:
            y += hauteur + 22
        return y

    def _molette_vignettes(self, evenement) -> None:
        monter = getattr(evenement, "num", 0) == 4 \
            or getattr(evenement, "delta", 0) > 0
        self.toile_vignettes.yview_scroll(-2 if monter else 2, "units")

    def _selectionner_page(self, numero: int) -> None:
        self.page_courante = numero
        self._dessiner_vignettes()
        self._dessiner_apercu()

    # --------------------------------------------------------------- aperçu

    def _dessiner_apercu(self) -> None:
        self.toile_apercu.delete("all")
        self._apercu = None
        if self.document.nb_pages == 0:
            return
        numero = min(self.page_courante, self.document.nb_pages - 1)
        largeur = max(self.toile_apercu.winfo_width() - 24, 300)
        pixmap = self.document.pixmap_page(numero, largeur)
        image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
        self._apercu = ImageTk.PhotoImage(image)
        page = self.document.doc.load_page(numero)
        self._echelle = pixmap.width / page.rect.width
        self.toile_apercu.create_image(8, 8, image=self._apercu, anchor="nw")
        self.toile_apercu.configure(scrollregion=(0, 0, pixmap.width + 16,
                                                  pixmap.height + 16))

    def a_propos(self) -> None:
        messagebox.showinfo(
            "À propos", "Éditeur PDF — application locale et hors ligne.\n\n"
            "• Vos fichiers restent sur votre ordinateur.\n"
            "• L'original n'est jamais modifié : « Enregistrer une copie » "
            "crée un nouveau fichier.\n\n"
            "D'après PyMuPDF et Pillow (bibliothèques locales).")


def principal() -> None:
    EditeurPDF().mainloop()


if __name__ == "__main__":
    principal()
