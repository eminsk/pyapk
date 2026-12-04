"""First-class support and templates for Kivy, Pygame, and Python-for-Android frameworks.



Provides framework detection, manifest generators, and project scaffolding.

"""



from __future__ import annotations



import os

from pathlib import Path

from typing import Any, Dict, List, Optional, Sequence, Tuple, Union



FRAMEWORK_SIGNATURES: Dict[str, Tuple[str, ...]] = {

    "kivy": (

        "libkivy.so",

        "org.kivy.android.PythonActivity",

        "org/kivy/android",

        ".kv",

    ),

    "pygame": (

        "libpygame.so",

        "org.renpy.android.PythonSDLActivity",

        "org.renpy.android",

        "pygame",

    ),

    "flet": (

        "libflet.so",

        "io.flet",

        "flet",

    ),

    "beeware": (

        "org.beeware",

        "toga",

        "rubicon",

    ),

    "renpy": (

        "librenpy.so",

        ".rpy",

        ".rpyc",

        "renpy",

    ),

    "webview": (

        "android.webkit.WebView",

        "assets/index.html",

    ),

    "pyside": (

        "org.qtproject.qt.android.bindings.QtActivity",

        "libplugins_platforms_qtforandroid.so",

        "libQt6Core.so",

        "libQt5Core.so",

        "pyside6",

        "pyqt6",

    ),

    "flutter": ("libflutter.so", "io.flutter.app.FlutterActivity"),

    "react-native": ("libreactnativejni.so", "com.facebook.react"),

    "unity": ("libunity.so", "com.unity3d.player"),

    "godot": ("libgodot_android.so", "org.godotengine.godot"),

}





class FrameworkDetector:

    """Detects mobile game/app frameworks inside APK archives."""



    __slots__ = ()



    @staticmethod

    def detect(filenames: Sequence[str], activities: Sequence[str]) -> str:

        files_lower = tuple(map(str.lower, filenames))

        acts_lower = tuple(map(str.lower, activities))



        def has_marker(marker: str) -> bool:

            m = marker.lower()

            return any(m in f for f in files_lower) or any(m in a for a in acts_lower)



        for fw, markers in FRAMEWORK_SIGNATURES.items():

            if any(map(has_marker, markers)):

                return fw



        # Check generic python

        if any("libpython" in f for f in files_lower):

            return "python"



        return "native"





def patch_arsc_private_version(arsc: bytes, new_version: str) -> bytes:

    """Replace the 40-char SHA1 ``private_version`` value inside a p4a resources.arsc.

    p4a stores ``private_version`` as a 40-hex-digit string in the UTF-8 global
    string pool (encoded as ``0x28 0x28 <40 bytes> 0x00``). The replacement has the
    same length, so the pool layout and all offsets stay intact. Returns the input
    unchanged when no unique candidate is found.

    """

    import re

    if len(new_version) != 40 or not re.fullmatch(r"[0-9a-f]{40}", new_version):

        raise ValueError("new_version must be a 40-char lowercase hex string")

    matches = list(re.finditer(rb"\x28\x28([0-9a-f]{40})\x00", arsc))

    if len(matches) != 1:

        return arsc

    start, end = matches[0].span(1)

    return arsc[:start] + new_version.encode("ascii") + arsc[end:]



def _detect_runtime_python_version(
    src: Path,
    runtime_apk: Optional[Union[str, Path]] = None,
) -> Optional[str]:
    """Detect targeted Python runtime version (e.g. '3.8', '3.9', '3.10', '3.11', '3.12') from native libraries."""
    import re
    import zipfile

    for abi in ("arm64-v8a", "armeabi-v7a", "x86_64", "x86"):
        abi_dir = src / "lib" / abi
        if abi_dir.is_dir():
            for f in abi_dir.iterdir():
                m = re.match(r"libpython(3\.\d+)\.so", f.name)
                if m:
                    return m.group(1)

    if runtime_apk:
        rt_path = Path(runtime_apk)
        if rt_path.is_dir():
            return _detect_runtime_python_version(rt_path, None)
        if rt_path.is_file():
            try:
                with zipfile.ZipFile(rt_path, "r") as zf:
                    for name in zf.namelist():
                        m = re.search(r"lib/[^/]+/libpython(3\.\d+)\.so$", name)
                        if m:
                            return m.group(1)
            except Exception:
                pass
    return None


import functools

@functools.lru_cache(maxsize=16)
def _find_python(target_version: str = "3.10") -> Optional[str]:
    """Locate Python executable on host for a specific target version to compile compatible bytecode."""
    import shutil
    uv_bin = shutil.which("uv")
    if uv_bin:
        try:
            import subprocess
            res = subprocess.run([uv_bin, "python", "find", target_version], capture_output=True, text=True, timeout=5)
            if res.returncode == 0:
                lines = [line.strip() for line in res.stdout.strip().splitlines() if line.strip() and not line.strip().startswith("warning:")]
                if lines and os.path.exists(lines[-1]):
                    return lines[-1]
            # Try auto-installing target python version via uv if missing
            res_inst = subprocess.run([uv_bin, "python", "install", target_version], capture_output=True, text=True, timeout=60)
            if res_inst.returncode == 0:
                res = subprocess.run([uv_bin, "python", "find", target_version], capture_output=True, text=True, timeout=5)
                if res.returncode == 0:
                    lines = [line.strip() for line in res.stdout.strip().splitlines() if line.strip() and not line.strip().startswith("warning:")]
                    if lines and os.path.exists(lines[-1]):
                        return lines[-1]
        except Exception:
            pass
    p = shutil.which(f"python{target_version}")
    if p:
        return p
    # Check Windows uv directory
    win_uv = Path.home() / "AppData" / "Roaming" / "uv" / "python"
    if win_uv.is_dir():
        for cand in win_uv.glob(f"*cpython-{target_version}*"):
            exe = cand / "python.exe"
            if exe.exists():
                return str(exe)
    # Check Posix uv directory
    posix_uv = Path.home() / ".local" / "share" / "uv" / "python"
    if posix_uv.is_dir():
        for cand in posix_uv.glob(f"*cpython-{target_version}*"):
            exe = cand / "bin" / "python3"
            if exe.exists():
                return str(exe)
    return None


def _compile_py_bytecode(
    full_path: Optional[Path],
    filename: str,
    target_version: Optional[str] = None,
    source_bytes: Optional[bytes] = None,
) -> Optional[bytes]:
    """Compile Python source to timestamp-based .pyc bytecode compatible with target runtime version."""
    import sys
    import tempfile

    raw_bytes = source_bytes if source_bytes is not None else Path(full_path).read_bytes()
    host_ver = f"{sys.version_info[0]}.{sys.version_info[1]}"
    if target_version is not None and target_version != host_ver:
        py_bin = _find_python(target_version)
        if py_bin:
            tmp_src = None
            try:
                import subprocess

                src_path = full_path
                if source_bytes is not None or src_path is None:
                    with tempfile.NamedTemporaryFile(suffix=".py", delete=False) as tf_s:
                        tf_s.write(raw_bytes)
                        tmp_src = tf_s.name
                    src_path = Path(tmp_src)

                with tempfile.NamedTemporaryFile(suffix=".pyc", delete=False) as tmp:
                    tmp_path = tmp.name
                res = subprocess.run(
                    [
                        py_bin,
                        "-c",
                        (
                            "import py_compile, sys; "
                            "py_compile.compile(sys.argv[1], cfile=sys.argv[2], dfile=sys.argv[3], doraise=True)"
                        ),
                        str(src_path),
                        tmp_path,
                        filename,
                    ],
                    capture_output=True,
                    timeout=10,
                )
                if res.returncode == 0 and os.path.exists(tmp_path):
                    with open(tmp_path, "rb") as f:
                        data = f.read()
                    os.unlink(tmp_path)
                    return data
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)
            except Exception:
                pass
            finally:
                if tmp_src and os.path.exists(tmp_src):
                    try:
                        os.unlink(tmp_src)
                    except Exception:
                        pass
        # CRITICAL: If target version differs from host but matching compiler was not found or failed,
        # DO NOT fallback to host compilation. Host compilation produces bytecode with the wrong magic number,
        # crashing Android runtime with "Bad magic number in .pyc file".
        # Returning None ensures the raw .py file is used instead, which Python compiles on device cleanly.
        return None

    try:
        import importlib._bootstrap_external
        code_obj = compile(raw_bytes, filename, "exec")
        return importlib._bootstrap_external._code_to_timestamp_pyc(code_obj)
    except Exception:
        return None


_EXCEPTIONGROUP_CLASS_DEFS = '''class BaseExceptionGroup(BaseException):
    def __new__(cls, message, exceptions):
        excs = tuple(exceptions)
        if not excs:
            raise ValueError("second argument (exceptions) must be a non-empty sequence")
        self = super().__new__(cls, message, excs)
        self._message = message
        self._exceptions = excs
        return self

    @property
    def message(self):
        return self._message

    @property
    def exceptions(self):
        return self._exceptions

    def derive(self, excs):
        return type(self)(self._message, excs)

    def subgroup(self, condition):
        matched = []
        for exc in self._exceptions:
            if isinstance(exc, BaseExceptionGroup):
                sub = exc.subgroup(condition)
                if sub is not None:
                    matched.append(sub)
            elif isinstance(condition, type) and isinstance(exc, condition):
                matched.append(exc)
            elif isinstance(condition, tuple) and isinstance(exc, condition):
                matched.append(exc)
            elif callable(condition) and not isinstance(condition, type) and condition(exc):
                matched.append(exc)
        return self.derive(matched) if matched else None

    def split(self, condition):
        matched, rest = [], []
        for exc in self._exceptions:
            if isinstance(exc, BaseExceptionGroup):
                m, r = exc.split(condition)
                if m is not None:
                    matched.append(m)
                if r is not None:
                    rest.append(r)
            else:
                hit = (
                    isinstance(exc, condition)
                    if isinstance(condition, (type, tuple))
                    else bool(condition(exc))
                )
                (matched if hit else rest).append(exc)
        return (
            self.derive(matched) if matched else None,
            self.derive(rest) if rest else None,
        )

    def __str__(self):
        return f"{self._message} ({len(self._exceptions)} sub-exceptions)"


class ExceptionGroup(BaseExceptionGroup, Exception):
    pass
'''

_EXCEPTIONGROUP_MODULE_CODE = (
    '"""Pure-Python Python <3.11 exceptiongroup backport bundled by pureapk."""\n'
    '__all__ = ("BaseExceptionGroup", "ExceptionGroup")\n\n'
    + _EXCEPTIONGROUP_CLASS_DEFS
)


def _make_exceptiongroup_shim_code() -> str:
    import textwrap
    indented = textwrap.indent(_EXCEPTIONGROUP_CLASS_DEFS, "    ")
    return (
        '# Python <3.11 ExceptionGroup / BaseExceptionGroup backport (needed by asyncgui/KivyMD 2/anyio on py310 runtime)\n'
        'def _pureapk_install_exceptiongroup_shim():\n'
        '    import sys as _sys\n'
        '    if _sys.version_info >= (3, 11) or "exceptiongroup" in _sys.modules:\n'
        '        return\n'
        '    try:\n'
        '        import importlib.util as _iu\n'
        '        if _iu.find_spec("exceptiongroup") is not None:\n'
        '            return\n'
        '    except Exception:\n'
        '        pass\n'
        '    import builtins as _bi\n'
        '    import types as _tp\n\n'
        + indented
        + '\n    mod = _tp.ModuleType("exceptiongroup")\n'
        '    mod.BaseExceptionGroup = BaseExceptionGroup\n'
        '    mod.ExceptionGroup = ExceptionGroup\n'
        '    _sys.modules["exceptiongroup"] = mod\n'
        '    if not hasattr(_bi, "BaseExceptionGroup"):\n'
        '        _bi.BaseExceptionGroup = BaseExceptionGroup\n'
        '    if not hasattr(_bi, "ExceptionGroup"):\n'
        '        _bi.ExceptionGroup = ExceptionGroup\n\n\n'
        '_pureapk_install_exceptiongroup_shim()\n'
    )


_EXCEPTIONGROUP_SHIM_CODE = _make_exceptiongroup_shim_code()


def _inject_sitecustomize_into_main(main_bytes: bytes) -> bytes:
    """Ensures packaged main.py imports sitecustomize (p4a libmain.so starts before chdir)."""
    import ast
    text = main_bytes.decode("utf-8-sig", errors="replace")
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return main_bytes

    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(alias.name == "sitecustomize" for alias in node.names):
            return main_bytes
        if isinstance(node, ast.ImportFrom) and node.module == "sitecustomize":
            return main_bytes

    insert_after_line = 0
    for idx, stmt in enumerate(tree.body):
        is_docstring = (
            idx == 0
            and isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str)
        )
        is_future = isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__"
        if is_docstring or is_future:
            insert_after_line = getattr(stmt, "end_lineno", stmt.lineno)
        else:
            break

    snippet = (
        "import os as _po, sys as _ps\n"
        "_pd = _po.path.dirname(_po.path.abspath(__file__))\n"
        "if _pd not in _ps.path: _ps.path.insert(0, _pd)\n"
        "try: import sitecustomize as _psc\n"
        "except Exception: pass\n"
    )
    lines = text.splitlines(keepends=True)
    # Keep encoding cookie lines at top when there is no docstring/__future__
    if insert_after_line == 0:
        for i in range(min(2, len(lines))):
            if lines[i].lstrip().startswith("#"):
                insert_after_line = i + 1
            else:
                break
    new_lines = lines[:insert_after_line] + [snippet] + lines[insert_after_line:]
    return "".join(new_lines).encode("utf-8")

_SDL_ORIENTATION_HINTS: Dict[str, Tuple[str, str]] = {
    "portrait": ("Portrait", "Portrait"),
    "reverse_portrait": ("PortraitUpsideDown", "PortraitUpsideDown"),
    "sensor_portrait": ("Portrait", "Portrait PortraitUpsideDown"),
    "user_portrait": ("Portrait", "Portrait PortraitUpsideDown"),
    "landscape": ("LandscapeLeft", "LandscapeLeft LandscapeRight"),
    "reverse_landscape": ("LandscapeRight", "LandscapeRight"),
    "sensor_landscape": ("LandscapeLeft", "LandscapeLeft LandscapeRight"),
    "user_landscape": ("LandscapeLeft", "LandscapeLeft LandscapeRight"),
}


