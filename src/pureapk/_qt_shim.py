# -*- coding: utf-8 -*-
"""Pure-Python Qt6 / PySide6 / QtWebEngine compatibility shim for pureapk Android builds.

Allows desktop & mobile Qt browser apps using PyQt6, PySide6, PyQt5, or PySide2
(including QMainWindow, QTabWidget, QDialog, layouts, controls, QThread/signals,
and QWebEngineView / QWebEngineProfile / QWebEngineUrlRequestInterceptor) to run
natively inside pureapk-packaged Kivy/SDL2 Android runtimes backed by Chromium
android.webkit.WebView + pure-Python BridgeWebViewClient DEX callbacks.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict

_CORE_PY = r'''# -*- coding: utf-8 -*-
"""Pure-Python QtCore compatibility layer for Android & headless hosts."""

from __future__ import annotations

import inspect as _inspect
import threading as _threading
import urllib.parse as _urlparse
from enum import IntEnum, IntFlag
from typing import Any, Callable, Dict, List, Optional

try:
    from kivy.clock import Clock as _Clock
except Exception:
    _Clock = None


def _is_main_thread() -> bool:
    return _threading.current_thread() is _threading.main_thread()


def _call_slot(fn: Callable[..., Any], args: tuple) -> None:
    """Invokes slot passing at most the positional parameters it accepts."""
    try:
        sig = _inspect.signature(fn)
        params = list(sig.parameters.values())
        has_var = any(p.kind == _inspect.Parameter.VAR_POSITIONAL for p in params)
        if has_var:
            fn(*args)
            return
        max_pos = sum(
            1 for p in params
            if p.kind in (_inspect.Parameter.POSITIONAL_ONLY, _inspect.Parameter.POSITIONAL_OR_KEYWORD)
        )
        fn(*args[:max_pos])
    except (ValueError, TypeError):
        try:
            fn(*args)
        except TypeError:
            fn()


class _BoundSignal:
    """Thread-safe signal emitter with automatic main-thread marshaling."""

    def __init__(self) -> None:
        self._slots: List[Callable[..., Any]] = []
        self._lock = _threading.Lock()

    def connect(self, slot: Callable[..., Any]) -> None:
        if callable(slot):
            with self._lock:
                if slot not in self._slots:
                    self._slots.append(slot)

    def disconnect(self, slot: Optional[Callable[..., Any]] = None) -> None:
        with self._lock:
            if slot is None:
                self._slots.clear()
            elif slot in self._slots:
                self._slots.remove(slot)

    def emit(self, *args: Any) -> None:
        with self._lock:
            targets = list(self._slots)
        if not targets:
            return

        def _deliver(_dt: float = 0.0) -> None:
            for fn in targets:
                try:
                    _call_slot(fn, args)
                except Exception as exc:
                    print(f"[pureapk-qt] Signal slot error: {exc}", flush=True)

        if not _is_main_thread() and _Clock is not None:
            _Clock.schedule_once(_deliver)
        else:
            _deliver()


class pyqtSignal:
    """Descriptor defining a Qt-compatible signal on a QObject subclass."""

    def __init__(self, *types: Any, name: str = "") -> None:
        self._types = types
        self._name = name or f"_sig_{id(self)}"

    def __set_name__(self, owner: Any, name: str) -> None:
        self._name = name

    def __get__(self, obj: Any, owner: Any = None) -> _BoundSignal:
        if obj is None:
            return self  # type: ignore[return-value]
        sigs = obj.__dict__.setdefault("_pureapk_signals", {})
        sig = sigs.get(self._name)
        if sig is None:
            sig = _BoundSignal()
            sigs[self._name] = sig
        return sig


Signal = pyqtSignal


def pyqtSlot(*_args: Any, **_kwargs: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def _dec(fn: Callable[..., Any]) -> Callable[..., Any]:
        return fn
    return _dec


Slot = pyqtSlot


class QObject:
    """Base Qt object tracking parent hierarchy."""

    def __init__(self, parent: Optional["QObject"] = None) -> None:
        self._parent = parent
        self._object_name = ""

    def parent(self) -> Optional["QObject"]:
        return self._parent

    def setParent(self, parent: Optional["QObject"]) -> None:
        self._parent = parent

    def objectName(self) -> str:
        return self._object_name

    def setObjectName(self, name: str) -> None:
        self._object_name = str(name)

    def deleteLater(self) -> None:
        pass


class QUrl:
    """URL container compatible with PyQt6/PySide6 QUrl."""

    def __init__(self, url: Any = "") -> None:
        if isinstance(url, QUrl):
            self._url = url._url
        else:
            self._url = str(url or "").strip()

    @staticmethod
    def fromUserInput(user_input: str) -> "QUrl":
        s = str(user_input or "").strip()
        if not s:
            return QUrl("")
        if "://" not in s and not s.startswith(("about:", "data:", "javascript:")):
            return QUrl(f"https://{s}")
        return QUrl(s)

    def toString(self) -> str:
        return self._url

    def scheme(self) -> str:
        return _urlparse.urlparse(self._url).scheme

    def host(self) -> str:
        return _urlparse.urlparse(self._url).hostname or ""

    def path(self) -> str:
        return _urlparse.urlparse(self._url).path

    def isEmpty(self) -> bool:
        return not bool(self._url)

    def isValid(self) -> bool:
        return bool(self._url)

    def __str__(self) -> str:
        return self._url

    def __repr__(self) -> str:
        return f"QUrl({self._url!r})"

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, QUrl):
            return self._url == other._url
        return False


class QSize:
    def __init__(self, w: int = 0, h: int = 0) -> None:
        self._w = int(w)
        self._h = int(h)

    def width(self) -> int:
        return self._w

    def height(self) -> int:
        return self._h


class QPoint:
    def __init__(self, x: int = 0, y: int = 0) -> None:
        self._x = int(x)
        self._y = int(y)

    def x(self) -> int:
        return self._x

    def y(self) -> int:
        return self._y


class QRect:
    def __init__(self, x: int = 0, y: int = 0, w: int = 0, h: int = 0) -> None:
        self._x = int(x)
        self._y = int(y)
        self._w = int(w)
        self._h = int(h)

    def x(self) -> int:
        return self._x

    def y(self) -> int:
        return self._y

    def width(self) -> int:
        return self._w

    def height(self) -> int:
        return self._h


class QTimer(QObject):
    """Qt timer backed by Kivy Clock when available, with threading.Timer fallback."""

    timeout = pyqtSignal()

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._interval_ms = 0
        self._single_shot = False
        self._ev: Any = None
        self._th_timer: Any = None

    def setSingleShot(self, single: bool) -> None:
        self._single_shot = bool(single)

    def isSingleShot(self) -> bool:
        return self._single_shot

    def setInterval(self, msec: int) -> None:
        self._interval_ms = max(0, int(msec))

    def start(self, msec: Optional[int] = None) -> None:
        self.stop()
        if msec is not None:
            self.setInterval(msec)
        sec = max(0.001, self._interval_ms / 1000.0)
        if _Clock is not None:
            if self._single_shot:
                self._ev = _Clock.schedule_once(lambda _dt: self.timeout.emit(), sec)
            else:
                self._ev = _Clock.schedule_interval(lambda _dt: self.timeout.emit(), sec)
        else:
            if self._single_shot:
                self._th_timer = _threading.Timer(sec, self.timeout.emit)
                self._th_timer.daemon = True
                self._th_timer.start()

    def stop(self) -> None:
        if self._ev is not None:
            try:
                self._ev.cancel()
            except Exception:
                pass
            self._ev = None
        if self._th_timer is not None:
            try:
                self._th_timer.cancel()
            except Exception:
                pass
            self._th_timer = None

    @staticmethod
    def singleShot(msec: int, callback: Callable[..., Any]) -> None:
        sec = max(0.001, int(msec) / 1000.0)
        if _Clock is not None:
            _Clock.schedule_once(lambda _dt: _call_slot(callback, ()), sec)
        else:
            t = _threading.Timer(sec, lambda: _call_slot(callback, ()))
            t.daemon = True
            t.start()


class QThread(QObject):
    """Qt worker thread backed by Python threading.Thread."""

    started = pyqtSignal()
    finished = pyqtSignal()

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._thread: Optional[_threading.Thread] = None
        self._running = False

    def run(self) -> None:
        pass

    def start(self) -> None:
        if self._running:
            return
        self._running = True

        def _target() -> None:
            try:
                self.started.emit()
                self.run()
            finally:
                self._running = False
                self.finished.emit()

        self._thread = _threading.Thread(target=_target, daemon=True)
        self._thread.start()

    def isRunning(self) -> bool:
        return self._running

    def wait(self, msecs: int = -1) -> bool:
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(None if msecs < 0 else msecs / 1000.0)
        return not self.isRunning()


class _QtNamespace:
    class AlignmentFlag(IntFlag):
        AlignLeft = 0x0001
        AlignRight = 0x0002
        AlignHCenter = 0x0004
        AlignTop = 0x0020
        AlignBottom = 0x0040
        AlignVCenter = 0x0080
        AlignCenter = 0x0084

    class WindowType(IntFlag):
        Widget = 0x0
        Dialog = 0x3
        FramelessWindowHint = 0x800
        Window = 0x1

    class WidgetAttribute(IntEnum):
        WA_TranslucentBackground = 120
        WA_DeleteOnClose = 55

    class ItemDataRole(IntEnum):
        DisplayRole = 0
        ToolTipRole = 3
        UserRole = 0x0100

    class Orientation(IntEnum):
        Horizontal = 1
        Vertical = 2

    class CursorShape(IntEnum):
        ArrowCursor = 0
        PointingHandCursor = 13

    class ScrollBarPolicy(IntEnum):
        ScrollBarAsNeeded = 0
        ScrollBarAlwaysOff = 1
        ScrollBarAlwaysOn = 2

    class ContextMenuPolicy(IntEnum):
        DefaultContextMenu = 1
        CustomContextMenu = 3

    class GlobalColor(IntEnum):
        transparent = 19
        black = 2
        white = 3

    class Key(IntEnum):
        Key_Escape = 0x01000000
        Key_Return = 0x01000004
        Key_Enter = 0x01000005
        Key_Backspace = 0x01000003
        Key_Back = 0x01000061

    class MouseButton(IntFlag):
        NoButton = 0
        LeftButton = 1
        RightButton = 2
        MiddleButton = 4

    class AspectRatioMode(IntEnum):
        IgnoreAspectRatio = 0
        KeepAspectRatio = 1
        KeepAspectRatioByExpanding = 2

    class TransformationMode(IntEnum):
        FastTransformation = 0
        SmoothTransformation = 1

    AlignLeft = AlignmentFlag.AlignLeft
    AlignRight = AlignmentFlag.AlignRight
    AlignHCenter = AlignmentFlag.AlignHCenter
    AlignTop = AlignmentFlag.AlignTop
    AlignBottom = AlignmentFlag.AlignBottom
    AlignVCenter = AlignmentFlag.AlignVCenter
    AlignCenter = AlignmentFlag.AlignCenter
    FramelessWindowHint = WindowType.FramelessWindowHint
    UserRole = ItemDataRole.UserRole
    PointingHandCursor = CursorShape.PointingHandCursor
    CustomContextMenu = ContextMenuPolicy.CustomContextMenu
    transparent = GlobalColor.transparent


Qt = _QtNamespace
PYQT_VERSION_STR = "6.7.0-pureapk"


def qVersion() -> str:
    return "6.7.0-pureapk"
'''

_GUI_PY = r'''# -*- coding: utf-8 -*-
"""Pure-Python QtGui compatibility layer for Android & headless hosts."""

from __future__ import annotations

import os
from typing import Any, Optional
from .core import QObject, QUrl, pyqtSignal


class QColor:
    """RGBA color container supporting hex strings and 0..255 components."""

    def __init__(self, r: Any = 0, g: int = 0, b: int = 0, a: int = 255) -> None:
        if isinstance(r, str):
            s = r.strip().lstrip("#")
            if len(s) == 6:
                self._r, self._g, self._b, self._a = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), 255
            elif len(s) == 8:
                self._a, self._r, self._g, self._b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), int(s[6:8], 16)
            else:
                self._r = self._g = self._b = 0
                self._a = 255
        elif isinstance(r, QColor):
            self._r, self._g, self._b, self._a = r._r, r._g, r._b, r._a
        else:
            self._r, self._g, self._b, self._a = int(r), int(g), int(b), int(a)

    def name(self) -> str:
        return f"#{self._r:02x}{self._g:02x}{self._b:02x}"

    def rgba_01(self) -> tuple[float, float, float, float]:
        return (self._r / 255.0, self._g / 255.0, self._b / 255.0, self._a / 255.0)


class QFont:
    def __init__(self, family: str = "", point_size: int = 13, weight: int = 400) -> None:
        self._family = family
        self._size = point_size
        self._weight = weight

    def setBold(self, bold: bool) -> None:
        self._weight = 700 if bold else 400


class QIcon:
    def __init__(self, source: Any = "") -> None:
        self._source = str(source or "")

    @staticmethod
    def fromTheme(name: str, fallback: Optional["QIcon"] = None) -> "QIcon":
        return fallback or QIcon(name)

    def isNull(self) -> bool:
        return not bool(self._source)


class QImage:
    def __init__(self, width: int = 0, height: int = 0) -> None:
        self._w = int(width)
        self._h = int(height)

    def width(self) -> int:
        return self._w

    def height(self) -> int:
        return self._h


class QPixmap:
    def __init__(self, source: Any = "", height: Optional[int] = None) -> None:
        if isinstance(source, int) and height is not None:
            self._w, self._h = source, height
            self._path = ""
        else:
            self._path = str(source or "")
            self._w, self._h = (128, 128) if self._path else (0, 0)

    def isNull(self) -> bool:
        return self._w == 0 and self._h == 0 and not self._path

    def width(self) -> int:
        return self._w

    def height(self) -> int:
        return self._h

    def scaled(self, *args: Any, **kwargs: Any) -> "QPixmap":
        return self


class QKeySequence:
    def __init__(self, seq: Any = "") -> None:
        self._seq = str(seq)

    def toString(self) -> str:
        return self._seq


class QAction(QObject):
    triggered = pyqtSignal(bool)

    def __init__(self, *args: Any, parent: Optional[QObject] = None) -> None:
        text = ""
        icon = None
        for a in args:
            if isinstance(a, QIcon):
                icon = a
            elif isinstance(a, str):
                text = a
            elif isinstance(a, QObject) and parent is None:
                parent = a
        super().__init__(parent)
        self._text = text
        self._icon = icon
        self._shortcut = ""
        self._enabled = True

    def setText(self, text: str) -> None:
        self._text = str(text)

    def text(self) -> str:
        return self._text

    def setShortcut(self, shortcut: Any) -> None:
        self._shortcut = str(shortcut)

    def setEnabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)


class QDesktopServices:
    @staticmethod
    def openUrl(url: QUrl) -> bool:
        target = url.toString() if isinstance(url, QUrl) else str(url)
        if not target:
            return False
        if "ANDROID_ARGUMENT" in os.environ or "ANDROID_PRIVATE" in os.environ:
            try:
                from jnius import autoclass
                act = getattr(autoclass("org.kivy.android.PythonActivity"), "mActivity", None)
                if act:
                    Intent = autoclass("android.content.Intent")
                    Uri = autoclass("android.net.Uri")
                    intent = Intent(Intent.ACTION_VIEW, Uri.parse(target))
                    intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    act.startActivity(intent)
                    return True
            except Exception:
                return False
        return False
'''

_WIDGETS_PY = r'''# -*- coding: utf-8 -*-
"""Kivy-backed QtWidgets compatibility layer with QSS theme parsing & modal stack."""

from __future__ import annotations

import os
import re
from typing import Any, Callable, Dict, List, Optional, Tuple
from .core import QObject, Qt, QTimer, pyqtSignal
from .gui import QColor, QIcon

IS_ANDROID = "ANDROID_ARGUMENT" in os.environ or "ANDROID_PRIVATE" in os.environ

try:
    from kivy.app import App as _KivyApp
    from kivy.clock import Clock as _Clock
    from kivy.core.clipboard import Clipboard as _KivyClipboard
    from kivy.core.window import Window as _KivyWindow
    from kivy.graphics import Color as _KvColor, RoundedRectangle as _KvRect
    from kivy.metrics import dp as _dp
    from kivy.uix.boxlayout import BoxLayout as _KvBox
    from kivy.uix.button import Button as _KvButton
    from kivy.uix.gridlayout import GridLayout as _KvGrid
    from kivy.uix.label import Label as _KvLabel
    from kivy.uix.modalview import ModalView as _KvModal
    from kivy.uix.progressbar import ProgressBar as _KvProgress
    from kivy.uix.screenmanager import NoTransition as _NoTrans, Screen as _KvScreen, ScreenManager as _KvSM
    from kivy.uix.scrollview import ScrollView as _KvScroll
    from kivy.uix.textinput import TextInput as _KvTextInput
    from kivy.uix.widget import Widget as _KvWidget

    _KIVY_UI = True
except Exception:
    _KIVY_UI = False
    _dp = lambda x: float(x)  # type: ignore[assignment]

_OPEN_MODALS: List[Any] = []
_WEBVIEW_SYNC_HOOKS: List[Callable[[], None]] = []

_EMOJI_MAP = {
    "⚡": "[APK]",
    "🛡️": "[Shield]",
    "🛡": "[Shield]",
    "⬅️": "←",
    "⬅": "←",
    "➡️": "→",
    "➡": "→",
    "🔄": "⟳",
    "🔒": "[HTTPS]",
    "🔓": "[HTTP]",
    "⚙️": "Настройки",
    "⚙": "Настройки",
    "📱": "",
    "🖥️": "ПК",
    "🖥": "ПК",
    "🌐": "",
    "📑": "",
    "⭐": "★",
    "🕒": "",
    "⬇️": "↓",
    "⬇": "↓",
    "📄": "",
    "✅": "[OK]",
    "❌": "[ERR]",
    "⚠️": "[!]",
    "⚠": "[!]",
}


def _clean_text(raw: Any) -> str:
    txt = str(raw or "")
    for k, v in _EMOJI_MAP.items():
        if k in txt:
            txt = txt.replace(k, v)
    txt = re.sub(r"[\U00010000-\U0010ffff\ufe0f]+", "", txt)
    txt = re.sub(r"<(b|strong)>(.*?)</\1>", r"\2", txt, flags=re.IGNORECASE | re.DOTALL)
    txt = re.sub(r"<code[^>]*>(.*?)</code>", r"\1", txt, flags=re.IGNORECASE | re.DOTALL)
    return re.sub(r"\s{2,}", " ", txt).strip() if txt.strip() else txt


def _notify_webview_sync() -> None:
    for fn in list(_WEBVIEW_SYNC_HOOKS):
        try:
            fn()
        except Exception:
            pass


def register_webview_sync(fn: Callable[[], None]) -> None:
    if fn not in _WEBVIEW_SYNC_HOOKS:
        _WEBVIEW_SYNC_HOOKS.append(fn)


def has_open_modals() -> bool:
    return bool(_OPEN_MODALS)


def _track_modal(mv: Any) -> None:
    if mv not in _OPEN_MODALS:
        _OPEN_MODALS.append(mv)
    _notify_webview_sync()


def _untrack_modal(mv: Any) -> None:
    while mv in _OPEN_MODALS:
        _OPEN_MODALS.remove(mv)
    _notify_webview_sync()


def _parse_qss_color(val: str) -> Optional[Tuple[float, float, float, float]]:
    s = val.strip()
    m_rgba = re.match(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*([0-9.]+))?\s*\)", s, re.IGNORECASE)
    if m_rgba:
        r, g, b = int(m_rgba.group(1)), int(m_rgba.group(2)), int(m_rgba.group(3))
        a = float(m_rgba.group(4)) if m_rgba.group(4) is not None else 1.0
        if a > 1.0:
            a /= 255.0
        return (r / 255.0, g / 255.0, b / 255.0, max(0.0, min(1.0, a)))
    m_hex = re.search(r"#([0-9a-fA-F]{6})", s)
    if m_hex:
        h = m_hex.group(1)
        return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0, 1.0)
    return None


def _extract_qss(qss: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    if not qss:
        return out
    m_bg = re.search(r"(?:background-color|background)\s*:\s*([^;\n}]+)", qss, re.IGNORECASE)
    if m_bg:
        c = _parse_qss_color(m_bg.group(1))
        if c:
            out["bg"] = c
    m_fg = re.search(r"(?<![-])color\s*:\s*([^;\n}]+)", qss, re.IGNORECASE)
    if m_fg:
        c = _parse_qss_color(m_fg.group(1))
        if c:
            out["fg"] = c
    m_fs = re.search(r"font-size\s*:\s*(\d+)px", qss, re.IGNORECASE)
    if m_fs:
        out["font_px"] = int(m_fs.group(1))
    m_rad = re.search(r"border-radius\s*:\s*(\d+)px", qss, re.IGNORECASE)
    if m_rad:
        out["radius"] = int(m_rad.group(1))
    return out


def _paint_bg(kw: Any, rgba: Tuple[float, float, float, float], radius_px: float = 0.0) -> None:
    if not _KIVY_UI or kw is None:
        return
    try:
        kw.canvas.before.clear()
        with kw.canvas.before:
            _KvColor(*rgba)
            rect = _KvRect(pos=kw.pos, size=kw.size, radius=[_dp(radius_px)] * 4 if radius_px else [0])
        kw.bind(
            pos=lambda inst, p, r=rect: setattr(r, "pos", p),
            size=lambda inst, s, r=rect: setattr(r, "size", s),
        )
    except Exception:
        pass


class QSizePolicy:
    class Policy:
        Fixed = 0
        Minimum = 1
        Expanding = 7
        Preferred = 5

    Expanding = Policy.Expanding
    Preferred = Policy.Preferred


class QGraphicsDropShadowEffect(QObject):
    def setBlurRadius(self, _r: float) -> None:
        pass

    def setColor(self, _c: Any) -> None:
        pass

    def setOffset(self, *_args: Any) -> None:
        pass


class _ClipboardProxy:
    def setText(self, text: str) -> None:
        if _KIVY_UI:
            try:
                _KivyClipboard.copy(str(text))
            except Exception:
                pass

    def text(self) -> str:
        if _KIVY_UI:
            try:
                return str(_KivyClipboard.paste() or "")
            except Exception:
                pass
        return ""


class QApplication(QObject):
    """Singleton Qt application host mapped onto Kivy EventLoop."""

    _instance: Optional["QApplication"] = None

    def __init__(self, argv: Optional[List[str]] = None) -> None:
        super().__init__()
        self._argv = list(argv or [])
        self._name = "PureAPK Qt App"
        self._ver = "1.0"
        self._org = ""
        self._dom = ""
        self._stylesheet = ""
        self._main_window: Optional[QWidget] = None
        QApplication._instance = self

    @classmethod
    def instance(cls) -> Optional["QApplication"]:
        return cls._instance

    @staticmethod
    def clipboard() -> _ClipboardProxy:
        return _ClipboardProxy()

    def setApplicationName(self, name: str) -> None:
        self._name = str(name)

    def setApplicationVersion(self, ver: str) -> None:
        self._ver = str(ver)

    def setOrganizationName(self, org: str) -> None:
        self._org = str(org)

    def setOrganizationDomain(self, dom: str) -> None:
        self._dom = str(dom)

    def setWindowIcon(self, _icon: Any) -> None:
        pass

    def setStyleSheet(self, qss: str) -> None:
        self._stylesheet = str(qss or "")

    @staticmethod
    def processEvents() -> None:
        pass

    def exec(self) -> int:
        if not _KIVY_UI:
            return 0
        root_q = self._main_window
        app_title = self._name

        class _QtKivyHost(_KivyApp):
            title = app_title

            def build(self_app):
                if root_q is not None and root_q._kw is not None:
                    _paint_bg(root_q._kw, (0.043, 0.059, 0.098, 1.0))
                    try:
                        _KivyWindow.softinput_mode = "below_target"
                    except Exception:
                        pass

                    def _on_kb(_win, key, *_args):
                        if key == 27:
                            if _OPEN_MODALS:
                                try:
                                    _OPEN_MODALS[-1].dismiss()
                                except Exception:
                                    _OPEN_MODALS.pop()
                                    _notify_webview_sync()
                                return True
                            for fn in list(_WEBVIEW_SYNC_HOOKS):
                                owner = getattr(fn, "__self__", None)
                                if owner is not None and getattr(owner, "_last_bounds", (0, 0, 0, 0, False))[4]:
                                    try:
                                        if owner.history().canGoBack():
                                            owner.back()
                                            return True
                                    except Exception:
                                        pass
                        return False

                    _KivyWindow.bind(on_keyboard=_on_kb)
                    if IS_ANDROID:
                        _Clock.schedule_once(lambda _dt: _notify_webview_sync(), 0.25)
                        _Clock.schedule_interval(lambda _dt: _notify_webview_sync(), 0.20)
                    return root_q._kw
                return _KvLabel(text=app_title)

        _QtKivyHost().run()
        return 0

    def quit(self) -> None:
        if _KIVY_UI:
            inst = _KivyApp.get_running_app()
            if inst:
                inst.stop()


class QLayoutItem:
    def __init__(self, widget: Optional["QWidget"] = None) -> None:
        self._w = widget

    def widget(self) -> Optional["QWidget"]:
        return self._w


class QLayout(QObject):
    """Base Qt layout managing Kivy children safely."""

    def __init__(self, parent: Optional["QWidget"] = None) -> None:
        super().__init__(parent)
        self._items: List[Any] = []
        self._kw: Any = None
        self._margins = (0, 0, 0, 0)
        self._spacing = 4
        if parent is not None:
            parent.setLayout(self)

    def _build_kw(self) -> Any:
        return None

    def setContentsMargins(self, left: int, top: int, right: int, bottom: int) -> None:
        self._margins = (left, top, right, bottom)
        if self._kw is not None and hasattr(self._kw, "padding"):
            self._kw.padding = [_dp(left), _dp(top), _dp(right), _dp(bottom)]

    def setSpacing(self, spacing: int) -> None:
        self._spacing = int(spacing)
        if self._kw is not None and hasattr(self._kw, "spacing"):
            self._kw.spacing = _dp(spacing)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> Optional[QLayoutItem]:
        if 0 <= index < len(self._items):
            obj = self._items[index]
            return QLayoutItem(obj if isinstance(obj, QWidget) else None)
        return None

    def takeAt(self, index: int) -> Optional[QLayoutItem]:
        if not (0 <= index < len(self._items)):
            return None
        obj = self._items.pop(index)
        if self._kw is not None:
            child_kw = getattr(obj, "_kw", obj)
            if child_kw in getattr(self._kw, "children", ()):
                self._kw.remove_widget(child_kw)
        return QLayoutItem(obj if isinstance(obj, QWidget) else None)


class QBoxLayout(QLayout):
    def __init__(self, orientation: str, parent: Optional["QWidget"] = None) -> None:
        self._orient = orientation
        super().__init__(parent)
        if parent is not None and orientation == "horizontal" and not getattr(parent, "_is_main_window", False) and parent._fixed_h is None:
            parent._prefers_compact_height = True
            parent._compact_h = max(parent._compact_h, 50)
        if _KIVY_UI:
            self._kw = _KvBox(
                orientation=orientation,
                padding=[_dp(x) for x in self._margins],
                spacing=_dp(self._spacing),
            )
            if parent is not None and parent._kw is not None:
                parent._attach_layout_kw(self._kw)

    def addWidget(self, widget: "QWidget", stretch: int = 0, alignment: Any = None) -> None:
        if widget is None:
            return
        self._items.append(widget)
        if self._kw is not None and widget._kw is not None:
            w_kw = widget._kw
            if stretch > 0:
                if self._orient == "horizontal" and widget._fixed_w is None:
                    w_kw.size_hint_x = float(stretch)
                elif self._orient == "vertical" and widget._fixed_h is None:
                    w_kw.size_hint_y = float(stretch)
            else:
                if widget._fixed_h is None and self._orient == "vertical" and widget._prefers_compact_height:
                    if widget._visible:
                        w_kw.size_hint_y = None
                        w_kw.height = _dp(widget._compact_h)
                    else:
                        w_kw.size_hint_y = None
                        w_kw.height = 0
                        widget._saved_hints = (w_kw.size_hint_x, None)
                if widget._fixed_w is None and self._orient == "horizontal" and getattr(widget, "_prefers_compact_width", False):
                    w_kw.size_hint_x = None
                    w_kw.width = _dp(getattr(widget, "_compact_w", 68))
            if w_kw.parent is not None:
                w_kw.parent.remove_widget(w_kw)
            self._kw.add_widget(w_kw)

    def addLayout(self, layout: QLayout, stretch: int = 0) -> None:
        if layout is None:
            return
        self._items.append(layout)
        if self._kw is not None and layout._kw is not None:
            l_kw = layout._kw
            if stretch > 0:
                if self._orient == "horizontal":
                    l_kw.size_hint_x = float(stretch)
                else:
                    l_kw.size_hint_y = float(stretch)
            elif self._orient == "vertical" and getattr(layout, "_orient", "") == "horizontal":
                l_kw.size_hint_y = None
                l_kw.height = _dp(48)
            if l_kw.parent is not None:
                l_kw.parent.remove_widget(l_kw)
            self._kw.add_widget(l_kw)

    def addStretch(self, stretch: int = 1) -> None:
        if _KIVY_UI and self._kw is not None:
            spacer = _KvWidget(size_hint=(float(max(1, stretch)), float(max(1, stretch))))
            self._items.append(spacer)
            self._kw.add_widget(spacer)


class QVBoxLayout(QBoxLayout):
    def __init__(self, parent: Optional["QWidget"] = None) -> None:
        super().__init__("vertical", parent)


class QHBoxLayout(QBoxLayout):
    def __init__(self, parent: Optional["QWidget"] = None) -> None:
        super().__init__("horizontal", parent)


class QGridLayout(QLayout):
    def __init__(self, parent: Optional["QWidget"] = None) -> None:
        self._cols = 4
        super().__init__(parent)
        if _KIVY_UI:
            self._kw = _KvGrid(cols=4, spacing=_dp(8), size_hint_y=None)
            self._kw.bind(minimum_height=self._kw.setter("height"))
            if parent is not None and parent._kw is not None:
                parent._attach_layout_kw(self._kw)

    def addWidget(self, widget: "QWidget", _row: int = 0, col: int = 0, *_args: Any) -> None:
        self._items.append(widget)
        if _KIVY_UI and self._kw is not None and widget._kw is not None:
            self._cols = max(self._cols, int(col) + 1)
            self._kw.cols = self._cols
            if widget._kw.parent is not None:
                widget._kw.parent.remove_widget(widget._kw)
            self._kw.add_widget(widget._kw)


class QWidget(QObject):
    """Base visual widget composed over a Kivy UI element."""

    customContextMenuRequested = pyqtSignal(object)

    def __init__(self, parent: Optional["QWidget"] = None) -> None:
        super().__init__(parent)
        self._visible = True
        self._enabled = True
        self._title = ""
        self._stylesheet = ""
        self._layout: Optional[QLayout] = None
        self._fixed_w: Optional[int] = None
        self._fixed_h: Optional[int] = None
        self._saved_hints: Optional[Tuple[Any, Any]] = None
        self._prefers_compact_height = False
        self._compact_h = 40
        self._kw: Any = _KvBox(orientation="vertical") if _KIVY_UI else None
        if isinstance(parent, QWidget) and parent._kw is not None and type(self) is QWidget:
            pass

    def _attach_layout_kw(self, l_kw: Any) -> None:
        if not _KIVY_UI or self._kw is None or l_kw is None:
            return
        if isinstance(self._kw, _KvBox):
            self._kw.clear_widgets()
            self._kw.add_widget(l_kw)

    def setLayout(self, layout: QLayout) -> None:
        self._layout = layout
        if getattr(layout, "_orient", "") == "horizontal" and not getattr(self, "_is_main_window", False) and self._fixed_h is None:
            self._prefers_compact_height = True
            self._compact_h = max(self._compact_h, 50)
        if _KIVY_UI and layout._kw is not None and self._kw is not None:
            self._attach_layout_kw(layout._kw)

    def layout(self) -> Optional[QLayout]:
        return self._layout

    def setWindowTitle(self, title: str) -> None:
        self._title = str(title)

    def setWindowFlags(self, _flags: Any) -> None:
        pass

    def setAttribute(self, _attr: Any, _on: bool = True) -> None:
        pass

    def setCursor(self, _cursor: Any) -> None:
        pass

    def setContextMenuPolicy(self, _p: Any) -> None:
        pass

    def setGraphicsEffect(self, _eff: Any) -> None:
        pass

    def setToolTip(self, _tip: str) -> None:
        pass

    def setStyleSheet(self, qss: str) -> None:
        self._stylesheet = str(qss or "")
        parsed = _extract_qss(self._stylesheet)
        if "bg" in parsed:
            _paint_bg(self._kw, parsed["bg"], radius_px=float(parsed.get("radius", 6)))
        if "fg" in parsed and hasattr(self._kw, "color"):
            self._kw.color = parsed["fg"]

    def setFixedHeight(self, h: int) -> None:
        self._fixed_h = int(h)
        if _KIVY_UI and self._kw is not None:
            self._kw.size_hint_y = None
            self._kw.height = _dp(int(h))

    def setFixedWidth(self, w: int) -> None:
        self._fixed_w = int(w)
        if _KIVY_UI and self._kw is not None:
            self._kw.size_hint_x = None
            self._kw.width = _dp(int(w))

    def setFixedSize(self, *args: Any) -> None:
        w, h = (args[0].width(), args[0].height()) if len(args) == 1 else (args[0], args[1])
        if IS_ANDROID and (getattr(self, "_is_main_window", False) or (int(w) >= 260 and int(h) >= 400)):
            return
        self.setFixedWidth(int(w))
        self.setFixedHeight(int(h))

    def setMinimumSize(self, _w: int, _h: int) -> None:
        pass

    def resize(self, _w: int, _h: int) -> None:
        pass

    def setSizePolicy(self, *_args: Any) -> None:
        pass

    def setEnabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        if self._kw is not None and hasattr(self._kw, "disabled"):
            self._kw.disabled = not self._enabled

    def show(self) -> None:
        self._visible = True
        if self.parent() is None and QApplication.instance() is not None:
            QApplication.instance()._main_window = self
        if self._kw is not None:
            self._kw.opacity = 1.0
            self._kw.disabled = not self._enabled
            if self._fixed_h is not None:
                self._kw.size_hint_y = None
                self._kw.height = _dp(self._fixed_h)
            elif self._prefers_compact_height:
                self._kw.size_hint_y = None
                self._kw.height = _dp(self._compact_h)
            elif self._saved_hints is not None:
                self._kw.size_hint_y = self._saved_hints[1] if self._saved_hints[1] is not None else 1.0
        _notify_webview_sync()

    def hide(self) -> None:
        self._visible = False
        if self._kw is not None:
            self._saved_hints = (self._kw.size_hint_x, self._kw.size_hint_y)
            self._kw.opacity = 0.0
            self._kw.disabled = True
            self._kw.size_hint_y = None
            self._kw.height = 0
        _notify_webview_sync()

    def setVisible(self, visible: bool) -> None:
        self.show() if visible else self.hide()

    def isVisible(self) -> bool:
        return self._visible

    def close(self) -> bool:
        self.hide()
        return True

    def setFocus(self) -> None:
        if self._kw is not None and hasattr(self._kw, "focus"):
            self._kw.focus = True


class QFrame(QWidget):
    class Shape:
        NoFrame = 0
        StyledPanel = 6

    def setFrameShape(self, _shape: Any) -> None:
        pass


class QMainWindow(QWidget):
    """Top-level main window supporting toolbars, centralWidget & statusBar."""

    _is_main_window = True

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._central: Optional[QWidget] = None
        self._status_bar: Optional[QWidget] = None
        self._toolbars: List["QToolBar"] = []
        self._toolbars_kw: Any = None
        self._central_kw: Any = None
        if _KIVY_UI:
            self._kw = _KvBox(orientation="vertical", spacing=0)
            self._toolbars_kw = _KvBox(orientation="vertical", size_hint_y=None, height=0, spacing=0)
            self._central_kw = _KvBox(orientation="vertical", size_hint_y=1.0)
            self._kw.add_widget(self._toolbars_kw)
            self._kw.add_widget(self._central_kw)
        if QApplication.instance() is not None and QApplication.instance()._main_window is None:
            QApplication.instance()._main_window = self

    def setCentralWidget(self, widget: QWidget) -> None:
        self._central = widget
        if _KIVY_UI and self._central_kw is not None and widget._kw is not None:
            self._central_kw.clear_widgets()
            if widget._kw.parent is not None:
                widget._kw.parent.remove_widget(widget._kw)
            widget._kw.size_hint_y = 1.0
            self._central_kw.add_widget(widget._kw)

    def centralWidget(self) -> Optional[QWidget]:
        return self._central

    def addToolBar(self, toolbar_or_title: Any = "") -> "QToolBar":
        tb = toolbar_or_title if isinstance(toolbar_or_title, QToolBar) else QToolBar(str(toolbar_or_title or ""), self)
        tb.setParent(self)
        if tb not in self._toolbars:
            self._toolbars.append(tb)
            if _KIVY_UI and self._toolbars_kw is not None and tb._kw is not None:
                if tb._kw.parent is not None:
                    tb._kw.parent.remove_widget(tb._kw)
                tb._kw.size_hint_y = None
                tb._kw.height = _dp(tb._compact_h)
                self._toolbars_kw.add_widget(tb._kw)
                self._toolbars_kw.height = sum(float(getattr(c, "height", _dp(48))) for c in self._toolbars_kw.children)
        return tb

    def addToolBarBreak(self) -> None:
        pass

    def menuBar(self) -> QWidget:
        return QWidget(self)

    def setStatusBar(self, bar: QWidget) -> None:
        self._status_bar = bar

    def statusBar(self) -> QWidget:
        if self._status_bar is None:
            self._status_bar = QStatusBar(self)
        return self._status_bar


class QStatusBar(QWidget):
    def showMessage(self, msg: str, _timeout: int = 0) -> None:
        pass


class QToolBar(QWidget):
    """Horizontal Chrome-like action & widget toolbar for QMainWindow."""

    def __init__(self, title: Any = "", parent: Optional[QWidget] = None) -> None:
        if not isinstance(title, str) and parent is None and isinstance(title, QWidget):
            parent = title
            title = ""
        super().__init__(parent)
        self._title = str(title or "")
        self._prefers_compact_height = True
        self._compact_h = 50
        self._actions: List[Any] = []
        if _KIVY_UI:
            self._kw = _KvBox(
                orientation="horizontal",
                size_hint_y=None,
                height=_dp(50),
                spacing=_dp(6),
                padding=[_dp(6), _dp(4), _dp(6), _dp(4)],
            )
            _paint_bg(self._kw, (0.063, 0.086, 0.137, 1.0))

    def setMovable(self, _movable: bool) -> None:
        pass

    def setFloatable(self, _floatable: bool) -> None:
        pass

    def setIconSize(self, _size: Any) -> None:
        pass

    def addSeparator(self) -> None:
        if _KIVY_UI and self._kw is not None:
            self._kw.add_widget(_KvWidget(size_hint=(None, 1), width=_dp(6)))

    def addWidget(self, widget: QWidget) -> None:
        if widget is None:
            return
        self._actions.append(widget)
        if _KIVY_UI and self._kw is not None and widget._kw is not None:
            w_kw = widget._kw
            if isinstance(widget, QLineEdit):
                w_kw.size_hint_x = 1.0
            elif widget._fixed_w is None and getattr(widget, "_prefers_compact_width", False):
                w_kw.size_hint_x = None
                w_kw.width = _dp(getattr(widget, "_compact_w", 52))
            if w_kw.parent is not None:
                w_kw.parent.remove_widget(w_kw)
            self._kw.add_widget(w_kw)

    def addAction(self, *args: Any):
        from .gui import QAction, QIcon

        if len(args) == 1 and isinstance(args[0], QAction):
            act = args[0]
        else:
            text = ""
            cb = None
            for a in args:
                if isinstance(a, str):
                    text = a
                elif isinstance(a, QIcon) and not text:
                    text = a._source
                elif callable(a):
                    cb = a
            act = QAction(text, self)
            if cb is not None:
                act.triggered.connect(cb)
        self._actions.append(act)
        btn = QPushButton(act.text() or "Go", self)
        btn.clicked.connect(lambda *_: act.triggered.emit(False))
        self.addWidget(btn)
        return act


class QStackedWidget(QWidget):
    """Page switcher synced directly with native Android WebView visibility."""

    currentChanged = pyqtSignal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._pages: List[QWidget] = []
        self._index = -1
        if _KIVY_UI:
            self._kw = _KvSM(transition=_NoTrans())

    def addWidget(self, widget: QWidget) -> int:
        idx = len(self._pages)
        self._pages.append(widget)
        if _KIVY_UI and isinstance(self._kw, _KvSM):
            scr = _KvScreen(name=f"page_{idx}_{id(widget)}")
            if widget._kw is not None:
                if widget._kw.parent is not None:
                    widget._kw.parent.remove_widget(widget._kw)
                scr.add_widget(widget._kw)
            self._kw.add_widget(scr)
            if self._index < 0:
                self._index = 0
                self._kw.current = scr.name
        elif self._index < 0:
            self._index = 0
        _notify_webview_sync()
        return idx

    def removeWidget(self, widget: QWidget) -> None:
        if widget not in self._pages:
            return
        idx = self._pages.index(widget)
        self._pages.pop(idx)
        if _KIVY_UI and isinstance(self._kw, _KvSM) and idx < len(self._kw.screens):
            scr = self._kw.screens[idx]
            scr.clear_widgets()
            self._kw.remove_widget(scr)
        if self._index >= len(self._pages):
            self._index = len(self._pages) - 1
        _notify_webview_sync()

    def indexOf(self, widget: QWidget) -> int:
        return self._pages.index(widget) if widget in self._pages else -1

    def count(self) -> int:
        return len(self._pages)

    def currentIndex(self) -> int:
        return self._index

    def currentWidget(self) -> Optional[QWidget]:
        return self._pages[self._index] if 0 <= self._index < len(self._pages) else None

    def setCurrentIndex(self, index: int) -> None:
        if not (0 <= index < len(self._pages)):
            return
        self._index = index
        if _KIVY_UI and isinstance(self._kw, _KvSM) and index < len(self._kw.screens):
            self._kw.current = self._kw.screens[index].name
        self.currentChanged.emit(index)
        _notify_webview_sync()

    def setCurrentWidget(self, widget: QWidget) -> None:
        if widget in self._pages:
            self.setCurrentIndex(self._pages.index(widget))


class QTabWidget(QWidget):
    """Tabbed container with compact horizontal tab bar and stacked body."""

    currentChanged = pyqtSignal(int)
    tabCloseRequested = pyqtSignal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._tabs: List[Tuple[QWidget, str]] = []
        self._closable = False
        self._stack = QStackedWidget(self)
        if _KIVY_UI:
            root = _KvBox(orientation="vertical", spacing=0)
            self._bar = _KvBox(orientation="horizontal", size_hint_y=None, height=_dp(40), spacing=_dp(4), padding=[_dp(4), _dp(2), _dp(4), _dp(2)])
            _paint_bg(self._bar, (0.063, 0.086, 0.137, 1.0))
            root.add_widget(self._bar)
            root.add_widget(self._stack._kw)
            self._kw = root
        self._stack.currentChanged.connect(self.currentChanged.emit)

    def setTabsClosable(self, closable: bool) -> None:
        self._closable = bool(closable)

    def addTab(self, widget: QWidget, label: str = "Tab") -> int:
        idx = self._stack.addWidget(widget)
        self._tabs.append((widget, _clean_text(label)))
        self._rebuild_tab_bar()
        return idx

    def removeTab(self, index: int) -> None:
        if 0 <= index < len(self._tabs):
            w, _ = self._tabs.pop(index)
            self._stack.removeWidget(w)
            self._rebuild_tab_bar()

    def setTabText(self, index: int, text: str) -> None:
        if 0 <= index < len(self._tabs):
            w, _ = self._tabs[index]
            self._tabs[index] = (w, _clean_text(text))
            self._rebuild_tab_bar()

    def setCurrentIndex(self, index: int) -> None:
        self._stack.setCurrentIndex(index)
        self._rebuild_tab_bar()

    def setCurrentWidget(self, widget: QWidget) -> None:
        self._stack.setCurrentWidget(widget)
        self._rebuild_tab_bar()

    def currentIndex(self) -> int:
        return self._stack.currentIndex()

    def currentWidget(self) -> Optional[QWidget]:
        return self._stack.currentWidget()

    def count(self) -> int:
        return len(self._tabs)

    def _rebuild_tab_bar(self) -> None:
        if not _KIVY_UI:
            return
        self._bar.clear_widgets()
        cur = self._stack.currentIndex()
        for i, (_w, title) in enumerate(self._tabs):
            active = (i == cur)
            btn = _KvButton(
                text=title[:18] or f"Tab {i+1}",
                font_size="12sp",
                background_normal="",
                background_color=(0.14, 0.22, 0.36, 1.0) if active else (0.09, 0.12, 0.18, 1.0),
                color=(0.98, 0.99, 1.0, 1.0) if active else (0.7, 0.75, 0.82, 1.0),
            )
            btn.bind(on_release=lambda _b, idx=i: self.setCurrentIndex(idx))
            self._bar.add_widget(btn)


class QScrollArea(QWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._inner: Optional[QWidget] = None
        if _KIVY_UI:
            self._kw = _KvScroll(do_scroll_x=False)

    def setWidgetResizable(self, _res: bool) -> None:
        pass

    def setWidget(self, widget: QWidget) -> None:
        self._inner = widget
        if _KIVY_UI and isinstance(self._kw, _KvScroll) and widget._kw is not None:
            self._kw.clear_widgets()
            widget._kw.size_hint_y = None
            if widget._layout is not None and widget._layout._kw is not None:
                lkw = widget._layout._kw
                lkw.size_hint_y = None
                if hasattr(lkw, "minimum_height"):
                    lkw.bind(minimum_height=lambda _i, h: (setattr(lkw, "height", h), setattr(widget._kw, "height", max(_dp(120), h))))
            elif hasattr(widget._kw, "minimum_height"):
                widget._kw.bind(minimum_height=widget._kw.setter("height"))
            self._kw.add_widget(widget._kw)


class QLabel(QWidget):
    def __init__(self, text: Any = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._prefers_compact_height = True
        self._compact_h = 28
        self._wrap = False
        self._text = _clean_text(text)
        if _KIVY_UI:
            self._kw = _KvLabel(
                text=self._text,
                font_size="13sp",
                color=(0.94, 0.96, 0.98, 1.0),
                halign="left",
                valign="middle",
            )
            self._kw.bind(size=lambda inst, sz: setattr(inst, "text_size", (max(40, sz[0] - _dp(6)), None)))

    def setText(self, text: str) -> None:
        self._text = _clean_text(text)
        if self._kw is not None:
            self._kw.text = self._text

    def text(self) -> str:
        return self._text

    def setPixmap(self, _pm: Any) -> None:
        pass

    def setWordWrap(self, wrap: bool) -> None:
        self._wrap = bool(wrap)

    def setAlignment(self, _align: Any) -> None:
        if self._kw is not None:
            self._kw.halign = "center"


class QPushButton(QWidget):
    clicked = pyqtSignal(bool)

    def __init__(self, text: str = "", parent: Optional[QWidget] = None) -> None:
        if isinstance(text, QIcon):
            text = ""
        super().__init__(parent)
        self._prefers_compact_height = True
        self._compact_h = 42
        self._text = _clean_text(text)
        self._prefers_compact_width = len(self._text) <= 12
        self._compact_w = max(44, min(140, 22 + len(self._text) * 9))
        if _KIVY_UI:
            self._kw = _KvButton(
                text=self._text,
                font_size="13sp",
                background_normal="",
                background_color=(0.13, 0.19, 0.30, 1.0),
                color=(0.95, 0.97, 0.99, 1.0),
            )
            self._kw.bind(on_release=lambda *_: self.clicked.emit(False))

    def setText(self, text: str) -> None:
        self._text = _clean_text(text)
        if self._kw is not None:
            self._kw.text = self._text

    def text(self) -> str:
        return self._text

    def setStyleSheet(self, qss: str) -> None:
        parsed = _extract_qss(qss)
        if self._kw is not None:
            if "bg" in parsed:
                self._kw.background_color = parsed["bg"]
            if "fg" in parsed:
                self._kw.color = parsed["fg"]


QToolButton = QPushButton


class QLineEdit(QWidget):
    returnPressed = pyqtSignal()
    textChanged = pyqtSignal(str)
    editingFinished = pyqtSignal()

    def __init__(self, text: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._prefers_compact_height = True
        self._compact_h = 42
        self._placeholder = ""
        if _KIVY_UI:
            self._kw = _KvTextInput(
                text=str(text),
                multiline=False,
                font_size="14sp",
                foreground_color=(0.96, 0.98, 1.0, 1.0),
                hint_text_color=(0.55, 0.64, 0.76, 1.0),
                cursor_color=(0.25, 0.85, 0.65, 1.0),
                background_normal="",
                background_active="",
                background_color=(0.10, 0.14, 0.22, 1.0),
                padding=[_dp(10), _dp(11), _dp(10), _dp(10)],
            )
            self._kw.bind(on_text_validate=lambda *_: self.returnPressed.emit())
            self._kw.bind(text=lambda _i, val: self.textChanged.emit(val))

    def addAction(self, *_args: Any, **_kwargs: Any) -> None:
        pass

    def text(self) -> str:
        return str(self._kw.text) if self._kw is not None else ""

    def setText(self, text: str) -> None:
        if self._kw is not None:
            self._kw.text = str(text)

    def setPlaceholderText(self, hint: str) -> None:
        self._placeholder = _clean_text(hint)
        if self._kw is not None:
            self._kw.hint_text = self._placeholder

    def selectAll(self) -> None:
        if self._kw is not None and hasattr(self._kw, "select_all"):
            self._kw.select_all()

    def clearFocus(self) -> None:
        if self._kw is not None and hasattr(self._kw, "focus"):
            self._kw.focus = False

    def hasFocus(self) -> bool:
        return bool(getattr(self._kw, "focus", False)) if self._kw is not None else False

    def setStyleSheet(self, qss: str) -> None:
        parsed = _extract_qss(qss)
        if self._kw is not None:
            if "bg" in parsed:
                self._kw.background_color = parsed["bg"]
            if "fg" in parsed:
                self._kw.foreground_color = parsed["fg"]


class QTextEdit(QWidget):
    def __init__(self, text: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        if _KIVY_UI:
            self._kw = _KvTextInput(
                text=str(text),
                multiline=True,
                font_size="12sp",
                foreground_color=(0.95, 0.97, 0.99, 1.0),
                background_normal="",
                background_color=(0.08, 0.11, 0.18, 1.0),
            )

    def setReadOnly(self, ro: bool) -> None:
        if self._kw is not None:
            self._kw.readonly = bool(ro)

    def setMaximumHeight(self, h: int) -> None:
        self.setFixedHeight(h)

    def setPlainText(self, text: str) -> None:
        if self._kw is not None:
            self._kw.text = str(text)

    def append(self, line: str) -> None:
        if self._kw is not None:
            prev = self._kw.text
            self._kw.text = f"{prev}\n{line}" if prev else str(line)

    def toPlainText(self) -> str:
        return str(self._kw.text) if self._kw is not None else ""


QPlainTextEdit = QTextEdit


class QProgressBar(QWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._prefers_compact_height = True
        self._compact_h = 4
        self._val = 0
        if _KIVY_UI:
            self._kw = _KvProgress(max=100, value=0, size_hint_y=None, height=_dp(4))

    def setRange(self, _min: int, max_v: int) -> None:
        if self._kw is not None:
            self._kw.max = max(1, int(max_v))

    def setTextVisible(self, _vis: bool) -> None:
        pass

    def setValue(self, val: int) -> None:
        self._val = int(val)
        if self._kw is not None:
            self._kw.value = self._val


class QCheckBox(QWidget):
    toggled = pyqtSignal(bool)
    stateChanged = pyqtSignal(int)

    def __init__(self, text: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._prefers_compact_height = True
        self._compact_h = 44
        self._label = _clean_text(text)
        self._checked = False
        if _KIVY_UI:
            self._kw = _KvButton(
                text=self._render_label(),
                font_size="13sp",
                background_normal="",
                background_color=(0.10, 0.14, 0.22, 1.0),
                color=(0.94, 0.97, 0.99, 1.0),
            )
            self._kw.bind(on_release=lambda *_: self.setChecked(not self._checked))

    def _render_label(self) -> str:
        mark = "[ВКЛ]" if self._checked else "[ВЫКЛ]"
        return f"{mark} {self._label}"

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, val: bool) -> None:
        val = bool(val)
        changed = (val != self._checked)
        self._checked = val
        if self._kw is not None:
            self._kw.text = self._render_label()
            self._kw.background_color = (0.06, 0.45, 0.34, 1.0) if val else (0.10, 0.14, 0.22, 1.0)
        if changed:
            self.toggled.emit(val)
            self.stateChanged.emit(2 if val else 0)


class QComboBox(QWidget):
    currentIndexChanged = pyqtSignal(int)
    currentTextChanged = pyqtSignal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._prefers_compact_height = True
        self._compact_h = 42
        self._items: List[str] = []
        self._idx = -1
        if _KIVY_UI:
            self._kw = _KvButton(
                text="Выбрать...",
                font_size="13sp",
                background_normal="",
                background_color=(0.12, 0.17, 0.27, 1.0),
                color=(0.95, 0.97, 0.99, 1.0),
            )
            self._kw.bind(on_release=lambda *_: self._open_picker())

    def addItem(self, text: str) -> None:
        self._items.append(str(text))
        if self._idx < 0:
            self.setCurrentIndex(0)

    def addItems(self, texts: List[str]) -> None:
        for t in texts:
            self.addItem(t)

    def currentText(self) -> str:
        return self._items[self._idx] if 0 <= self._idx < len(self._items) else ""

    def setCurrentIndex(self, idx: int) -> None:
        if 0 <= idx < len(self._items):
            self._idx = idx
            if self._kw is not None:
                self._kw.text = f"{self._items[idx]}  v"
            self.currentIndexChanged.emit(idx)
            self.currentTextChanged.emit(self._items[idx])

    def setCurrentText(self, text: str) -> None:
        if text in self._items:
            self.setCurrentIndex(self._items.index(text))

    def _open_picker(self) -> None:
        if not _KIVY_UI or not self._items:
            return
        mv = _KvModal(size_hint=(0.86, None), height=_dp(min(380, 56 + 48 * len(self._items))))
        box = _KvBox(orientation="vertical", padding=_dp(10), spacing=_dp(6))
        _paint_bg(box, (0.07, 0.10, 0.16, 1.0), radius_px=12)
        for i, item in enumerate(self._items):
            b = _KvButton(
                text=item,
                size_hint_y=None,
                height=_dp(44),
                background_normal="",
                background_color=(0.16, 0.25, 0.40, 1.0) if i == self._idx else (0.10, 0.14, 0.22, 1.0),
            )
            b.bind(on_release=lambda _x, idx=i: (self.setCurrentIndex(idx), mv.dismiss()))
            box.add_widget(b)
        mv.add_widget(box)
        _track_modal(mv)
        mv.bind(on_dismiss=lambda *_: _untrack_modal(mv))
        mv.open()


class QListWidgetItem:
    def __init__(self, text: str = "") -> None:
        self._text = _clean_text(text)
        self._data: Dict[int, Any] = {}

    def setData(self, role: int, value: Any) -> None:
        self._data[int(role)] = value

    def data(self, role: int) -> Any:
        return self._data.get(int(role))

    def text(self) -> str:
        return self._text


class QListWidget(QWidget):
    itemClicked = pyqtSignal(object)
    itemDoubleClicked = pyqtSignal(object)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._items: List[QListWidgetItem] = []
        self._current: Optional[QListWidgetItem] = None
        if _KIVY_UI:
            self._box = _KvBox(orientation="vertical", spacing=_dp(6), size_hint_y=None)
            self._box.bind(minimum_height=self._box.setter("height"))
            sv = _KvScroll(do_scroll_x=False)
            sv.add_widget(self._box)
            self._kw = sv

    def clear(self) -> None:
        self._items.clear()
        self._current = None
        if _KIVY_UI:
            self._box.clear_widgets()

    def addItem(self, item: Any) -> None:
        it = item if isinstance(item, QListWidgetItem) else QListWidgetItem(str(item))
        self._items.append(it)
        if _KIVY_UI:
            btn = _KvButton(
                text=it.text(),
                size_hint_y=None,
                height=_dp(48),
                font_size="12sp",
                background_normal="",
                background_color=(0.10, 0.14, 0.22, 1.0),
                color=(0.95, 0.97, 0.99, 1.0),
            )
            btn.bind(on_release=lambda _b, obj=it: self._on_tap(obj))
            self._box.add_widget(btn)

    def _on_tap(self, obj: QListWidgetItem) -> None:
        self._current = obj
        self.itemClicked.emit(obj)
        self.itemDoubleClicked.emit(obj)

    def currentItem(self) -> Optional[QListWidgetItem]:
        return self._current


class QDialog(QWidget):
    """Modal Qt dialog rendered in Kivy ModalView with native WebView Z-order isolation."""

    class DialogCode:
        Rejected = 0
        Accepted = 1

    accepted = pyqtSignal()
    rejected = pyqtSignal()
    finished = pyqtSignal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._modal: Any = None
        self._result = 0

    def result(self) -> int:
        return self._result

    def open(self) -> None:
        self.exec()

    def exec(self) -> int:
        if not _KIVY_UI:
            return self.DialogCode.Accepted
        if self._modal is not None:
            return self._result
        mv = _KvModal(size_hint=(0.92, 0.84), auto_dismiss=True)
        root = _KvBox(orientation="vertical", padding=_dp(12), spacing=_dp(8))
        _paint_bg(root, (0.055, 0.075, 0.125, 1.0), radius_px=14)
        if self._kw is not None:
            if self._kw.parent is not None:
                self._kw.parent.remove_widget(self._kw)
            self._kw.size_hint_y = 1.0
            root.add_widget(self._kw)
        mv.add_widget(root)
        self._modal = mv
        _track_modal(mv)
        mv.bind(on_dismiss=lambda *_: self._cleanup_modal(mv))
        mv.open()
        return self._result

    def _cleanup_modal(self, mv: Any) -> None:
        self._modal = None
        _untrack_modal(mv)

    def accept(self) -> None:
        self._result = self.DialogCode.Accepted
        self.accepted.emit()
        self.finished.emit(self._result)
        self.close()

    def reject(self) -> None:
        self._result = self.DialogCode.Rejected
        self.rejected.emit()
        self.finished.emit(self._result)
        self.close()

    def close(self) -> bool:
        if self._modal is not None:
            try:
                self._modal.dismiss()
            except Exception:
                pass
        return True


class QMessageBox:
    class StandardButton:
        Ok = 0x400
        Yes = 0x4000
        No = 0x10000
        Cancel = 0x400000

    @staticmethod
    def _popup(title: str, text: str) -> int:
        if not _KIVY_UI:
            return QMessageBox.StandardButton.Yes
        mv = _KvModal(size_hint=(0.88, None), height=_dp(220))
        box = _KvBox(orientation="vertical", padding=_dp(14), spacing=_dp(10))
        _paint_bg(box, (0.06, 0.08, 0.14, 1.0), radius_px=14)
        box.add_widget(_KvLabel(text=_clean_text(title), bold=True, font_size="15sp", size_hint_y=None, height=_dp(30)))
        lbl = _KvLabel(text=_clean_text(text), font_size="13sp")
        lbl.bind(size=lambda i, s: setattr(i, "text_size", (max(60, s[0] - _dp(10)), None)))
        box.add_widget(lbl)
        btn = _KvButton(text="OK", size_hint_y=None, height=_dp(42), background_normal="", background_color=(0.06, 0.72, 0.50, 1.0), color=(0.02, 0.05, 0.08, 1.0))
        btn.bind(on_release=lambda *_: mv.dismiss())
        box.add_widget(btn)
        mv.add_widget(box)
        _track_modal(mv)
        mv.bind(on_dismiss=lambda *_: _untrack_modal(mv))
        mv.open()
        return QMessageBox.StandardButton.Yes

    @staticmethod
    def information(_p: Any, title: str, text: str) -> int:
        return QMessageBox._popup(title, text)

    @staticmethod
    def warning(_p: Any, title: str, text: str) -> int:
        return QMessageBox._popup(title, text)

    @staticmethod
    def critical(_p: Any, title: str, text: str) -> int:
        return QMessageBox._popup(title, text)

    @staticmethod
    def question(_p: Any, title: str, text: str, *_args: Any) -> int:
        return QMessageBox._popup(title, text)


class QFileDialog:
    @staticmethod
    def getOpenFileName(_p: Any = None, _cap: str = "", directory: str = "", _flt: str = "") -> Tuple[str, str]:
        return ("", "")

    @staticmethod
    def getSaveFileName(_p: Any = None, _cap: str = "", directory: str = "", _flt: str = "") -> Tuple[str, str]:
        return (directory or "", "")
'''

_WEBENGINE_PY = r'''# -*- coding: utf-8 -*-
"""Android native Chromium WebView & DEX Bridge implementation of QtWebEngine."""

from __future__ import annotations

import html
import os
import re
import ssl
import threading
import time
import urllib.parse
import urllib.request
from enum import IntEnum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from .core import QObject, QUrl, pyqtSignal
from .widgets import IS_ANDROID, QWidget, has_open_modals, register_webview_sync

try:
    from kivy.clock import Clock as _Clock
    from kivy.core.window import Window as _Window
    _HAS_KIVY = True
except Exception:
    _Clock = None
    _Window = None
    _HAS_KIVY = False

_JNI_WEB_OK = False
_WEB_BRIDGE_OK = False
if IS_ANDROID:
    try:
        from android.runnable import run_on_ui_thread
        from jnius import PythonJavaClass, autoclass, java_method

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        AndroidWebView = autoclass("android.webkit.WebView")
        AndroidWebSettings = autoclass("android.webkit.WebSettings")
        FrameLayout = autoclass("android.widget.FrameLayout")
        FrameLayoutParams = autoclass("android.widget.FrameLayout$LayoutParams")
        View = autoclass("android.view.View")
        AndroidColor = autoclass("android.graphics.Color")
        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")
        _JNI_WEB_OK = True

        for pkg_name in ("org.pureapk.webkit", "org.probrowser.mobile"):
            try:
                BridgeWebViewClient = autoclass(f"{pkg_name}.BridgeWebViewClient")
                BridgeWebChromeClient = autoclass(f"{pkg_name}.BridgeWebChromeClient")
                _WEB_CALLBACK_IFACE = f"{pkg_name.replace('.', '/')}/WebViewCallback"
                _WEB_BRIDGE_OK = True
                break
            except Exception:
                continue
    except Exception:
        _JNI_WEB_OK = False


_CONTAINER_LOCK = threading.Lock()
_SHARED_CONTAINER: Any = None


class QWebEngineSettings(QObject):
    class WebAttribute(IntEnum):
        JavascriptEnabled = 0
        LocalStorageEnabled = 1
        ScrollAnimatorEnabled = 2
        FullScreenSupportEnabled = 3
        PluginsEnabled = 4
        AllowRunningInsecureContent = 5

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._attrs: Dict[int, bool] = {
            int(self.WebAttribute.JavascriptEnabled): True,
            int(self.WebAttribute.LocalStorageEnabled): True,
        }

    def setAttribute(self, attr: Any, on: bool) -> None:
        self._attrs[int(attr)] = bool(on)

    def testAttribute(self, attr: Any) -> bool:
        return self._attrs.get(int(attr), False)


class QWebEngineUrlRequestInfo:
    def __init__(self, url: QUrl) -> None:
        self._url = url
        self._blocked = False

    def requestUrl(self) -> QUrl:
        return self._url

    def block(self, should_block: bool) -> None:
        self._blocked = bool(should_block)


class QWebEngineUrlRequestInterceptor(QObject):
    def interceptRequest(self, _info: QWebEngineUrlRequestInfo) -> None:
        pass


class QWebEngineDownloadRequest(QObject):
    class DownloadState(IntEnum):
        DownloadRequested = 0
        DownloadInProgress = 1
        DownloadCompleted = 2
        DownloadCancelled = 3
        DownloadInterrupted = 4

    receivedBytesChanged = pyqtSignal()
    totalBytesChanged = pyqtSignal()
    stateChanged = pyqtSignal(int)

    _counter = 1

    def __init__(self, url: str, suggested_name: str = "", user_agent: str = "") -> None:
        super().__init__()
        self._id = QWebEngineDownloadRequest._counter
        QWebEngineDownloadRequest._counter += 1
        self._url = QUrl(url)
        self._filename = suggested_name or os.path.basename(urllib.parse.urlparse(url).path) or "download.bin"
        self._dir = str(Path.home() / "Downloads")
        self._ua = user_agent
        self._received = 0
        self._total = 0
        self._state = self.DownloadState.DownloadRequested
        self._cancel = threading.Event()

    def id(self) -> int:
        return self._id

    def url(self) -> QUrl:
        return self._url

    def suggestedFileName(self) -> str:
        return self._filename

    def setDownloadDirectory(self, path: str) -> None:
        self._dir = str(path)

    def setDownloadFileName(self, name: str) -> None:
        self._filename = str(name)

    def receivedBytes(self) -> int:
        return self._received

    def totalBytes(self) -> int:
        return self._total

    def state(self) -> int:
        return int(self._state)

    def cancel(self) -> None:
        self._cancel.set()

    def accept(self) -> None:
        if self._state != self.DownloadState.DownloadRequested:
            return
        self._state = self.DownloadState.DownloadInProgress
        self.stateChanged.emit(int(self._state))

        def _worker() -> None:
            dest = Path(self._dir) / self._filename
            try:
                dest.parent.mkdir(parents=True, exist_ok=True)
                req = urllib.request.Request(self._url.toString(), headers={"User-Agent": self._ua or "PureAPK-QtBrowser/1.0"})
                try:
                    resp_ctx = urllib.request.urlopen(req, timeout=20)
                except ssl.SSLError:
                    resp_ctx = urllib.request.urlopen(req, timeout=20, context=ssl._create_unverified_context())
                with resp_ctx as resp:
                    clen = resp.headers.get("Content-Length")
                    if clen and clen.isdigit():
                        self._total = int(clen)
                        self.totalBytesChanged.emit()
                    tmp = dest.with_suffix(dest.suffix + ".part")
                    with open(tmp, "wb") as fh:
                        while not self._cancel.is_set():
                            chunk = resp.read(65536)
                            if not chunk:
                                break
                            fh.write(chunk)
                            self._received += len(chunk)
                            self.receivedBytesChanged.emit()
                    if self._cancel.is_set():
                        tmp.unlink(missing_ok=True)
                        self._state = self.DownloadState.DownloadCancelled
                    else:
                        if dest.exists():
                            dest.unlink()
                        tmp.replace(dest)
                        self._state = self.DownloadState.DownloadCompleted
            except Exception:
                self._state = self.DownloadState.DownloadInterrupted
            self.stateChanged.emit(int(self._state))

        threading.Thread(target=_worker, daemon=True).start()


class QWebEngineProfile(QObject):
    downloadRequested = pyqtSignal(object)

    def __init__(self, *args: Any, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._name = str(args[0]) if args and isinstance(args[0], str) else ""
        self._interceptor: Optional[QWebEngineUrlRequestInterceptor] = None
        self._ua = (
            "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
        )
        self._settings = QWebEngineSettings(self)

    def isOffTheRecord(self) -> bool:
        return not bool(self._name)

    def setUrlRequestInterceptor(self, interceptor: Optional[QWebEngineUrlRequestInterceptor]) -> None:
        self._interceptor = interceptor

    def urlRequestInterceptor(self) -> Optional[QWebEngineUrlRequestInterceptor]:
        return self._interceptor

    def setHttpUserAgent(self, ua: str) -> None:
        self._ua = str(ua)

    def httpUserAgent(self) -> str:
        return self._ua

    def setPersistentCookiesPolicy(self, _policy: Any) -> None:
        pass

    def settings(self) -> QWebEngineSettings:
        return self._settings


class QWebEngineHistory(QObject):
    def __init__(self, view: "QWebEngineView") -> None:
        super().__init__(view)
        self._view = view

    def canGoBack(self) -> bool:
        return self._view._can_back

    def canGoForward(self) -> bool:
        return self._view._can_fwd


class QWebEnginePage(QObject):
    loadStarted = pyqtSignal()
    loadProgress = pyqtSignal(int)
    loadFinished = pyqtSignal(bool)
    urlChanged = pyqtSignal(object)
    titleChanged = pyqtSignal(str)
    linkHovered = pyqtSignal(str)

    class FindFlag:
        FindBackward = 1

    def __init__(self, profile: Optional[QWebEngineProfile] = None, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._profile = profile or QWebEngineProfile(parent=self)
        self._settings = QWebEngineSettings(self)
        self._url = QUrl("about:blank")
        self._title = ""
        self._view: Optional["QWebEngineView"] = parent if isinstance(parent, QWebEngineView) else None
        self._pending_js: List[str] = []

    def profile(self) -> QWebEngineProfile:
        return self._profile

    def settings(self) -> QWebEngineSettings:
        return self._settings

    def url(self) -> QUrl:
        return self._url

    def title(self) -> str:
        return self._title

    def runJavaScript(self, script: str, _cb: Optional[Callable[[Any], None]] = None) -> None:
        if self._view is not None:
            self._view._eval_js(script)


if _JNI_WEB_OK:

    class _QtBridgeCallback(PythonJavaClass):
        __javainterfaces__ = [_WEB_CALLBACK_IFACE]
        __javacontext__ = "app"

        def __init__(self, view: "QWebEngineView") -> None:
            super().__init__()
            self._view = view

        @java_method("(Ljava/lang/String;)V")
        def onPageStarted(self, url: str) -> None:
            u = str(url or "")
            if _HAS_KIVY:
                _Clock.schedule_once(lambda _dt: self._view._on_started(u))

        @java_method("(Ljava/lang/String;)V")
        def onPageFinished(self, url: str) -> None:
            u = str(url or "")
            if _HAS_KIVY:
                _Clock.schedule_once(lambda _dt: self._view._on_finished(u, True))

        @java_method("(I)V")
        def onProgressChanged(self, progress: int) -> None:
            p = int(progress)
            if _HAS_KIVY:
                _Clock.schedule_once(lambda _dt: self._view._on_progress(p))

        @java_method("(Ljava/lang/String;)V")
        def onReceivedTitle(self, title: str) -> None:
            t = str(title or "")
            if _HAS_KIVY:
                _Clock.schedule_once(lambda _dt: self._view._on_title(t))

        @java_method("(Ljava/lang/String;)Z")
        def shouldOverrideUrlLoading(self, url: str) -> bool:
            u = str(url or "")
            low = u.lower()
            if low.startswith(("tel:", "mailto:", "sms:", "intent:", "tg:", "market:")):
                try:
                    act = PythonActivity.mActivity
                    if act:
                        intent = Intent(Intent.ACTION_VIEW, Uri.parse(u))
                        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                        act.startActivity(intent)
                        return True
                except Exception:
                    return False
            return False

        @java_method("(Ljava/lang/String;)Z")
        def shouldBlockUrl(self, url: str) -> bool:
            try:
                prof = self._view.page().profile()
                inter = prof.urlRequestInterceptor() if prof else None
                if inter is None:
                    return False
                info = QWebEngineUrlRequestInfo(QUrl(str(url or "")))
                inter.interceptRequest(info)
                return bool(info._blocked)
            except Exception:
                return False

        @java_method("(ILjava/lang/String;Ljava/lang/String;)V")
        def onReceivedError(self, code: int, desc: str, furl: str) -> None:
            if _HAS_KIVY:
                _Clock.schedule_once(lambda _dt: self._view._on_error(int(code), str(desc or ""), str(furl or "")))

    class _QtDownloadListener(PythonJavaClass):
        __javainterfaces__ = ["android/webkit/DownloadListener"]
        __javacontext__ = "app"

        def __init__(self, view: "QWebEngineView") -> None:
            super().__init__()
            self._view = view

        @java_method("(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;J)V")
        def onDownloadStart(self, url: str, ua: str, cd: str, mt: str, _clen: int) -> None:
            name = os.path.basename(urllib.parse.urlparse(str(url or "")).path) or "download.bin"
            m = re.search(r'filename="?([^";\r\n]+)"?', str(cd or ""))
            if m:
                name = m.group(1).strip()
            dl_req = QWebEngineDownloadRequest(str(url or ""), suggested_name=name, user_agent=str(ua or ""))
            if _HAS_KIVY:
                _Clock.schedule_once(lambda _dt: self._view.page().profile().downloadRequested.emit(dl_req))


class QWebEngineView(QWidget):
    """Hardware-accelerated QtWebEngine viewport mapped to Android android.webkit.WebView."""

    loadStarted = pyqtSignal()
    loadProgress = pyqtSignal(int)
    loadFinished = pyqtSignal(bool)
    urlChanged = pyqtSignal(object)
    titleChanged = pyqtSignal(str)

    _instances: List["QWebEngineView"] = []

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._page = QWebEnginePage(parent=self)
        self._history = QWebEngineHistory(self)
        self._android_wv: Any = None
        self._jni_refs: List[Any] = []
        self._can_back = False
        self._can_fwd = False
        self._last_bounds: Tuple[int, int, int, int, bool] = (0, 0, 0, 0, False)
        self._pending_url: Optional[str] = None
        self._pending_html: Optional[Tuple[str, str]] = None

        QWebEngineView._instances.append(self)
        self._wire_page_signals()
        register_webview_sync(self._sync_android_bounds)
        if _HAS_KIVY and self._kw is not None:
            self._kw.bind(pos=lambda *_: self._sync_android_bounds(), size=lambda *_: self._sync_android_bounds())

    def _wire_page_signals(self) -> None:
        self._page.loadStarted.connect(self.loadStarted.emit)
        self._page.loadProgress.connect(self.loadProgress.emit)
        self._page.loadFinished.connect(self.loadFinished.emit)
        self._page.urlChanged.connect(self.urlChanged.emit)
        self._page.titleChanged.connect(self.titleChanged.emit)

    def page(self) -> QWebEnginePage:
        return self._page

    def setPage(self, page: QWebEnginePage) -> None:
        self._page = page
        page._view = self
        self._wire_page_signals()
        if _JNI_WEB_OK and self._android_wv is not None:
            ua = page.profile().httpUserAgent()

            @run_on_ui_thread
            def _apply_ua():
                try:
                    self._android_wv.getSettings().setUserAgentString(ua)
                except Exception:
                    pass

            _apply_ua()

    def settings(self) -> QWebEngineSettings:
        return self._page.settings()

    def history(self) -> QWebEngineHistory:
        return self._history

    def url(self) -> QUrl:
        return self._page.url()

    def title(self) -> str:
        return self._page.title()

    def load(self, target: Any) -> None:
        u = target.toString() if isinstance(target, QUrl) else str(target or "")
        if not u:
            return
        self._page._url = QUrl(u)
        if _JNI_WEB_OK:
            self._pending_url = u
            self._ensure_webview()
            self._load_on_android(u)
        else:
            self._page.loadStarted.emit()
            self._page.loadProgress.emit(100)
            self._page.urlChanged.emit(self._page._url)
            self._page.loadFinished.emit(True)

    def setUrl(self, url: Any) -> None:
        self.load(url)

    def setHtml(self, raw_html: str, base_url: Any = None) -> None:
        b = base_url.toString() if isinstance(base_url, QUrl) else str(base_url or "about:blank")
        if _JNI_WEB_OK:
            self._pending_html = (str(raw_html), b)
            self._ensure_webview()
            if self._android_wv is not None:
                @run_on_ui_thread
                def _load_h():
                    self._android_wv.loadDataWithBaseURL(b, str(raw_html), "text/html", "utf-8", b)

                _load_h()

    def reload(self) -> None:
        if _JNI_WEB_OK and self._android_wv is not None:
            @run_on_ui_thread
            def _r():
                self._android_wv.reload()

            _r()

    def stop(self) -> None:
        if _JNI_WEB_OK and self._android_wv is not None:
            @run_on_ui_thread
            def _s():
                self._android_wv.stopLoading()

            _s()

    def back(self) -> None:
        if _JNI_WEB_OK and self._android_wv is not None:
            @run_on_ui_thread
            def _b():
                if self._android_wv.canGoBack():
                    self._android_wv.goBack()

            _b()

    def forward(self) -> None:
        if _JNI_WEB_OK and self._android_wv is not None:
            @run_on_ui_thread
            def _f():
                if self._android_wv.canGoForward():
                    self._android_wv.goForward()

            _f()

    def findText(self, sub: str, flags: Any = 0) -> None:
        if _JNI_WEB_OK and self._android_wv is not None:
            q = str(sub or "")

            @run_on_ui_thread
            def _find():
                if not q:
                    self._android_wv.clearMatches()
                else:
                    self._android_wv.findAllAsync(q)

            _find()

    def grab(self):
        from .gui import QPixmap
        return QPixmap(320, 480)

    def _eval_js(self, js: str) -> None:
        if not _JNI_WEB_OK or self._android_wv is None:
            self._page._pending_js.append(js)
            return

        @run_on_ui_thread
        def _run():
            try:
                self._android_wv.evaluateJavascript(str(js), None)
            except Exception:
                pass

        _run()

    def _ensure_webview(self) -> None:
        global _SHARED_CONTAINER
        if not _JNI_WEB_OK or self._android_wv is not None:
            return
        act = getattr(PythonActivity, "mActivity", None)
        if not act:
            return
        ua = self._page.profile().httpUserAgent()
        js_on = self._page.settings().testAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled)

        @run_on_ui_thread
        def _create():
            global _SHARED_CONTAINER
            try:
                with _CONTAINER_LOCK:
                    if _SHARED_CONTAINER is None:
                        _SHARED_CONTAINER = FrameLayout(act)
                        lp = FrameLayoutParams(FrameLayoutParams.MATCH_PARENT, FrameLayoutParams.MATCH_PARENT)
                        act.addContentView(_SHARED_CONTAINER, lp)
                wv = AndroidWebView(act)
                st = wv.getSettings()
                st.setJavaScriptEnabled(bool(js_on))
                st.setDomStorageEnabled(not self._page.profile().isOffTheRecord())
                st.setDatabaseEnabled(not self._page.profile().isOffTheRecord())
                st.setBuiltInZoomControls(True)
                st.setDisplayZoomControls(False)
                st.setUseWideViewPort(True)
                st.setLoadWithOverviewMode(True)
                st.setMediaPlaybackRequiresUserGesture(False)
                for _setter in (
                    lambda: st.setAllowContentAccess(True),
                    lambda: st.setLoadsImagesAutomatically(True),
                    lambda: st.setMixedContentMode(2),
                    lambda: st.setSafeBrowsingEnabled(True),
                ):
                    try:
                        _setter()
                    except Exception:
                        pass
                st.setUserAgentString(ua)
                wv.setBackgroundColor(AndroidColor.WHITE)

                if _WEB_BRIDGE_OK:
                    cb = _QtBridgeCallback(self)
                    cl = BridgeWebViewClient(cb)
                    cc = BridgeWebChromeClient(cb)
                    self._jni_refs.extend([cb, cl, cc])
                    wv.setWebViewClient(cl)
                    wv.setWebChromeClient(cc)
                else:
                    wv.setWebViewClient(autoclass("android.webkit.WebViewClient")())
                    wv.setWebChromeClient(autoclass("android.webkit.WebChromeClient")())

                dl = _QtDownloadListener(self)
                self._jni_refs.append(dl)
                wv.setDownloadListener(dl)

                wv_lp = FrameLayoutParams(1, 1)
                _SHARED_CONTAINER.addView(wv, wv_lp)
                wv.setVisibility(View.GONE)
                self._android_wv = wv
                if _HAS_KIVY:
                    _Clock.schedule_once(lambda _dt: self._sync_android_bounds(), 0)
                if self._pending_html:
                    h, b = self._pending_html
                    self._pending_html = None
                    wv.loadDataWithBaseURL(b, h, "text/html", "utf-8", b)
                elif self._pending_url:
                    u = self._pending_url
                    self._pending_url = None
                    wv.loadUrl(u)
            except Exception as exc:
                print(f"[pureapk-qt] Native WebView creation error: {exc}", flush=True)

        _create()

    def _load_on_android(self, url: str) -> None:
        if not _JNI_WEB_OK or self._android_wv is None:
            return

        @run_on_ui_thread
        def _go():
            try:
                self._android_wv.loadUrl(url)
            except Exception:
                pass

        _go()

    def _is_effectively_visible(self) -> bool:
        if not (self._visible and not has_open_modals() and _HAS_KIVY and self._kw is not None):
            return False
        if self._kw.get_root_window() is None or self._kw.width <= 8 or self._kw.height <= 8:
            return False
        # Verify every Qt parent widget is visible (guard cycles)
        seen_qp: set[int] = set()
        qp = self.parent()
        while qp is not None and id(qp) not in seen_qp:
            seen_qp.add(id(qp))
            if hasattr(qp, "isVisible") and not qp.isVisible():
                return False
            qp = qp.parent() if hasattr(qp, "parent") else None
        # Verify every Kivy ancestor is unhidden; stop at Window (in Kivy Window.parent is Window!)
        seen_kw: set[int] = set()
        cur = self._kw
        while cur is not None and id(cur) not in seen_kw:
            seen_kw.add(id(cur))
            if cur is _Window:
                break
            if float(getattr(cur, "opacity", 1.0)) <= 0.01:
                return False
            if getattr(cur, "width", 10) <= 2 or getattr(cur, "height", 10) <= 2:
                return False
            par = getattr(cur, "parent", None)
            if par is cur or par is _Window:
                break
            if par is not None and hasattr(par, "current_screen") and par.current_screen is not cur:
                return False
            cur = par
        return True

    def _sync_android_bounds(self) -> None:
        if not _JNI_WEB_OK or self._android_wv is None or not _HAS_KIVY or self._kw is None:
            return
        vis = self._is_effectively_visible()
        if vis:
            gx, gy = self._kw.to_window(*self._kw.pos)
            w = max(1, int(round(self._kw.width)))
            h = max(1, int(round(self._kw.height)))
            left = max(0, int(round(gx)))
            top = max(0, int(round(_Window.height - (gy + self._kw.height))))
        else:
            left = top = 0
            w = h = 1

        state = (left, top, w, h, vis)
        if state == self._last_bounds:
            return
        self._last_bounds = state

        @run_on_ui_thread
        def _apply():
            try:
                if not vis:
                    self._android_wv.setVisibility(View.GONE)
                    return
                nlp = FrameLayoutParams(w, h)
                try:
                    nlp.gravity = 0x33  # Gravity.TOP (0x30) | Gravity.LEFT (0x03)
                except Exception:
                    pass
                nlp.setMargins(left, top, 0, 0)
                self._android_wv.setLayoutParams(nlp)
                self._android_wv.setVisibility(View.VISIBLE)
            except Exception:
                pass

        _apply()

    def _on_started(self, url: str) -> None:
        self._refresh_nav_flags()
        self._page._url = QUrl(url)
        self._page.urlChanged.emit(self._page._url)
        self._page.loadStarted.emit()

    def _on_progress(self, pct: int) -> None:
        self._page.loadProgress.emit(pct)

    def _on_title(self, title: str) -> None:
        self._page._title = title
        self._page.titleChanged.emit(title)

    def _on_finished(self, url: str, ok: bool) -> None:
        self._refresh_nav_flags()
        if url:
            self._page._url = QUrl(url)
            self._page.urlChanged.emit(self._page._url)
        if self._page._pending_js:
            for js in self._page._pending_js:
                self._eval_js(js)
            self._page._pending_js.clear()
        self._page.loadFinished.emit(ok)

    def _refresh_nav_flags(self) -> None:
        if not _JNI_WEB_OK or self._android_wv is None:
            return

        @run_on_ui_thread
        def _chk():
            try:
                self._can_back = bool(self._android_wv.canGoBack())
                self._can_fwd = bool(self._android_wv.canGoForward())
            except Exception:
                pass

        _chk()

    def _on_error(self, code: int, desc: str, furl: str) -> None:
        self._page.loadFinished.emit(False)
        cur = self._page._url.toString().rstrip("/")
        tgt = str(furl or "").rstrip("/")
        if self._android_wv is not None and (not tgt or tgt == cur):
            err_html = (
                "<html><body style='background:#0b0f19;color:#e5edf7;font-family:sans-serif;padding:24px'>"
                f"<h3>Ошибка загрузки ({code})</h3><p>{html.escape(desc)}</p><p>{html.escape(furl)}</p>"
                "</body></html>"
            )
            self.setHtml(err_html, furl)
'''


def _pkg_wrapper(reexports: Dict[str, str], version: str = "6.7.0-pureapk") -> Dict[str, str]:
    files = {"__init__.py": f'__version__ = "{version}"\n'}
    for submod, src_mod in reexports.items():
        files[f"{submod}.py"] = f"from {src_mod} import *\n"
    return files


def ensure_qt_shim(applibs_dir: str | Path) -> bool:
    """Seeds pure-Python PyQt6 / PySide6 / PyQt5 / PySide2 browser compatibility packages."""
    base = Path(applibs_dir)
    core_dir = base / "_pureapk_qt"
    core_dir.mkdir(parents=True, exist_ok=True)

    core_map = {
        "__init__.py": '"""Shared Qt-on-Kivy/Android WebView compatibility backend."""\n',
        "core.py": _CORE_PY,
        "gui.py": _GUI_PY,
        "widgets.py": _WIDGETS_PY,
        "webengine.py": _WEBENGINE_PY,
    }
    for fname, code in core_map.items():
        (core_dir / fname).write_text(code, encoding="utf-8")

    reexports = {
        "QtCore": "_pureapk_qt.core",
        "QtGui": "_pureapk_qt.gui",
        "QtWidgets": "_pureapk_qt.widgets",
        "QtWebEngineCore": "_pureapk_qt.webengine",
        "QtWebEngineWidgets": "_pureapk_qt.webengine",
    }

    for pkg_name in ("PyQt6", "PySide6", "PyQt5", "PySide2"):
        pdir = base / pkg_name
        pdir.mkdir(parents=True, exist_ok=True)
        for fn, content in _pkg_wrapper(reexports).items():
            (pdir / fn).write_text(content, encoding="utf-8")
        (pdir / "QtNetwork.py").write_text(
            "class QNetworkProxy:\n"
            "    class ProxyType:\n"
            "        HttpProxy = 3\n"
            "        Socks5Proxy = 1\n"
            "    @staticmethod\n"
            "    def setApplicationProxy(_p): pass\n",
            encoding="utf-8",
        )
    return True
