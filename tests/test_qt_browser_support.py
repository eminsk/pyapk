# -*- coding: utf-8 -*-
"""Tests for pypureapk Qt6/PySide6 browser compatibility shim & WebView DEX bridge."""

from __future__ import annotations

import io
import py_compile
import sys
import tarfile
from pathlib import Path

from pureapk import APK, DexBuilder, DexHeader, PyQtAppHelper, PySideAppHelper
from pureapk._qt_shim import ensure_qt_shim
from pureapk._webview_dex import build_webview_bridge_dex, next_free_dex_filename
from pureapk.cli import main as cli_main
from pureapk.manifest import AxmlEncoder


def test_webview_dex_bridge_valid_and_classes() -> None:
    dex_bytes = build_webview_bridge_dex("org.pureapk.webkit")
    hdr = DexHeader.from_bytes(dex_bytes)
    assert hdr.is_valid is True
    assert hdr.class_defs_size == 3
    names = DexBuilder.extract_class_names(dex_bytes)
    assert "org.pureapk.webkit.WebViewCallback" in names
    assert "org.pureapk.webkit.BridgeWebViewClient" in names
    assert "org.pureapk.webkit.BridgeWebChromeClient" in names
    assert next_free_dex_filename(["classes.dex", "classes2.dex"]) == "classes3.dex"
    assert next_free_dex_filename([]) == "classes.dex"


def test_qt_shim_compiles_and_runs_browser_headless(tmp_path: Path) -> None:
    applibs = tmp_path / "_applibs"
    assert ensure_qt_shim(applibs) is True

    for pkg in ("_pureapk_qt", "PyQt6", "PySide6", "PyQt5", "PySide2"):
        assert (applibs / pkg).is_dir()
    for py_f in applibs.rglob("*.py"):
        py_compile.compile(str(py_f), doraise=True)

    sys.path.insert(0, str(applibs))
    try:
        for k in list(sys.modules):
            if k.startswith(("_pureapk_qt", "PyQt6", "PySide6", "PyQt5", "PySide2")):
                sys.modules.pop(k, None)

        from PyQt6.QtCore import Qt, QUrl
        from PyQt6.QtGui import QAction
        from PyQt6.QtWebEngineCore import QWebEngineProfile, QWebEngineUrlRequestInterceptor
        from PyQt6.QtWebEngineWidgets import QWebEngineView
        from PyQt6.QtWidgets import (
            QApplication,
            QHBoxLayout,
            QLineEdit,
            QMainWindow,
            QProgressBar,
            QPushButton,
            QTabWidget,
            QToolBar,
            QVBoxLayout,
            QWidget,
        )

        blocked_urls: list[str] = []

        class _Interceptor(QWebEngineUrlRequestInterceptor):
            def interceptRequest(self, info):
                u = info.requestUrl().toString()
                if "doubleclick.net" in u:
                    blocked_urls.append(u)
                    info.block(True)

        app = QApplication([])
        win = QMainWindow()
        tb = win.addToolBar("Navigation")
        act_fired: list[bool] = []
        act = QAction("Home", win)
        act.triggered.connect(lambda: act_fired.append(True))
        tb.addAction(act)
        url_edit = QLineEdit("https://example.org")
        url_edit.addAction(act)
        tb.addWidget(url_edit)
        assert isinstance(tb, QToolBar)

        bar_host = QWidget()
        bar_l = QHBoxLayout(bar_host)
        bar_l.addWidget(QPushButton("Go"))
        assert bar_host._prefers_compact_height is True

        prof = QWebEngineProfile("Test", win)
        prof.setUrlRequestInterceptor(_Interceptor())
        tabs = QTabWidget(win)
        web = QWebEngineView(tabs)
        tabs.addTab(web, "Main")
        page = web.page()
        assert page.profile() is prof or page.profile().isOffTheRecord() is True

        seen_urls: list[str] = []
        web.urlChanged.connect(lambda u: seen_urls.append(u.toString()))
        web.load(QUrl("https://example.org/test"))
        assert "https://example.org/test" in seen_urls
        assert Qt.MouseButton.LeftButton == 1
        assert Qt.AspectRatioMode.KeepAspectRatio == 1

        root = QWidget()
        v = QVBoxLayout(root)
        prog = QProgressBar()
        prog.setValue(60)
        v.addWidget(bar_host)
        v.addWidget(prog)
        v.addWidget(tabs, 1)
        win.setCentralWidget(root)
        win.setFixedSize(412, 915)
        win.show()
        assert app.exec() == 0

        # Regression test: self-referential Kivy Window.parent cycle must never hang visibility check
        import _pureapk_qt.webengine as we_mod

        class _LoopWin:
            width = 1080
            height = 2048
            opacity = 1.0
            def get_root_window(self):
                return self
        win_obj = _LoopWin()
        win_obj.parent = win_obj
        orig_kw, orig_win, orig_kivy = web._kw, getattr(we_mod, "_Window", None), we_mod._HAS_KIVY
        try:
            we_mod._Window = win_obj
            we_mod._HAS_KIVY = True
            web._kw = _LoopWin()
            web._kw.parent = win_obj
            assert web._is_effectively_visible() is True
        finally:
            web._kw, we_mod._Window, we_mod._HAS_KIVY = orig_kw, orig_win, orig_kivy
    finally:
        if str(applibs) in sys.path:
            sys.path.remove(str(applibs))
        for k in list(sys.modules):
            if k.startswith(("_pureapk_qt", "PyQt6", "PySide6", "PyQt5", "PySide2")):
                sys.modules.pop(k, None)


