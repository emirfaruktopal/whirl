#!/bin/sh
# Per-user install of Whirl from this checkout, on any distribution. Writes only
# under ~/.local and ~/.config, only files named whirl*, plus one line in an existing
# Sway or Hyprland config, marked lines in the labwc, Wayfire and COSMIC configs, and
# on GNOME the enabled-extensions setting.
# Uninstall: ./install.sh --uninstall
set -eu
SRC=$(cd "$(dirname "$0")" && pwd)
DATA=${XDG_DATA_HOME:-$HOME/.local/share}
CONF=${XDG_CONFIG_HOME:-$HOME/.config}
BIN=$HOME/.local/bin
APP=$DATA/whirl
SWAY=$CONF/sway/config
HYPR=$CONF/hypr/hyprland.conf
HYPR_LUA=$CONF/hypr/hyprland.lua
SWAY_LINE="include $CONF/sway/whirl.conf"
HYPR_LINE="source = $CONF/hypr/whirl.conf"
HYPR_LUA_LINE="pcall(dofile, \"$CONF/hypr/whirl.lua\")"
# A tap calls the running Whirl directly: starting Python per tap would be slow.
TAP="gdbus call --session --dest org.whirl.Whirl --object-path /Whirl --method org.whirl.Whirl.Wheel"
LABWC=$CONF/labwc/rc.xml
LABWC_AUTOSTART=$CONF/labwc/autostart
WAYFIRE=$CONF/wayfire.ini
[ -f "$CONF/wayfire/wayfire.ini" ] && WAYFIRE=$CONF/wayfire/wayfire.ini
COSMIC=$CONF/cosmic/com.system76.CosmicSettings.Shortcuts/v1/custom
UUID=whirl@emirfaruktopal.github.io
EXT=$DATA/gnome-shell/extensions/$UUID

# Messages in the desktop's language (whirl/locale/); %s marks where the arguments go.
say() {
    fmt=$(python3 "$SRC/whirl/i18n.py" "$1")
    shift
    printf "$fmt\n" "$@"
}

add_line() {  # file line
    grep -qxF "$2" "$1" && return 0
    [ -z "$(tail -c1 "$1")" ] || echo >> "$1"  # no newline at the end
    echo "$2" >> "$1"
}

remove_line() {  # file line
    [ -f "$1" ] && grep -qxF "$2" "$1" || return 0
    grep -vxF "$2" "$1" > "$1.whirl-tmp" || true
    cat "$1.whirl-tmp" > "$1" && rm -f "$1.whirl-tmp"
}

