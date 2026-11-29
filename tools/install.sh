
#!/system/bin/sh
set -e

DEST=/data/local/tmp/gnu-rootfs
MODULES=/data/adb/modules/gnu_android
PKGLIST="$DEST/installed.txt"

mkdir -p "$DEST"
> "$PKGLIST"

for PKG in *.pkg.tar.xz *.pkg.tar.zst; do
    [ -f "$PKG" ] || continue

    echo "Extracting: $PKG"

/usr/bin/tar -xOf "$PKG" .PKGINFO |
    sed -n 's/^pkgname = //p' >> "$PKGLIST"

    /usr/bin/tar -xpf "$PKG" -C "$DEST" \
        --exclude=.PKGINFO \
        --exclude=.BUILDINFO \
        --exclude=.MTREE \
        --exclude=.INSTALL || exit 1
done

[ -s "$PKGLIST" ] || exit 1

echo "Installing packages..."

if [ -d "$DEST/usr" ]; then
    /usr/bin/cp -av --remove-destination \
        "$DEST/usr/." "$MODULES/usr/"
fi

if [ -d "$DEST/etc" ]; then
    /usr/bin/cp -av --remove-destination \
        "$DEST/etc/." "$MODULES/etc/"
fi

if [ -d "$DEST/var" ]; then
    mkdir -p "$MODULES/usr/var"
    /usr/bin/cp -av --remove-destination \
        "$DEST/var/." "$MODULES/usr/var/"
fi

cat "$PKGLIST" >> "$MODULES/installed.txt"
sort -u -o "$MODULES/installed.txt" "$MODULES/installed.txt"

echo "Installation completed."

# Clean staging directory
rm -rf /data/local/tmp/gnu-rootfs/*

# Clean downloaded packages
rm -f /data/local/tmp/*.pkg.tar.xz /data/local/tmp/*.pkg.tar.zst

echo "Cleanup completed."
