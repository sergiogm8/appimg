"""Textos en español e inglés. Para otro idioma, añade su columna."""
from appimg.core import LANG

_ES = {
    "Drop an AppImage here": "Suelta aquí una AppImage",
    "Choose file…": "Elegir archivo…",
    "Choose an AppImage": "Elige una AppImage",
    "All files": "Todos los archivos",
    "Installed": "Instaladas",
    "Remove": "Quitar",
    "Open": "Abrir",
    "Name": "Nombre",
    "Version {v}": "Versión {v}",
    "Show on the desktop": "Mostrar en el escritorio",
    "The file will be moved to {d}": "El archivo se moverá a {d}",
    "Replaces version {v}, which goes to the trash":
        "Sustituye a la versión {v}, que irá a la papelera",
    "Replaces the installed copy, which goes to the trash":
        "Sustituye a la copia instalada, que irá a la papelera",
    "Install": "Instalar",
    "Update": "Actualizar",
    "Installing…": "Instalando…",
    "Cancel": "Cancelar",
    "Back": "Volver",
    "{n} is installed": "{n} está instalada",
    "You will find it in the applications menu.": "La encontrarás en el menú de aplicaciones.",
    "You will find it in the applications menu and on the desktop.":
        "La encontrarás en el menú de aplicaciones y en el escritorio.",
    "Remove {n}?": "¿Quitar {n}?",
    "Its shortcuts will be deleted and the AppImage will go to the trash.":
        "Se borrarán sus accesos y la AppImage irá a la papelera.",
    "File missing": "Falta el archivo",
    "This file is not an AppImage.": "Este archivo no es una AppImage.",
    "This AppImage uses the old type 1 format, which is not supported. "
    "Look for a newer version of the application.":
        "Esta AppImage usa el formato antiguo (tipo 1), que no es compatible. "
        "Busca una versión más reciente de la aplicación.",
    "The file is incomplete. Download it again.":
        "El archivo está incompleto. Vuelve a descargarlo.",
    "This AppImage uses a compression format that is not supported (only squashfs is).":
        "Esta AppImage usa un formato de compresión no compatible (solo se admite squashfs).",
    "This AppImage has no name or icon information, so it can't be integrated.":
        "Esta AppImage no trae información de nombre e icono, así que no se puede integrar.",
    "unsquashfs is missing. Install the squashfs-tools package.":
        "Falta unsquashfs. Instala el paquete squashfs-tools.",
    "The AppImage could not be moved to the trash, so nothing was changed.":
        "No se pudo mover la AppImage a la papelera, así que no se ha cambiado nada.",
}


def tr(text, **values):
    return (_ES.get(text, text) if LANG == "es" else text).format(**values)


def error_text(error):
    return tr({
        "not_appimage": "This file is not an AppImage.",
        "type1": "This AppImage uses the old type 1 format, which is not supported. "
                 "Look for a newer version of the application.",
        "incomplete": "The file is incomplete. Download it again.",
        "unsupported": "This AppImage uses a compression format that is not supported "
                       "(only squashfs is).",
        "no_desktop": "This AppImage has no name or icon information, "
                      "so it can't be integrated.",
        "no_unsquashfs": "unsquashfs is missing. Install the squashfs-tools package.",
        "trash": "The AppImage could not be moved to the trash, so nothing was changed.",
    }[error.code]) if hasattr(error, "code") else str(error)
