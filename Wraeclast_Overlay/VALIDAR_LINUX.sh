#!/bin/sh
set -eu
cd -- "$(dirname -- "$0")"
PYTHON=${PYTHON:-python3}
OUT=${1:-"$HOME/Wraeclast_Validacao_$(date +%Y%m%d_%H%M%S)_$$"}
shift "$(( $# > 0 ? 1 : 0 ))"
exec "$PYTHON" -B coletar_validacao.py --out "$OUT" "$@"
