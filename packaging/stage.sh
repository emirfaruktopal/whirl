#!/bin/sh
# Lays out the files every distribution package installs, under DESTDIR (the first
# argument). The Whirl modules go to /usr/share/whirl and run with the system python3,
# as from install.sh; the per-user setup happens at Whirl's first start (whirl/usersetup.py).
set -eu
SRC=$(cd "$(dirname "$0")/.." && pwd)
D=$1
EXT=usr/share/gnome-shell/extensions/whirl@emirfaruktopal.github.io
mkdir -p "$D/usr/share/whirl" "$D/usr/bin" "$D/$EXT"
cp -r "$SRC/whirl" "$D/usr/share/whirl/"
find "$D/usr/share/whirl" -name __pycache__ -prune -exec rm -rf {} +
# Bytecode belongs to the package, so removing it leaves nothing behind; Python never
# writes more there, even when root runs Whirl with another Python version.
python3 -m compileall -q -s "$D" -p / "$D/usr/share/whirl/whirl"
printf '#!/bin/sh\nPYTHONPATH=/usr/share/whirl exec python3 -B -m whirl "$@"\n' > "$D/usr/bin/whirl"
chmod 755 "$D/usr/bin/whirl"
install -Dm644 "$SRC/data/whirl.desktop" "$D/usr/share/applications/whirl.desktop"
install -Dm644 "$SRC/data/whirl-autostart.desktop" "$D/etc/xdg/autostart/whirl.desktop"
install -Dm644 "$SRC/whirl/whirl.svg" "$D/usr/share/icons/hicolor/scalable/apps/whirl.svg"
install -m644 "$SRC/whirl/gnome/metadata.json" "$SRC/whirl/gnome/extension.js" "$D/$EXT/"
