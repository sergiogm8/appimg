<p align="center">
  <img src="docs/banner-en.png" alt="AppImg: drop an AppImage, get a real application" width="100%">
</p>

<p align="center">
  <a href="https://github.com/sergiogm8/appimg/actions/workflows/tests.yml"><img src="https://github.com/sergiogm8/appimg/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-17394d" alt="MIT"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-17394d" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/Linux-Qt%206-17394d" alt="Linux, Qt 6">
</p>

<p align="center"><b>English</b> | <a href="README.es.md">Español</a></p>

AppImages are handy to download and awkward to keep: no menu entry, no icon, and a file lost in Downloads. **AppImg** is a small window that fixes that. Drop the file and it gets its menu entry, desktop shortcut, icon and name.

<p align="center">
  <img src="docs/demo-en.gif" alt="Dropping an AppImage on the window and installing it" width="440">
</p>

## Install

AppImg needs Python 3.10+, PySide6 and squashfs-tools. Most distributions don't include PySide6 by default, so install these first:

| | |
|---|---|
| Fedora | `sudo dnf install python3-pyside6 squashfs-tools` |
| Debian 13+, Ubuntu 26.04+ | `sudo apt install python3-pyside6.qtwidgets squashfs-tools` |
| Arch | `sudo pacman -S pyside6 squashfs-tools` |

Then install AppImg. It doesn't use `sudo` and only writes to your home folder:

```sh
curl -fsSL https://raw.githubusercontent.com/sergiogm8/appimg/main/install.sh | sh
```

Run the same command to update. Open **AppImg** from the applications menu, or choose it in "Open with" on any AppImage.

<details>
<summary>Uninstall, or install from a copy of the repository</summary>

Uninstalling AppImg keeps the applications you added:

```sh
curl -fsSL https://raw.githubusercontent.com/sergiogm8/appimg/main/install.sh | sh -s -- --uninstall
```

From a copy of the repository:

```sh
git clone https://github.com/sergiogm8/appimg.git
cd appimg
./install.sh
```

</details>

## How to use it

| Drop | Review | Manage |
|:---:|:---:|:---:|
| <img src="docs/drop-en.png" alt="Drop"> | <img src="docs/review-en.png" alt="Review"> | <img src="docs/installed-en.png" alt="Manage"> |
| Drag the file in, or choose it | Check the icon and name, or change the name | Open or remove what you installed |

## What it does

- **Real icon and name**, taken from the AppImage at the best size it contains.
- **Updates in place.** Drop a newer version and the old one goes to the trash. Applications that update themselves keep their shortcuts.
- **Clean removal.** The shortcuts are deleted and the AppImage goes to the trash.
- **Fast.** A 350 MB AppImage on the same disk was added in about 50 ms on the development machine.
- **Nothing in the background.** AppImg only runs while its window is open.
- **English and Spanish**, following your system language.

## How it works

AppImg finds the squashfs image inside the AppImage and uses `unsquashfs` to read only the `.desktop` file and the icon. The AppImage is never run or mounted to do this. Then it creates:

| What | Where |
|---|---|
| The AppImage, made executable | `~/Applications` (or `~/Aplicaciones`) |
| Menu entry | `~/.local/share/applications` |
| Icon | `~/.local/share/appimg/icons` |
| Desktop shortcut, if you want it | Your desktop folder |

## Limitations

- Supports type 2 AppImages with squashfs. The old type 1 format and DwarFS are rejected with an explanation.
- Used on Fedora with KDE Plasma. Other desktops should work but haven't been tried. GNOME needs an extension to show desktop icons.
- AppImages are not verified or sandboxed. Install only those you trust.

## Contributing

Issues and pull requests are welcome. The tests need `mksquashfs` and `desktop-file-validate`.

```sh
python3 -m appimg                    # run without installing
python3 -m unittest discover tests   # run the tests
```

The code is split into [`core.py`](appimg/core.py) (reading and integration, no Qt), [`gui.py`](appimg/gui.py) (the window) and [`i18n.py`](appimg/i18n.py) (texts).

## License

[MIT](LICENSE). Orca appears in the images as an example; its name and icon belong to its authors.
