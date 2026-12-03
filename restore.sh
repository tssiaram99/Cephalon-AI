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

echo "==> 5. Restoring KWin Window Rules & Krohnkite Ignore Settings..."
if [ -f "$BACKUP_DIR/kwin/kwinrulesrc" ]; then
    [ -f ~/.config/kwinrulesrc ] && cp ~/.config/kwinrulesrc ~/.config/kwinrulesrc.pre-cephalon.bak
    cp "$BACKUP_DIR/kwin/kwinrulesrc" ~/.config/kwinrulesrc
fi
if [ -f "$BACKUP_DIR/kwin/krohnkite-kwinrc.ini" ]; then
    python3 - << 'PYEOF'
import configparser, os
src = os.path.expanduser("~/CephalonAI/backup/kwin/krohnkite-kwinrc.ini")
dst = os.path.expanduser("~/.config/kwinrc")
in_cfg = configparser.RawConfigParser()
in_cfg.optionxform = str
in_cfg.read(src)
out_cfg = configparser.RawConfigParser()
out_cfg.optionxform = str
out_cfg.read(dst)
for sec in in_cfg.sections():
    if not out_cfg.has_section(sec):
        out_cfg.add_section(sec)
    for k, v in in_cfg.items(sec):
        out_cfg.set(sec, k, v)
with open(dst, "w") as f:
    out_cfg.write(f)
PYEOF
fi
busctl --user call org.kde.KWin /KWin org.kde.KWin reconfigure >/dev/null 2>&1 || true

echo "==> 6. Rebuilding Python virtual environment for wakeword & HUD..."
if command -v uv >/dev/null 2>&1; then
    uv venv "$REPO_DIR/wakeword/.venv" --python 3.11
    uv pip install --python "$REPO_DIR/wakeword/.venv/bin/python" openwakeword sounddevice numpy evdev piper-tts
else
    python3 -m venv "$REPO_DIR/wakeword/.venv"
    "$REPO_DIR/wakeword/.venv/bin/pip" install openwakeword sounddevice numpy evdev piper-tts
fi

echo "==> 7. Applying CephalonAtlas KDE Plasma themes & clearing caches..."
rm -f ~/.cache/plasma_theme_CephalonAtlas*.kcache ~/.cache/icon-cache.kcache
plasma-apply-colorscheme CephalonAtlas 2>/dev/null || true
plasma-apply-desktoptheme CephalonAtlas 2>/dev/null || true
kwriteconfig6 --file kdeglobals --group Icons --key Theme CephalonAtlas 2>/dev/null || true

echo "==> 8. Enabling systemd user services..."
systemctl --user daemon-reload
systemctl --user enable --now cephalon-ui.service 2>/dev/null || true
systemctl --user enable --now atlas.service 2>/dev/null || true

echo ""
echo "Restore complete! Everything (HUD rules, themes, icons, and services) is deployed."
