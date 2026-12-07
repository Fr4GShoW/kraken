#!/usr/bin/env bash
# Build dist/kraken-ai_<version>_all.deb  (needs: dpkg-deb, python3)
#   install:  sudo apt install ./dist/kraken-ai_<version>_all.deb
set -euo pipefail
REPO="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
VERSION="${VERSION:-$(sed -n 's/^VERSION *= *"\(.*\)"/\1/p' "$REPO/kraken/setup.py" | head -1)}"
PKG="kraken-ai_${VERSION}_all"
BUILD="$REPO/build/$PKG"
mkdir -p "$REPO/dist"
rm -rf "$BUILD"

python3 "$REPO/packaging/stage.py" "$BUILD/opt/kraken"
chmod 0755 "$BUILD/opt/kraken/bin/kraken" "$BUILD/opt/kraken/install.sh" "$BUILD/opt/kraken/uninstall.sh"
find "$BUILD/opt/kraken" -name '*.bat' -o -name '*.cmd' -o -name '*.ps1' | xargs -r rm -f

mkdir -p "$BUILD/usr/bin" "$BUILD/usr/share/applications" \
         "$BUILD/usr/share/icons/hicolor/256x256/apps" "$BUILD/usr/share/icons/hicolor/scalable/apps" \
         "$BUILD/usr/share/doc/kraken-ai" "$BUILD/DEBIAN"
for l in kraken kraken-gui kraken-mcp; do ln -s /opt/kraken/bin/kraken "$BUILD/usr/bin/$l"; done
cp "$REPO/kraken/assets/kraken-logo.png" "$BUILD/usr/share/icons/hicolor/256x256/apps/kraken.png"
cp "$REPO/kraken/assets/kraken-logo.svg" "$BUILD/usr/share/icons/hicolor/scalable/apps/kraken.svg"
cp "$REPO/LICENSE" "$BUILD/usr/share/doc/kraken-ai/copyright"

cat > "$BUILD/usr/share/applications/kraken-ai.desktop" <<DESK
[Desktop Entry]
Type=Application
Version=1.0
Name=Kraken AI
GenericName=AI Security Assistant
Comment=Control panel for the Kraken AI MCP server
Exec=kraken gui
Icon=kraken
Terminal=false
Categories=Utility;Security;
Keywords=security;pentest;ai;mcp;
StartupWMClass=Kraken AI
Actions=terminal;

[Desktop Action terminal]
Name=Prompt terminal
Exec=x-terminal-emulator -e kraken terminal
DESK

SIZE=$(du -sk "$BUILD/opt" | cut -f1)
cat > "$BUILD/DEBIAN/control" <<CTRL
Package: kraken-ai
Version: $VERSION
Section: net
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), python3-venv, python3-pip, python3-tk, curl
Recommends: git, nmap, sqlmap, ffuf, gobuster
Suggests: kali-linux-headless
Installed-Size: $SIZE
Maintainer: Fr4GShoW <Fr4GShoW@users.noreply.github.com>
Homepage: https://github.com/Fr4GShoW/kraken
Description: AI security automation MCP server with a control panel
 Kraken AI connects your AI coding tools (Claude Code, Claude Desktop,
 Cursor, Windsurf, VS Code Copilot, Gemini CLI, Codex CLI, OpenCode) to
 120+ security tools through the Model Context Protocol.
 .
 After installing, open "Kraken AI" from the applications menu (or run
 "kraken install") to finish the per-user setup.
CTRL

cat > "$BUILD/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
    command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
    command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -f /usr/share/icons/hicolor || true
    echo ""
    echo "  Kraken AI installed. Open 'Kraken AI' from your applications menu"
    echo "  (or run: kraken install) to finish setup for your user."
    echo ""
fi
exit 0
POST
cat > "$BUILD/DEBIAN/postrm" <<'POSTRM'
#!/bin/sh
set -e
if [ "$1" = "remove" ] || [ "$1" = "purge" ]; then
    command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
fi
exit 0
POSTRM
cat > "$BUILD/DEBIAN/prerm" <<'PRERM'
#!/bin/sh
# Per-user data (~/.local/share/kraken), autostart units and AI-client
# registrations are owned by each user: run `kraken uninstall` before removing.
exit 0
PRERM
chmod 0755 "$BUILD/DEBIAN/postinst" "$BUILD/DEBIAN/postrm" "$BUILD/DEBIAN/prerm"
find "$BUILD" -type d -exec chmod 0755 {} +
find "$BUILD/opt" -type f ! -perm -u+x -exec chmod 0644 {} +

dpkg-deb --root-owner-group -Zxz --build "$BUILD" "$REPO/dist/$PKG.deb" >/dev/null
echo "built dist/$PKG.deb ($(du -h "$REPO/dist/$PKG.deb" | cut -f1))"
