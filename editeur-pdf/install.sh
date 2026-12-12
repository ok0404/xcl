#!/usr/bin/env bash
# Installateur de l'Éditeur PDF — aucun droit administrateur requis.
# Tout est installé dans votre dossier personnel ; vos fichiers restent locaux.
set -euo pipefail

SOURCE_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="${HOME}/.local/share/editeur-pdf"
ICON_DIR="${HOME}/.local/share/icons/hicolor/256x256/apps"

echo "=== Installation de l'Éditeur PDF (sans mot de passe administrateur) ==="

command -v python3 >/dev/null 2>&1 || {
    echo "Erreur : Python 3 n'est pas installé. Installez-le (ex. : sudo apt install python3) puis relancez."
    exit 1
}

if ! python3 -c "import tkinter" >/dev/null 2>&1; then
    echo ""
    echo "ATTENTION : le module graphique Tkinter n'est pas présent sur votre système."
    echo "Une seule installation est nécessaire pour l'ajouter (elle demande le mot"
    echo "de passe administrateur, c'est la SEULE de toute l'installation) :"
    echo ""
    echo "    sudo apt install python3-tk"
    echo ""
    echo "Relancez ensuite ce script."
    exit 1
fi

mkdir -p "${APP_DIR}/app" "$ICON_DIR"
cp -f "${SOURCE_DIR}/app/pdf_editor.py" "${SOURCE_DIR}/app/pdf_core.py" "${APP_DIR}/app/"
cp -f "${SOURCE_DIR}/app/icon.png" "${APP_DIR}/app/icon.png"
cp -f "${SOURCE_DIR}/app/icon.png" "${ICON_DIR}/editeur-pdf.png"

# ---------------------------------------------------------------- bibliothèques
BIBLIOTHEQUES_OK=0

if python3 -c "import ensurepip" >/dev/null 2>&1; then
    echo "--> Création d'un environnement Python isolé (aucun droit root nécessaire)…"
    if python3 -m venv "${APP_DIR}/venv" 2>/dev/null; then
        if "${APP_DIR}/venv/bin/pip" install --quiet --disable-pip-version-check pymupdf pillow; then
            BIBLIOTHEQUES_OK=1
        fi
    fi
fi

if [ "$BIBLIOTHEQUES_OK" -eq 0 ]; then
    echo "--> Environnement isolé indisponible, installation dans votre dossier personnel (~/.local)…"
    if python3 -m pip install --user --break-system-packages --quiet --disable-pip-version-check pymupdf pillow \
       || python3 -m pip install --user --quiet --disable-pip-version-check pymupdf pillow; then
        BIBLIOTHEQUES_OK=1
    fi
fi

if [ "$BIBLIOTHEQUES_OK" -eq 0 ]; then
    echo "Erreur : l'installation des bibliothèques a échoué."
    echo "Sur Ubuntu/Debian, la seule commande « sudo » qui peut débloquer est :"
    echo "    sudo apt install python3-venv"
    echo "Puis relancez ce script."
    exit 1
fi

# ---------------------------------------------------------------------- lanceur
cat > "${APP_DIR}/lancer.sh" <<EOF
#!/usr/bin/env bash
DIR="\$(cd "\$(dirname "\$(readlink -f "\$0")")" && pwd)"
if ! python3 -c "import tkinter" >/dev/null 2>&1; then
    MSG="Le module graphique Tkinter est absent.\nOuvrez un terminal et lancez :\nsudo apt install python3-tk"
    command -v zenity >/dev/null 2>&1 && zenity --error --text="\$MSG" || { printf '%b\n' "\$MSG" >&2; sleep 5; }
    exit 1
fi
if [ -x "\${DIR}/venv/bin/python" ]; then
    exec "\${DIR}/venv/bin/python" "\${DIR}/app/pdf_editor.py" "\$@"
fi
SITE="\$(ls -d "\${HOME}"/.local/lib/python3*/site-packages 2>/dev/null | head -n 1)"
if [ -n "\${SITE}" ]; then
    PYTHONPATH="\${SITE}\${PYTHONPATH:+:\$PYTHONPATH}"
    export PYTHONPATH
fi
exec python3 "\${DIR}/app/pdf_editor.py" "\$@"
EOF
chmod +x "${APP_DIR}/lancer.sh"

# ------------------------------------------------------------ lanceurs visibles
CONTENU_DESKTOP="[Desktop Entry]
Type=Application
Version=1.0
Name=Éditeur PDF
GenericName=Éditeur de documents PDF
Comment=Fusionner, réorganiser, signer vos PDF — hors ligne, 100 % local
Exec=\"${APP_DIR}/lancer.sh\"
Icon=${ICON_DIR}/editeur-pdf.png
Terminal=false
Categories=Office;Viewer;Utility;
StartupNotify=true"

FICHIER_MENU="${HOME}/.local/share/applications/editeur-pdf.desktop"
mkdir -p "${HOME}/.local/share/applications"
echo "$CONTENU_DESKTOP" > "$FICHIER_MENU"
chmod +x "$FICHIER_MENU"

BUREAU="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
[ -z "$BUREAU" ] && { [ -d "${HOME}/Bureau" ] && BUREAU="${HOME}/Bureau" || BUREAU="${HOME}/Desktop"; }
mkdir -p "$BUREAU"
FICHIER_BUREAU="${BUREAU}/editeur-pdf.desktop"
echo "$CONTENU_DESKTOP" > "$FICHIER_BUREAU"
chmod +x "$FICHIER_BUREAU"
command -v gio >/dev/null 2>&1 && gio set "$FICHIER_BUREAU" metadata::trusted true 2>/dev/null || true

command -v update-desktop-database >/dev/null 2>&1 \
    && update-desktop-database "${HOME}/.local/share/applications" 2>/dev/null || true

echo ""
echo "=== Installation terminée ==="
echo "  • Icône « Éditeur PDF » sur le bureau : $FICHIER_BUREAU"
echo "    (si le double-clic est bloqué par le bureau : clic droit → « Autoriser le lancement »)"
echo "  • Entrée « Éditeur PDF » dans le menu des applications."
echo "  • Fichiers installés dans : $APP_DIR"
echo "  • Signature conservée dans : ~/.config/editeur-pdf/signature.png"
echo ""
echo "Aucune connexion Internet n'est nécessaire pour utiliser l'application :"
echo "tout fonctionne en local, vos documents ne quittent jamais votre ordinateur."
