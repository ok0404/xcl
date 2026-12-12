"""Logique métier de l'éditeur PDF, indépendante de l'interface graphique.

Toutes les opérations se font en mémoire : le fichier d'origine n'est
jamais modifié, seule la copie enregistrée par l'utilisateur est écrite.
"""

from __future__ import annotations

import datetime
import os

import pymupdf


class DocumentVide(Exception):
    """Levée quand une action est demandée alors qu'aucun document n'est ouvert."""


class DocumentPDF:
    """Document PDF en cours d'édition, avec annulation et rendu des pages."""

    def __init__(self) -> None:
        self.doc: pymupdf.Document | None = None
        self._annules: list[bytes] = []
        self._refaits: list[bytes] = []

    # ------------------------------------------------------------------ état

    @property
    def nb_pages(self) -> int:
        return 0 if self.doc is None else self.doc.page_count

    @property
    def modifie(self) -> bool:
        return self.doc is not None and bool(self._annules)

    def _exiger_document(self) -> pymupdf.Document:
        if self.doc is None:
            raise DocumentVide("Aucun document ouvert.")
        return self.doc

    def _pousser_etat(self) -> None:
        self._annules.append(self.doc.tobytes(garbage=0, deflate=False))
        if len(self._annules) > 25:
            self._annules.pop(0)
        self._refaits.clear()

    def annuler(self) -> bool:
        if not self._annules:
            return False
        self._refaits.append(self.doc.tobytes(garbage=0, deflate=False))
        self.doc.close()
        self.doc = pymupdf.open(stream=self._annules.pop(), filetype="pdf")
        return True

    def refaire(self) -> bool:
        if not self._refaits:
            return False
        self._annules.append(self.doc.tobytes(garbage=0, deflate=False))
        self.doc.close()
        self.doc = pymupdf.open(stream=self._refaits.pop(), filetype="pdf")
        return True

    # ------------------------------------------------------- ouvrir / fusion

    def ouvrir(self, chemins: list[str]) -> None:
        """Ouvre une ou plusieurs piles de pages fusionnées dans l'ordre donné."""
        if not chemins:
            raise ValueError("Aucun fichier fourni.")
        doc = pymupdf.open(chemins[0])
        for chemin in chemins[1:]:
            doc.insert_pdf(pymupdf.open(chemin))
        self.doc = doc
        self._annules.clear()
        self._refaits.clear()

    def ajouter(self, chemins: list[str]) -> None:
        """Ajoute des fichiers PDF à la fin du document courant."""
        doc = self._exiger_document()
        if not chemins:
            raise ValueError("Aucun fichier fourni.")
        self._pousser_etat()
        for chemin in chemins:
            doc.insert_pdf(pymupdf.open(chemin))

    # ------------------------------------------------------------- structure

    def deplacer_page(self, de: int, vers: int) -> None:
        doc = self._exiger_document()
        if not (0 <= de < doc.page_count and 0 <= vers < doc.page_count):
            raise IndexError("Numéro de page hors limites.")
        if de == vers:
            return
        self._pousser_etat()
        doc.move_page(de, vers)

    def supprimer_pages(self, indices: list[int]) -> None:
        doc = self._exiger_document()
        indices = sorted({i for i in indices if 0 <= i < doc.page_count}, reverse=True)
        if not indices:
            raise IndexError("Aucune page valide à supprimer.")
        self._pousser_etat()
        doc.delete_pages(indices)

    # ---------------------------------------------------------------- rendu

    def pixmap_page(self, numero: int, largeur_max: int) -> pymupdf.Pixmap:
        doc = self._exiger_document()
        if not (0 <= numero < doc.page_count):
            raise IndexError("Numéro de page hors limites.")
        page = doc.load_page(numero)
        ratio = largeur_max / max(page.rect.width, 1.0)
        matrice = pymupdf.Matrix(ratio, ratio)
        return page.get_pixmap(matrix=matrice, alpha=False)

    # ------------------------------------------------------------ inscription

    def inserer_texte(self, numero: int, x: float, y: float, texte: str,
                      taille: float = 12.0) -> None:
        doc = self._exiger_document()
        if not texte.strip():
            raise ValueError("Le texte est vide.")
        page = doc.load_page(numero)
        self._pousser_etat()
        page.insert_text((x, y), texte, fontsize=taille, fontname="helv",
                         color=(0, 0, 0))

    def inserer_date(self, numero: int, x: float, y: float,
                     taille: float = 12.0) -> None:
        date = datetime.date.today().strftime("%d/%m/%Y")
        self.inserer_texte(numero, x, y, f"Le {date}", taille)

    def inserer_signature(self, numero: int, x: float, y: float,
                          x2: float, y2: float, chemin_image: str) -> None:
        """Place la signature dans le rectangle dessiné à la souris."""
        doc = self._exiger_document()
        if not os.path.isfile(chemin_image):
            raise FileNotFoundError("Aucune signature enregistrée.")
        largeur = abs(x2 - x)
        hauteur = abs(y2 - y)
        if largeur < 5 or hauteur < 5:
            raise ValueError("Zone trop petite : cliquez-glissez pour dessiner "
                             "le rectangle de la signature.")
        page = doc.load_page(numero)
        rect = pymupdf.Rect(min(x, x2), min(y, y2), max(x, x2), max(y, y2))
        self._pousser_etat()
        page.insert_image(rect, filename=chemin_image, keep_proportion=True)

    # ----------------------------------------------------------- enregistrement

    def enregistrer_copie(self, chemin: str) -> str:
        """Enregistre le document dans un nouveau fichier, sans toucher l'original."""
        doc = self._exiger_document()
        if os.path.abspath(chemin) == os.path.abspath(doc.name):
            raise ValueError("Choisissez un nom différent du fichier d'origine "
                             "pour ne pas l'écraser.")
        doc.save(chemin, garbage=3, deflate=True)
        return chemin