def _make_orientation_env_code(orientation: Optional[str]) -> str:
    """Builds early SDL2/Kivy orientation env defaults so AndroidManifest lock isn't overridden to FULL_SENSOR."""
    key = (orientation or "").strip().lower()
    pair = _SDL_ORIENTATION_HINTS.get(key)
    if not pair:
        return ""
    kivy_val, sdl_val = pair
    return (
        "import os as _os_orient\n"
        f'_os_orient.environ.setdefault("KIVY_ORIENTATION", {kivy_val!r})\n'
        f'_os_orient.environ.setdefault("SDL_HINT_ORIENTATION", {sdl_val!r})'
    )


_KIVY_COMPAT_SHIM_CODE = '''# Kivy runtime compatibility helpers (Python 3.10 shims, SSL CA roots, DisplayMetrics & graphics aliases)
def _pureapk_patch_kivy_compat():
    import os as _os
    import re as _re
    if not hasattr(_re, "NOFLAG"):
        _re.NOFLAG = 0
    if not (_os.environ.get("ANDROID_PRIVATE") or _os.environ.get("ANDROID_ARGUMENT")):
        return
    if "SSL_CERT_FILE" not in _os.environ or "REQUESTS_CA_BUNDLE" not in _os.environ:
        try:
            import certifi as _certifi
            _ca_path = _certifi.where()
            if _ca_path and _os.path.isfile(_ca_path):
                _os.environ.setdefault("SSL_CERT_FILE", _ca_path)
                _os.environ.setdefault("REQUESTS_CA_BUNDLE", _ca_path)
        except Exception:
            pass
    # Avoid negative/zero Hardware.metrics.scaledDensity bugs on Android 10+ by reading DisplayMetrics early
    if "KIVY_DPI" not in _os.environ or "KIVY_METRICS_DENSITY" not in _os.environ:
        _dpi_val, _dens_val = 320.0, 2.0
        try:
            from jnius import autoclass as _autoclass
            _dm = _autoclass("android.content.res.Resources").getSystem().getDisplayMetrics()
            _raw_dpi = float(_dm.densityDpi)
            _raw_dens = float(_dm.density)
            if 120.0 <= _raw_dpi <= 640.0:
                _dpi_val = _raw_dpi
            if 0.75 <= _raw_dens <= 4.5:
                _dens_val = _raw_dens
        except Exception:
            pass
        _os.environ.setdefault("KIVY_DPI", str(_dpi_val))
        _os.environ.setdefault("KIVY_METRICS_DENSITY", str(_dens_val))
        _os.environ.setdefault("KIVY_METRICS_FONTSCALE", "1.0")
    try:
        import kivy as _kivy
        _orig_req = getattr(_kivy, "require", None)
        def _safe_require(version):
            try:
                if _orig_req:
                    return _orig_req(version)
            except Exception:
                return True
        _kivy.require = _safe_require
    except Exception:
        pass
    try:
        import kivy.graphics as _kg
        import kivy.graphics.vertex_instructions as _vi
        from kivy.factory import Factory as _Factory
        from kivy.graphics import Ellipse as _El, Line as _Ln, Quad as _Qd, Rectangle as _Rc, RoundedRectangle as _Rr
        for _name, _cls in (
            ("SmoothRoundedRectangle", _Rr),
            ("SmoothLine", _Ln),
            ("SmoothRectangle", _Rc),
            ("SmoothQuad", _Qd),
            ("SmoothEllipse", _El),
        ):
            if not hasattr(_kg, _name):
                setattr(_kg, _name, _cls)
            if not hasattr(_vi, _name):
                setattr(_vi, _name, _cls)
            try:
                _Factory.register(_name, cls=_cls)
            except Exception:
                pass
    except Exception:
        pass


_pureapk_patch_kivy_compat()
'''


_PYJNIUS_PATCH_CODE = '''# PyJNIus Cython 3 compatibility patch (_JavaClass__cls_storage & app JavaContext)
def _pureapk_patch_pyjnius():
    try:
        import jnius
        import jnius.jnius as _jj
    except Exception:
        return

    try:
        orig_resolve = getattr(_jj.MetaJavaClass, "resolve_class", None)
        if orig_resolve and not getattr(orig_resolve, "_pureapk_patched", False):
            @classmethod
            def _patched_resolve(meta, classDict):
                orig_resolve(classDict)
                if "__cls_storage" in classDict:
                    st = classDict["__cls_storage"]
                    classDict["_JavaClass__cls_storage"] = st
                    classDict["_Class__cls_storage"] = st
            _patched_resolve.__func__._pureapk_patched = True  # type: ignore[attr-defined]
            _jj.MetaJavaClass.resolve_class = _patched_resolve
    except Exception:
        pass

    try:
        orig_new = getattr(_jj.MetaJavaClass, "__new__", None)
        if orig_new and not getattr(orig_new, "_pureapk_patched", False):
            def _patched_new(meta, classname, bases, classDict, classparams=(True, True)):
                if "__cls_storage" in classDict:
                    st = classDict["__cls_storage"]
                    classDict["_JavaClass__cls_storage"] = st
                    classDict["_Class__cls_storage"] = st
                    classDict[f"_{classname}__cls_storage"] = st
                tp = orig_new(meta, classname, bases, classDict, classparams)
                storage = getattr(tp, "__cls_storage", None)
                if storage is not None:
                    for attr in ("_JavaClass__cls_storage", "_Class__cls_storage", f"_{classname}__cls_storage"):
                        try:
                            setattr(tp, attr, storage)
                        except Exception:
                            pass
                return tp
            _patched_new._pureapk_patched = True  # type: ignore[attr-defined]
            _jj.MetaJavaClass.__new__ = _patched_new
    except Exception:
        pass

    # Cython cdef JavaClass may forbid attribute mutation (TypeError); keep isolated so reflect patch always runs
    try:
        if hasattr(_jj, "JavaClass"):
            orig_getattr = getattr(_jj.JavaClass, "__getattr__", None)
            if not getattr(orig_getattr, "_pureapk_patched", False):
                def _safe_getattr(self, name):
                    if "cls_storage" in name:
                        for k in ("_JavaClass__cls_storage", "_Class__cls_storage", "__cls_storage"):
                            val = getattr(type(self), k, None) or getattr(self, "__dict__", {}).get(k)
                            if val is not None:
                                return val
                    if orig_getattr:
                        return orig_getattr(self, name)
                    raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")
                _safe_getattr._pureapk_patched = True  # type: ignore[attr-defined]
                _jj.JavaClass.__getattr__ = _safe_getattr
    except Exception:
        pass

    try:
        import jnius.reflect as _jr
        for mod in (_jr, jnius, _jj):
            for _k, obj in list(vars(mod).items()):
                if hasattr(obj, "__cls_storage"):
                    st = getattr(obj, "__cls_storage")
                    obj_name = getattr(obj, "__name__", "")
                    for attr in ("_JavaClass__cls_storage", "_Class__cls_storage", f"_{obj_name}__cls_storage"):
                        try:
                            setattr(obj, attr, st)
                        except Exception:
                            pass
    except Exception:
        pass

    try:
        if hasattr(jnius, "PythonJavaClass"):
            setattr(jnius.PythonJavaClass, "__javacontext__", "app")
    except Exception:
        pass


_pureapk_patch_pyjnius()
'''


def _generate_sitecustomize_script(
    user_script: Optional[bytes] = None,
    orientation: Optional[str] = None,
) -> bytes:
    """Generates a clean sitecustomize.py ensuring sys.path for _applibs, py310 compat shims, and PyJNIus fixes."""
    orient_code = _make_orientation_env_code(orientation)
    if user_script:
        user_str = user_script.decode("utf-8", errors="replace")
        header_parts = []
        if "_applibs" not in user_str:
            header_parts.append(
                'import os, sys\n'
                '_app_root = os.path.dirname(__file__)\n'
                'for _sub in ("_applibs", "src", "packages"):\n'
                '    _p = os.path.join(_app_root, _sub)\n'
                '    if os.path.isdir(_p) and _p not in sys.path:\n'
                '        sys.path.insert(0, _p)'
            )
        if orient_code and "SDL_HINT_ORIENTATION" not in user_str and "KIVY_ORIENTATION" not in user_str:
            header_parts.append(orient_code)
        if "_pureapk_install_exceptiongroup_shim" not in user_str and "exceptiongroup" not in user_str:
            header_parts.append(_EXCEPTIONGROUP_SHIM_CODE.strip())
        if "_patch_pyjnius" not in user_str and "_pureapk_patch_pyjnius" not in user_str and "cls_storage" not in user_str:
            header_parts.append(_PYJNIUS_PATCH_CODE.strip())
        if "_pureapk_patch_kivy_compat" not in user_str and "SmoothRoundedRectangle" not in user_str:
            header_parts.append(_KIVY_COMPAT_SHIM_CODE.strip())
        if header_parts:
            return ("\n\n".join(header_parts) + "\n\n# --- User custom sitecustomize.py ---\n").encode("utf-8") + user_script
        return user_script

    bootstrap_parts = [
        '''# -*- coding: utf-8 -*-
"""pureapk runtime bootstrap: sys.path, Python 3.10 shims, PyJNIus fixes, and Kivy compat."""
import os
import sys

# 1. Add _applibs, src, and packages directories to sys.path if present
_pureapk_root = os.path.dirname(__file__)
for _sub in ("_applibs", "src", "packages"):
    _sub_path = os.path.join(_pureapk_root, _sub)
    if os.path.isdir(_sub_path) and _sub_path not in sys.path:
        sys.path.insert(0, _sub_path)
'''
    ]
    if orient_code:
        bootstrap_parts.append(orient_code)
    bootstrap_parts.extend([_EXCEPTIONGROUP_SHIM_CODE, _PYJNIUS_PATCH_CODE, _KIVY_COMPAT_SHIM_CODE])
    return "\n\n".join(bootstrap_parts).encode("utf-8")


