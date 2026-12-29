"""Motor: lee una AppImage y la integra en el escritorio. No depende de Qt.

Los metadatos se leen directamente del squashfs: la AppImage no se ejecuta
ni se monta. El estado se guarda en los propios .desktop generados.
"""
import locale
import os
import re
import shutil
import struct
import subprocess
from dataclasses import dataclass

HOME = os.path.expanduser("~")
CONFIG = os.environ.get("XDG_CONFIG_HOME") or f"{HOME}/.config"
DATA = os.environ.get("XDG_DATA_HOME") or f"{HOME}/.local/share"
ENTRIES = f"{DATA}/applications"
ICONS = f"{DATA}/appimg/icons"
KEY_PATH, KEY_ID, KEY_STAMP = "X-AppImg-Path", "X-AppImg-Id", "X-AppImg-Stamp"

LANG = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES")
        or os.environ.get("LANG") or locale.getlocale()[0] or "en")[:2]


class AppImageError(Exception):
    """code: not_appimage | type1 | incomplete | unsupported | no_desktop |
    no_unsquashfs | trash"""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


@dataclass
class AppInfo:
    path: str
    id: str          # nombre original del .desktop, identifica a la aplicación
    text: str        # contenido original del .desktop
    icon: bytes | None

    @property
    def name(self):
        return localized(self.text, "Name") or self.id.removesuffix(".desktop")

    @property
    def comment(self):
        return localized(self.text, "Comment")

    @property
    def version(self):
        return field(self.text, "X-AppImage-Version")


@dataclass
class Installed:
    entry: str       # .desktop generado
    text: str
    path: str        # AppImage

    @property
    def id(self):
        return field(self.text, KEY_ID)

    @property
    def name(self):
        return localized(self.text, "Name")

    @property
    def version(self):
        return field(self.text, "X-AppImage-Version")

    @property
    def icon(self):
        return field(self.text, "Icon")

    @property
    def missing(self):
        return not os.path.exists(self.path)


# --- Lectura de la AppImage -------------------------------------------------

def squashfs_offset(path):
    """El squashfs va justo detrás del ELF, que acaba en su tabla de secciones."""
    with open(path, "rb") as f:
        head = f.read(64)
        if len(head) < 64 or head[:4] != b"\x7fELF":
            raise AppImageError("not_appimage")
        if head[8:11] == b"AI\x01":
            raise AppImageError("type1")
        if head[8:11] != b"AI\x02":
            raise AppImageError("not_appimage")
        end = "<" if head[5] == 1 else ">"
        if head[4] == 2:
            shoff, = struct.unpack_from(end + "Q", head, 40)
            size, count = struct.unpack_from(end + "HH", head, 58)
        else:
            shoff, = struct.unpack_from(end + "I", head, 32)
            size, count = struct.unpack_from(end + "HH", head, 46)
        offset = shoff + size * count
        f.seek(offset)
        sb = f.read(96)
        if len(sb) < 96:
            raise AppImageError("incomplete")
        if sb[:4] != b"hsqs":
            raise AppImageError("unsupported")
        used, = struct.unpack_from("<Q", sb, 40)
        if os.fstat(f.fileno()).st_size < offset + used:
            raise AppImageError("incomplete")
    return offset


