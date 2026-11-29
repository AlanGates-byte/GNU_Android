#!/system/bin/sh
# GNU/Android Scratch Edition - bootstrap installer using Termux tools.
set -eu

TERMUX_BIN=/data/data/com.termux/files/usr/bin
DOWNLOAD=/data/local/tmp
MODULES=/data/adb/modules/gnu_android

# Prefer Termux tools inside this installer only (including tar's decompressors).
export PATH="$TERMUX_BIN:$PATH"
unset ENV BASH_ENV

[ "$(id -u)" = 0 ] || { echo 'ERROR: root required' >&2; exit 1; }
[ -d "$MODULES" ] && [ ! -L "$MODULES" ] && [ -f "$MODULES/module.prop" ] || {
    echo 'ERROR: install the GNU/Android Scratch module first' >&2
    exit 1
}
for tool in tar cp sed mktemp mkdir rm cat; do
    [ -x "$TERMUX_BIN/$tool" ] || {
        echo "ERROR: missing Termux tool: $tool" >&2
        exit 1
    }
done

# Snapshot the archives to install; never delete unrelated downloads.
set --
for PKG in "$DOWNLOAD"/*.pkg.tar.xz "$DOWNLOAD"/*.pkg.tar.zst; do
    [ -f "$PKG" ] || continue
    [ ! -L "$PKG" ] || { echo "ERROR: symlink archive: $PKG" >&2; exit 1; }
    case "$PKG" in
        *.xz) DEC=xz ;;
        *.zst) DEC=zstd ;;
    esac
    [ -x "$TERMUX_BIN/$DEC" ] || { echo "ERROR: missing Termux tool: $DEC" >&2; exit 1; }
    set -- "$@" "$PKG"
done
[ "$#" -gt 0 ] || { echo "No packages found in $DOWNLOAD" >&2; exit 1; }

# A fresh staging directory avoids accidentally reinstalling old payloads.
DEST=$("$TERMUX_BIN/mktemp" -d "$DOWNLOAD/gnu-rootfs.XXXXXX")
PKGLIST="$DEST/installed.txt"
: > "$PKGLIST"
echo "Staging: $DEST"

for PKG in "$@"; do
    echo "Extracting: $PKG"
    INFO=$("$TERMUX_BIN/tar" -xOf "$PKG" .PKGINFO)
    NAME=$(printf '%s\n' "$INFO" | "$TERMUX_BIN/sed" -n 's/^pkgname = //p')
    case "$NAME" in
        ''|*[!a-zA-Z0-9@._+-]*) echo "ERROR: invalid package name: $PKG" >&2; exit 1 ;;
    esac
    "$TERMUX_BIN/tar" -xpf "$PKG" -C "$DEST" \
        --exclude=.PKGINFO --exclude=.BUILDINFO \
        --exclude=.MTREE --exclude=.INSTALL
    printf '%s\n' "$NAME" >> "$PKGLIST"
done

echo 'Installing packages...'
[ ! -L "$MODULES/installed.txt" ] || { echo 'ERROR: symlink installed.txt' >&2; exit 1; }
for dir in usr etc; do
    [ ! -L "$MODULES/$dir" ] || { echo "ERROR: symlink destination: $dir" >&2; exit 1; }
    "$TERMUX_BIN/mkdir" -p "$MODULES/$dir"
done
[ ! -L "$MODULES/usr/var" ] || { echo 'ERROR: symlink destination: usr/var' >&2; exit 1; }
"$TERMUX_BIN/mkdir" -p "$MODULES/usr/var"

if [ -d "$DEST/usr" ]; then
    "$TERMUX_BIN/cp" -av --remove-destination "$DEST/usr/." "$MODULES/usr/"
fi
if [ -d "$DEST/etc" ]; then
    "$TERMUX_BIN/cp" -av --remove-destination "$DEST/etc/." "$MODULES/etc/"
fi
if [ -d "$DEST/var" ]; then
    "$TERMUX_BIN/cp" -av --remove-destination "$DEST/var/." "$MODULES/usr/var/"
fi

# Only record packages and clean up after all copies succeeded.
"$TERMUX_BIN/cat" "$PKGLIST" >> "$MODULES/installed.txt"
echo 'Installation completed.'
"$TERMUX_BIN/rm" -rf -- "$DEST"
"$TERMUX_BIN/rm" -f -- "$@"
echo 'Cleanup completed.'