def _pack_framework_project(
    builder: APKBuilder,
    src: Path,
    is_webview: bool = False,
    channel: Optional[str] = None,
    package_name: Optional[str] = None,
    app_title: Optional[str] = None,
    runtime_apk: Optional[Union[str, Path]] = None,
    orientation: Optional[str] = None,
) -> None:
    """Packages framework project folders: lib/, res/, assets/, root DEX/resources, and private python tarballs."""
    import io
    import tarfile
    import zipfile

    # Optional runtime template APK / directory
    rt_zf: Optional[zipfile.ZipFile] = None
    rt_dir: Optional[Path] = None
    if runtime_apk:
        rt_p = Path(runtime_apk)
        if not rt_p.exists():
            raise FileNotFoundError(f"Runtime APK or directory not found: {runtime_apk}")
        if rt_p.is_dir():
            rt_dir = rt_p
        else:
            rt_zf = zipfile.ZipFile(rt_p, "r")

    try:
        # 1. Native shared libraries (lib/ -> lib/)
        lib_dir = src / "lib"
        has_native_so = False
        added_lib_entries = set()
        if lib_dir.is_dir():
            builder.add_directory(lib_dir, prefix="lib", compress=True)
            for root_l, _, files_l in os.walk(lib_dir):
                for f in files_l:
                    rel_l = (Path(root_l) / f).relative_to(lib_dir).as_posix()
                    added_lib_entries.add(f"lib/{rel_l}")
                    if f.endswith(".so"):
                        has_native_so = True

        if rt_dir and (rt_dir / "lib").is_dir():
            for root_l, _, files_l in os.walk(rt_dir / "lib"):
                for f in files_l:
                    full_l = Path(root_l) / f
                    arc_l = f"lib/{full_l.relative_to(rt_dir / 'lib').as_posix()}"
                    if arc_l not in added_lib_entries:
                        builder.add_file(full_l, arc_l, compress=True)
                        added_lib_entries.add(arc_l)
                        if f.endswith(".so"):
                            has_native_so = True
        elif rt_zf:
            for name in rt_zf.namelist():
                if name.startswith("lib/") and not name.endswith("/") and name not in added_lib_entries:
                    builder.add_bytes(name, rt_zf.read(name), compress=True)
                    added_lib_entries.add(name)
                    if name.endswith(".so"):
                        has_native_so = True

        if not has_native_so and not is_webview:
            import sys
            print(
                "WARNING: Packaging skeleton APK without native Python runtime (0 .so files in lib/).\n"
                "  This APK contains your Python code in assets/private.tar, but requires a native Python runtime to execute on device.\n"
                "  To bundle a working runtime, pass '--runtime-apk <base.apk>', run 'pureapk prepare-runtime', or use 'pureapk unpack-wheel'.",
                file=sys.stderr,
            )

        # 2. Android resources (res/ -> res/)
        res_dir = src / "res"
        added_res_entries = set()
        custom_icon_bytes = (src / "icon.png").read_bytes() if (src / "icon.png").is_file() else None
        custom_presplash_bytes = (
            (src / "presplash.png").read_bytes()
            if (src / "presplash.png").is_file()
            else ((src / "presplash.jpg").read_bytes() if (src / "presplash.jpg").is_file() else None)
        )
        if res_dir.is_dir():
            for root_r, _, files_r in os.walk(res_dir):
                for f in files_r:
                    full_r = Path(root_r) / f
                    arc_r = f"res/{full_r.relative_to(res_dir).as_posix()}"
                    builder.add_file(full_r, arc_r)
                    added_res_entries.add(arc_r)

        if rt_dir and (rt_dir / "res").is_dir():
            for root_r, _, files_r in os.walk(rt_dir / "res"):
                for f in files_r:
                    full_r = Path(root_r) / f
                    arc_r = f"res/{full_r.relative_to(rt_dir / 'res').as_posix()}"
                    if arc_r not in added_res_entries:
                        if custom_icon_bytes and f in ("icon.png", "ic_launcher.png"):
                            builder.add_bytes(arc_r, custom_icon_bytes)
                        elif custom_presplash_bytes and f in ("presplash.png", "presplash.jpg"):
                            builder.add_bytes(arc_r, custom_presplash_bytes)
                        else:
                            builder.add_file(full_r, arc_r)
                        added_res_entries.add(arc_r)
        elif rt_zf:
            for name in rt_zf.namelist():
                if name.startswith("res/") and not name.endswith("/") and name not in added_res_entries:
                    base_fn = name.rsplit("/", 1)[-1]
                    if custom_icon_bytes and base_fn in ("icon.png", "ic_launcher.png"):
                        builder.add_bytes(name, custom_icon_bytes)
                    elif custom_presplash_bytes and base_fn in ("presplash.png", "presplash.jpg"):
                        builder.add_bytes(name, custom_presplash_bytes)
                    else:
                        builder.add_bytes(name, rt_zf.read(name))
                    added_res_entries.add(name)

        # 3. Root DEX files and compiled resources table (classes*.dex, resources.arsc)
        arsc_bytes: Optional[bytes] = None
        private_tar_bytes: Optional[bytes] = None
        added_dex_entries = set()
        has_webview_bridge_dex = False
        for entry in src.iterdir():
            if entry.is_file():
                if entry.name == "resources.arsc":
                    arsc_bytes = entry.read_bytes()
                elif entry.name.endswith(".dex"):
                    raw_dex = entry.read_bytes()
                    if b"BridgeWebViewClient" in raw_dex:
                        has_webview_bridge_dex = True
                    builder.add_bytes(entry.name, raw_dex)
                    added_dex_entries.add(entry.name)

        if rt_dir:
            if arsc_bytes is None and (rt_dir / "resources.arsc").is_file():
                arsc_bytes = (rt_dir / "resources.arsc").read_bytes()
            for entry in sorted(rt_dir.glob("classes*.dex")):
                if entry.name not in added_dex_entries:
                    raw_dex = entry.read_bytes()
                    if b"BridgeWebViewClient" in raw_dex:
                        has_webview_bridge_dex = True
                    builder.add_bytes(entry.name, raw_dex)
                    added_dex_entries.add(entry.name)
        elif rt_zf:
            if arsc_bytes is None and "resources.arsc" in rt_zf.namelist():
                arsc_bytes = rt_zf.read("resources.arsc")
            for name in sorted(rt_zf.namelist()):
                if "/" not in name and name.startswith("classes") and name.endswith(".dex") and name not in added_dex_entries:
                    raw_dex = rt_zf.read(name)
                    if b"BridgeWebViewClient" in raw_dex:
                        has_webview_bridge_dex = True
                    builder.add_bytes(name, raw_dex)
                    added_dex_entries.add(name)

        # Auto-seed multi-dex WebViewClient/WebChromeClient bridge when bundling native runtime
        if (has_native_so or is_webview) and not has_webview_bridge_dex and added_dex_entries:
            from pureapk._webview_dex import build_webview_bridge_dex, next_free_dex_filename

            dex_slot = next_free_dex_filename(added_dex_entries)
            builder.add_bytes(dex_slot, build_webview_bridge_dex("org.pureapk.webkit"))
            added_dex_entries.add(dex_slot)

        # 4. Custom assets (assets/ -> APK assets/ for WebView/skeleton, and into private.tar for native Python apps)
        assets_dir = src / "assets"
        has_custom_private_tar = False
        if assets_dir.is_dir():
            for asset_root, _, asset_files in os.walk(assets_dir):
                for af in asset_files:
                    af_full = Path(asset_root) / af
                    af_rel = af_full.relative_to(assets_dir)
                    arc_name = f"assets/{af_rel}".replace("\\", "/")
                    if arc_name == "assets/private.tar":
                        has_custom_private_tar = True
                        data = af_full.read_bytes()
                        if not data.startswith(b"\x1f\x8b"):
                            import gzip
                            data = gzip.compress(data)
                        builder.add_bytes(arc_name, data, compress=False)
                        private_tar_bytes = data
                    elif is_webview or not has_native_so or arc_name in ("assets/private.mp3", "assets/channel.txt"):
                        builder.add_file(af_full, arc_name)

        if is_webview:
            index_html = src / "index.html"
            if index_html.exists() and not (assets_dir / "index.html").exists():
                builder.add_file(index_html, "assets/index.html")

        # 5. Bundle Python codebase (and app assets/ for non-WebView Python apps) into assets/private.tar
        if not has_custom_private_tar:
            tar_buf = io.BytesIO()
            has_files = False
            target_py_ver = _detect_runtime_python_version(src, runtime_apk=runtime_apk)
            excluded_top_list = [
                "lib",
                "res",
                "META-INF",
                ".git",
                ".github",
                ".venv",
                "__pycache__",
                ".pytest_cache",
                ".mypy_cache",
                ".ruff_cache",
                ".idea",
                ".vscode",
                "dist",
                "build",
                "tests",
                "asm",
                "docs",
                "debian",
                "scripts",
                "temp",
                ".user_uploaded",
            ]
            if is_webview:
                excluded_top_list.append("assets")
            excluded_top = tuple(excluded_top_list)
            excluded_exts = (
                ".apk",
                ".aab",
                ".ipa",
                ".msix",
                ".dex",
                ".exe",
                ".dll",
                ".pyd",
                ".dylib",
                ".ico",
                ".keystore",
                ".jks",
                ".p12",
                ".whl",
                ".log",
                ".coverage",
                ".bat",
                ".cmd",
                ".sh",
                ".plist",
                ".spec",
            )
            with tarfile.open(fileobj=tar_buf, mode="w:gz", format=tarfile.USTAR_FORMAT) as tf:
                emitted_dirs: set[str] = set()
                if has_native_so and not is_webview:
                    user_sc_py = src / "sitecustomize.py"
                    user_sc_bytes = user_sc_py.read_bytes() if user_sc_py.is_file() else None
                    sc_code = _generate_sitecustomize_script(user_sc_bytes, orientation=orientation)
                    sc_pyc = _compile_py_bytecode(
                        None,
                        "sitecustomize.py",
                        target_version=target_py_ver,
                        source_bytes=sc_code,
                    )

                    # Add sitecustomize.py source to tar
                    sc_src_ti = tarfile.TarInfo(name="sitecustomize.py")
                    sc_src_ti.type = tarfile.REGTYPE
                    sc_src_ti.size = len(sc_code)
                    sc_src_ti.mode = 0o644
                    tf.addfile(sc_src_ti, io.BytesIO(sc_code))
                    has_files = True

                    # Only embed sitecustomize.pyc when actually compiled from sc_code
                    if sc_pyc:
                        sc_ti = tarfile.TarInfo(name="sitecustomize.pyc")
                        sc_ti.type = tarfile.REGTYPE
                        sc_ti.size = len(sc_pyc)
                        sc_ti.mode = 0o644
                        tf.addfile(sc_ti, io.BytesIO(sc_pyc))
                        has_files = True

                    # Seed real physical _applibs/exceptiongroup.py for Python <3.11 runtimes
                    has_eg = (
                        (src / "_applibs" / "exceptiongroup.py").is_file()
                        or (src / "_applibs" / "exceptiongroup" / "__init__.py").is_file()
                    )
                    if not has_eg and target_py_ver in (None, "3.8", "3.9", "3.10"):
                        eg_bytes = _EXCEPTIONGROUP_MODULE_CODE.encode("utf-8")
                        if "_applibs" not in emitted_dirs:
                            eg_dir = tarfile.TarInfo(name="_applibs/")
                            eg_dir.type = tarfile.DIRTYPE
                            eg_dir.mode = 0o755
                            tf.addfile(eg_dir)
                            emitted_dirs.add("_applibs")
                        eg_ti = tarfile.TarInfo(name="_applibs/exceptiongroup.py")
                        eg_ti.type = tarfile.REGTYPE
                        eg_ti.size = len(eg_bytes)
                        eg_ti.mode = 0o644
                        tf.addfile(eg_ti, io.BytesIO(eg_bytes))
                        has_files = True

                for root, dirs, files in os.walk(src):
                    dirs[:] = [d for d in dirs if d not in excluded_top and not d.endswith((".dist-info", ".egg-info"))]

                    if Path(root) != src:
                        rel_dir = Path(root).relative_to(src)
                        dir_key = rel_dir.as_posix().rstrip("/")
                        if rel_dir.parts[0] not in excluded_top and dir_key not in emitted_dirs:
                            emitted_dirs.add(dir_key)
                            dti = tarfile.TarInfo(name=dir_key + "/")
                            dti.type = tarfile.DIRTYPE
                            dti.mode = 0o755
                            dti.mtime = int(Path(root).stat().st_mtime)
                            tf.addfile(dti)

                    for f in files:
                        full_f = Path(root) / f
                        rel_f = full_f.relative_to(src)
                        rel_parts = rel_f.parts
                        if rel_parts[0] in excluded_top or rel_parts[0].endswith((".dist-info", ".egg-info")):
                            continue
                        if rel_parts[0] in (
                            "AndroidManifest.xml",
                            "buildozer.spec",
                            ".lock",
                            ".gitignore",
                            "pyproject.toml",
                            "README.md",
                            "README_RU.md",
                            "uv.lock",
                            ".python-version",
                            "package_weather.py",
                            "package_apk.py",
                            "pack_apk.py",
                            "build_all_apps.py",
                            "verify_all.py",
                        ) or f.startswith("test_") or f.endswith("_test.py") or (f.endswith(".txt") and "crash" in f.lower()):
                            continue
                        if f.lower().endswith(excluded_exts) or f == "resources.arsc":
                            continue
                        if f in ("sitecustomize.py", "sitecustomize.pyc") and has_native_so and not is_webview:
                            continue
                        rel_str = rel_f.as_posix()
                        if rel_str in ("assets/private.tar", "assets/private.mp3", "assets/channel.txt"):
                            continue
                        file_bytes = full_f.read_bytes()
                        modified_main = False
                        if rel_str == "main.py" and has_native_so and not is_webview:
                            injected = _inject_sitecustomize_into_main(file_bytes)
                            if injected != file_bytes:
                                file_bytes = injected
                                modified_main = True

                        fti = tarfile.TarInfo(name=rel_str)
                        fti.type = tarfile.REGTYPE
                        fti.size = len(file_bytes)
                        fti.mode = 0o644
                        fti.mtime = int(full_f.stat().st_mtime)
                        tf.addfile(fti, io.BytesIO(file_bytes))
                        has_files = True

                        # Compile only project source files (skip re-compiling external library files in _applibs/packages)
                        is_dep_dir = rel_parts[0] in ("_applibs", "packages", "site-packages")
                        if builder._compile_py and f.endswith(".py") and not is_dep_dir:
                            existing_pyc = full_f.parent / f"{f}c"
                            if modified_main or not existing_pyc.exists():
                                pyc_bytes = _compile_py_bytecode(
                                    full_f,
                                    f,
                                    target_version=target_py_ver,
                                    source_bytes=(file_bytes if modified_main else None),
                                )
                                if pyc_bytes:
                                    pyc_ti = tarfile.TarInfo(name=f"{rel_str}c")
                                    pyc_ti.type = tarfile.REGTYPE
                                    pyc_ti.size = len(pyc_bytes)
                                    pyc_ti.mode = 0o644
                                    pyc_ti.mtime = int(full_f.stat().st_mtime)
                                    tf.addfile(pyc_ti, io.BytesIO(pyc_bytes))

            tar_bytes = tar_buf.getvalue()
            if has_files and tar_bytes:
                builder.add_bytes("assets/private.tar", tar_bytes, compress=False)
                private_tar_bytes = tar_bytes

        # 6. resources.arsc with package_name, app_name, and "private_version" bound to private.tar SHA-1
        from pureapk.resources import ArscBuilder

        if arsc_bytes is None:
            arsc_bytes = ArscBuilder.generate_minimal_arsc(
                package_name=package_name or "org.pureapk.app",
                app_name=app_title or "PureAPK App",
            )

        if arsc_bytes is not None:
            priv_ver = None
            if private_tar_bytes:
                import hashlib
                priv_ver = hashlib.sha1(private_tar_bytes).hexdigest()
            arsc_bytes = ArscBuilder.patch_arsc(
                arsc_bytes,
                package_name=package_name,
                app_name=app_title,
                private_version=priv_ver,
            )
            if priv_ver:
                arsc_bytes = patch_arsc_private_version(arsc_bytes, priv_ver)
            builder.add_bytes("resources.arsc", arsc_bytes, compress=False)

        if channel:
            builder.add_bytes("assets/channel.txt", channel.strip().encode("utf-8"), compress=False)
    finally:
        if rt_zf is not None:
            rt_zf.close()


def _runtime_contains_tokens(runtime_apk: Union[str, Path], tokens: Sequence[str]) -> bool:
    """Checks whether a runtime APK/directory contains any filename matching tokens."""
    import zipfile

    rt_p = Path(runtime_apk)
    toks = tuple(t.lower() for t in tokens)
    try:
        if rt_p.is_dir():
            for p in rt_p.rglob("*"):
                low = p.name.lower()
                if any(t in low for t in toks):
                    return True
            return False
        if rt_p.is_file():
            with zipfile.ZipFile(rt_p, "r") as zf:
                for name in zf.namelist():
                    low = name.lower()
                    if any(t in low for t in toks):
                        return True
    except Exception:
        pass
    return False


def _runtime_contains_pygame(runtime_apk: Union[str, Path]) -> bool:
    """Quickly checks whether a runtime APK/directory provides native/bundled pygame."""
    return _runtime_contains_tokens(runtime_apk, ("pygame",))


def _runtime_contains_qt(runtime_apk: Union[str, Path]) -> bool:
    """Checks whether a runtime APK/directory provides native Qt for Android libraries."""
    return _runtime_contains_tokens(runtime_apk, ("libqt6core", "libqt5core", "qtforandroid", "pyside6", "pyqt6"))


def _resolve_runtime_launcher_activity(runtime_apk: Union[str, Path]) -> Optional[str]:
    """Inspects runtime classes*.dex to select the actual Android launcher activity class."""
    import zipfile
    from pureapk.dex import DexBuilder

    rt_p = Path(runtime_apk)
    dex_classes: set[str] = set()
    try:
        if rt_p.is_dir():
            for p in rt_p.glob("classes*.dex"):
                dex_classes.update(DexBuilder.extract_class_names(p.read_bytes()))
        elif rt_p.is_file():
            with zipfile.ZipFile(rt_p, "r") as zf:
                for n in zf.namelist():
                    if "/" not in n and n.startswith("classes") and n.endswith(".dex"):
                        dex_classes.update(DexBuilder.extract_class_names(zf.read(n)))
    except Exception:
        return None
    if "org.qtproject.qt.android.bindings.QtActivity" in dex_classes:
        return "org.qtproject.qt.android.bindings.QtActivity"
    if "org.renpy.android.PythonSDLActivity" in dex_classes:
        return "org.renpy.android.PythonSDLActivity"
    if "org.kivy.android.PythonActivity" in dex_classes:
        return "org.kivy.android.PythonActivity"
    return None


