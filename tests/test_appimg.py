"""python3 -m unittest discover tests   (necesita mksquashfs y gio)"""
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parents[1]))
from appimg import core  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n"
DESKTOP = """[Desktop Entry]
Type=Application
Name=Demo
Name[es]=Demostración
Exec=env FOO=1 AppRun --flag %U
Icon=demo
Categories=Utility;
X-AppImage-Version=1.0
Actions=new;

[Desktop Action new]
Name=Nueva
Exec=AppRun --new
"""


def make(dest, desktop=DESKTOP, extra=b""):
    with tempfile.TemporaryDirectory() as t:
        root = Path(t) / "root"
        for size in (16, 256):
            d = root / f"usr/share/icons/hicolor/{size}x{size}/apps"
            d.mkdir(parents=True)
            (d / "demo.png").write_bytes(PNG + str(size).encode() + extra)
        (root / "demo.desktop").write_text(desktop)
        (root / ".DirIcon").symlink_to("usr/share/icons/hicolor/16x16/apps/demo.png")
        sq = Path(t) / "sq"
        subprocess.run(["mksquashfs", root, sq, "-quiet", "-no-progress"], check=True,
                       stdout=subprocess.DEVNULL)
        elf = bytearray(64)
        elf[:11] = b"\x7fELF\x02\x01\x01\0AI\x02"
        struct.pack_into("<Q", elf, 40, 64)
        dest.write_bytes(bytes(elf) + sq.read_bytes())
    return dest


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "ho$me 100%"
        self.desk = self.home / "Escritorio"
        self.entries = self.home / "data/applications"
        self.trash = self.home / "trash"
        for d in (self.desk, self.home / "config", self.trash):
            d.mkdir(parents=True)
        (self.home / "config/user-dirs.dirs").write_text('XDG_DESKTOP_DIR="$HOME/Escritorio"\n')
        data = f"{self.home}/data"
        patch = mock.patch.multiple(
            core, HOME=str(self.home), CONFIG=f"{self.home}/config", DATA=data, LANG="es",
            ENTRIES=str(self.entries), ICONS=f"{data}/appimg/icons",
            _trash=lambda p: os.rename(p, self.trash / os.path.basename(p)))
        patch.start()
        self.addCleanup(patch.stop)

    def install(self, filename="Demo-1.0.AppImage", desktop=DESKTOP, extra=b"", **kw):
        return core.install(core.inspect(make(self.home / filename, desktop, extra)), **kw)


