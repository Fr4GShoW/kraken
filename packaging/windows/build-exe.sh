#!/usr/bin/env bash
# Build dist/KrakenAI-Setup-<version>.exe with NSIS (works on Linux: apt install nsis)
set -euo pipefail
REPO="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
VERSION="${VERSION:-$(sed -n 's/^VERSION *= *"\(.*\)"/\1/p' "$REPO/kraken/setup.py" | head -1)}"
STAGE="$REPO/build/windows"
OUT="$REPO/dist/KrakenAI-Setup-$VERSION.exe"
mkdir -p "$REPO/dist"
python3 "$REPO/packaging/stage.py" "$STAGE"
rm -f "$STAGE/install.sh" "$STAGE/uninstall.sh"
makensis -V2 -DVERSION="$VERSION" -DSRC="$STAGE" -DOUTFILE="$OUT" "$REPO/packaging/windows/kraken.nsi"
echo "built dist/$(basename "$OUT") ($(du -h "$OUT" | cut -f1))"
