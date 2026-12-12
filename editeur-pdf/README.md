# Éditeur PDF — application de bureau locale (Linux / Ubuntu)

Application de bureau qui fonctionne **entièrement hors ligne** : vos fichiers
ne quittent jamais votre ordinateur et l'original n'est **jamais modifié** —
l'enregistrement crée toujours une nouvelle copie.

## Installation

```bash
cd editeur-pdf
./install.sh
```

Aucun mot de passe administrateur n'est demandé : tout est installé dans
votre dossier personnel (`~/.local/share/editeur-pdf`). Une connexion
Internet est nécessaire **une seule fois**, pendant l'installation, pour
télécharger les deux bibliothèques locales (PyMuPDF et Pillow) ; ensuite,
plus jamais.

À la fin de l'installation :
- une icône **« Éditeur PDF »** apparaît sur votre **bureau** ;
- l'application figure aussi dans le **menu des applications**.

Si le double-clic sur l'icône du bureau est bloqué (GNOME) : clic droit sur
l'icône → **« Autoriser le lancement »**.

Si l'installateur échoue faute d'environnement Python isolé, la seule
commande `sudo` qui peut débloquer est :

```bash
sudo apt install python3-venv
```

## Utilisation

1. **Ouvrir / fusionner** — « 📂 Ouvrir » accepte plusieurs PDF à la fois :
   ils sont fusionnés dans l'ordre sélectionné. « ➕ Ajouter / fusionner »
   ajoute d'autres fichiers à la fin du document courant.
2. **Voir les pages** — les vignettes sont dans le panneau de gauche ;
   cliquez pour afficher une page dans l'aperçu de droite.
3. **Réorganiser** — faites glisser une vignette : une ligne orange indique
   la nouvelle position.
4. **Supprimer** — sélectionnez une page puis « 🗑 Supprimer la page »
   (ou la touche Suppr).
5. **Ajouter du texte** — « 🅰 Ajouter du texte », saisissez le texte et la
   taille, puis cliquez sur la page à l'endroit voulu.
6. **Date** — « 📅 Insérer la date » puis cliquez sur la page : la date du
   jour y est insérée (« Le 31/12/2025 »).
7. **Signer** — « ✍ Créer ma signature » pour dessiner votre signature à la
   souris (ou au stylet). Elle est **conservée** pour les prochaines
   sessions (~/.config/editeur-pdf/signature.png). Ensuite « 🖊 Signer » :
   cliquez-glissez sur la page pour dessiner le rectangle où la placer
   (les proportions sont respectées).
8. **Enregistrer** — « 💾 Enregistrer une copie » crée un nouveau fichier ;
   l'original reste intact.

Menu **Édition** : Annuler / Refaire (Ctrl+Z / Ctrl+Y), jusqu'à 25 actions.

## Confidentialité

- Aucune connexion réseau n'est utilisée par l'application.
- Aucun fichier n'est envoyé nulle part ; tout se passe sur votre machine.
- Votre signature est stockée uniquement dans `~/.config/editeur-pdf/`.

## Désinstallation

```bash
./uninstall.sh
```

Vos documents et votre signature enregistrée ne sont pas supprimés.

## Structure

```
editeur-pdf/
├── install.sh          Installation (sans sudo) : icône bureau + menu
├── uninstall.sh        Désinstallation
├── README.md           Ce fichier
└── app/
    ├── pdf_editor.py   Interface graphique (Tkinter, en français)
    ├── pdf_core.py     Logique PDF (PyMuPDF) : fusion, pages, texte, signature
    └── icon.png        Icône de l'application
```