def _pack_mobile_python_app(
    source_dir: Union[str, Path],
    output_apk: Union[str, Path],
    *,
    default_title: str,
    default_pkg: str,
    default_orient: str,
    manifest_fn: Any,
    runtime_resolver: Any,
    framework_name: str,
    package_name: Optional[str] = None,
    app_title: Optional[str] = None,
    release: bool = False,
    channel: Optional[str] = None,
    orientation: Optional[str] = None,
    keystore: Optional[Union[str, Path]] = None,
    password: str = "",
    alias: Optional[str] = None,
    runtime_apk: Optional[Union[str, Path]] = None,
    skeleton: bool = False,
    version_code: Optional[int] = None,
    version_name: Optional[str] = None,
    permissions: Optional[Sequence[str]] = None,
    request_legacy_external_storage: Optional[bool] = None,
    min_sdk: Optional[int] = None,
    target_sdk: Optional[int] = None,
    packages: Optional[Sequence[str]] = None,
    seed_android_shim: bool = False,
    site_packages: Optional[Union[str, Path]] = None,
) -> None:
    """Unified APK packager for Python SDL2/Kivy/Pygame mobile apps with AXML patching."""
    import re
    import shutil as _shutil
    import sys as _sys
    import tempfile
    import zipfile
    from pureapk.builder import APKBuilder
    from pureapk.manifest import AxmlEncoder, normalize_permission
    from pureapk.stores import ReleaseHelper

    orig_src = Path(source_dir)

    # Auto-resolve prebuilt Python mobile runtime if project does not already contain lib/*.so
    if runtime_apk is None and not skeleton and os.environ.get("PUREAPK_SKELETON") != "1":
        has_local_so = False
        if (orig_src / "lib").is_dir():
            for _, _, files_l in os.walk(orig_src / "lib"):
                if any(f.endswith(".so") for f in files_l):
                    has_local_so = True
                    break
        if not has_local_so:
            in_pytest = os.environ.get("PYTEST_CURRENT_TEST") is not None
            if not in_pytest or os.environ.get("PUREAPK_AUTO_RUNTIME") == "1":
                resolved_rt = runtime_resolver(download=True)
                if resolved_rt is not None:
                    runtime_apk = resolved_rt

    # Auto-seed SDL2/Kivy-backed pure-Python pygame or Qt/QtWebEngine shims when runtime lacks native bindings
    has_pkg_pygame = any(p.strip().lower().replace("-", "_").startswith("pygame") for p in (packages or ()))
    has_local_pygame = (orig_src / "pygame").is_dir() or (orig_src / "_applibs" / "pygame").is_dir()
    needs_pygame_shim = (
        framework_name == "pygame"
        and runtime_apk is not None
        and not skeleton
        and not has_pkg_pygame
        and not has_local_pygame
        and not _runtime_contains_pygame(runtime_apk)
    )
    if needs_pygame_shim and os.environ.get("PYTEST_CURRENT_TEST") is None:
        print(
            "INFO: Runtime APK has Kivy/SDL2 without native 'pygame'; seeding pureapk SDL2/Kivy pygame compatibility shim.",
            file=_sys.stderr,
        )

    has_local_qt = any((orig_src / "_applibs" / q).is_dir() for q in ("PyQt6", "PySide6", "PyQt5", "PySide2"))
    needs_qt_shim = (
        framework_name in ("pyside", "pyqt")
        and runtime_apk is not None
        and not skeleton
        and not has_local_qt
        and not _runtime_contains_qt(runtime_apk)
    )
    if needs_qt_shim and os.environ.get("PYTEST_CURRENT_TEST") is None:
        print(
            "INFO: Runtime APK lacks native Qt libraries; seeding pureapk Qt6/QtWebEngine Android WebView bridge.",
            file=_sys.stderr,
        )

    needs_qt_entry_bridge = (
        framework_name in ("pyside", "pyqt")
        and runtime_apk is not None
        and not skeleton
        and not (orig_src / "main.py").is_file()
        and (orig_src / "app.py").is_file()
    )

    # Stage into an isolated temp copy only when dependencies/shim need bundling without mutating orig_src
    tmp_stage_ctx = None
    src = orig_src
    if packages or seed_android_shim or needs_pygame_shim or needs_qt_shim or needs_qt_entry_bridge:
        tmp_stage_ctx = tempfile.TemporaryDirectory()
        src = Path(tmp_stage_ctx.name) / "app_stage"
        _shutil.copytree(
            orig_src,
            src,
            dirs_exist_ok=True,
            ignore=_shutil.ignore_patterns(
                ".git",
                ".venv",
                "__pycache__",
                ".pytest_cache",
                ".mypy_cache",
                ".ruff_cache",
                "dist",
                "build",
                "*.apk",
                "*.pyc",
            ),
        )
        applibs = src / "_applibs"
        if seed_android_shim or needs_qt_shim:
            KivyAppHelper.ensure_android_shim(applibs)
        if needs_pygame_shim:
            from pureapk._pygame_shim import ensure_pygame_shim

            ensure_pygame_shim(applibs)
        if needs_qt_shim:
            from pureapk._qt_shim import ensure_qt_shim

            ensure_qt_shim(applibs)
        if needs_qt_entry_bridge and not (src / "main.py").is_file():
            (src / "main.py").write_text(
                "import runpy\nrunpy.run_module('app', run_name='__main__')\n",
                encoding="utf-8",
            )
        if packages:
            KivyAppHelper.bundle_packages(applibs, packages, site_packages=site_packages)
    elif (orig_src / "_applibs").is_dir():
        KivyAppHelper.apply_android_compat_patches(orig_src / "_applibs")

    try:
        spec_file = src / "buildozer.spec"
        spec_title = None
        spec_pkg = None
        spec_orientation = default_orient
        spec_ver = None
        spec_min_sdk = None
        spec_target_sdk = None
        spec_perms: List[str] = []
        if spec_file.exists():
            try:
                import configparser
                cfg = configparser.ConfigParser()
                cfg.read(str(spec_file), encoding="utf-8")
                if "app" in cfg:
                    sec = cfg["app"]
                    spec_title = sec.get("title")
                    p_name = sec.get("package.name")
                    p_dom = sec.get("package.domain")
                    if p_name and p_dom:
                        spec_pkg = f"{p_dom}.{p_name}"
                    elif p_name:
                        spec_pkg = p_name
                    spec_orientation = sec.get("orientation", default_orient)
                    spec_ver = sec.get("version")
                    raw_perms = sec.get("android.permissions", "")
                    if raw_perms:
                        spec_perms = [
                            normalize_permission(p)
                            for p in raw_perms.split(",")
                            if p.strip()
                        ]
                    if sec.get("android.minapi") and sec.get("android.minapi", "").strip().isdigit():
                        spec_min_sdk = int(sec["android.minapi"].strip())
                    for k_api in ("android.api", "android.sdk"):
                        val_api = sec.get(k_api, "").strip()
                        if val_api.isdigit():
                            spec_target_sdk = int(val_api)
                            break
            except Exception:
                pass

        final_title = app_title or spec_title or default_title
        final_pkg = package_name or spec_pkg or default_pkg
        final_orient = orientation or spec_orientation or default_orient

        has_icon = False
        res_dir = src / "res"
        if res_dir.is_dir():
            for _, _, files in os.walk(res_dir):
                if any(f.startswith("ic_launcher") or f.endswith((".png", ".webp")) for f in files):
                    has_icon = True
                    break

        builder = APKBuilder(
            output_apk,
            auto_axml=True,
            auto_dex=True,
            auto_resources=True,
            sign=True,
            compile_py=True,
            keystore_path=keystore,
            keystore_password=password,
            key_alias=alias or ("release" if (release or keystore) else "androiddebugkey"),
        )

        manifest_path = src / "AndroidManifest.xml"
        rt_manifest_bytes: Optional[bytes] = None
        if runtime_apk:
            rt_p = Path(runtime_apk)
            if rt_p.is_dir() and (rt_p / "AndroidManifest.xml").is_file():
                rt_manifest_bytes = (rt_p / "AndroidManifest.xml").read_bytes()
            elif rt_p.is_file():
                with zipfile.ZipFile(rt_p, "r") as zf:
                    if "AndroidManifest.xml" in zf.namelist():
                        rt_manifest_bytes = zf.read("AndroidManifest.xml")

        if manifest_path.exists() or rt_manifest_bytes is not None:
            xml_vc: Optional[int] = None
            xml_vn: Optional[str] = None
            xml_pkg: Optional[str] = None
            xml_label: Optional[str] = None
            xml_min_sdk: Optional[int] = None
            xml_target_sdk: Optional[int] = None
            xml_legacy: Optional[bool] = None
            xml_cleartext: Optional[bool] = None
            xml_soft_input: Optional[str] = None
            xml_queries_pkgs: List[str] = []
            xml_perms: List[str] = []
            local_m = manifest_path.read_bytes() if manifest_path.exists() else b""
            local_is_binary = len(local_m) >= 4 and local_m[:2] == b"\x03\x00"
            if local_m and not local_is_binary:
                txt_m = local_m.decode("utf-8", errors="ignore")
                m_vc = re.search(r'android:versionCode="(\d+)"', txt_m)
                if m_vc:
                    xml_vc = int(m_vc.group(1))
                m_vn = re.search(r'android:versionName="([^"]+)"', txt_m)
                if m_vn:
                    xml_vn = m_vn.group(1)
                m_pk = re.search(r'\bpackage="([^"]+)"', txt_m)
                if m_pk:
                    xml_pkg = m_pk.group(1)
                m_lb = re.search(r'android:label="([^"@][^"]*)"', txt_m)
                if m_lb:
                    xml_label = m_lb.group(1)
                m_min = re.search(r'android:minSdkVersion="(\d+)"', txt_m)
                if m_min:
                    xml_min_sdk = int(m_min.group(1))
                m_tgt = re.search(r'android:targetSdkVersion="(\d+)"', txt_m)
                if m_tgt:
                    xml_target_sdk = int(m_tgt.group(1))
                m_leg = re.search(r'android:requestLegacyExternalStorage="(true|false)"', txt_m, re.IGNORECASE)
                if m_leg:
                    xml_legacy = (m_leg.group(1).lower() == "true")
                m_clr = re.search(r'android:usesCleartextTraffic="(true|false)"', txt_m, re.IGNORECASE)
                if m_clr:
                    xml_cleartext = (m_clr.group(1).lower() == "true")
                m_soft = re.search(r'android:windowSoftInputMode="([^"]+)"', txt_m)
                if m_soft:
                    xml_soft_input = m_soft.group(1)
                for q_block in re.findall(r'<queries\b[^>]*>(.*?)</queries>', txt_m, re.DOTALL):
                    for q_pkg in re.findall(r'<package\s+[^>]*android:name="([^"]+)"', q_block):
                        if q_pkg not in xml_queries_pkgs:
                            xml_queries_pkgs.append(q_pkg)
                xml_perms = [
                    normalize_permission(p)
                    for p in re.findall(r'<uses-permission\s+[^>]*android:name="([^"]+)"', txt_m)
                ]

            merged_perms: List[str] = []
            for p in (*spec_perms, *xml_perms, *(normalize_permission(x) for x in (permissions or ()))):
                if p and p not in merged_perms:
                    merged_perms.append(p)

            eff_vc = version_code if version_code is not None else xml_vc
            eff_vn = version_name or xml_vn or spec_ver
            eff_min = min_sdk if min_sdk is not None else (xml_min_sdk if xml_min_sdk is not None else spec_min_sdk)
            eff_tgt = target_sdk if target_sdk is not None else (xml_target_sdk if xml_target_sdk is not None else spec_target_sdk)
            eff_legacy = (
                request_legacy_external_storage
                if request_legacy_external_storage is not None
                else xml_legacy
            )

            raw_m = (
                local_m
                if local_is_binary
                else (
                    rt_manifest_bytes
                    if (rt_manifest_bytes is not None and len(rt_manifest_bytes) >= 4 and rt_manifest_bytes[:2] == b"\x03\x00")
                    else local_m
                )
            )
            if len(raw_m) >= 4 and raw_m[:2] == b"\x03\x00":
                raw_m = AxmlEncoder.patch_binary_axml(
                    raw_m,
                    package_name=package_name or spec_pkg or xml_pkg,
                    app_label=app_title or spec_title or xml_label,
                    version_code=eff_vc,
                    version_name=eff_vn,
                    permissions=merged_perms,
                    min_sdk=eff_min,
                    target_sdk=eff_tgt,
                    request_legacy_external_storage=eff_legacy,
                    orientation=final_orient,
                    uses_cleartext_traffic=(True if (xml_cleartext is None and framework_name == "pyside") else xml_cleartext),
                    window_soft_input_mode=(xml_soft_input or ("adjustResize" if framework_name == "pyside" else None)),
                    queries_packages=xml_queries_pkgs or None,
                )
            builder.add_bytes("AndroidManifest.xml", raw_m)
        else:
            merged_perms = []
            for p in (*spec_perms, *(normalize_permission(x) for x in (permissions or ()))):
                if p and p not in merged_perms:
                    merged_perms.append(p)
            manifest_str = manifest_fn(
                final_pkg,
                final_title,
                version_code=version_code if version_code is not None else 1,
                version_name=version_name or spec_ver or "0.1",
                orientation=final_orient,
                has_icon=has_icon,
            )
            if merged_perms:
                perm_xml = "\n    ".join(f'<uses-permission android:name="{p}" />' for p in merged_perms)
                manifest_str = manifest_str.replace(
                    '<uses-permission android:name="android.permission.INTERNET" />',
                    perm_xml,
                )
            eff_min = min_sdk if min_sdk is not None else spec_min_sdk
            eff_tgt = target_sdk if target_sdk is not None else spec_target_sdk
            if eff_min is not None:
                manifest_str = re.sub(
                    r'android:minSdkVersion="\d+"',
                    f'android:minSdkVersion="{int(eff_min)}"',
                    manifest_str,
                )
            if eff_tgt is not None:
                manifest_str = re.sub(
                    r'android:targetSdkVersion="\d+"',
                    f'android:targetSdkVersion="{int(eff_tgt)}"',
                    manifest_str,
                )
            if request_legacy_external_storage:
                manifest_str = manifest_str.replace(
                    'android:hardwareAccelerated="true">',
                    'android:hardwareAccelerated="true"\n        android:requestLegacyExternalStorage="true">',
                )
            if release:
                manifest_str = ReleaseHelper.sanitize_manifest_for_release(manifest_str)
            if runtime_apk and framework_name == "pygame":
                rt_act = _resolve_runtime_launcher_activity(runtime_apk)
                if rt_act == "org.kivy.android.PythonActivity":
                    manifest_str = manifest_str.replace(
                        "org.renpy.android.PythonSDLActivity",
                        "org.kivy.android.PythonActivity",
                    )
            elif runtime_apk and framework_name in ("pyside", "pyqt"):
                rt_act = _resolve_runtime_launcher_activity(runtime_apk)
                if rt_act == "org.kivy.android.PythonActivity":
                    manifest_str = manifest_str.replace(
                        "org.qtproject.qt.android.bindings.QtActivity",
                        "org.kivy.android.PythonActivity",
                    )
            builder.add_bytes("AndroidManifest.xml", manifest_str.encode("utf-8"))

        _pack_framework_project(
            builder,
            src,
            channel=channel,
            package_name=final_pkg,
            app_title=final_title,
            runtime_apk=runtime_apk,
            orientation=final_orient,
        )
        builder.build()
    finally:
        if tmp_stage_ctx is not None:
            tmp_stage_ctx.cleanup()





