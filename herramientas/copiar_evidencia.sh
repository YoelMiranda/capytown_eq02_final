#!/usr/bin/env bash
# Copia la evidencia de una tanda (por defecto la última) del Pi5 al repositorio.
#   ./herramientas/copiar_evidencia.sh                       # en el Pi5, la última carpeta
#   ./herramientas/copiar_evidencia.sh ~/granprix_evidencia/20261210_101500
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ORIGEN="${1:-$(ls -d "$HOME"/granprix_evidencia/*/ | sort | tail -1)}"
DESTINO="$REPO/evidencia/tanda_oficial"
mkdir -p "$DESTINO"
cp -r "$ORIGEN"/. "$DESTINO"/
echo "== copiado $ORIGEN -> $DESTINO"
python3 "$REPO/herramientas/validar_evidencia.py" "$DESTINO"
