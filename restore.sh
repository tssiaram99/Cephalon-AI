#!/usr/bin/env bash
set -e

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKUP_DIR="$REPO_DIR/backup"

echo "==> 1. Backing up existing ~/.bashrc and restoring shell/Fastfetch configs..."
[ -f ~/.bashrc ] && cp ~/.bashrc ~/.bashrc.pre-cephalon.bak
cp "$BACKUP_DIR/shell/bashrc" ~/.bashrc
if [ -d "$BACKUP_DIR/shell/fastfetch" ]; then
    mkdir -p ~/.config
    cp -r "$BACKUP_DIR/shell/fastfetch" ~/.config/
fi

echo "==> 2. Restoring systemd user services and KDE autostart..."
mkdir -p ~/.config/systemd/user ~/.config/autostart
cp "$BACKUP_DIR/systemd/"*.service ~/.config/systemd/user/ 2>/dev/null || true
cp "$BACKUP_DIR/autostart/cephalon-hud.desktop" ~/.config/autostart/ 2>/dev/null || true

echo "==> 3. Restoring Falkon zero-chrome theme and cephalon profile..."
FALKON_BASE="$HOME/.var/app/org.kde.falkon/config/falkon"
mkdir -p "$FALKON_BASE/themes" "$FALKON_BASE/profiles/cephalon"
cp -r "$BACKUP_DIR/falkon/cephalon-hud" "$FALKON_BASE/themes/" 2>/dev/null || true
cp "$BACKUP_DIR/falkon/settings.ini" "$FALKON_BASE/profiles/cephalon/" 2>/dev/null || true

echo "==> 4. Restoring KDE Plasma Desktop Theme, Color Scheme, Konsole & Icons..."
mkdir -p ~/.local/share/plasma/desktoptheme ~/.local/share/color-schemes ~/.local/share/konsole ~/.local/share/icons
cp -r "$BACKUP_DIR/plasma-theme/CephalonAtlas" ~/.local/share/plasma/desktoptheme/ 2>/dev/null || true
cp "$BACKUP_DIR/color-schemes/CephalonAtlas.colors" ~/.local/share/color-schemes/ 2>/dev/null || true
cp "$BACKUP_DIR/konsole/CephalonAtlas.colorscheme" ~/.local/share/konsole/ 2>/dev/null || true
cp -r "$BACKUP_DIR/icons/CephalonAtlas" ~/.local/share/icons/ 2>/dev/null || true

echo "==> 5. Rebuilding Python virtual environment for wakeword & HUD..."
if command -v uv >/dev/null 2>&1; then
    uv venv "$REPO_DIR/wakeword/.venv" --python 3.11
    uv pip install --python "$REPO_DIR/wakeword/.venv/bin/python" openwakeword sounddevice numpy evdev piper-tts
else
    python3 -m venv "$REPO_DIR/wakeword/.venv"
    "$REPO_DIR/wakeword/.venv/bin/pip" install openwakeword sounddevice numpy evdev piper-tts
fi

echo "==> 6. Applying CephalonAtlas KDE Plasma themes & clearing caches..."
rm -f ~/.cache/plasma_theme_CephalonAtlas*.kcache ~/.cache/icon-cache.kcache
plasma-apply-colorscheme CephalonAtlas 2>/dev/null || true
plasma-apply-desktoptheme CephalonAtlas 2>/dev/null || true
kwriteconfig6 --file kdeglobals --group Icons --key Theme CephalonAtlas 2>/dev/null || true

echo "==> 7. Enabling systemd user services..."
systemctl --user daemon-reload
systemctl --user enable --now cephalon-ui.service 2>/dev/null || true
systemctl --user enable --now atlas.service 2>/dev/null || true

echo ""
echo "Restore complete!"
echo "Note: Re-create your 'CEPHALON HUD' KDE Window Rule (Size: 380x245, Keep above, Window manager draws titlebar: No) and add 'CEPHALON HUD' to Krohnkite's Ignore list."
