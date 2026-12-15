#!/bin/sh
set -eu
cd -- "$(dirname -- "$0")"
PYTHON=${PYTHON:-python3}
if ! command -v "$PYTHON" >/dev/null 2>&1 || ! "$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3,11))'; then
    echo 'Python 3.11+ necessário.' >&2; exit 1
fi
case ${1:-} in
    --logs)
        [ "$#" -eq 1 ] || exit 2
        exec "$PYTHON" -B -c 'import platform_support; print(platform_support.data_dir() / "overlay.log")';;
    --check|--headless-check)
        [ "$#" -eq 1 ] || exit 2
        if [ "$1" = --headless-check ]; then exec "$PYTHON" -B linux_preflight.py --headless; fi
        exec "$PYTHON" -B linux_preflight.py;;
    --teste)
        [ "$#" -eq 1 ] || exit 2
        tmp=$(mktemp -d "${TMPDIR:-/tmp}/wraeclast-teste.XXXXXXXX")
        trap 'rm -rf -- "$tmp"' EXIT
        trap 'exit 130' INT
        trap 'exit 143' TERM
        export WRAECLAST_DATA_DIR="$tmp" WRAECLAST_OFFLINE=1 WRAECLAST_DIAGNOSTIC=1
        "$PYTHON" -B linux_preflight.py
        "$PYTHON" -B overlay.py
        exit $?;;
    --offline) export WRAECLAST_OFFLINE=1; shift;;
    ''|--overlay|--overlay-web|--safe-window) ;;
    *) echo 'Uso: sh INICIAR_LINUX.sh [--check|--headless-check|--logs|--teste|--offline [--safe-window] [--overlay|--overlay-web]]' >&2; exit 2;;
esac
case ${1:-} in
    --safe-window)
        [ "$#" -le 2 ] || exit 2
        case ${2:-} in ''|--overlay|--overlay-web) ;; *) exit 2;; esac;;
    --overlay|--overlay-web) [ "$#" -eq 1 ] || exit 2;;
    "") [ "$#" -eq 0 ] || exit 2;;
    *) exit 2;;
esac
"$PYTHON" -B linux_preflight.py
exec "$PYTHON" -B overlay.py "$@"
