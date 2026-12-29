"""Ventana de AppImg."""
import os
import sys

from PySide6.QtCore import (
    QProcess, QRectF, QSize, QStandardPaths, Qt, QThread, Signal,
)
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout,
    QWidget,
)

from appimg import core
from appimg.i18n import error_text, tr

SLOT = 128


def generic_icon():
    return QIcon.fromTheme("application-vnd.appimage",
                           QIcon.fromTheme("application-x-executable"))


class IconSlot(QWidget):
    """Hueco con la forma de un icono de escritorio; se llena con el de la app."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(SLOT + 16, SLOT + 16)
        self.pixmap = None
        self.active = False

    def set_icon(self, data):
        pixmap = QPixmap()
        if not data or not pixmap.loadFromData(data):
            pixmap = generic_icon().pixmap(SLOT, SLOT)
        ratio = self.devicePixelRatioF()
        self.pixmap = pixmap.scaled(QSize(SLOT, SLOT) * ratio, Qt.KeepAspectRatio,
                                    Qt.SmoothTransformation)
        self.pixmap.setDevicePixelRatio(ratio)
        self.update()

    def set_active(self, active):
        self.active = active
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.pixmap:
            size = self.pixmap.deviceIndependentSize()
            p.drawPixmap(int((self.width() - size.width()) / 2),
                         int((self.height() - size.height()) / 2), self.pixmap)
            return
        accent = self.palette().highlight().color()
        line = QColor(accent) if self.active else self.palette().text().color()
        if not self.active:
            line.setAlphaF(0.45)
        fill = QColor(accent)
        fill.setAlphaF(0.22 if self.active else 0.0)
        p.setBrush(fill)
        p.setPen(QPen(line, 2, Qt.SolidLine if self.active else Qt.DashLine))
        p.drawRoundedRect(QRectF(9, 9, SLOT - 2, SLOT - 2), 28, 28)
        # Flecha que cae en el hueco.
        p.setPen(QPen(line, 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        x, y = self.width() / 2, self.height() / 2
        arrow = QPainterPath()  # un solo trazo: sin solapes al ser translúcido
        arrow.moveTo(x, y - 24)
        arrow.lineTo(x, y + 23)
        arrow.moveTo(x - 17, y + 6)
        arrow.lineTo(x, y + 23)
        arrow.lineTo(x + 17, y + 6)
        p.setBrush(Qt.NoBrush)
        p.drawPath(arrow)


def label(text="", scale=1.0, bold=False, muted=False, center=False):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)  # el texto viene de la AppImage
    w.setWordWrap(True)
    font = w.font()
    font.setPointSizeF(font.pointSizeF() * scale)
    font.setBold(bold)
    w.setFont(font)
    if muted:
        palette = w.palette()
        color = palette.windowText().color()
        color.setAlphaF(0.7)
        palette.setColor(w.foregroundRole(), color)
        w.setPalette(palette)
    if center:
        w.setAlignment(Qt.AlignCenter)
    return w


class Row(QWidget):
    remove = Signal(object)

    def __init__(self, app):
        super().__init__()
        icon = QLabel()
        source = QIcon(app.icon) if os.path.isfile(app.icon) else generic_icon()
        icon.setPixmap(source.pixmap(32, 32))
        texts = QVBoxLayout()
        texts.setSpacing(0)
        texts.addWidget(label(app.name))
        detail = tr("File missing") if app.missing else app.version
        if detail:
            texts.addWidget(label(detail, 0.9, muted=True))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 6, 0, 6)
        layout.setSpacing(12)
        layout.addWidget(icon)
        layout.addLayout(texts, 1)
        if not app.missing:
            open_ = QPushButton(tr("Open"))
            open_.setAccessibleName(f"{tr('Open')} {app.name}")
            open_.clicked.connect(lambda: QProcess.startDetached(app.path, []))
            layout.addWidget(open_)
        remove = QPushButton(tr("Remove"))
        remove.setAccessibleName(f"{tr('Remove')} {app.name}")
        remove.clicked.connect(lambda: self.remove.emit(app))
        layout.addWidget(remove)


class Installer(QThread):
    """Mover entre discos puede tardar: fuera del hilo de la ventana."""
    done = Signal(object, object)

    def __init__(self, parent, info, name, on_desktop):
        super().__init__(parent)
        self.args = info, name, on_desktop

    def run(self):
        try:
            self.done.emit(core.install(*self.args), None)
        except (core.AppImageError, OSError) as e:
            self.done.emit(None, e)


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AppImg")
        self.setAcceptDrops(True)
        self.resize(460, 540)
        self.setMinimumSize(380, 460)
        self.info = self.app = self.worker = None

        self.pages = QStackedWidget()
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.addWidget(self.pages)
        self.pages.addWidget(self._home())
        self.pages.addWidget(self._review())
        self.pages.addWidget(self._done())
        self.go_home()

    # Páginas

    def _home(self):
        page = QWidget()
        self.slot = IconSlot()
        choose = QPushButton(QIcon.fromTheme("document-open"), tr("Choose file…"))
        choose.clicked.connect(self.choose)
        self.error = label(center=True)
        self.error.hide()
        self.list_title = label(tr("Installed"), bold=True)
        self.rows = QVBoxLayout()
        self.rows.setContentsMargins(0, 0, 8, 0)
        self.rows.setSpacing(0)
        inner = QWidget()
        wrap = QVBoxLayout(inner)
        wrap.setContentsMargins(0, 0, 0, 0)
        wrap.addLayout(self.rows)
        wrap.addStretch()
        self.scroll = QScrollArea()
        self.scroll.setWidget(inner)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.viewport().setAutoFillBackground(False)
        inner.setAutoFillBackground(False)

        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addStretch(1)
        layout.addWidget(self.slot, 0, Qt.AlignHCenter)
        layout.addWidget(label(tr("Drop an AppImage here"), 1.25, center=True))
        layout.addWidget(self.error)
        layout.addWidget(choose, 0, Qt.AlignHCenter)
        layout.addStretch(1)
        layout.addWidget(self.list_title)
        layout.addWidget(self.scroll, 3)
        return page

    def _review(self):
        page = QWidget()
        self.preview = IconSlot()
        self.name = QLineEdit()
        self.name.setAlignment(Qt.AlignCenter)
        self.name.setAccessibleName(tr("Name"))
        self.name.setMaximumWidth(280)
        self.name.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        font = self.name.font()
        font.setPointSizeF(font.pointSizeF() * 1.25)
        self.name.setFont(font)
        self.name.textChanged.connect(self._update_button)
        self.name.returnPressed.connect(self.install)
        self.version = label(muted=True, center=True)
        self.comment = label(center=True)
        self.on_desktop = QCheckBox(tr("Show on the desktop"))
        self.note = label(muted=True, center=True)
        self.review_error = label(center=True)
        self.cancel = QPushButton(tr("Cancel"))
        self.cancel.clicked.connect(self.go_home)
        self.action = QPushButton()
        self.action.setDefault(True)
        self.action.clicked.connect(self.install)

        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addStretch(1)
        layout.addWidget(self.preview, 0, Qt.AlignHCenter)
        name_row = QHBoxLayout()
        name_row.addStretch(1)
        name_row.addWidget(self.name, 6)
        name_row.addStretch(1)
        layout.addLayout(name_row)
        layout.addWidget(self.version)
        layout.addWidget(self.comment)
        layout.addSpacing(10)
        layout.addWidget(self.on_desktop, 0, Qt.AlignHCenter)
        layout.addWidget(self.review_error)
        layout.addStretch(2)
        layout.addWidget(self.note)
        layout.addLayout(self._buttons(self.cancel, self.action))
        return page

    def _done(self):
        page = QWidget()
        self.done_icon = IconSlot()
        self.done_title = label(scale=1.25, bold=True, center=True)
        self.done_text = label(center=True)
        back = QPushButton(tr("Back"))
        back.clicked.connect(self.go_home)
        self.open = QPushButton(tr("Open"))
        self.open.clicked.connect(lambda: QProcess.startDetached(self.app.path, []))

        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addStretch(1)
        layout.addWidget(self.done_icon, 0, Qt.AlignHCenter)
        layout.addWidget(self.done_title)
        layout.addWidget(self.done_text)
        layout.addStretch(2)
        layout.addLayout(self._buttons(back, self.open))
        return page

    @staticmethod
    def _buttons(secondary, primary):
        row = QHBoxLayout()
        row.addWidget(secondary)
        row.addStretch()
        row.addWidget(primary)
        return row

    # Acciones

    def go_home(self):
        self.info = None
        self.error.hide()
        self.refresh()
        self.pages.setCurrentIndex(0)

    def refresh(self):
        while self.rows.count():
            self.rows.takeAt(0).widget().deleteLater()
        core.refresh_updated()
        apps = core.installed()
        for app in apps:
            row = Row(app)
            row.remove.connect(self.remove)
            self.rows.addWidget(row)
        self.list_title.setVisible(bool(apps))
        self.scroll.setVisible(bool(apps))

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(
            self, tr("Choose an AppImage"), self._downloads(),
            f"AppImage (*.AppImage *.appimage);;{tr('All files')} (*)")
        if path:
            self.load(path)

    @staticmethod
    def _downloads():
        return QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)

    def load(self, path):
        if self.worker:
            return
        try:
            self.info = core.inspect(path)
        except (core.AppImageError, OSError) as e:
            self.go_home()
            self.error.setText(error_text(e))
            self.error.show()
            return
        info, old = self.info, core.find_installed(self.info)
        self.preview.set_icon(info.icon)
        self.name.setText(old.name if old else info.name)
        self.version.setText(tr("Version {v}", v=info.version) if info.version else "")
        self.version.setVisible(bool(info.version))
        self.comment.setText(info.comment)
        self.comment.setVisible(bool(info.comment))
        self.on_desktop.setVisible(core.desktop_dir() is not None)
        self.on_desktop.setChecked(core.has_link(old.entry) if old else True)
        self.review_error.hide()
        if old and not old.missing:
            self.note.setText(
                tr("Replaces version {v}, which goes to the trash", v=old.version) if old.version
                else tr("Replaces the installed copy, which goes to the trash"))
        else:
            self.note.setText(tr("The file will be moved to {d}",
                                 d=core.apps_dir().replace(core.HOME, "~", 1)))
        self.action_text = tr("Update") if old else tr("Install")
        self._busy(False)
        self.pages.setCurrentIndex(1)
        self.action.setFocus()

    def _busy(self, busy):
        for w in (self.name, self.on_desktop, self.cancel):
            w.setEnabled(not busy)
        self.action.setText(tr("Installing…") if busy else self.action_text)
        self._update_button()

    def _update_button(self):
        self.action.setEnabled(not self.worker and bool(self.name.text().strip()))

    def install(self):
        if self.worker or not self.name.text().strip():
            return
        self.worker = Installer(self, self.info, self.name.text().strip(),
                                self.on_desktop.isChecked())
        self.worker.done.connect(self._installed)
        self._busy(True)
        self.worker.start()

    def _installed(self, app, error):
        self.worker.wait()
        self.worker = None
        self._busy(False)
        if error:
            self.review_error.setText(error_text(error))
            self.review_error.show()
            return
        self.app = app
        self.done_icon.set_icon(self.info.icon)
        self.done_title.setText(tr("{n} is installed", n=app.name))
        self.done_text.setText(
            tr("You will find it in the applications menu and on the desktop.")
            if core.has_link(app.entry) else tr("You will find it in the applications menu."))
        self.pages.setCurrentIndex(2)
        self.open.setFocus()

    def remove(self, app):
        box = QMessageBox(QMessageBox.Question, tr("Remove {n}?", n=app.name),
                          tr("Remove {n}?", n=app.name), parent=self)
        box.setTextFormat(Qt.PlainText)
        box.setInformativeText(
            tr("Its shortcuts will be deleted and the AppImage will go to the trash."))
        yes = box.addButton(tr("Remove"), QMessageBox.DestructiveRole)
        box.setDefaultButton(box.addButton(tr("Cancel"), QMessageBox.RejectRole))
        box.exec()
        if box.clickedButton() is not yes:
            return
        try:
            core.remove(app)
        except (core.AppImageError, OSError) as e:
            self.error.setText(error_text(e))
            self.error.show()
        self.refresh()

    # Arrastrar y soltar en cualquier parte de la ventana

    @staticmethod
    def _dropped(event):
        return next((u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()), None)

    def dragEnterEvent(self, event):
        if not self.worker and self._dropped(event):
            self.slot.set_active(True)
            event.setDropAction(Qt.CopyAction)
            event.accept()

    def dragLeaveEvent(self, _event):
        self.slot.set_active(False)

    def dropEvent(self, event):
        self.slot.set_active(False)
        event.setDropAction(Qt.CopyAction)
        event.accept()
        self.load(self._dropped(event))

    def closeEvent(self, event):
        # No cortar una instalación a medias.
        if self.worker:
            event.ignore()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("AppImg")
    app.setDesktopFileName("io.github.sergiogm8.appimg")
    app.setWindowIcon(QIcon.fromTheme("io.github.sergiogm8.appimg", QIcon(
        os.path.join(os.path.dirname(__file__), "..", "data", "appimg.svg"))))
    window = Window()
    if len(app.arguments()) > 1:
        window.load(app.arguments()[1])
    window.show()
    return app.exec()
