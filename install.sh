#!/bin/sh
# Instala o actualiza AppImg para el usuario actual (no usa sudo).
#   curl -fsSL https://raw.githubusercontent.com/sergiogm8/appimg/main/install.sh | sh
# Para quitarlo: añade --uninstall (con curl: | sh -s -- --uninstall)
set -eu

# Todo va en una función para que una descarga cortada no ejecute nada a medias.
main() {

ID=io.github.sergiogm8.appimg
TARBALL=${APPIMG_TARBALL:-https://github.com/sergiogm8/appimg/archive/refs/heads/main.tar.gz}
DATA=${XDG_DATA_HOME:-$HOME/.local/share}
LIB=$DATA/appimg/lib
BIN=$HOME/.local/bin/appimg
ENTRY=$DATA/applications/$ID.desktop
ICON=$DATA/icons/hicolor/scalable/apps/$ID.svg

# Mismo criterio que la ventana: español si el sistema lo está, si no inglés.
case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in
    es*) LANGUAGE_ES=1 ;;
    *) LANGUAGE_ES= ;;
esac

say() {  # say "español" "english"
    if [ -n "$LANGUAGE_ES" ]; then echo "$1"; else echo "$2"; fi
}

refresh() {
    if command -v update-desktop-database >/dev/null; then
        update-desktop-database -q "$DATA/applications" || true
    fi
}

if [ "${1:-}" = --uninstall ]; then
    rm -rf "$LIB"
    rm -f "$BIN" "$ENTRY" "$ICON"
    refresh
    say "AppImg desinstalado. Las aplicaciones que integraste siguen funcionando." \
        "AppImg uninstalled. The applications you added keep working."
    exit 0
fi

missing=
/usr/bin/python3 -c 'import PySide6.QtWidgets' 2>/dev/null || missing="PySide6"
command -v unsquashfs >/dev/null || missing="${missing:+$missing, }squashfs-tools"
if [ -n "$missing" ]; then
    say "Falta: $missing. Instálalo con:" "Missing: $missing. Install it with:" >&2
    echo "  Fedora:  sudo dnf install python3-pyside6 squashfs-tools" >&2
    echo "  Debian:  sudo apt install python3-pyside6.qtwidgets squashfs-tools" >&2
    echo "  Arch:    sudo pacman -S pyside6 squashfs-tools" >&2
    exit 1
fi

if [ "$(basename -- "$0")" = install.sh ]; then
    SRC=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
else  # ejecutado con curl | sh
    SRC=$(mktemp -d)
    trap 'rm -rf "$SRC"' EXIT
    curl -fsSL "$TARBALL" -o "$SRC/appimg.tar.gz"
    tar -xzf "$SRC/appimg.tar.gz" -C "$SRC" --strip-components=1
fi

rm -rf "$LIB"
mkdir -p "$LIB/appimg" "$(dirname "$BIN")" "$(dirname "$ENTRY")" "$(dirname "$ICON")"
cp "$SRC"/appimg/*.py "$LIB/appimg/"
cp "$SRC/data/appimg.svg" "$ICON"
cat > "$BIN" <<LAUNCHER
#!/bin/sh
PYTHONPATH='$LIB' exec /usr/bin/python3 -m appimg "\$@"
LAUNCHER
chmod 755 "$BIN"
sed "s|^Exec=.*|Exec=\"$BIN\" %f|" "$SRC/data/$ID.desktop" > "$ENTRY"
refresh
say "AppImg instalado. Búscalo en el menú de aplicaciones." \
    "AppImg installed. Find it in the applications menu."
}

main "$@"