class CoreTest(Base):
    def test_install(self):
        app = self.install()
        self.assertEqual(app.path, f"{self.home}/Aplicaciones/demo.AppImage")
        self.assertFalse((self.home / "Demo-1.0.AppImage").exists())
        self.assertTrue(os.access(app.path, os.X_OK))
        self.assertEqual(app.name, "Demostración")
        self.assertEqual(Path(app.icon).read_bytes(), PNG + b"256")
        self.assertEqual((self.desk / "demo.desktop").resolve(), Path(app.entry).resolve())
        self.assertIn('Exec=env FOO=1 "', app.text)
        self.assertIn('ho\\\\$me 100%%/Aplicaciones/demo.AppImage" --flag %U', app.text)
        self.assertIn('.AppImage" --new', app.text)
        subprocess.run(["desktop-file-validate", app.entry], check=True)
        self.assertEqual([a.path for a in core.installed()], [app.path])

    def test_custom_name_and_no_shortcut(self):
        app = self.install(name="Mi app", on_desktop=False)
        self.assertEqual(core.installed()[0].name, "Mi app")
        self.assertNotIn("Name[es]", app.text)
        self.assertIn("Name=Nueva", app.text)
        self.assertEqual(list(self.desk.iterdir()), [])

    def test_update_replaces_old_version(self):
        old = self.install()
        new = self.install("Demo-2.0.AppImage", DESKTOP.replace("=1.0", "=2.0"), b"x")
        self.assertEqual((new.entry, new.path), (old.entry, old.path))
        self.assertEqual([a.version for a in core.installed()], ["2.0"])
        self.assertEqual(core.inspect(new.path).version, "2.0")
        self.assertEqual(core.inspect(self.trash / "demo.AppImage").version, "1.0")

    def test_self_updated_app_is_refreshed(self):
        app = self.install(name="Mi app")
        make(Path(app.path), DESKTOP.replace("=1.0", "=2.0"), b"x")
        core.refresh_updated()
        now, = core.installed()
        self.assertEqual((now.name, now.version, now.entry), ("Mi app", "2.0", app.entry))
        self.assertEqual(Path(now.icon).read_bytes(), PNG + b"256x")
        self.assertTrue(core.has_link(now.entry))

    def test_failed_trash_changes_nothing(self):
        old = self.install()
        src = make(self.home / "Demo-2.0.AppImage", DESKTOP.replace("=1.0", "=2.0"))
        with mock.patch.object(core, "_trash", side_effect=core.AppImageError("trash")):
            with self.assertRaises(core.AppImageError):
                core.install(core.inspect(src))
        self.assertTrue(src.exists())
        self.assertEqual(core.inspect(old.path).version, "1.0")
        self.assertEqual(core.installed()[0].version, "1.0")

    def test_remove_only_touches_ours(self):
        self.entries.mkdir(parents=True)
        (self.entries / "demo.desktop").write_text("[Desktop Entry]\nName=Otra\n")
        app = self.install()
        self.assertEqual(Path(app.entry).name, "demo-2.desktop")
        core.remove(app)
        self.assertEqual([p.name for p in self.entries.glob("*.desktop")], ["demo.desktop"])
        self.assertEqual(list(self.desk.iterdir()), [])
        self.assertFalse(Path(app.icon).exists())
        self.assertTrue((self.trash / "demo-2.AppImage").exists())

    def test_bad_files(self):
        good = make(self.home / "a.AppImage").read_bytes()
        cases = {"not_appimage": b"hola", "incomplete": good[:300],
                 "type1": good[:10] + b"\x01" + good[11:],
                 "unsupported": good[:64] + b"DWAR" + good[68:]}
        for code, data in cases.items():
            bad = self.home / "bad.AppImage"
            bad.write_bytes(data)
            with self.subTest(code), self.assertRaises(core.AppImageError) as e:
                core.inspect(bad)
            self.assertEqual(e.exception.code, code)


class GuiTest(Base):
    def test_flow(self):
        from PySide6.QtWidgets import QApplication
        from appimg.gui import Window
        qt = QApplication.instance() or QApplication([])
        w = Window()
        bad = self.home / "bad.AppImage"
        bad.write_text("hola")
        w.load(str(bad))
        self.assertEqual(w.pages.currentIndex(), 0)
        self.assertFalse(w.error.isHidden())
        w.load(str(make(self.home / "a.AppImage")))
        self.assertEqual((w.pages.currentIndex(), w.name.text()), (1, "Demostración"))
        w.action.click()
        w.worker.wait()
        while w.worker:
            qt.processEvents()
        self.assertEqual(w.pages.currentIndex(), 2)
        w.go_home()
        self.assertEqual(w.rows.count(), 1)

    def test_long_list_scrolls_without_growing_window(self):
        from PySide6.QtWidgets import QApplication
        from appimg.gui import Window
        qt = QApplication.instance() or QApplication([])
        for i in range(20):
            self.install(desktop=DESKTOP.replace("Name[es]=Demostración", f"Name[es]=App {i:02}"))
            # Cada una con su propio identificador, como aplicaciones distintas.
            entry = self.entries / "demo.desktop"
            entry.write_text(entry.read_text().replace("Id=demo.desktop", f"Id=demo{i}.desktop"))
            entry.rename(self.entries / f"demo{i}.desktop")
        w = Window()
        size = w.size()
        w.show()
        qt.processEvents()
        self.addCleanup(w.close)
        self.assertEqual(w.rows.count(), 20)
        self.assertEqual(w.size(), size)
        self.assertGreater(w.scroll.verticalScrollBar().maximum(), 0)
        self.assertEqual(w.scroll.horizontalScrollBar().maximum(), 0)
        self.assertTrue(w.rect().contains(w.slot.geometry()))
        if os.environ.get("APPIMG_SHOT"):
            w.grab().save(os.environ["APPIMG_SHOT"])


if __name__ == "__main__":
    unittest.main()
