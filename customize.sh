#!/system/bin/sh

SKIPUNZIP=1

[ -n "$MODPATH" ] || abort "! MODPATH is empty"
[ -n "$ZIPFILE" ] || abort "! ZIPFILE is empty"
[ -f "$ZIPFILE" ] || abort "! ZIP file not found"

umask 022

ui_print "- Extracting GNU/Android"

mkdir -p "$MODPATH" || abort "! mkdir failed"

unzip -o "$ZIPFILE" \
    -x 'META-INF/*' 'customize.sh' 'usr/sbin' 'var' \
    -d "$MODPATH" >&2 \
    || abort "! Extraction failed"

ui_print "- Restoring symbolic links"

mkdir -p "$MODPATH/usr/bin" "$MODPATH/usr/var" \
    || abort "! mkdir failed"

rm -f "$MODPATH/usr/sbin" "$MODPATH/var" \
    || abort "! Failed to remove old links"

ln -s bin "$MODPATH/usr/sbin" \
    || abort "! Failed to create usr/sbin"

ln -s usr/var "$MODPATH/var" \
    || abort "! Failed to create var"

ui_print "- Setting permissions"

chmod 0755 "$MODPATH"
chmod 0755 "$MODPATH/gnu-shell"
chmod 0755 "$MODPATH/namespace.sh"
chmod 0755 "$MODPATH/session.sh"

touch "$MODPATH/skip_mount"

ui_print "- GNU/Android installation completed"