# Adds (+) or removes (-) the extension in org.gnome.shell enabled-extensions.
gnome_enabled() {
    command -v gsettings >/dev/null || return 0
    current=$(gsettings get org.gnome.shell enabled-extensions 2>/dev/null) || return 0
    new=$(python3 -c 'import ast, sys
op, uuid, value = sys.argv[1:]
names = [n for n in ast.literal_eval(value.removeprefix("@as ")) if n != uuid]
print(names + [uuid] if op == "+" else names)' "$1" "$UUID" "$current")
    gsettings set org.gnome.shell enabled-extensions "$new"
}

if [ "${1:-}" = "--uninstall" ]; then
    pkill -f "python3 -m whirl" 2>/dev/null || true
    rm -rf "$APP"
    rm -f "$BIN/whirl" "$DATA/applications/whirl.desktop" "$CONF/autostart/whirl.desktop" \
          "$DATA/icons/hicolor/scalable/apps/whirl.svg"
    for name in whirl-open whirl-tools whirl-actions; do
        gdbus call --session --dest org.kde.kglobalaccel --object-path /kglobalaccel \
            --method org.kde.KGlobalAccel.unregister kwin "$name" >/dev/null 2>&1 || true
    done
    remove_line "$SWAY" "$SWAY_LINE"
    remove_line "$HYPR" "$HYPR_LINE"
    remove_line "$HYPR_LUA" "$HYPR_LUA_LINE"
    rm -f "$CONF/sway/whirl.conf" "$CONF/hypr/whirl.conf" "$CONF/hypr/whirl.lua"
    for f in "$LABWC" "$WAYFIRE" "$COSMIC"; do python3 "$SRC/whirl/hooks.py" remove - "$f"; done
    remove_line "$LABWC_AUTOSTART" "whirl &"
    [ -s "$LABWC_AUTOSTART" ] || rm -f "$LABWC_AUTOSTART"
    if [ -d "$EXT" ]; then
        rm -rf "$EXT"
        gnome_enabled -
        # Hand "locate pointer" back to GNOME's defaults if the extension still holds it.
        if [ "$(gsettings get org.gnome.mutter locate-pointer-key 2>/dev/null)" = "'Shift_L'" ]; then
            gsettings reset org.gnome.mutter locate-pointer-key
            gsettings reset org.gnome.desktop.interface locate-pointer
        fi
    fi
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

# Sway and Hyprland neither run XDG autostart nor let an app watch the keyboard, but
# their own release bindings fire on a lone modifier tap.
if [ -f "$SWAY" ]; then
    {
        echo "exec whirl"
        echo "bindsym --release Shift_L exec $TAP convert tap 0 0 0 none"
        echo "bindsym --release Control_L exec $TAP tools tap 0 0 0 none"
        echo "bindsym --release Alt_L exec $TAP actions tap 0 0 0 none"
        # A fullscreen window hides the windows behind it; float the wheel over them instead.
        echo 'for_window [app_id="^whirl$" title="^Whirl wheel"] floating enable, fullscreen disable, border none, resize set width 100 ppt height 100 ppt, move position 0 0'
        echo 'for_window [app_id="^whirl$" title="^Whirl shelf"] floating enable, sticky enable'
    } > "$CONF/sway/whirl.conf"
    add_line "$SWAY" "$SWAY_LINE"
    say "%s: shortcuts added (%s applies them now)" Sway "swaymsg reload"
fi
# Hyprland 0.57 and later read only hyprland.lua; older ones read hyprland.conf.
if [ -f "$HYPR_LUA" ]; then
    {
        echo 'hl.on("hyprland.start", function() hl.exec_cmd("whirl") end)'
        echo "hl.bind(\"Shift_L\", hl.dsp.exec_cmd(\"$TAP convert tap 0 0 0 none\"), { release = true })"
        echo "hl.bind(\"Control_L\", hl.dsp.exec_cmd(\"$TAP tools tap 0 0 0 none\"), { release = true })"
        echo "hl.bind(\"Alt_L\", hl.dsp.exec_cmd(\"$TAP actions tap 0 0 0 none\"), { release = true })"
        # A fullscreen window hides the windows behind it; float the wheel over them instead.
        echo 'hl.window_rule({ name = "whirl-wheel", match = { class = "whirl", title = "Whirl wheel.*" },'
        echo '    float = true, suppress_event = "fullscreen", move = "0 0", size = "monitor_w monitor_h",'
        echo '    no_anim = true, border_size = 0, rounding = 0, no_shadow = true, no_blur = true })'
        echo 'hl.window_rule({ name = "whirl-shelf", match = { class = "whirl", title = "Whirl shelf.*" },'
        echo '    float = true, pin = true })'
    } > "$CONF/hypr/whirl.lua"
    add_line "$HYPR_LUA" "$HYPR_LUA_LINE"
    say "%s: shortcuts added (%s applies them now)" Hyprland "hyprctl reload"
fi
if [ -f "$HYPR" ]; then
    {
        echo "exec-once = whirl"
        echo "bindr = SHIFT, Shift_L, exec, $TAP convert tap 0 0 0 none"
        echo "bindr = CTRL, Control_L, exec, $TAP tools tap 0 0 0 none"
        echo "bindr = ALT, Alt_L, exec, $TAP actions tap 0 0 0 none"
    } > "$CONF/hypr/whirl.conf"
    add_line "$HYPR" "$HYPR_LINE"
    say "%s: shortcuts added" "Hyprland (hyprland.conf)"
fi
# labwc, Wayfire and COSMIC have no include directive: whirl/hooks.py adds marked lines.
if command -v labwc >/dev/null; then
    # A user rc.xml replaces the system one, so start from the system one's settings.
    if [ ! -f "$LABWC" ] && [ -f /etc/xdg/labwc/rc.xml ]; then
        mkdir -p "$(dirname "$LABWC")" && cp /etc/xdg/labwc/rc.xml "$LABWC"
    fi
    python3 "$SRC/whirl/hooks.py" add labwc "$LABWC" "$TAP"
    [ -f "$LABWC_AUTOSTART" ] || : > "$LABWC_AUTOSTART"
    add_line "$LABWC_AUTOSTART" "whirl &"
    say "%s: shortcuts added (%s applies them now)" labwc "labwc --reconfigure"
fi
if command -v wayfire >/dev/null; then
    python3 "$SRC/whirl/hooks.py" add wayfire "$WAYFIRE" "$TAP"
    say "%s: shortcuts added" Wayfire
fi
if command -v cosmic-comp >/dev/null; then
    python3 "$SRC/whirl/hooks.py" add cosmic "$COSMIC" "$TAP"
    say "%s: shortcuts added" COSMIC
fi
if command -v gnome-shell >/dev/null; then
    rm -rf "$EXT"
    mkdir -p "$EXT"
    cp "$SRC/whirl/gnome/metadata.json" "$SRC/whirl/gnome/extension.js" "$EXT/"
    gnome_enabled +
    say "GNOME: the Shift extension is installed; log out and back in once to turn it on"
    if [ "$(gsettings get org.gnome.shell disable-user-extensions 2>/dev/null)" = "true" ]; then
        say "  Note: user extensions are turned off; turn them on in the Extensions app"
    fi
fi

say "Installed. To start it: %s  (it starts by itself at login)" whirl
case ":$PATH:" in *":$BIN:"*) ;; *) say "Note: %s is not in PATH." "$BIN" ;; esac
