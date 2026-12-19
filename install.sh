#!/bin/sh
# Per-user install of Whirl from this checkout, on any distribution. Writes only
# under ~/.local and ~/.config, only files named whirl*, plus what whirl/usersetup.py
# adds: one line in an existing Sway or Hyprland config, marked lines in the labwc,
# Wayfire and COSMIC configs, and on GNOME the enabled-extensions setting.
# Uninstall: ./install.sh --uninstall
set -eu
SRC=$(cd "$(dirname "$0")" && pwd)
DATA=${XDG_DATA_HOME:-$HOME/.local/share}
CONF=${XDG_CONFIG_HOME:-$HOME/.config}
BIN=$HOME/.local/bin
APP=$DATA/whirl
# Messages in the desktop's language (whirl/locale/); %s marks where the arguments go.
say() {
    fmt=$(python3 "$SRC/whirl/i18n.py" "$1")
    shift
    printf "$fmt\n" "$@"
}

if [ "${1:-}" = "--uninstall" ]; then
    pkill -f "python3 -m whirl" 2>/dev/null || true
    rm -rf "$APP"
    rm -f "$BIN/whirl" "$DATA/applications/whirl.desktop" "$CONF/autostart/whirl.desktop" \
          "$DATA/icons/hicolor/scalable/apps/whirl.svg"
    python3 "$SRC/whirl/usersetup.py" remove
    say "Whirl was removed."
    exit 0
fi

# Installs Arch-named packages with the distribution's own names and package manager,
# which asks for the password. Without a terminal to ask in, prints the command instead.
install_packages() {
    cmd=$(python3 "$SRC/whirl/distro.py" "$@")
    case "$cmd" in
        sudo\ *) if [ -t 0 ]; then
                     say "Installing missing packages: %s" "${cmd#sudo }"
                     $cmd && return 0
                 fi ;;
    esac
    say "Could not install. Install it yourself: %s" "$cmd"
    return 1
}

if ! python3 -c "import PySide6.QtWidgets, PySide6.QtDBus" 2>/dev/null; then
    install_packages pyside6 || true
    if ! python3 -c "import PySide6.QtWidgets, PySide6.QtDBus" 2>/dev/null; then
        say "PySide6 not found; if your distribution has no package for it: %s" "pip install --user PySide6-Essentials"
        exit 1
    fi
fi

# Everything else is optional: a missing tool only greys out its slices.
missing=""
command -v magick >/dev/null || missing="$missing imagemagick"
command -v ffmpeg >/dev/null || missing="$missing ffmpeg"
command -v pdftoppm >/dev/null || missing="$missing poppler"
command -v rsvg-convert >/dev/null || missing="$missing librsvg"
command -v gs >/dev/null || missing="$missing ghostscript"
command -v bsdtar >/dev/null || missing="$missing libarchive"
command -v notify-send >/dev/null || missing="$missing libnotify"
command -v gdbus >/dev/null || missing="$missing glib2"
if [ -n "${WAYLAND_DISPLAY:-}" ]; then
    command -v wl-paste >/dev/null || missing="$missing wl-clipboard"
else
    python3 -c "import Xlib" 2>/dev/null || missing="$missing python-xlib"
fi
if [ -n "$missing" ]; then
    install_packages $missing || say "  (without them the matching slices are greyed out)"
fi

mkdir -p "$APP" "$BIN" "$DATA/applications" "$CONF/autostart" "$DATA/icons/hicolor/scalable/apps"
rm -rf "$APP/whirl"
cp -r "$SRC/whirl" "$APP/"
rm -rf "$APP"/whirl/__pycache__ "$APP"/whirl/*/__pycache__
printf '#!/bin/sh\nPYTHONPATH="%s" exec python3 -m whirl "$@"\n' "$APP" > "$BIN/whirl"
chmod +x "$BIN/whirl"
cp "$SRC/whirl/whirl.svg" "$DATA/icons/hicolor/scalable/apps/whirl.svg"
cp "$SRC/data/whirl.desktop" "$DATA/applications/whirl.desktop"
cp "$SRC/data/whirl-autostart.desktop" "$CONF/autostart/whirl.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database "$DATA/applications" 2>/dev/null || true

# The same setup Whirl does itself at its first start: shortcuts and the GNOME extension.
python3 "$APP/whirl/usersetup.py" add

say "Installed. To start it: %s  (it starts by itself at login)" whirl
case ":$PATH:" in *":$BIN:"*) ;; *) say "Note: %s is not in PATH." "$BIN" ;; esac