class KivyAppHelper:

    """Helper utilities and template generators for Kivy Android applications."""



    __slots__ = ()



    @staticmethod
    def generate_manifest_xml(
        package_name: str,
        app_title: str,
        version_code: int = 1,
        version_name: str = "0.1",
        orientation: str = "portrait",
        has_icon: bool = False,
    ) -> str:
        icon_attr = '\n        android:icon="@mipmap/ic_launcher"' if has_icon else ""
        return f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{package_name}"
    android:versionCode="{version_code}"
    android:versionName="{version_name}">

    <uses-sdk android:minSdkVersion="21" android:targetSdkVersion="34" />
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.WRITE_EXTERNAL_STORAGE" />
    <uses-feature android:glEsVersion="0x00020000" android:required="true" />

    <application
        android:label="{app_title}"{icon_attr}
        android:extractNativeLibs="true"
        android:hardwareAccelerated="true">
        <activity
            android:name="org.kivy.android.PythonActivity"
            android:label="{app_title}"
            android:screenOrientation="{orientation}"
            android:configChanges="keyboard|keyboardHidden|orientation|screenSize"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
"""



    @staticmethod

    def generate_buildozer_spec(

        title: str = "Kivy App",

        package_name: str = "kivyapp",

        package_domain: str = "org.kivy",

        orientation: str = "portrait",

    ) -> str:

        return f"""[app]

title = {title}

package.name = {package_name}

package.domain = {package_domain}

source.dir = .

source.include_exts = py,png,jpg,kv,atlas,json,txt

version = 0.1

requirements = python3,kivy

orientation = {orientation}

android.minapi = 21

android.sdk = 34

android.ndk = 25b

android.archs = arm64-v8a, armeabi-v7a

android.permissions = INTERNET