def _unsquashfs(path, offset, *args, files=()):
    try:
        return subprocess.run(["unsquashfs", "-o", str(offset), *args, path, *files],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
    except FileNotFoundError:
        raise AppImageError("no_unsquashfs") from None


_LISTING = re.compile(r"^([-l])\S+ \S+ +\d+ \S+ \S+ squashfs-root/(.*)$")


def icon_ext(data):
    if data.startswith(b"\x89PNG"):
        return ".png"
    return ".svg" if b"<svg" in data[:4096] else None


def inspect(path):
    path = os.path.abspath(path)
    offset = squashfs_offset(path)
    names = []
    for line in _unsquashfs(path, offset, "-lln").decode("utf-8", "replace").splitlines():
        m = _LISTING.match(line)
        if m:
            names.append(m[2].split(" -> ")[0] if m[1] == "l" else m[2])

    def cat(name):
        return _unsquashfs(path, offset, "-no-wildcards", "-cat", files=[name])

    desktop = next((n for n in names if n.endswith(".desktop") and "/" not in n), None)
    text = cat(desktop).decode("utf-8", "replace") if desktop else ""
    if "[Desktop Entry]" not in text:
        raise AppImageError("no_desktop")

    wanted = re.sub(r"\.(png|svg)$", "", os.path.basename(field(text, "Icon")))

    def score(name):
        if name.endswith(".svg"):
            return 100000
        size = re.search(r"/(\d+)x\d+(@2x?)?/", name)
        return int(size[1]) if size else 1

    icons = [n for n in names if wanted and "symbolic" not in n and
             os.path.basename(n) in (wanted + ".svg", wanted + ".png")]
    icons.sort(key=score, reverse=True)
    icon = next((d for d in map(cat, [*icons, ".DirIcon"]) if icon_ext(d)), None)
    return AppInfo(path, desktop, text, icon)


# --- Archivos .desktop ------------------------------------------------------

def field(text, key):
    """Valor de una clave del grupo principal."""
    main = re.split(r"^\[(?!Desktop Entry\])", text, maxsplit=1, flags=re.M)[0]
    m = re.search(rf"^{re.escape(key)}[ \t]*=[ \t]*(.*?)[ \t\r]*$", main, re.M)
    return m[1] if m else ""


def localized(text, key):
    return field(text, f"{key}[{LANG}]") or field(text, key)


def _stamp(path):
    st = os.stat(path)
    return f"{st.st_size}-{st.st_mtime_ns}"


def _escape(value):
    return value.replace("\\", "\\\\").replace("\n", " ")


def _quote_exec(path):
    # Primero las comillas de Exec, luego el escape general de cadenas.
    quoted = re.sub(r'(["`$\\])', r"\\\1", path).replace("\\", "\\\\")
    return '"' + quoted.replace("%", "%%") + '"'


_EXEC = re.compile(r'^((?:env\s+)?(?:[A-Za-z_]\w*=\S*\s+)*)("(?:[^"\\]|\\.)*"|\S+)(.*)$')


def rewrite(info, path, icon, name=None):
    """El .desktop original, apuntando a la AppImage instalada."""
    out, main = [], False
    for line in info.text.splitlines():
        line = line.strip()
        if line.startswith("["):
            main = line == "[Desktop Entry]"
            out.append(line)
            if main:
                out += [f"{KEY_PATH}={_escape(path)}", f"{KEY_ID}={info.id}",
                        f"{KEY_STAMP}={_stamp(path)}",
                        f"TryExec={_escape(path)}", f"Icon={icon}"]
                if name:
                    out.append(f"Name={_escape(name)}")
            continue
        key, sep, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if sep and not line.startswith("#"):
            if key in ("TryExec", "DBusActivatable", "Path",
                       KEY_PATH, KEY_ID, KEY_STAMP):
                continue
            if main and (key == "Icon" or name and re.match(r"Name(\[|$)", key)):
                continue
            if key == "Exec":
                m = _EXEC.match(value)
                line = "Exec=" + (m[1] + _quote_exec(path) + m[3] if m else _quote_exec(path))
        out.append(line)
    return "\n".join(out) + "\n"


def _free_name(name):
    """Conserva el nombre original (Wayland asocia por él ventana e icono)
    salvo que ya lo use otra aplicación."""
    dirs = [ENTRIES, "/usr/local/share/applications", "/usr/share/applications",
            "/var/lib/flatpak/exports/share/applications",
            f"{DATA}/flatpak/exports/share/applications"]
    stem, candidate, n = name.removesuffix(".desktop"), name, 1
    while any(os.path.lexists(f"{d}/{candidate}") for d in dirs):
        n += 1
        candidate = f"{stem}-{n}.desktop"
    return candidate


# --- Integración ------------------------------------------------------------

def apps_dir():
    options = [f"{HOME}/Aplicaciones", f"{HOME}/Applications"]
    if LANG != "es":
        options.reverse()
    return next((d for d in options if os.path.isdir(d)), options[0])


def desktop_dir():
    try:
        with open(f"{CONFIG}/user-dirs.dirs") as f:
            m = re.search(r'^XDG_DESKTOP_DIR="(.*)"', f.read(), re.M)
        path = m[1].replace("$HOME", HOME).rstrip("/") if m else ""
    except OSError:
        path = ""
    path = path or f"{HOME}/Desktop"
    return path if path != HOME and os.path.isdir(path) else None


def _link_for(entry):
    folder = desktop_dir()
    return f"{folder}/{os.path.basename(entry)}" if folder else None


def has_link(entry):
    link = _link_for(entry)
    return bool(link) and os.path.islink(link) and os.readlink(link) == entry


def installed():
    """Aplicaciones integradas por AppImg, por orden alfabético."""
    found = []
    if os.path.isdir(ENTRIES):
        for e in os.scandir(ENTRIES):
            if e.name.endswith(".desktop") and e.is_file():
                with open(e.path, encoding="utf-8", errors="replace") as f:
                    text = f.read()
                path = field(text, KEY_PATH).replace("\\\\", "\\")
                if path:
                    found.append(Installed(e.path, text, path))
    return sorted(found, key=lambda a: a.name.lower())


def find_installed(info):
    return next((a for a in installed() if a.id == info.id), None)


def _write(path, data):
    tmp = f"{path}.appimg-tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def _trash(path):
    try:
        ok = subprocess.run(["gio", "trash", path], stderr=subprocess.DEVNULL).returncode == 0
    except FileNotFoundError:
        ok = False
    if not ok:
        raise AppImageError("trash")


def _delete_entry(app):
    if has_link(app.entry):
        os.unlink(_link_for(app.entry))
    for path in (app.icon if app.icon.startswith(ICONS + "/") else None, app.entry):
        if path and os.path.lexists(path):
            os.unlink(path)


def _refresh():
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", "-q", ENTRIES], stderr=subprocess.DEVNULL)


def _write_entry(info, entry, dest, name):
    icon = "application-x-executable"
    if info.icon:
        stem = os.path.basename(entry).removesuffix(".desktop")
        icon = f"{ICONS}/{stem}{icon_ext(info.icon)}"
        _write(icon, info.icon)
    text = rewrite(info, dest, icon, name if name and name != info.name else None)
    _write(entry, text.encode())
    return text


def refresh_updated():
    """Pone al día las aplicaciones que se han actualizado solas."""
    changed = False
    for app in installed():
        try:
            if field(app.text, KEY_STAMP) != _stamp(app.path):
                _write_entry(inspect(app.path), app.entry, app.path, app.name)
                changed = True
        except (AppImageError, OSError):
            pass  # falta el archivo o se está escribiendo: se conserva lo que había
    if changed:
        _refresh()


def install(info, name=None, on_desktop=True):
    """Mueve la AppImage a su carpeta y crea sus accesos. Si la aplicación ya
    estaba, la sustituye y manda la versión anterior a la papelera."""
    folder = apps_dir()
    for d in (folder, ENTRIES, ICONS):
        os.makedirs(d, exist_ok=True)
    old = find_installed(info)
    if old:
        final = os.path.basename(old.entry)
        dest = old.path
    else:
        # Sin la versión en el nombre, las aplicaciones que se actualizan solas
        # reemplazan el archivo en su sitio y los accesos siguen valiendo.
        final = _free_name(info.id)
        stem, n = final.removesuffix(".desktop"), 1
        dest = f"{folder}/{stem}.AppImage"
        while os.path.lexists(dest) and not os.path.samefile(dest, info.path):
            n += 1
            dest = f"{folder}/{stem}-{n}.AppImage"

    if os.path.abspath(info.path) != dest:
        # Copia completa antes de tocar la versión anterior.
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        staged = f"{dest}.part"
        shutil.move(info.path, staged)
        try:
            if os.path.lexists(dest):
                _trash(dest)
        except AppImageError:
            shutil.move(staged, info.path)
            raise
        os.replace(staged, dest)
    os.chmod(dest, os.stat(dest).st_mode | 0o100)

    if old:
        _delete_entry(old)
    entry = f"{ENTRIES}/{final}"
    text = _write_entry(info, entry, dest, name)
    link = _link_for(entry)
    if on_desktop and link and not os.path.lexists(link):
        os.symlink(entry, link)
    _refresh()
    return Installed(entry, text, dest)


def remove(app):
    if not app.missing:
        _trash(app.path)
    _delete_entry(app)
    _refresh()
