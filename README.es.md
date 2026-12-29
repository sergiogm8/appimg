<p align="center">
  <img src="docs/banner-es.png" alt="AppImg: suelta una AppImage, ten una aplicación de verdad" width="100%">
</p>

<p align="center">
  <a href="https://github.com/sergiogm8/appimg/actions/workflows/tests.yml"><img src="https://github.com/sergiogm8/appimg/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-17394d" alt="MIT"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-17394d" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/Linux-Qt%206-17394d" alt="Linux, Qt 6">
</p>

<p align="center"><a href="README.md">English</a> | <b>Español</b></p>

Las AppImages son cómodas de descargar e incómodas de conservar: sin entrada en el menú, sin icono y con el archivo perdido en Descargas. **AppImg** es una pequeña ventana que lo arregla. Suelta el archivo y tendrá su entrada en el menú, su acceso en el escritorio, su icono y su nombre.

<p align="center">
  <img src="docs/demo-es.gif" alt="Soltar una AppImage en la ventana e instalarla" width="440">
</p>

## Instalación

AppImg necesita Python 3.10+, PySide6 y squashfs-tools. La mayoría de las distribuciones no traen PySide6 de serie, así que instala esto primero:

| | |
|---|---|
| Fedora | `sudo dnf install python3-pyside6 squashfs-tools` |
| Debian 13+, Ubuntu 26.04+ | `sudo apt install python3-pyside6.qtwidgets squashfs-tools` |
| Arch | `sudo pacman -S pyside6 squashfs-tools` |

Después instala AppImg. No usa `sudo` y solo escribe en tu carpeta personal:

```sh
curl -fsSL https://raw.githubusercontent.com/sergiogm8/appimg/main/install.sh | sh
```

Repite el mismo comando para actualizar. Abre **AppImg** desde el menú de aplicaciones, o elígelo en «Abrir con» sobre cualquier AppImage.

<details>
<summary>Desinstalar, o instalar desde una copia del repositorio</summary>

Al desinstalar AppImg se conservan las aplicaciones que hayas añadido:

```sh
curl -fsSL https://raw.githubusercontent.com/sergiogm8/appimg/main/install.sh | sh -s -- --uninstall
```

Desde una copia del repositorio:

```sh
git clone https://github.com/sergiogm8/appimg.git
cd appimg
./install.sh
```

</details>

## Cómo se usa

| Suelta | Revisa | Gestiona |
|:---:|:---:|:---:|
| <img src="docs/drop-es.png" alt="Suelta"> | <img src="docs/review-es.png" alt="Revisa"> | <img src="docs/installed-es.png" alt="Gestiona"> |
| Arrastra el archivo, o elígelo | Comprueba el icono y el nombre, o cambia el nombre | Abre o quita lo que has instalado |

## Qué hace

- **Icono y nombre reales**, sacados de la AppImage al mejor tamaño que contenga.
- **Actualiza en su sitio.** Suelta una versión nueva y la anterior va a la papelera. Las aplicaciones que se actualizan solas conservan sus accesos.
- **Quita sin dejar restos.** Se borran los accesos y la AppImage va a la papelera.
- **Rápida.** Una AppImage de 350 MB en el mismo disco se añadió en unos 50 ms en el equipo de desarrollo.
- **Nada en segundo plano.** AppImg solo funciona mientras su ventana está abierta.
- **Español e inglés**, según el idioma de tu sistema.

## Cómo funciona

AppImg localiza la imagen squashfs que hay dentro de la AppImage y usa `unsquashfs` para leer solo el archivo `.desktop` y el icono. Para ello nunca ejecuta ni monta la AppImage. Después crea:

| Qué | Dónde |
|---|---|
| La AppImage, con permiso de ejecución | `~/Aplicaciones` (o `~/Applications`) |
| Entrada del menú | `~/.local/share/applications` |
| Icono | `~/.local/share/appimg/icons` |
| Acceso en el escritorio, si lo quieres | Tu carpeta de escritorio |

## Limitaciones

- Admite AppImages de tipo 2 con squashfs. El formato antiguo (tipo 1) y DwarFS se rechazan con una explicación.
- Usada en Fedora con KDE Plasma. Otros escritorios deberían funcionar, pero no se han probado. GNOME necesita una extensión para mostrar iconos en el escritorio.
- Las AppImages no se verifican ni se aíslan. Instala solo las que sean de confianza.

## Contribuir

Las incidencias y los pull requests son bienvenidos. Las pruebas necesitan `mksquashfs` y `desktop-file-validate`.

```sh
python3 -m appimg                    # ejecutar sin instalar
python3 -m unittest discover tests   # pasar las pruebas
```

El código se divide en [`core.py`](appimg/core.py) (lectura e integración, sin Qt), [`gui.py`](appimg/gui.py) (la ventana) e [`i18n.py`](appimg/i18n.py) (textos).

## Licencia

[MIT](LICENSE). Orca aparece en las imágenes como ejemplo; su nombre y su icono pertenecen a sus autores.