"""



    @staticmethod

    def init_project(target_dir: Union[str, Path], title: str = "Kivy App") -> None:

        path = Path(target_dir)

        path.mkdir(parents=True, exist_ok=True)

        main_py = path / "main.py"

        if not main_py.exists():

            main_py.write_text(

                "from kivy.app import App\n"

                "from kivy.uix.label import Label\n\n"

                "class MainApp(App):\n"

                "    def build(self):\n"

                f"        return Label(text='Hello from {title}!')\n\n"

                "if __name__ == '__main__':\n"

                "    MainApp().run()\n",

                encoding="utf-8",

            )

        spec = path / "buildozer.spec"

        if not spec.exists():

            spec.write_text(KivyAppHelper.generate_buildozer_spec(title=title), encoding="utf-8")



    DEFAULT_RUNTIME_URL: str = "https://github.com/eminsk/pyapk/releases/download/runtime-py310/kivy-runtime-py310.apk"
    DEFAULT_RUNTIME_SHA256: str = "00b9959d542524dc8b33e2840702b6f02c5eb500e97478de380a5a1b55287aee"

    @staticmethod
    def ensure_runtime(
        cache_dir: Optional[Union[str, Path]] = None,
        download: bool = True,
    ) -> Optional[Path]:
        """Locates or downloads the prebuilt p4a Python 3.10 + Kivy 2.1 + SDL2 Android runtime APK."""
        import hashlib
        import tempfile
        import urllib.request

        env_rt = os.environ.get("PUREAPK_RUNTIME_APK")
        if env_rt:
            p = Path(env_rt)
            if p.exists():
                return p

        base_cache = Path(cache_dir) if cache_dir else (Path.home() / ".pureapk" / "runtime")
        cached_apk = base_cache / "kivy-runtime-py310.apk"
        if cached_apk.is_file() and cached_apk.stat().st_size > 1_000_000:
            return cached_apk

        if not download or os.environ.get("PUREAPK_OFFLINE") == "1":
            return None

        url = os.environ.get("PUREAPK_RUNTIME_URL", KivyAppHelper.DEFAULT_RUNTIME_URL)
        try:
            base_cache.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(url, headers={"User-Agent": "pureapk-runtime-fetcher/1.0"})
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = resp.read()
            if len(data) < 1_000_000:
                return None
            if url == KivyAppHelper.DEFAULT_RUNTIME_URL:
                digest = hashlib.sha256(data).hexdigest()
                if digest != KivyAppHelper.DEFAULT_RUNTIME_SHA256:
                    return None
            with tempfile.NamedTemporaryFile(dir=str(base_cache), suffix=".apk.tmp", delete=False) as tf:
                tf.write(data)
                tmp_name = tf.name
            os.replace(tmp_name, str(cached_apk))
            return cached_apk
        except Exception:
            return None

    @staticmethod
    def prepare_runtime(
        source_apk_or_dir: Union[str, Path],
        target_dir: Union[str, Path],
    ) -> Dict[str, Any]:
        """Extracts native Python/Kivy runtime (lib/*.so, classes*.dex, resources.arsc, res/, AndroidManifest.xml) into a project folder."""
        import io
        import shutil
        import tarfile
        import zipfile

        src_p = Path(source_apk_or_dir)
        if not src_p.exists():
            raise FileNotFoundError(f"Runtime source not found: {source_apk_or_dir}")

        dst_p = Path(target_dir)
        dst_p.mkdir(parents=True, exist_ok=True)

        extracted_so = 0
        dex_files: List[str] = []
        abis: set[str] = set()
        has_arsc = False
        has_manifest = False

        if src_p.is_dir():
            for dname in ("lib", "res"):
                sub = src_p / dname
                if sub.is_dir():
                    for root, _, files in os.walk(sub):
                        for f in files:
                            full = Path(root) / f
                            rel = full.relative_to(src_p)
                            out_f = dst_p / rel
                            out_f.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(full, out_f)
                            if dname == "lib" and f.endswith(".so"):
                                extracted_so += 1
                                if len(rel.parts) >= 2:
                                    abis.add(rel.parts[1])
            for dex_f in sorted(src_p.glob("classes*.dex")):
                shutil.copy2(dex_f, dst_p / dex_f.name)
                dex_files.append(dex_f.name)
            if (src_p / "resources.arsc").is_file():
                shutil.copy2(src_p / "resources.arsc", dst_p / "resources.arsc")
                has_arsc = True
            if (src_p / "AndroidManifest.xml").is_file():
                shutil.copy2(src_p / "AndroidManifest.xml", dst_p / "AndroidManifest.xml")
                has_manifest = True
            if (src_p / "sitecustomize.pyc").is_file():
                shutil.copy2(src_p / "sitecustomize.pyc", dst_p / "sitecustomize.pyc")
        else:
            with zipfile.ZipFile(src_p, "r") as zf:
                for name in zf.namelist():
                    if name.endswith("/"):
                        continue
                    if name.startswith("lib/"):
                        out_f = dst_p / name
                        out_f.parent.mkdir(parents=True, exist_ok=True)
                        out_f.write_bytes(zf.read(name))
                        if name.endswith(".so"):
                            extracted_so += 1
                            parts = name.split("/")
                            if len(parts) >= 3:
                                abis.add(parts[1])
                    elif name.startswith("res/"):
                        out_f = dst_p / name
                        out_f.parent.mkdir(parents=True, exist_ok=True)
                        out_f.write_bytes(zf.read(name))
                    elif "/" not in name and name.startswith("classes") and name.endswith(".dex"):
                        (dst_p / name).write_bytes(zf.read(name))
                        dex_files.append(name)
                    elif name == "resources.arsc":
                        (dst_p / "resources.arsc").write_bytes(zf.read(name))
                        has_arsc = True
                    elif name == "AndroidManifest.xml":
                        (dst_p / "AndroidManifest.xml").write_bytes(zf.read(name))
                        has_manifest = True
                    elif name == "assets/private.tar":
                        try:
                            with tarfile.open(fileobj=io.BytesIO(zf.read(name))) as btf:
                                for member in btf.getmembers():
                                    if member.name.lstrip("./") == "sitecustomize.pyc":
                                        extr = btf.extractfile(member)
                                        if extr:
                                            (dst_p / "sitecustomize.pyc").write_bytes(extr.read())
                                        break
                        except Exception:
                            pass

        return {
            "target_dir": str(dst_p),
            "abis": sorted(abis),
            "extracted_so_count": extracted_so,
            "dex_files": sorted(dex_files),
            "has_arsc": has_arsc,
            "has_manifest": has_manifest,
            "python_version": _detect_runtime_python_version(dst_p),
        }

    @staticmethod
    def apply_android_compat_patches(applibs_dir: Union[str, Path]) -> List[str]:
        """Patches known Python UI dependencies inside _applibs for Android Kivy runtime compatibility."""
        target = Path(applibs_dir)
        patched: List[str] = []

        kmd_init = target / "kivymd" / "__init__.py"
        if kmd_init.is_file():
            txt = kmd_init.read_text(encoding="utf-8", errors="ignore")
            import re as _re
            new_txt, n_sub = _re.subn(
                r'kivy\.require\(\s*["\']2\.[3-9]\.\d+["\']\s*\)',
                'pass  # patched by pureapk for Android Kivy 2.2 runtime',
                txt,
            )
            if n_sub > 0:
                kmd_init.write_text(new_txt, encoding="utf-8")
                patched.append("kivymd/__init__.py")

        myc_quant = target / "materialyoucolor" / "quantize" / "__init__.py"
        if myc_quant.is_file():
            myc_quant.write_text(
                '"""Pure-Python safe fallback for Android runtime without native C++ celebi extension."""\n'
                'try:\n'
                '    from .celebi import QuantizeCelebi, ImageQuantizeCelebi\n'
                'except Exception:\n'
                '    QuantizeCelebi = None\n'
                '    ImageQuantizeCelebi = None\n',
                encoding="utf-8",
            )
            patched.append("materialyoucolor/quantize/__init__.py")

        plat_utils = target / "materialyoucolor" / "utils" / "platform_utils.py"
        if plat_utils.is_file():
            txt = plat_utils.read_text(encoding="utf-8", errors="ignore")
            bad_block = (
                'if _is_android:\n'
                '    from android import mActivity\n'
                '    from jnius import autoclass\n'
                '\n'
                '    Integer = autoclass("java.lang.Integer")\n'
                '    BuildVERSION = autoclass("android.os.Build$VERSION")\n'
                '    context = mActivity.getApplicationContext()\n'
                '    WallpaperManager = autoclass("android.app.WallpaperManager").getInstance(mActivity)'
            )
            safe_block = (
                'Integer = None\n'
                'BuildVERSION = None\n'
                'context = None\n'
                'WallpaperManager = None\n'
                'if _is_android:\n'
                '    try:\n'
                '        from android import mActivity\n'
                '        from jnius import autoclass\n'
                '        if mActivity is not None:\n'
                '            Integer = autoclass("java.lang.Integer")\n'
                '            BuildVERSION = autoclass("android.os.Build$VERSION")\n'
                '            context = mActivity.getApplicationContext()\n'
                '            WallpaperManager = autoclass("android.app.WallpaperManager").getInstance(mActivity)\n'
                '    except Exception:\n'
                '        pass'
            )
            if bad_block in txt:
                plat_utils.write_text(txt.replace(bad_block, safe_block), encoding="utf-8")
                patched.append("materialyoucolor/utils/platform_utils.py")

        return patched

    @staticmethod
    def _find_site_packages(explicit_dir: Optional[Union[str, Path]] = None) -> Optional[Path]:
        import site as _site
        import sys as _sys

        if explicit_dir:
            p = Path(explicit_dir)
            if p.is_dir():
                return p
        prefix_p = Path(_sys.prefix)
        for cand in (
            prefix_p / "Lib" / "site-packages",
            prefix_p / "lib" / f"python{_sys.version_info[0]}.{_sys.version_info[1]}" / "site-packages",
        ):
            if cand.is_dir():
                return cand
        for raw in _site.getsitepackages():
            p = Path(raw)
            if p.is_dir() and "site-packages" in p.name.lower():
                return p
        return Path(__file__).resolve().parent.parent

    @staticmethod
    def ensure_android_shim(applibs_dir: Union[str, Path]) -> bool:
        """Creates a lightweight pure-Python `android` + `android.permissions` shim inside `_applibs/android` if absent."""
        android_dir = Path(applibs_dir) / "android"
        if android_dir.exists():
            return False
        android_dir.mkdir(parents=True, exist_ok=True)
        (android_dir / "__init__.py").write_text(
            '"""Pure-Python android compatibility package generated by pureapk."""\n'
            'api_version = 29\n'
            'try:\n'
            '    from jnius import autoclass\n'
            '    PythonActivity = autoclass("org.kivy.android.PythonActivity")\n'
            '    _init_act = getattr(PythonActivity, "mActivity", None)\n'
            '    if _init_act is not None:\n'
            '        globals()["mActivity"] = _init_act\n'
            '        globals()["activity"] = _init_act\n'
            'except Exception:\n'
            '    PythonActivity = None\n'
            'try:\n'
            '    from jnius import autoclass\n'
            '    api_version = int(autoclass("android.os.Build$VERSION").SDK_INT)\n'
            'except Exception:\n'
            '    api_version = 29\n'
            '\n'
            'def to_jint(val):\n'
            '    """Converts unsigned 32-bit Android flags/ARGB ints into signed Java int range."""\n'
            '    masked = int(val) & 0xFFFFFFFF\n'
            '    return masked - 0x100000000 if masked >= 0x80000000 else masked\n'
            '\n'
            'def remove_presplash(*args, **kwargs):\n'
            '    pass\n'
            '\n'
            'hide_presplash = remove_presplash\n'
            '\n'
            'def run_on_ui_thread(func):\n'
            '    try:\n'
            '        from .runnable import run_on_ui_thread as _rt\n'
            '        return _rt(func)\n'
            '    except Exception:\n'
            '        return func\n'
            '\n'
            'def set_system_bars_color(argb_color=0xFF0A0D14, light_status=False, light_nav=False, nav_color=None):\n'
            '    """Safely themes Android status and navigation bar colors on UI thread."""\n'
            '    def _apply():\n'
            '        try:\n'
            '            from jnius import autoclass\n'
            '            act = getattr(autoclass("org.kivy.android.PythonActivity"), "mActivity", None)\n'
            '            win = act.getWindow() if act else None\n'
            '            if not win:\n'
            '                return\n'
            '            win.clearFlags(to_jint(0x04000000))\n'
            '            win.addFlags(to_jint(0x80000000))\n'
            '            win.setStatusBarColor(to_jint(argb_color))\n'
            '            win.setNavigationBarColor(to_jint(argb_color if nav_color is None else nav_color))\n'
            '            decor = win.getDecorView()\n'
            '            if decor:\n'
            '                vis = int(decor.getSystemUiVisibility()) & ~0x2010\n'
            '                if light_status:\n'
            '                    vis |= 0x2000\n'
            '                if light_nav:\n'
            '                    vis |= 0x10\n'
            '                decor.setSystemUiVisibility(to_jint(vis))\n'
            '        except Exception:\n'
            '            pass\n'
            '    run_on_ui_thread(_apply)()\n'
            '\n'
            'def __getattr__(name):\n'
            '    if name in ("mActivity", "activity"):\n'
            '        try:\n'
            '            from jnius import autoclass\n'
            '            act = getattr(autoclass("org.kivy.android.PythonActivity"), "mActivity", None)\n'
            '            if act is not None:\n'
            '                globals()["mActivity"] = act\n'
            '                globals()["activity"] = act\n'
            '            return act\n'
            '        except Exception:\n'
            '            return None\n'
            '    raise AttributeError(name)\n',
            encoding="utf-8",
        )
        (android_dir / "runnable.py").write_text(
            '"""Android UI thread runner shim via PyJNIus."""\n'
            'import threading\n'
            'try:\n'
            '    from jnius import PythonJavaClass, autoclass, java_method\n'
            '    PythonActivity = autoclass("org.kivy.android.PythonActivity")\n'
            '    _HAS_JNIUS = True\n'
            'except Exception:\n'
            '    _HAS_JNIUS = False\n'
            '\n'
            '_RUNNABLE_LOCK = threading.Lock()\n'
            '_ACTIVE_RUNNABLES = set()\n'
            '\n'
            'if _HAS_JNIUS:\n'
            '    class _Runnable(PythonJavaClass):\n'
            '        __javacontext__ = "app"\n'
            '        __javainterfaces__ = ["java/lang/Runnable"]\n'
            '        def __init__(self, func, args, kwargs):\n'
            '            super().__init__()\n'
            '            self.func, self.args, self.kwargs = func, args, kwargs\n'
            '        @java_method("()V")\n'
            '        def run(self):\n'
            '            try:\n'
            '                self.func(*self.args, **self.kwargs)\n'
            '            except Exception:\n'
            '                import traceback\n'
            '                traceback.print_exc()\n'
            '            finally:\n'
            '                with _RUNNABLE_LOCK:\n'
            '                    _ACTIVE_RUNNABLES.discard(self)\n'
            '    def run_on_ui_thread(func):\n'
            '        def wrapper(*args, **kwargs):\n'
            '            act = getattr(PythonActivity, "mActivity", None)\n'
            '            if act is not None:\n'
            '                runner = _Runnable(func, args, kwargs)\n'
            '                # Retain strong Python reference until Android UI looper executes run()\n'
            '                with _RUNNABLE_LOCK:\n'
            '                    _ACTIVE_RUNNABLES.add(runner)\n'
            '                try:\n'
            '                    act.runOnUiThread(runner)\n'
            '                except Exception:\n'
            '                    with _RUNNABLE_LOCK:\n'
            '                        _ACTIVE_RUNNABLES.discard(runner)\n'
            '                    raise\n'
            '            else:\n'
            '                func(*args, **kwargs)\n'
            '        return wrapper\n'
            'else:\n'
            '    def run_on_ui_thread(func):\n'
            '        return func\n',
            encoding="utf-8",
        )
        (android_dir / "activity.py").write_text(
            '"""Android Activity lifecycle helper shim."""\n'
            '_callbacks = {}\n'
            'def bind(**kwargs):\n'
            '    for k, fn in kwargs.items():\n'
            '        _callbacks.setdefault(k, []).append(fn)\n'
            'def unbind(**kwargs):\n'
            '    for k, fn in kwargs.items():\n'
            '        if k in _callbacks and fn in _callbacks[k]:\n'
            '            _callbacks[k].remove(fn)\n',
            encoding="utf-8",
        )
        (android_dir / "permissions.py").write_text(
            '"""Android runtime permissions shim via PyJNIus."""\n'
            'import threading\n'
            'from typing import Callable, List, Optional\n'
            'try:\n'
            '    from jnius import PythonJavaClass, autoclass, java_method\n'
            '    PythonActivity = autoclass("org.kivy.android.PythonActivity")\n'
            '    PackageManager = autoclass("android.content.pm.PackageManager")\n'
            '    _HAS_JNIUS = True\n'
            'except Exception:\n'
            '    _HAS_JNIUS = False\n'
            '\n'
            'class Permission:\n'
            '    CAMERA = "android.permission.CAMERA"\n'
            '    READ_EXTERNAL_STORAGE = "android.permission.READ_EXTERNAL_STORAGE"\n'
            '    WRITE_EXTERNAL_STORAGE = "android.permission.WRITE_EXTERNAL_STORAGE"\n'
            '    MANAGE_EXTERNAL_STORAGE = "android.permission.MANAGE_EXTERNAL_STORAGE"\n'
            '    RECORD_AUDIO = "android.permission.RECORD_AUDIO"\n'
            '    ACCESS_FINE_LOCATION = "android.permission.ACCESS_FINE_LOCATION"\n'
            '    ACCESS_COARSE_LOCATION = "android.permission.ACCESS_COARSE_LOCATION"\n'
            '\n'
            'def check_permission(permission: str) -> bool:\n'
            '    if not _HAS_JNIUS:\n'
            '        return True\n'
            '    try:\n'
            '        act = getattr(PythonActivity, "mActivity", None)\n'
            '        if not act:\n'
            '            return False\n'
            '        return act.checkSelfPermission(permission) == PackageManager.PERMISSION_GRANTED\n'
            '    except Exception:\n'
            '        return False\n'
            '\n'
            '_CB_LOCK = threading.Lock()\n'
            '_ACTIVE_CALLBACKS = set()\n'
            '_active_callbacks = _ACTIVE_CALLBACKS\n'
            '\n'
            'def request_permissions(permissions: List[str], callback: Optional[Callable[[List[str], List[bool]], None]] = None) -> None:\n'
            '    if not _HAS_JNIUS:\n'
            '        if callback:\n'
            '            callback(permissions, [True] * len(permissions))\n'
            '        return\n'
            '    act = getattr(PythonActivity, "mActivity", None)\n'
            '    if not act:\n'
            '        if callback:\n'
            '            callback(permissions, [False] * len(permissions))\n'
            '        return\n'
            '    missing = [p for p in permissions if not check_permission(p)]\n'
            '    if not missing:\n'
            '        if callback:\n'
            '            callback(permissions, [True] * len(permissions))\n'
            '        return\n'
            '    class _Cb(PythonJavaClass):\n'
            '        __javacontext__ = "app"\n'
            '        __javainterfaces__ = ["org/kivy/android/PythonActivity$PermissionsCallback"]\n'
            '        def __init__(self, fn):\n'
            '            super().__init__()\n'
            '            self.fn = fn\n'
            '        @java_method("(I[Ljava/lang/String;[I)V")\n'
            '        def onRequestPermissionsResult(self, code, perms, grants):\n'
            '            try:\n'
            '                if self.fn:\n'
            '                    self.fn(list(perms), [g == PackageManager.PERMISSION_GRANTED for g in grants])\n'
            '            except Exception:\n'
            '                import traceback\n'
            '                traceback.print_exc()\n'
            '            finally:\n'
            '                with _CB_LOCK:\n'
            '                    _ACTIVE_CALLBACKS.discard(self)\n'
            '    inst = _Cb(callback)\n'
            '    try:\n'
            '        with _CB_LOCK:\n'
            '            _ACTIVE_CALLBACKS.add(inst)\n'
            '        if hasattr(act, "addPermissionsCallback"):\n'
            '            act.addPermissionsCallback(inst)\n'
            '        elif hasattr(PythonActivity, "addPermissionsCallback"):\n'
            '            PythonActivity.addPermissionsCallback(inst)\n'
            '    except Exception:\n'
            '        pass\n'
            '    try:\n'
            '        act.requestPermissions(missing, 1001)\n'
            '    except Exception:\n'
            '        with _CB_LOCK:\n'
            '            _ACTIVE_CALLBACKS.discard(inst)\n'
            '        raise\n',
            encoding="utf-8",
        )
        return True

    @staticmethod
    def bundle_packages(
        applibs_dir: Union[str, Path],
        packages: Sequence[str],
        site_packages: Optional[Union[str, Path]] = None,
        patch_android_compat: bool = True,
        strip_host_binaries: bool = True,
    ) -> Dict[str, Any]:
        """Bundles installed pure-Python packages/modules into `_applibs` with Android compat patches."""
        import importlib.util as _iu
        import shutil as _shutil

        dst = Path(applibs_dir)
        dst.mkdir(parents=True, exist_ok=True)
        sp = KivyAppHelper._find_site_packages(site_packages)
        bundled: List[str] = []
        missing: List[str] = []
        stripped = 0

        ignore_globs = ["__pycache__", "*.pyc", "*.dist-info", "*.egg-info"]
        if strip_host_binaries:
            ignore_globs.extend(["*.pyd", "*.dll", "*.exe", "*.dylib"])
        ignore_fn = _shutil.ignore_patterns(*ignore_globs)

        for raw_name in packages:
            pkg_name = raw_name.strip().replace("-", "_")
            if not pkg_name:
                continue
            pkg_dir = (sp / pkg_name) if sp else None
            mod_file = (sp / f"{pkg_name}.py") if sp else None
            # Require __init__.py to treat a site-packages folder as a regular package immediately,
            # so leftover orphan directories from old wheels cannot shadow editable/active installs.
            has_pkg = pkg_dir is not None and pkg_dir.is_dir() and (pkg_dir / "__init__.py").is_file()
            has_mod = mod_file is not None and mod_file.is_file()
            if not has_pkg and not has_mod:
                spec = _iu.find_spec(pkg_name)
                if spec and spec.origin and spec.origin != "namespace":
                    origin_p = Path(spec.origin)
                    if origin_p.name == "__init__.py":
                        pkg_dir = origin_p.parent
                        has_pkg = True
                    elif origin_p.suffix == ".py":
                        mod_file = origin_p
                        has_mod = True
                if not has_pkg and not has_mod and pkg_dir is not None and pkg_dir.is_dir() and any(pkg_dir.rglob("*.py")):
                    has_pkg = True

            if has_pkg and pkg_dir is not None and pkg_dir.is_dir():
                _shutil.copytree(pkg_dir, dst / pkg_name, dirs_exist_ok=True, ignore=ignore_fn)
                bundled.append(pkg_name)
            elif has_mod and mod_file is not None and mod_file.is_file():
                _shutil.copy2(mod_file, dst / f"{pkg_name}.py")
                bundled.append(f"{pkg_name}.py")
            else:
                missing.append(pkg_name)

        if strip_host_binaries:
            for ext in ("*.pyd", "*.dll", "*.exe", "*.dylib"):
                for f in dst.rglob(ext):
                    try:
                        f.unlink()
                        stripped += 1
                    except Exception:
                        pass

        patched = KivyAppHelper.apply_android_compat_patches(dst) if patch_android_compat else []
        return {
            "bundled": bundled,
            "missing": missing,
            "patched": patched,
            "stripped_binaries": stripped,
            "site_packages": str(sp) if sp else None,
        }

    @staticmethod
    def pack_app(
        source_dir: Union[str, Path],
        output_apk: Union[str, Path],
        package_name: Optional[str] = None,
        app_title: Optional[str] = None,
        release: bool = False,
        channel: Optional[str] = None,
        orientation: Optional[str] = None,
        keystore: Optional[Union[str, Path]] = None,
        password: str = "",
        alias: Optional[str] = None,
        runtime_apk: Optional[Union[str, Path]] = None,
        skeleton: bool = False,
        *,
        version_code: Optional[int] = None,
        version_name: Optional[str] = None,
        permissions: Optional[Sequence[str]] = None,
        request_legacy_external_storage: Optional[bool] = None,
        min_sdk: Optional[int] = None,
        target_sdk: Optional[int] = None,
        packages: Optional[Sequence[str]] = None,
        seed_android_shim: bool = False,
        site_packages: Optional[Union[str, Path]] = None,
    ) -> None:
        """Packs a Kivy project directory into a standard Android APK."""
        _pack_mobile_python_app(
            source_dir,
            output_apk,
            default_title="Kivy App",
            default_pkg="org.kivy.app",
            default_orient="portrait",
            manifest_fn=KivyAppHelper.generate_manifest_xml,
            runtime_resolver=KivyAppHelper.ensure_runtime,
            framework_name="kivy",
            package_name=package_name,
            app_title=app_title,
            release=release,
            channel=channel,
            orientation=orientation,
            keystore=keystore,
            password=password,
            alias=alias,
            runtime_apk=runtime_apk,
            skeleton=skeleton,
            version_code=version_code,
            version_name=version_name,
            permissions=permissions,
            request_legacy_external_storage=request_legacy_external_storage,
            min_sdk=min_sdk,
            target_sdk=target_sdk,
            packages=packages,
            seed_android_shim=seed_android_shim,
            site_packages=site_packages,
        )





class PygameAppHelper:

    """Helper utilities and template generators for Pygame Android applications."""

    __slots__ = ()

    @staticmethod
    def ensure_pygame_shim(applibs_dir: Union[str, Path]) -> bool:
        from pureapk._pygame_shim import ensure_pygame_shim as _seed_pg

        return _seed_pg(Path(applibs_dir))



    @staticmethod
    def generate_manifest_xml(
        package_name: str,
        app_title: str,
        version_code: int = 1,
        version_name: str = "0.1",
        orientation: str = "landscape",
        has_icon: bool = False,
    ) -> str:
        icon_attr = '\n        android:icon="@mipmap/ic_launcher"' if has_icon else ""
        return f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{package_name}"
    android:versionCode="{version_code}"
    android:versionName="{version_name}">

    <uses-sdk android:minSdkVersion="21" android:targetSdkVersion="34" />
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.VIBRATE" />
    <uses-feature android:glEsVersion="0x00020000" android:required="true" />

    <application
        android:label="{app_title}"{icon_attr}
        android:extractNativeLibs="true"
        android:hardwareAccelerated="true">
        <activity
            android:name="org.renpy.android.PythonSDLActivity"
            android:label="{app_title}"
            android:screenOrientation="{orientation}"
            android:configChanges="keyboard|keyboardHidden|orientation|screenSize"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
"""



    @staticmethod

    def generate_buildozer_spec(

        title: str = "Pygame App",

        package_name: str = "pygameapp",

        package_domain: str = "org.pygame",

        orientation: str = "landscape",

    ) -> str:

        return f"""[app]

title = {title}

package.name = {package_name}

package.domain = {package_domain}

source.dir = .

source.include_exts = py,png,jpg,ogg,wav,mp3,ttf,json

version = 0.1

requirements = python3,pygame

orientation = {orientation}

android.minapi = 21

android.sdk = 34

android.ndk = 25b

android.archs = arm64-v8a, armeabi-v7a

android.permissions = INTERNET,VIBRATE

"""



    @staticmethod

    def init_project(target_dir: Union[str, Path], title: str = "Pygame App") -> None:

        path = Path(target_dir)

        path.mkdir(parents=True, exist_ok=True)

        main_py = path / "main.py"

        if not main_py.exists():

            main_py.write_text(

                "import pygame\n"

                "import sys\n\n"

                "pygame.init()\n"

                "screen = pygame.display.set_mode((800, 600))\n"

                f"pygame.display.set_caption('{title}')\n"

                "clock = pygame.time.Clock()\n\n"

                "running = True\n"

                "while running:\n"

                "    for event in pygame.event.get():\n"

                "        if event.type == pygame.QUIT:\n"

                "            running = False\n"

                "    screen.fill((30, 30, 30))\n"

                "    pygame.display.flip()\n"

                "    clock.tick(60)\n"

                "pygame.quit()\n"

                "sys.exit()\n",

                encoding="utf-8",

            )

        spec = path / "buildozer.spec"

        if not spec.exists():

            spec.write_text(PygameAppHelper.generate_buildozer_spec(title=title), encoding="utf-8")



    @staticmethod
    def ensure_runtime(
        cache_dir: Optional[Union[str, Path]] = None,
        download: bool = True,
    ) -> Optional[Path]:
        """Resolves a Pygame-capable Android runtime APK or falls back to the base SDL2/Python runtime."""
        env_pg = os.environ.get("PUREAPK_PYGAME_RUNTIME_APK")
        if env_pg:
            p = Path(env_pg)
            if p.exists():
                return p
        base_cache = Path(cache_dir) if cache_dir else (Path.home() / ".pureapk" / "runtime")
        cached_pg = base_cache / "pygame-runtime-py310.apk"
        if cached_pg.is_file() and cached_pg.stat().st_size > 1_000_000:
            return cached_pg
        return KivyAppHelper.ensure_runtime(cache_dir=cache_dir, download=download)

    @staticmethod
    def pack_app(
        source_dir: Union[str, Path],
        output_apk: Union[str, Path],
        package_name: Optional[str] = None,
        app_title: Optional[str] = None,
        release: bool = False,
        channel: Optional[str] = None,
        orientation: Optional[str] = None,
        keystore: Optional[Union[str, Path]] = None,
        password: str = "",
        alias: Optional[str] = None,
        runtime_apk: Optional[Union[str, Path]] = None,
        skeleton: bool = False,
        *,
        version_code: Optional[int] = None,
        version_name: Optional[str] = None,
        permissions: Optional[Sequence[str]] = None,
        request_legacy_external_storage: Optional[bool] = None,
        min_sdk: Optional[int] = None,
        target_sdk: Optional[int] = None,
        packages: Optional[Sequence[str]] = None,
        seed_android_shim: bool = False,
        site_packages: Optional[Union[str, Path]] = None,
    ) -> None:
        """Packs a Pygame project directory into a standard Android APK with full parity."""
        _pack_mobile_python_app(
            source_dir,
            output_apk,
            default_title="Pygame App",
            default_pkg="org.pygame.app",
            default_orient="landscape",
            manifest_fn=PygameAppHelper.generate_manifest_xml,
            runtime_resolver=PygameAppHelper.ensure_runtime,
            framework_name="pygame",
            package_name=package_name,
            app_title=app_title,
            release=release,
            channel=channel,
            orientation=orientation,
            keystore=keystore,
            password=password,
            alias=alias,
            runtime_apk=runtime_apk,
            skeleton=skeleton,
            version_code=version_code,
            version_name=version_name,
            permissions=permissions,
            request_legacy_external_storage=request_legacy_external_storage,
            min_sdk=min_sdk,
            target_sdk=target_sdk,
            packages=packages,
            seed_android_shim=seed_android_shim,
            site_packages=site_packages,
        )





class FletAppHelper:

    """Helper utilities and template generators for Flet (Flutter/Python) mobile applications."""



    __slots__ = ()



    @staticmethod

    def generate_manifest_xml(

        package_name: str,

        app_title: str,

        version_code: int = 1,

        version_name: str = "0.1",

        orientation: str = "sensor",
        has_icon: bool = False,
    ) -> str:

        icon_attr = '\n        android:icon="@mipmap/ic_launcher"' if has_icon else ""
        return f"""<?xml version="1.0" encoding="utf-8"?>

<manifest xmlns:android="http://schemas.android.com/apk/res/android"

    package="{package_name}"

    android:versionCode="{version_code}"

    android:versionName="{version_name}">



    <uses-sdk android:minSdkVersion="21" android:targetSdkVersion="34" />

    <uses-permission android:name="android.permission.INTERNET" />



    <application

        android:label="{app_title}"

        {icon_attr}

        android:hardwareAccelerated="true">

        <activity

            android:name="io.flet.FletActivity"

            android:label="{app_title}"

            android:screenOrientation="{orientation}"

            android:configChanges="orientation|keyboardHidden|keyboard|screenSize|locale|layoutDirection|fontScale|screenLayout|density|uiMode"

            android:hardwareAccelerated="true"

            android:windowSoftInputMode="adjustResize"

            android:exported="true">

            <intent-filter>

                <action android:name="android.intent.action.MAIN" />

                <category android:name="android.intent.category.LAUNCHER" />

            </intent-filter>

        </activity>

    </application>

</manifest>

"""



    @staticmethod

    def init_project(target_dir: Union[str, Path], title: str = "Flet App") -> None:

        path = Path(target_dir)

        path.mkdir(parents=True, exist_ok=True)

        main_py = path / "main.py"

        if not main_py.exists():

            main_py.write_text(

                "import flet as ft\n\n"

                "def main(page: ft.Page):\n"

                f"    page.title = '{title}'\n"

                "    page.vertical_alignment = ft.MainAxisAlignment.CENTER\n"

                "    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER\n\n"

                "    txt_number = ft.TextField(value='0', text_align=ft.TextAlign.RIGHT, width=100)\n\n"

                "    def minus_click(e):\n"

                "        txt_number.value = str(int(txt_number.value) - 1)\n"

                "        page.update()\n\n"

                "    def plus_click(e):\n"

                "        txt_number.value = str(int(txt_number.value) + 1)\n"

                "        page.update()\n\n"

                "    page.add(\n"

                "        ft.Row(\n"

                "            [\n"

                "                ft.IconButton(ft.icons.REMOVE, on_click=minus_click),\n"

                "                txt_number,\n"

                "                ft.IconButton(ft.icons.ADD, on_click=plus_click),\n"

                "            ],\n"

                "            alignment=ft.MainAxisAlignment.CENTER,\n"

                "        )\n"

                "    )\n\n"

                "if __name__ == '__main__':\n"

                "    ft.app(target=main)\n",

                encoding="utf-8",

            )



    @staticmethod

    def pack_app(

        source_dir: Union[str, Path],

        output_apk: Union[str, Path],

        package_name: Optional[str] = None,

        app_title: str = "Flet App",

        release: bool = False,

        channel: Optional[str] = None,
        keystore: Optional[Union[str, Path]] = None, password: str = "", alias: Optional[str] = None) -> None:

        from pureapk.builder import APKBuilder

        from pureapk.stores import ReleaseHelper

        src = Path(source_dir)

        has_icon = False
        res_dir = src / "res"
        if res_dir.is_dir():
            for _, _, files in os.walk(res_dir):
                if any(f.startswith("ic_launcher") or f.endswith((".png", ".webp")) for f in files):
                    has_icon = True
                    break

        builder = APKBuilder(
            output_apk,
            auto_axml=True,
            auto_dex=True,
            auto_resources=True,
            sign=True,
            compile_py=True,
            keystore_path=keystore,
            keystore_password=password,
            key_alias=alias or ("release" if (release or keystore) else "androiddebugkey"),
        )

        manifest_path = src / "AndroidManifest.xml"

        if manifest_path.exists():

            builder.add_file(manifest_path, "AndroidManifest.xml")

        else:

            manifest_str = FletAppHelper.generate_manifest_xml(package_name or "com.flet.app", app_title, has_icon=has_icon)

            if release:

                manifest_str = ReleaseHelper.sanitize_manifest_for_release(manifest_str)

            builder.add_bytes("AndroidManifest.xml", manifest_str.encode("utf-8"))



        _pack_framework_project(builder, src, channel=channel)

        builder.build()





class TogaAppHelper:

    """Helper utilities and template generators for BeeWare Toga (native UI) applications."""



    __slots__ = ()



    @staticmethod

    def generate_manifest_xml(

        package_name: str,

        app_title: str,

        version_code: int = 1,

        version_name: str = "0.1",

        orientation: str = "portrait",
        has_icon: bool = False,
    ) -> str:

        icon_attr = '\n        android:icon="@mipmap/ic_launcher"' if has_icon else ""
        return f"""<?xml version="1.0" encoding="utf-8"?>

<manifest xmlns:android="http://schemas.android.com/apk/res/android"

    package="{package_name}"

    android:versionCode="{version_code}"

    android:versionName="{version_name}">



    <uses-sdk android:minSdkVersion="21" android:targetSdkVersion="34" />

    <uses-permission android:name="android.permission.INTERNET" />



    <application

        android:label="{app_title}"

        {icon_attr}>

        <activity

            android:name="org.beeware.android.MainActivity"

            android:label="{app_title}"

            android:screenOrientation="{orientation}"

            android:exported="true">

            <intent-filter>

                <action android:name="android.intent.action.MAIN" />

                <category android:name="android.intent.category.LAUNCHER" />

            </intent-filter>

        </activity>

    </application>

</manifest>

"""



    @staticmethod

    def init_project(target_dir: Union[str, Path], title: str = "Toga App") -> None:

        path = Path(target_dir)

        path.mkdir(parents=True, exist_ok=True)

        app_py = path / "app.py"

        if not app_py.exists():

            app_py.write_text(

                "import toga\n"

                "from toga.style import Pack\n"

                "from toga.style.pack import COLUMN, ROW\n\n"

                f"def build(app):\n"

                "    box = toga.Box(style=Pack(direction=COLUMN, padding=20))\n"

                f"    label = toga.Label('Welcome to {title}!', style=Pack(padding=(0, 0, 10, 0)))\n"

                "    button = toga.Button('Click Me', on_press=lambda widget: app.main_window.info_dialog('Hello', 'Button pressed!'))\n"

                "    box.add(label)\n"

                "    box.add(button)\n"

                "    return box\n\n"

                "def main():\n"

                f"    return toga.App('{title}', 'org.beeware.app', startup=build)\n\n"

                "if __name__ == '__main__':\n"

                "    main().main_loop()\n",

                encoding="utf-8",

            )



    @staticmethod

    def pack_app(

        source_dir: Union[str, Path],

        output_apk: Union[str, Path],

        package_name: Optional[str] = None,

        app_title: str = "Toga App",

        release: bool = False,

        channel: Optional[str] = None,
        keystore: Optional[Union[str, Path]] = None, password: str = "", alias: Optional[str] = None) -> None:

        from pureapk.builder import APKBuilder

        from pureapk.stores import ReleaseHelper

        src = Path(source_dir)

        has_icon = False
        res_dir = src / "res"
        if res_dir.is_dir():
            for _, _, files in os.walk(res_dir):
                if any(f.startswith("ic_launcher") or f.endswith((".png", ".webp")) for f in files):
                    has_icon = True
                    break

        builder = APKBuilder(
            output_apk,
            auto_axml=True,
            auto_dex=True,
            auto_resources=True,
            sign=True,
            compile_py=True,
            keystore_path=keystore,
            keystore_password=password,
            key_alias=alias or ("release" if (release or keystore) else "androiddebugkey"),
        )

        manifest_path = src / "AndroidManifest.xml"

        if manifest_path.exists():

            builder.add_file(manifest_path, "AndroidManifest.xml")

        else:

            manifest_str = TogaAppHelper.generate_manifest_xml(package_name or "org.beeware.app", app_title, has_icon=has_icon)

            if release:

                manifest_str = ReleaseHelper.sanitize_manifest_for_release(manifest_str)

            builder.add_bytes("AndroidManifest.xml", manifest_str.encode("utf-8"))



        _pack_framework_project(builder, src, channel=channel)

        builder.build()





class RenPyAppHelper:

    """Helper utilities and template generators for Ren'Py visual novels."""



    __slots__ = ()



    @staticmethod

    def generate_manifest_xml(

        package_name: str,

        app_title: str,

        version_code: int = 1,

        version_name: str = "0.1",

        orientation: str = "landscape",
        has_icon: bool = False,
    ) -> str:

        icon_attr = '\n        android:icon="@mipmap/ic_launcher"' if has_icon else ""
        return f"""<?xml version="1.0" encoding="utf-8"?>

<manifest xmlns:android="http://schemas.android.com/apk/res/android"

    package="{package_name}"

    android:versionCode="{version_code}"

    android:versionName="{version_name}">



    <uses-sdk android:minSdkVersion="21" android:targetSdkVersion="34" />

    <uses-permission android:name="android.permission.INTERNET" />

    <uses-permission android:name="android.permission.VIBRATE" />



    <application

        android:label="{app_title}"

        {icon_attr}

        android:hardwareAccelerated="true">

        <activity

            android:name="org.renpy.android.PythonSDLActivity"

            android:label="{app_title}"

            android:screenOrientation="{orientation}"

            android:configChanges="keyboard|keyboardHidden|orientation|screenSize"

            android:exported="true">

            <intent-filter>

                <action android:name="android.intent.action.MAIN" />

                <category android:name="android.intent.category.LAUNCHER" />

            </intent-filter>

        </activity>

    </application>

</manifest>

"""



    @staticmethod

    def init_project(target_dir: Union[str, Path], title: str = "Visual Novel") -> None:

        path = Path(target_dir)

        game_dir = path / "game"

        game_dir.mkdir(parents=True, exist_ok=True)

        script_rpy = game_dir / "script.rpy"

        if not script_rpy.exists():

            script_rpy.write_text(

                "define e = Character('Eileen')\n\n"

                "label start:\n"

                f"    e 'Welcome to {title} on Android!'\n"

                "    e 'You created this game in pure Python without Android Studio.'\n"

                "    return\n",

                encoding="utf-8",

            )



    @staticmethod

    def pack_app(

        source_dir: Union[str, Path],

        output_apk: Union[str, Path],

        package_name: Optional[str] = None,

        app_title: str = "Visual Novel",

        release: bool = False,

        channel: Optional[str] = None,
        keystore: Optional[Union[str, Path]] = None, password: str = "", alias: Optional[str] = None) -> None:

        from pureapk.builder import APKBuilder

        from pureapk.stores import ReleaseHelper

        src = Path(source_dir)

        has_icon = False
        res_dir = src / "res"
        if res_dir.is_dir():
            for _, _, files in os.walk(res_dir):
                if any(f.startswith("ic_launcher") or f.endswith((".png", ".webp")) for f in files):
                    has_icon = True
                    break

        builder = APKBuilder(
            output_apk,
            auto_axml=True,
            auto_dex=True,
            auto_resources=True,
            sign=True,
            compile_py=True,
            keystore_path=keystore,
            keystore_password=password,
            key_alias=alias or ("release" if (release or keystore) else "androiddebugkey"),
        )

        manifest_path = src / "AndroidManifest.xml"

        if manifest_path.exists():

            builder.add_file(manifest_path, "AndroidManifest.xml")

        else:

            manifest_str = RenPyAppHelper.generate_manifest_xml(package_name or "org.renpy.game", app_title, has_icon=has_icon)

            if release:

                manifest_str = ReleaseHelper.sanitize_manifest_for_release(manifest_str)

            builder.add_bytes("AndroidManifest.xml", manifest_str.encode("utf-8"))



        _pack_framework_project(builder, src, channel=channel)

        builder.build()





class WebViewAppHelper:

    """Helper utilities and template generators for Python + HTML5/CSS/JS WebView applications."""



    __slots__ = ()



    @staticmethod

    def generate_manifest_xml(

        package_name: str,

        app_title: str,

        version_code: int = 1,

        version_name: str = "0.1",

        orientation: str = "sensor",
        has_icon: bool = False,
    ) -> str:

        icon_attr = '\n        android:icon="@mipmap/ic_launcher"' if has_icon else ""
        return f"""<?xml version="1.0" encoding="utf-8"?>

<manifest xmlns:android="http://schemas.android.com/apk/res/android"

    package="{package_name}"

    android:versionCode="{version_code}"

    android:versionName="{version_name}">



    <uses-sdk android:minSdkVersion="21" android:targetSdkVersion="34" />

    <uses-permission android:name="android.permission.INTERNET" />



    <application

        android:label="{app_title}"

        {icon_attr}

        android:hardwareAccelerated="true">

        <activity

            android:name="android.webkit.WebViewActivity"

            android:label="{app_title}"

            android:screenOrientation="{orientation}"

            android:configChanges="orientation|screenSize"

            android:exported="true">

            <intent-filter>

                <action android:name="android.intent.action.MAIN" />

                <category android:name="android.intent.category.LAUNCHER" />

            </intent-filter>

        </activity>

    </application>

</manifest>

"""



    @staticmethod

    def init_project(target_dir: Union[str, Path], title: str = "WebView App") -> None:

        path = Path(target_dir)

        assets_dir = path / "assets"

        assets_dir.mkdir(parents=True, exist_ok=True)

        html_file = assets_dir / "index.html"

        if not html_file.exists():

            html_file.write_text(

                "<!DOCTYPE html>\n"

                "<html>\n"

                "<head>\n"

                "    <meta charset='utf-8'>\n"

                "    <meta name='viewport' content='width=device-width, initial-scale=1.0'>\n"

                f"    <title>{title}</title>\n"

                "    <style>\n"

                "        body { font-family: system-ui, sans-serif; background: #121212; color: #fff; display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 100vh; margin: 0; }\n"

                "        .card { background: #1e1e1e; padding: 2rem; border-radius: 12px; box-shadow: 0 4px 20px rgba(0,0,0,0.5); text-align: center; }\n"

                "        button { background: #6200ee; color: white; border: none; padding: 10px 20px; font-size: 16px; border-radius: 6px; cursor: pointer; margin-top: 1rem; }\n"

                "    </style>\n"

                "</head>\n"

                "<body>\n"

                "    <div class='card'>\n"

                f"        <h1>{title}</h1>\n"

                "        <p>Ultra-lightweight Python WebView Mobile Application</p>\n"

                "        <button onclick='alert(\"Clicked from Mobile!\")'>Click Me</button>\n"

                "    </div>\n"

                "</body>\n"

                "</html>\n",

                encoding="utf-8",

            )

        main_py = path / "main.py"

        if not main_py.exists():

            main_py.write_text('#!/usr/bin/env python3\nprint("Running WebView backend...")\n', encoding="utf-8")



    @staticmethod

    def pack_app(

        source_dir: Union[str, Path],

        output_apk: Union[str, Path],

        package_name: Optional[str] = None,

        app_title: str = "WebView App",

        release: bool = False,

        channel: Optional[str] = None,
        keystore: Optional[Union[str, Path]] = None, password: str = "", alias: Optional[str] = None) -> None:

        from pureapk.builder import APKBuilder

        from pureapk.stores import ReleaseHelper

        src = Path(source_dir)

        has_icon = False
        res_dir = src / "res"
        if res_dir.is_dir():
            for _, _, files in os.walk(res_dir):
                if any(f.startswith("ic_launcher") or f.endswith((".png", ".webp")) for f in files):
                    has_icon = True
                    break

        builder = APKBuilder(
            output_apk,
            auto_axml=True,
            auto_dex=True,
            auto_resources=True,
            sign=True,
            compile_py=True,
            keystore_path=keystore,
            keystore_password=password,
            key_alias=alias or ("release" if (release or keystore) else "androiddebugkey"),
        )

        manifest_path = src / "AndroidManifest.xml"

        if manifest_path.exists():

            builder.add_file(manifest_path, "AndroidManifest.xml")

        else:

            manifest_str = WebViewAppHelper.generate_manifest_xml(package_name or "com.webview.app", app_title, has_icon=has_icon)

            if release:

                manifest_str = ReleaseHelper.sanitize_manifest_for_release(manifest_str)

            builder.add_bytes("AndroidManifest.xml", manifest_str.encode("utf-8"))



        _pack_framework_project(builder, src, is_webview=True, channel=channel)

        builder.build()





class PySideAppHelper:

    """Helper utilities and template generators for Qt for Android (PySide6 / PyQt6) browser & desktop applications."""

    __slots__ = ()

    @staticmethod
    def ensure_qt_shim(applibs_dir: Union[str, Path]) -> bool:
        """Populates pure-Python PyQt6 / PySide6 / PyQt5 / PySide2 + QtWebEngine Android WebView modules."""
        from pureapk._qt_shim import ensure_qt_shim as _seed

        return _seed(applibs_dir)

    @staticmethod
    def ensure_runtime(
        cache_dir: Optional[Union[str, Path]] = None,
        download: bool = True,
    ) -> Optional[Path]:
        """Resolves a Qt runtime APK or falls back to the base Kivy/SDL2 Android Python runtime."""
        env_qt = os.environ.get("PUREAPK_PYSIDE_RUNTIME_APK") or os.environ.get("PUREAPK_QT_RUNTIME_APK")
        if env_qt:
            p = Path(env_qt)
            if p.exists():
                return p
        base_cache = Path(cache_dir) if cache_dir else (Path.home() / ".pureapk" / "runtime")
        cached_qt = base_cache / "pyside-runtime-py310.apk"
        if cached_qt.is_file() and cached_qt.stat().st_size > 1_000_000:
            return cached_qt
        return KivyAppHelper.ensure_runtime(cache_dir=cache_dir, download=download)

    @staticmethod
    def generate_manifest_xml(
        package_name: str,
        app_title: str,
        version_code: int = 1,
        version_name: str = "0.1",
        orientation: str = "unspecified",
        has_icon: bool = False,
        uses_cleartext_traffic: bool = True,
        window_soft_input_mode: str = "adjustResize",
    ) -> str:
        icon_attr = '\n        android:icon="@mipmap/ic_launcher"' if has_icon else ""
        cleartext_attr = '\n        android:usesCleartextTraffic="true"' if uses_cleartext_traffic else ""
        soft_attr = f'\n            android:windowSoftInputMode="{window_soft_input_mode}"' if window_soft_input_mode else ""
        return f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{package_name}"
    android:versionCode="{version_code}"
    android:versionName="{version_name}">

    <uses-sdk android:minSdkVersion="23" android:targetSdkVersion="34" />
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <uses-feature android:glEsVersion="0x00020000" android:required="true" />

    <application
        android:label="{app_title}"{icon_attr}{cleartext_attr}
        android:hardwareAccelerated="true">
        <activity
            android:name="org.qtproject.qt.android.bindings.QtActivity"
            android:label="{app_title}"
            android:screenOrientation="{orientation}"{soft_attr}
            android:configChanges="keyboard|keyboardHidden|orientation|screenSize|screenLayout|smallestScreenSize"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
            <meta-data android:name="android.app.lib_name" android:value="main" />
        </activity>
    </application>
</manifest>
"""

    @staticmethod
    def init_project(target_dir: Union[str, Path], title: str = "PySide App") -> None:
        path = Path(target_dir)
        path.mkdir(parents=True, exist_ok=True)
        main_py = path / "main.py"
        if not main_py.exists():
            main_py.write_text(
                "import sys\n"
                "try:\n"
                "    from PySide6.QtCore import QUrl\n"
                "    from PySide6.QtWidgets import QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton, QWidget\n"
                "    from PySide6.QtWebEngineWidgets import QWebEngineView\n"
                "except ImportError:\n"
                "    from PyQt6.QtCore import QUrl\n"
                "    from PyQt6.QtWidgets import QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton, QWidget\n"
                "    from PyQt6.QtWebEngineWidgets import QWebEngineView\n\n"
                "class MainWindow(QMainWindow):\n"
                "    def __init__(self):\n"
                "        super().__init__()\n"
                f"        self.setWindowTitle('{title}')\n"
                "        root = QWidget()\n"
                "        vbox = QVBoxLayout(root)\n"
                "        bar = QHBoxLayout()\n"
                "        self.url_bar = QLineEdit('https://example.com')\n"
                "        btn_go = QPushButton('Go')\n"
                "        bar.addWidget(self.url_bar, 1)\n"
                "        bar.addWidget(btn_go)\n"
                "        self.web = QWebEngineView()\n"
                "        btn_go.clicked.connect(lambda: self.web.load(QUrl.fromUserInput(self.url_bar.text())))\n"
                "        self.url_bar.returnPressed.connect(lambda: self.web.load(QUrl.fromUserInput(self.url_bar.text())))\n"
                "        vbox.addLayout(bar)\n"
                "        vbox.addWidget(self.web, 1)\n"
                "        self.setCentralWidget(root)\n"
                "        self.web.load(QUrl('https://example.com'))\n\n"
                "if __name__ == '__main__':\n"
                "    app = QApplication(sys.argv)\n"
                "    win = MainWindow()\n"
                "    win.show()\n"
                "    sys.exit(app.exec())\n",
                encoding="utf-8",
            )

    @staticmethod
    def pack_app(
        source_dir: Union[str, Path],
        output_apk: Union[str, Path],
        package_name: Optional[str] = None,
        app_title: Optional[str] = None,
        release: bool = False,
        channel: Optional[str] = None,
        orientation: Optional[str] = None,
        keystore: Optional[Union[str, Path]] = None,
        password: str = "",
        alias: Optional[str] = None,
        runtime_apk: Optional[Union[str, Path]] = None,
        skeleton: bool = False,
        *,
        version_code: Optional[int] = None,
        version_name: Optional[str] = None,
        permissions: Optional[Sequence[str]] = None,
        request_legacy_external_storage: Optional[bool] = None,
        min_sdk: Optional[int] = None,
        target_sdk: Optional[int] = None,
        packages: Optional[Sequence[str]] = None,
        seed_android_shim: bool = False,
        site_packages: Optional[Union[str, Path]] = None,
    ) -> None:
        """Packages a Qt (PySide6 / PyQt6) project into a standard Android APK with WebView support."""
        _pack_mobile_python_app(
            source_dir,
            output_apk,
            default_title=app_title or "PySide App",
            default_pkg=package_name or "org.qtproject.pysideapp",
            default_orient="unspecified",
            manifest_fn=PySideAppHelper.generate_manifest_xml,
            runtime_resolver=PySideAppHelper.ensure_runtime,
            framework_name="pyside",
            package_name=package_name,
            app_title=app_title,
            release=release,
            channel=channel,
            orientation=orientation,
            keystore=keystore,
            password=password,
            alias=alias,
            runtime_apk=runtime_apk,
            skeleton=skeleton,
            version_code=version_code,
            version_name=version_name,
            permissions=permissions,
            request_legacy_external_storage=request_legacy_external_storage,
            min_sdk=min_sdk,
            target_sdk=target_sdk,
            packages=packages,
            seed_android_shim=seed_android_shim,
            site_packages=site_packages,
        )





# Alias for PyQt applications

PyQtAppHelper = PySideAppHelper



