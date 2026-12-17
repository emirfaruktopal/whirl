#!/bin/sh
# Per-user install of Whirl from this checkout. Writes only under ~/.local and
# ~/.config/autostart, and only files named whirl*.
# Uninstall: ./install.sh --uninstall
set -eu
SRC=$(cd "$(dirname "$0")" && pwd)
DATA=${XDG_DATA_HOME:-$HOME/.local/share}
CONF=${XDG_CONFIG_HOME:-$HOME/.config}
BIN=$HOME/.local/bin
APP=$DATA/whirl

if [ "${1:-}" = "--uninstall" ]; then
    pkill -f "python3 -m whirl" 2>/dev/null || true
    rm -rf "$APP"
    rm -f "$BIN/whirl" "$DATA/applications/whirl.desktop" "$CONF/autostart/whirl.desktop" \
          "$DATA/icons/hicolor/scalable/apps/whirl.svg"
    for name in whirl-open whirl-tools whirl-actions; do
        gdbus call --session --dest org.kde.kglobalaccel --object-path /kglobalaccel \
            --method org.kde.KGlobalAccel.unregister kwin "$name" >/dev/null 2>&1 || true
    done
    echo "Whirl kaldırıldı."
    exit 0
fi

missing=""
python3 -c "import PySide6" 2>/dev/null || missing="$missing pyside6"
command -v wl-paste >/dev/null || missing="$missing wl-clipboard"
command -v magick >/dev/null || missing="$missing imagemagick"
command -v ffmpeg >/dev/null || missing="$missing ffmpeg"
command -v pdftoppm >/dev/null || missing="$missing poppler"
if [ -n "$missing" ]; then
    echo "Eksik paketler:$missing"
    echo "Kurmak için: sudo pacman -S --needed$missing"
    exit 1
fi

mkdir -p "$APP" "$BIN" "$DATA/applications" "$CONF/autostart" "$DATA/icons/hicolor/scalable/apps"
rm -rf "$APP/whirl"
cp -r "$SRC/whirl" "$APP/"
find "$APP" -name __pycache__ -type d -exec rm -rf {} +
printf '#!/bin/sh\nPYTHONPATH="%s" exec python3 -m whirl "$@"\n' "$APP" > "$BIN/whirl"
chmod +x "$BIN/whirl"
cp "$SRC/whirl/whirl.svg" "$DATA/icons/hicolor/scalable/apps/whirl.svg"
cp "$SRC/data/whirl.desktop" "$DATA/applications/whirl.desktop"
cp "$SRC/data/whirl-autostart.desktop" "$CONF/autostart/whirl.desktop"
echo "Kuruldu. Başlatmak için: whirl  (oturum açılışında otomatik başlar)"
case ":$PATH:" in *":$BIN:"*) ;; *) echo "Not: $BIN PATH içinde değil." ;; esac
