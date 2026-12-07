#!/usr/bin/env bash
# Build both installers into dist/:  .deb (Kali/Debian/Ubuntu) and Setup .exe (Windows)
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
./linux/build-deb.sh
./windows/build-exe.sh