def test_pack_pyqt_browser_with_runtime_injects_shim_and_bridge_dex(tmp_path: Path) -> None:
    # Build minimal mock Kivy runtime with classes.dex + libpython3.10.so
    rt = tmp_path / "mock_rt"
    (rt / "lib" / "arm64-v8a").mkdir(parents=True)
    (rt / "lib" / "arm64-v8a" / "libpython3.10.so").write_bytes(b"\x7fELF")
    (rt / "classes.dex").write_bytes(DexBuilder.generate_bootstrap_dex())
    from pureapk.frameworks import KivyAppHelper

    (rt / "AndroidManifest.xml").write_bytes(
        AxmlEncoder.encode(KivyAppHelper.generate_manifest_xml("org.rt.base", "RT"))
    )

    qt_proj = tmp_path / "qt_browser"
    qt_proj.mkdir()
    (qt_proj / "app.py").write_text(
        "from PyQt6.QtCore import QUrl\n"
        "from PyQt6.QtWidgets import QApplication, QMainWindow\n"
        "from PyQt6.QtWebEngineWidgets import QWebEngineView\n"
        "if __name__ == '__main__':\n"
        "    app = QApplication([])\n"
        "    win = QMainWindow()\n"
        "    wv = QWebEngineView()\n"
        "    wv.load(QUrl('https://example.com'))\n"
        "    win.setCentralWidget(wv)\n"
        "    win.show()\n"
        "    app.exec()\n",
        encoding="utf-8",
    )

    out_apk = tmp_path / "qt_browser.apk"
    rc = cli_main([
        "pack-pyqt",
        str(qt_proj),
        "-o",
        str(out_apk),
        "-p",
        "org.demo.qtbrowser",
        "--title",
        "Qt Browser",
        "--runtime-apk",
        str(rt),
    ])
    assert rc == 0
    assert out_apk.is_file()

    with APK(out_apk) as apk:
        assert "classes.dex" in apk.filenames
        assert "classes2.dex" in apk.filenames
        bridge_classes = DexBuilder.extract_class_names(apk.read("classes2.dex"))
        assert "org.pureapk.webkit.BridgeWebViewClient" in bridge_classes
        assert apk.manifest.package_name == "org.demo.qtbrowser"
        assert "org.kivy.android.PythonActivity" in apk.manifest.activities

        with tarfile.open(fileobj=io.BytesIO(apk.read("assets/private.tar")), mode="r:*") as tf:
            names = tf.getnames()
            assert "main.py" in names
            assert "_applibs/PyQt6/QtWebEngineWidgets.py" in names
            assert "_applibs/_pureapk_qt/webengine.py" in names
            assert "_applibs/android/__init__.py" in names
