#!/bin/sh
# Opt-in economy provider. Never start implicitly, never bind externally.
set -eu
cd -- "$(dirname -- "$0")"
PYTHON=${PYTHON:-python3}
if [ -z "${WRAECLAST_BACKEND_CONTACT:-}" ]; then
    printf '%s' 'Contato real para User-Agent do provedor autorizado: '
    IFS= read -r WRAECLAST_BACKEND_CONTACT
fi
[ -n "$WRAECLAST_BACKEND_CONTACT" ] || { echo 'Contato obrigatório.' >&2; exit 1; }
export WRAECLAST_BACKEND_CONTACT WRAECLAST_BACKEND_BIND=127.0.0.1
exec "$PYTHON" -B economy_backend.py
