#!/usr/bin/env python3
"""Wallpaper Market: find live wallpapers and set them with Smart Video Wallpaper Reborn."""
import hashlib, os, sys, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PySide6.QtCore import QObject, Property, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
import PySide6.QtMultimedia, PySide6.QtSvg  # noqa: E401,F401  (loaded so own_qt can see where they live)
import market


def own_qt():
    """On NixOS the desktop's own Qt can be a different version: use the parts that came with this Python's Qt."""
    try:
        libs = {l.split()[-1] for l in open("/proc/self/maps") if "/nix/store/" in l and "libQt6" in l}
    except OSError:
        libs = set()
    roots = sorted({str(Path(l).parent / "qt-6") for l in libs})
    plugins, qml = ([f"{r}/{d}" for r in roots if os.path.isdir(f"{r}/{d}")] for d in ("plugins", "qml"))
    if plugins:
        os.environ["QT_PLUGIN_PATH"] = ":".join(plugins)
    return plugins, qml


HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "wallpaper-market"


class Backend(QObject):
    changed = Signal()
    cards = Signal("QVariantList", bool)       # new cards, start over?
    details = Signal(str, "QVariantList")
    thumb = Signal(str, str)
    preview = Signal(str, str)
    message = Signal(str, bool)
    _done = Signal(object)

    def __init__(self):
        super().__init__()
        self.pool, self.pics = ThreadPoolExecutor(3), ThreadPoolExecutor(6)
        self.next, self.busy, self.turn = "", False, 0
        self.job, self.progress, self.stop = "", 0.0, False
        self.active = market.current_file()
        self._done.connect(lambda f: f())
        CACHE.mkdir(parents=True, exist_ok=True)

    loading = Property(bool, lambda s: s.busy, notify=changed)
    more = Property(bool, lambda s: bool(s.next), notify=changed)
    downloading = Property(str, lambda s: s.job, notify=changed)
    amount = Property(float, lambda s: s.progress, notify=changed)
    activeFile = Property(str, lambda s: s.active, notify=changed)
    ready = Property(bool, lambda s: market.installed(), constant=True)
    categories = Property("QVariantList", lambda s: [{"name": n, "path": p} for n, p in market.CATEGORIES], constant=True)

    def ui(self, fn):
        self._done.emit(fn)

    def fail(self, what, e):
        text = "Couldn't reach the wallpaper site" if isinstance(e, OSError) and not isinstance(e, InterruptedError) else str(e)
        self.ui(lambda: self.message.emit(f"{what}: {text}" if what else text, True))

    def _load(self, url, fresh):
        self.turn += 1
        turn, self.busy = self.turn, True
        self.changed.emit()

        def work():
            cards, nxt, err = [], "", None
            try:
                with market.fetch(url) as r:
                    cards, nxt = market.parse_list(r.read(5_000_000).decode("utf-8", "replace"))
            except Exception as e:
                err = e

            def finish():
                if turn != self.turn:
                    return
                self.busy, self.next = False, nxt if not err else self.next
                self.changed.emit()
                if err:
                    return self.fail("", err)
                self.cards.emit(cards, fresh)
                for c in cards:
                    self.pics.submit(self._cached, c["thumb"], c["id"], self.thumb, ".jpg")
            self.ui(finish)
        self.pool.submit(work)

    def _cached(self, url, key, signal, ext, limit=40_000_000):
        file = CACHE / (hashlib.sha1(url.encode()).hexdigest() + ext)
        try:
            if not file.exists():
                with market.fetch(url) as r:
                    data = r.read(limit)
                tmp = file.with_suffix(f".{threading.get_ident()}.part")
                tmp.write_bytes(data)
                tmp.replace(file)
            self.ui(lambda: signal.emit(key, file.as_uri()))
        except Exception:
            pass

    @Slot(str)
    def browse(self, path):
        self._load(market.list_url(path), True)

    @Slot(str)
    def search(self, text):
        self._load(market.list_url(query=text.strip()), True) if text.strip() else self.browse("")

    @Slot()
    def loadMore(self):
        if self.next and not self.busy:
            self._load(self.next, False)

    @Slot(str, str, str)
    def open(self, key, page, preview):
        self.pool.submit(self._cached, preview, key, self.preview, ".mp4")

        def work():
            try:
                with market.fetch(page) as r:
                    found = market.parse_details(r.read(5_000_000).decode("utf-8", "replace"))
                self.ui(lambda: self.details.emit(key, found))
            except Exception as e:
                self.fail("", e)
        self.pool.submit(work)

    @Slot(str, str, str, str)
    def get(self, url, slug, quality, title):
        if self.job:
            return
        self.job, self.progress, self.stop = title, 0.0, False
        self.changed.emit()
        last = [0.0]

        def progress(f):
            if f - last[0] >= .01:
                last[0] = f
                def show():
                    self.progress = f
                    self.changed.emit()
                self.ui(show)

        def work():
            try:
                file = market.download(url, slug, quality, progress, cancelled=lambda: self.stop)
                market.set_wallpaper(file)
                self.ui(lambda: self._set(file, title))
            except InterruptedError:
                self.ui(lambda: self.message.emit("Download cancelled", False))
            except Exception as e:
                self.fail("That didn't work", e)

            def end():
                self.job = ""
                self.changed.emit()
            self.ui(end)
        self.pool.submit(work)

    def _set(self, file, title):
        self.active = str(Path(file).resolve())
        self.changed.emit()
        self.message.emit(f"{title} is now your wallpaper", False)

    @Slot()
    def cancel(self):
        self.stop = True

    @Slot(result="QVariantList")
    def library(self):
        return [{"id": str(f), "title": f.stem.replace("-", " ").replace("_", " ").capitalize(), "file": str(f), "url": f.as_uri(),
                 "size": f"{f.stat().st_size / 1e6:.0f} MB"} for f in market.library()]

    @Slot(str, str)
    def use(self, file, title):
        def work():
            try:
                market.set_wallpaper(file)
                self.ui(lambda: self._set(file, title))
            except Exception as e:
                self.fail("That didn't work", e)
        self.pool.submit(work)

    @Slot()
    def openFolder(self):
        market.LIBRARY.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(market.LIBRARY)))

    @Slot(str)
    def openPage(self, url):
        if url.startswith(market.SITE + "/"):
            QDesktopServices.openUrl(QUrl(url))


def main():
    plugins, qml = own_qt()
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication(sys.argv)
    if plugins:
        app.setLibraryPaths(plugins)
    app.setApplicationName("Wallpaper Market")
    app.setDesktopFileName("wallpaper-market")
    app.setWindowIcon(QIcon(str(HERE / "icon.png")))
    backend = Backend()
    engine = QQmlApplicationEngine()
    engine.warnings.connect(lambda found: [print(w.toString(), file=sys.stderr) for w in found])
    if qml:
        engine.setImportPathList([*qml, "qrc:/qt-project.org/imports", "qrc:/qt/qml"])
    engine.setInitialProperties({"api": backend})
    engine.load(str(HERE / "Main.qml"))
    if not engine.rootObjects():
        return 1
    code = app.exec()
    backend.stop = True
    del engine
    for p in (backend.pool, backend.pics):
        p.shutdown(wait=False, cancel_futures=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
