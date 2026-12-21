#!/bin/sh
set -eu
STUDIO_DIRECTORY=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$STUDIO_DIRECTORY/linux.py" "$@"
