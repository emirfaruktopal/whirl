#!/bin/sh
# Builds one package from this checkout into OUTDIR, with the distribution's own tools:
#   packaging/build.sh deb OUTDIR    (on Debian or Ubuntu: dpkg-deb)
#   packaging/build.sh rpm OUTDIR    (on Fedora or openSUSE: rpmbuild; the spec picks the names)
#   packaging/build.sh arch OUTDIR   (on Arch, as a non-root user: makepkg)
#   packaging/build.sh aur OUTDIR    (on Arch: PKGBUILD and .SRCINFO for the AUR, from the pushed tag)
#   packaging/build.sh obs OUTDIR    (PKGBUILD, spec, .changes and source archive for the Open Build Service, from the pushed tag)
set -eu
SRC=$(cd "$(dirname "$0")/.." && pwd)
FORMAT=$1
OUT=$(mkdir -p "$2" && cd "$2" && pwd)
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$SRC/whirl/__init__.py")
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
# What the release tarball holds and stage.sh reads.
tarball() {
    tar -C "$SRC" --exclude=__pycache__ --transform "s,^,whirl-$VERSION/," -czf "$1" \
        whirl data packaging LICENSE README.md
}

case "$FORMAT" in
deb)
    "$SRC/packaging/stage.sh" "$WORK/root"
    mkdir "$WORK/root/DEBIAN"
    sed "s/@VERSION@/$VERSION/" "$SRC/packaging/debian/control" > "$WORK/root/DEBIAN/control"
    install -Dm644 "$SRC/LICENSE" "$WORK/root/usr/share/doc/whirl/copyright"
    echo /etc/xdg/autostart/whirl.desktop > "$WORK/root/DEBIAN/conffiles"
    dpkg-deb --root-owner-group --build "$WORK/root" "$OUT/whirl_${VERSION}_all.deb"
    ;;
rpm)
    mkdir -p "$WORK/SOURCES" "$WORK/SPECS"
    tarball "$WORK/SOURCES/whirl-$VERSION.tar.gz"
    sed "s/@VERSION@/$VERSION/" "$SRC/packaging/whirl.spec" > "$WORK/SPECS/whirl.spec"
    rpmbuild --define "_topdir $WORK" -bb "$WORK/SPECS/whirl.spec"
    cp "$WORK"/RPMS/noarch/*.rpm "$OUT/"
    ;;
arch)
    sed "s/@VERSION@/$VERSION/" "$SRC/packaging/arch/PKGBUILD" > "$WORK/PKGBUILD"
    tarball "$WORK/whirl-$VERSION.tar.gz"
    (cd "$WORK" && PKGDEST="$OUT" makepkg --nodeps --force)
    ;;
aur|obs)
    url="https://github.com/emirfaruktopal/whirl/archive/v$VERSION.tar.gz"
    curl -fsSL -o "$WORK/source.tar.gz" "$url"
    sum=$(sha256sum "$WORK/source.tar.gz" | cut -d' ' -f1)
    sed -e "s/@VERSION@/$VERSION/" -e "s/sha256sums=('SKIP')/sha256sums=('$sum')/" \
        "$SRC/packaging/arch/PKGBUILD" > "$OUT/PKGBUILD"
    if [ "$FORMAT" = aur ]; then
        (cd "$OUT" && makepkg --printsrcinfo > .SRCINFO)
    else
        # OBS builds offline: the archive goes along and the PKGBUILD names it as a local file.
        sed -i 's|^source=.*|source=("$pkgname-$pkgver.tar.gz")|' "$OUT/PKGBUILD"
        cp "$WORK/source.tar.gz" "$OUT/whirl-$VERSION.tar.gz"
        # The same package builds the openSUSE and Fedora repositories from the spec.
        sed "s/@VERSION@/$VERSION/" "$SRC/packaging/whirl.spec" > "$OUT/whirl.spec"
        cp "$SRC/packaging/whirl.changes" "$OUT/"
    fi
    ;;
*)
    echo "usage: $0 deb|rpm|arch|aur|obs OUTDIR" >&2
    exit 2
    ;;
esac
