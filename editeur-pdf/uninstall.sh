#!/usr/bin/env bash
# Désinstalle proprement l'Éditeur PDF (vos documents ne sont pas touchés).
set -euo pipefail
APP_DIR="${HOME}/.local/share/editeur-pdf"
rm -rf "$APP_DIR"
rm -f "${HOME}/.local/share/applications/editeur-pdf.desktop"
rm -f "${HOME}/.local/share/icons/hicolor/256x256/apps/editeur-pdf.png"
BUREAU="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
[ -z "$BUREAU" ] && { [ -d "${HOME}/Bureau" ] && BUREAU="${HOME}/Bureau" || BUREAU="${HOME}/Desktop"; }
rm -f "${BUREAU}/editeur-pdf.desktop"
echo "Éditeur PDF désinstallé."
echo "Votre signature (~/.config/editeur-pdf/) et vos documents n'ont pas été supprimés."
