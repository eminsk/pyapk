"""Tests for Kivy and Pygame framework integration and detection."""

from __future__ import annotations

import io
from pathlib import Path
import zipfile
import pytest

from pureapk.apk import APK
from pureapk.cli import main
from pureapk.frameworks import FrameworkDetector, KivyAppHelper, PygameAppHelper
from tests.conftest import make_test_axml, make_test_dex


def test_framework_detector_kivy() -> None:
    files = ["lib/arm64-v8a/libkivy.so", "main.py", "app.kv"]
    activities = ["org.kivy.android.PythonActivity"]
    fw = FrameworkDetector.detect(files, activities)
    assert fw == "kivy"


def test_framework_detector_pygame() -> None:
    files = ["lib/arm64-v8a/libpygame.so", "main.py", "sound.ogg"]
    activities = ["org.renpy.android.PythonSDLActivity"]
    fw = FrameworkDetector.detect(files, activities)
    assert fw == "pygame"


def test_framework_detector_native() -> None:
    files = ["lib/arm64-v8a/libnative.so", "classes.dex"]
    activities = ["com.example.MainActivity"]
    fw = FrameworkDetector.detect(files, activities)
    assert fw == "native"


def test_kivy_apk_detection() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("AndroidManifest.xml", make_test_axml(activities=("org.kivy.android.PythonActivity",)))
        zf.writestr("classes.dex", make_test_dex())
        zf.writestr("lib/arm64-v8a/libkivy.so", b"\x7fELF_KIVY")
        zf.writestr("ui.kv", b"<RootWidget>:\n")

    with APK(buf.getvalue()) as apk:
        assert apk.framework == "kivy"
        assert apk.is_python_app is True
        info = apk.info()
        assert info["framework"] == "kivy"
        assert info["is_python_app"] is True


def test_pygame_apk_detection() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("AndroidManifest.xml", make_test_axml(activities=("org.renpy.android.PythonSDLActivity",)))
        zf.writestr("classes.dex", make_test_dex())
        zf.writestr("lib/arm64-v8a/libpygame.so", b"\x7fELF_PYGAME")

    with APK(buf.getvalue()) as apk:
        assert apk.framework == "pygame"
        assert apk.is_python_app is True


def test_kivy_scaffolding(tmp_path: Path) -> None:
    target = tmp_path / "kivy_project"
    KivyAppHelper.init_project(target, title="My Kivy Game")
    assert (target / "main.py").exists()
    assert (target / "buildozer.spec").exists()
    assert "kivy" in (target / "buildozer.spec").read_text(encoding="utf-8")

    manifest = KivyAppHelper.generate_manifest_xml("com.example.kivy", "My Kivy Game")
    assert "org.kivy.android.PythonActivity" in manifest
    assert "glEsVersion" in manifest


def test_pygame_scaffolding(tmp_path: Path) -> None:
    target = tmp_path / "pygame_project"
    PygameAppHelper.init_project(target, title="My Pygame Game")
    assert (target / "main.py").exists()
    assert (target / "buildozer.spec").exists()
    assert "pygame" in (target / "buildozer.spec").read_text(encoding="utf-8")

    manifest = PygameAppHelper.generate_manifest_xml("com.example.pygame", "My Pygame Game")
    assert "org.renpy.android.PythonSDLActivity" in manifest
    assert "glEsVersion" in manifest


def test_cli_init_kivy_and_pygame(tmp_path: Path) -> None:
    k_dir = str(tmp_path / "cli_kivy")
    p_dir = str(tmp_path / "cli_pygame")

    code_k = main(["init-kivy", k_dir, "--title", "CLI Kivy"])
    assert code_k == 0
    assert (tmp_path / "cli_kivy" / "buildozer.spec").exists()

    code_p = main(["init-pygame", p_dir, "--title", "CLI Pygame"])
    assert code_p == 0
    assert (tmp_path / "cli_pygame" / "buildozer.spec").exists()


def test_pack_kivy_and_pygame(tmp_path: Path) -> None:
    k_dir = tmp_path / "kivy_pack_src"
    p_dir = tmp_path / "pygame_pack_src"
    KivyAppHelper.init_project(k_dir, title="PackKivy")
    PygameAppHelper.init_project(p_dir, title="PackPygame")

    k_apk = tmp_path / "kivy_out.apk"
    p_apk = tmp_path / "pygame_out.apk"

    KivyAppHelper.pack_app(k_dir, k_apk, app_title="PackKivy")
    assert k_apk.exists()
    with APK(k_apk) as apk:
        assert "assets/private.tar" in apk.filenames
        assert "AndroidManifest.xml" in apk.filenames

    PygameAppHelper.pack_app(p_dir, p_apk, app_title="PackPygame")
    assert p_apk.exists()
    with APK(p_apk) as apk:
        assert "assets/private.tar" in apk.filenames
        assert "AndroidManifest.xml" in apk.filenames


def test_cli_pack_kivy_and_pygame(tmp_path: Path) -> None:
    k_dir = tmp_path / "cli_k_src"
    p_dir = tmp_path / "cli_p_src"
    KivyAppHelper.init_project(k_dir)
    PygameAppHelper.init_project(p_dir)

    k_apk = str(tmp_path / "cli_k.apk")
    p_apk = str(tmp_path / "cli_p.apk")

    code_k = main(["pack-kivy", str(k_dir), "-o", k_apk, "--title", "KivyCLI"])
    assert code_k == 0
    assert Path(k_apk).exists()

    code_p = main(["pack-pygame", str(p_dir), "-o", p_apk, "--title", "PygameCLI"])
    assert code_p == 0
    assert Path(p_apk).exists()


def test_flet_toga_renpy_webview_helpers(tmp_path: Path) -> None:
    from pureapk.frameworks import FletAppHelper, TogaAppHelper, RenPyAppHelper, WebViewAppHelper

    # Flet
    f_dir = tmp_path / "flet_proj"
    f_apk = tmp_path / "flet.apk"
    FletAppHelper.init_project(f_dir, title="MyFlet")
    assert (f_dir / "main.py").exists()
    FletAppHelper.pack_app(f_dir, f_apk, app_title="MyFlet", release=True)
    assert f_apk.exists()

    # Toga
    t_dir = tmp_path / "toga_proj"
    t_apk = tmp_path / "toga.apk"
    TogaAppHelper.init_project(t_dir, title="MyToga")
    assert (t_dir / "app.py").exists()
    TogaAppHelper.pack_app(t_dir, t_apk, app_title="MyToga", release=True)
    assert t_apk.exists()

    # Ren'Py
    r_dir = tmp_path / "renpy_proj"
    r_apk = tmp_path / "renpy.apk"
    RenPyAppHelper.init_project(r_dir, title="MyNovel")
    assert (r_dir / "game" / "script.rpy").exists()
    RenPyAppHelper.pack_app(r_dir, r_apk, app_title="MyNovel", release=True)
    assert r_apk.exists()

    # WebView
    w_dir = tmp_path / "web_proj"
    w_apk = tmp_path / "webview.apk"
    WebViewAppHelper.init_project(w_dir, title="MyWeb")
    assert (w_dir / "assets" / "index.html").exists()
    WebViewAppHelper.pack_app(w_dir, w_apk, app_title="MyWeb", release=True)
    assert w_apk.exists()

    # PySide / PyQt
    from pureapk.frameworks import PySideAppHelper, PyQtAppHelper
    py_dir = tmp_path / "pyside_proj"
    py_apk = tmp_path / "pyside.apk"
    PySideAppHelper.init_project(py_dir, title="MyPySide")
    assert (py_dir / "main.py").exists()
    PySideAppHelper.pack_app(py_dir, py_apk, app_title="MyPySide", release=True)
    assert py_apk.exists()

    with APK(py_apk) as apk:
        assert "org.qtproject.qt.android.bindings.QtActivity" in apk.manifest.activities
        assert apk.framework == "pyside"
        assert apk.signature.is_signed is True

def test_cli_pack_frameworks_with_custom_package(tmp_path: Path) -> None:
    k_dir = tmp_path / "custom_k_src"
    KivyAppHelper.init_project(k_dir)
    k_apk = str(tmp_path / "custom_k.apk")

    code_k = main(["pack-kivy", str(k_dir), "-o", k_apk, "--title", "CustomApp", "-p", "com.custom.weather"])
    assert code_k == 0
    with APK(k_apk) as apk:
        assert apk.package_name == "com.custom.weather"
        assert apk.manifest.package_name == "com.custom.weather"


def test_sitecustomize_generation_and_pyjnius_patch() -> None:
    from pureapk.frameworks import _generate_sitecustomize_script
    code = _generate_sitecustomize_script()
    assert b"_pureapk_patch_pyjnius" in code
    assert b"_JavaClass__cls_storage" in code
    assert b"safe_get_dpi" not in code

    user_code = b"print('custom user sitecustomize')\n"
    merged = _generate_sitecustomize_script(user_code)
    assert b"custom user sitecustomize" in merged


def test_pack_kivy_embeds_enhanced_sitecustomize(tmp_path: Path) -> None:
    import tarfile
    k_dir = tmp_path / "kivy_sc_src"
    KivyAppHelper.init_project(k_dir, title="KivySC")
    # Simulate presence of native .so
    lib_dir = k_dir / "lib" / "arm64-v8a"
    lib_dir.mkdir(parents=True)
    (lib_dir / "libpython3.10.so").write_bytes(b"\x7fELF_PY310")

    k_apk = tmp_path / "kivy_sc.apk"
    KivyAppHelper.pack_app(k_dir, k_apk, app_title="KivySC")
    assert k_apk.exists()

    with APK(k_apk) as apk:
        assert "assets/private.tar" in apk.filenames
        tar_bytes = apk.read("assets/private.tar")
        with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:*") as tf:
            names = [m.name for m in tf.getmembers()]
            assert "sitecustomize.py" in names
            sc_f = tf.extractfile("sitecustomize.py")
            assert sc_f is not None
            sc_text = sc_f.read()
            assert b"_pureapk_patch_pyjnius" in sc_text


def test_compile_py_bytecode_safety(tmp_path: Path) -> None:
    from pureapk.frameworks import _compile_py_bytecode
    py_file = tmp_path / "test.py"
    py_file.write_text("x = 1 + 2\n", encoding="utf-8")
    
    # When target matches host (or None), compiling returns bytecode
    res = _compile_py_bytecode(py_file, "test.py", target_version=None)
    assert res is not None
    assert len(res) > 4

    # When target is nonexistent version (e.g. 2.7) and compiler cannot be found,
    # it safely returns None rather than generating invalid host bytecode
    res_fake = _compile_py_bytecode(py_file, "test.py", target_version="2.7")
    assert res_fake is None


def test_exceptiongroup_shim_and_bundle_packages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import importlib.util
    import sys
    import types
    from pureapk.frameworks import _EXCEPTIONGROUP_SHIM_CODE

    ns: dict[str, object] = {}
    exec(_EXCEPTIONGROUP_SHIM_CODE, ns)
    # Simulate an Android Python <3.11 runtime without third-party exceptiongroup installed
    orig_find_spec = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda name, *args, **kwargs: None if name == "exceptiongroup" else orig_find_spec(name, *args, **kwargs),
    )
    orig_ver = sys.version_info
    saved_mod = sys.modules.pop("exceptiongroup", None)
    try:
        sys.version_info = (3, 10, 10, "final", 0)  # type: ignore[assignment]
        exec(_EXCEPTIONGROUP_SHIM_CODE, ns)
        assert "exceptiongroup" in sys.modules
        eg_mod = sys.modules["exceptiongroup"]
        assert isinstance(eg_mod, types.ModuleType)
        eg = eg_mod.ExceptionGroup("test", [ValueError("a"), TypeError("b")])
        matched, rest = eg.split(ValueError)
        assert len(matched.exceptions) == 1 and isinstance(matched.exceptions[0], ValueError)
        assert len(rest.exceptions) == 1 and isinstance(rest.exceptions[0], TypeError)
    finally:
        sys.version_info = orig_ver  # type: ignore[assignment]
        if saved_mod is not None:
            sys.modules["exceptiongroup"] = saved_mod
        else:
            sys.modules.pop("exceptiongroup", None)

    # Test KivyAppHelper.bundle_packages + android compat patches + binary stripping + android shim
    fake_site = tmp_path / "site_pkg"
    (fake_site / "kivymd").mkdir(parents=True)
    (fake_site / "kivymd" / "__init__.py").write_text(
        'if "READTHEDOCS" not in os.environ:\n    kivy.require("2.3.0")\n',
        encoding="utf-8",
    )
    (fake_site / "kivymd" / "native.pyd").write_bytes(b"MZ_WIN_HOST")
    (fake_site / "asyncgui.py").write_text("x = 1\n", encoding="utf-8")

    applibs = tmp_path / "app" / "_applibs"
    res = KivyAppHelper.bundle_packages(
        applibs,
        ["kivymd", "asyncgui"],
        site_packages=fake_site,
    )
    assert "kivymd" in res["bundled"]
    assert "asyncgui.py" in res["bundled"]
    assert "kivymd/__init__.py" in res["patched"]
    assert not (applibs / "kivymd" / "native.pyd").exists()
    patched_txt = (applibs / "kivymd" / "__init__.py").read_text(encoding="utf-8")
    compile(patched_txt, "kivymd/__init__.py", "exec")  # must not break indentation

    assert KivyAppHelper.ensure_android_shim(applibs) is True
    assert (applibs / "android" / "permissions.py").is_file()
    assert (applibs / "android" / "runnable.py").is_file()
    init_src = (applibs / "android" / "__init__.py").read_text(encoding="utf-8")
    assert "\nmActivity = None" not in init_src
    assert "def __getattr__" in init_src
    assert KivyAppHelper.ensure_android_shim(applibs) is False


def test_pack_kivy_with_permissions_legacy_storage_and_spec(tmp_path: Path) -> None:
    proj = tmp_path / "clean_proj"
    KivyAppHelper.init_project(proj, title="DemoCleaner")
    (proj / "buildozer.spec").write_text(
        "[app]\n"
        "title = DemoCleaner\n"
        "package.name = democleaner\n"
        "package.domain = org.eminsk\n"
        "version = 2.1.0\n"
        "android.permissions = INTERNET, READ_EXTERNAL_STORAGE\n",
        encoding="utf-8",
    )
    lib_dir = proj / "lib" / "arm64-v8a"
    lib_dir.mkdir(parents=True)
    (lib_dir / "libpython3.10.so").write_bytes(b"\x7fELF")

    out_apk = tmp_path / "demo_cleaner.apk"
    KivyAppHelper.pack_app(
        proj,
        out_apk,
        version_code=7,
        permissions=["WRITE_EXTERNAL_STORAGE"],
        request_legacy_external_storage=True,
        seed_android_shim=True,
    )
    assert out_apk.exists()
    with APK(out_apk) as apk:
        assert apk.package_name == "org.eminsk.democleaner"
        assert apk.version_code == 7
        assert apk.version_name == "2.1.0"
        assert "android.permission.INTERNET" in apk.permissions
        assert "android.permission.READ_EXTERNAL_STORAGE" in apk.permissions
        assert "android.permission.WRITE_EXTERNAL_STORAGE" in apk.permissions
        app_elem = next(c for c in apk.manifest._root.children if c.tag == "application")
        assert app_elem.attributes["requestLegacyExternalStorage"].value == "true"


def test_inject_sitecustomize_into_main_ast_safety() -> None:
    from pureapk.frameworks import _inject_sitecustomize_into_main

    src = (
        b'"""Entrypoint docstring."""\n'
        b"from __future__ import annotations\n"
        b"import sys\n"
        b"print('ok')\n"
    )
    out = _inject_sitecustomize_into_main(src).decode("utf-8")
    compile(out, "main.py", "exec")  # Raises SyntaxError if placed before __future__
    assert out.index("from __future__ import annotations") < out.index("import sitecustomize")
    assert _inject_sitecustomize_into_main(out.encode("utf-8")) == out.encode("utf-8")

    enc_src = b"# -*- coding: utf-8 -*-\nimport os\nprint(os.name)\n"
    enc_out = _inject_sitecustomize_into_main(enc_src).decode("utf-8")
    compile(enc_out, "main.py", "exec")
    assert enc_out.startswith("# -*- coding: utf-8 -*-")
    assert "import sitecustomize" in enc_out


def test_pack_kivy_embeds_exceptiongroup_and_main_bootstrap_no_stale_pyc(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import tarfile
    import pureapk.frameworks as fw

    proj = tmp_path / "py310_proj"
    KivyAppHelper.init_project(proj, title="Py310Boot")
    # Pre-existing _applibs directory (regression test for AssetExtract parent dir ordering)
    KivyAppHelper.ensure_android_shim(proj / "_applibs")
    (proj / "main.py").write_text(
        '"""App entry."""\nfrom __future__ import annotations\nimport exceptiongroup\n',
        encoding="utf-8",
    )
    orig_main_on_disk = (proj / "main.py").read_text(encoding="utf-8")

    rt_dir = tmp_path / "rt_dir"
    (rt_dir / "lib" / "arm64-v8a").mkdir(parents=True)
    (rt_dir / "lib" / "arm64-v8a" / "libpython3.10.so").write_bytes(b"\x7fELF_PY310")
    (rt_dir / "sitecustomize.pyc").write_bytes(b"STALE_RUNTIME_PYC")

    monkeypatch.setattr(fw, "_find_python", lambda _ver="3.10": None)

    out_apk = tmp_path / "py310_boot.apk"
    KivyAppHelper.pack_app(proj, out_apk, runtime_apk=rt_dir)

    # Original main.py on disk must stay untouched
    assert (proj / "main.py").read_text(encoding="utf-8") == orig_main_on_disk

    with APK(out_apk) as apk:
        tar_bytes = apk.read("assets/private.tar")
        with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:*") as tf:
            members = tf.getmembers()
            names = [m.name for m in members]
            assert "_applibs" in names
            assert "_applibs/exceptiongroup.py" in names
            # Parent DIRTYPE entry must strictly precede child file entry (required by p4a AssetExtract.java)
            assert names.index("_applibs") < names.index("_applibs/exceptiongroup.py")
            assert sum(1 for m in members if m.name == "_applibs") == 1
            assert "sitecustomize.py" in names
            import sys

            host_ver = f"{sys.version_info[0]}.{sys.version_info[1]}"
            if host_ver != "3.10":
                assert "sitecustomize.pyc" not in names
            elif "sitecustomize.pyc" in names:
                pyc_bytes = tf.extractfile("sitecustomize.pyc").read()  # type: ignore[union-attr]
                assert pyc_bytes != b"STALE_RUNTIME_PYC"

            eg_src = tf.extractfile("_applibs/exceptiongroup.py").read().decode("utf-8")  # type: ignore[union-attr]
            ns: dict[str, object] = {}
            exec(eg_src, ns)
            eg_cls = ns["ExceptionGroup"]
            assert eg_cls("boom", [ValueError("x")]).subgroup(ValueError) is not None  # type: ignore[operator]

            packed_main = tf.extractfile("main.py").read().decode("utf-8")  # type: ignore[union-attr]
            compile(packed_main, "main.py", "exec")
            assert packed_main.index("from __future__ import annotations") < packed_main.index("import sitecustomize")


def test_android_shim_runnable_strong_ref_permissions_and_system_bars(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import gc
    import importlib
    import sys
    import types

    applibs = tmp_path / "_applibs"
    assert KivyAppHelper.ensure_android_shim(applibs) is True

    # Mock minimal jnius + Android activity/window objects
    queued_runners: list[object] = []
    registered_perm_cbs: list[object] = []
    window_calls: list[tuple[str, int]] = []

    class FakeDecor:
        def getSystemUiVisibility(self) -> int:
            return 0x2010

        def setSystemUiVisibility(self, vis: int) -> None:
            window_calls.append(("vis", vis))

    class FakeWindow:
        def clearFlags(self, flags: int) -> None:
            assert -0x80000000 <= flags <= 0x7FFFFFFF
            window_calls.append(("clearFlags", flags))

        def addFlags(self, flags: int) -> None:
            assert -0x80000000 <= flags <= 0x7FFFFFFF
            window_calls.append(("addFlags", flags))

        def setStatusBarColor(self, col: int) -> None:
            assert -0x80000000 <= col <= 0x7FFFFFFF
            window_calls.append(("statusBar", col))

        def setNavigationBarColor(self, col: int) -> None:
            assert -0x80000000 <= col <= 0x7FFFFFFF
            window_calls.append(("navBar", col))

        def getDecorView(self) -> FakeDecor:
            return FakeDecor()

    class FakeActivity:
        def __init__(self) -> None:
            self.win = FakeWindow()
            self.fail_ui = False

        def runOnUiThread(self, runner: object) -> None:
            if self.fail_ui:
                raise RuntimeError("UI thread busy")
            queued_runners.append(runner)

        def getWindow(self) -> FakeWindow:
            return self.win

        def checkSelfPermission(self, _perm: str) -> int:
            return -1  # PERMISSION_DENIED

        def addPermissionsCallback(self, cb: object) -> None:
            registered_perm_cbs.append(cb)

        def requestPermissions(self, _perms: list[str], _code: int) -> None:
            pass

    act = FakeActivity()
    fake_py_act = types.SimpleNamespace(mActivity=act)
    fake_pm = types.SimpleNamespace(PERMISSION_GRANTED=0)
    fake_ver = types.SimpleNamespace(SDK_INT=29)

    fake_jnius = types.ModuleType("jnius")

    class FakePythonJavaClass:
        pass

    fake_jnius.PythonJavaClass = FakePythonJavaClass  # type: ignore[attr-defined]
    fake_jnius.java_method = lambda _sig: (lambda fn: fn)  # type: ignore[attr-defined]

    def fake_autoclass(name: str):
        if name == "org.kivy.android.PythonActivity":
            return fake_py_act
        if name == "android.content.pm.PackageManager":
            return fake_pm
        if name == "android.os.Build$VERSION":
            return fake_ver
        return object

    fake_jnius.autoclass = fake_autoclass  # type: ignore[attr-defined]

    for mod_name in list(sys.modules):
        if mod_name == "android" or mod_name.startswith("android."):
            sys.modules.pop(mod_name, None)

    monkeypatch.setitem(sys.modules, "jnius", fake_jnius)
    monkeypatch.syspath_prepend(str(applibs))
    importlib.invalidate_caches()

    android_mod = importlib.import_module("android")
    runnable_mod = importlib.import_module("android.runnable")
    perms_mod = importlib.import_module("android.permissions")

    # 1. Strong ref retained across GC until run() finishes (both success & failure)
    results: list[str] = []

    @runnable_mod.run_on_ui_thread
    def _ok_task(tag: str) -> None:
        results.append(tag)

    _ok_task("ran")
    assert len(runnable_mod._ACTIVE_RUNNABLES) == 1
    gc.collect()
    assert len(runnable_mod._ACTIVE_RUNNABLES) == 1
    queued_runners.pop().run()  # type: ignore[attr-defined]
    assert results == ["ran"]
    assert len(runnable_mod._ACTIVE_RUNNABLES) == 0

    act.fail_ui = True
    with pytest.raises(RuntimeError, match="UI thread busy"):
        _ok_task("err")
    assert len(runnable_mod._ACTIVE_RUNNABLES) == 0
    act.fail_ui = False

    # 2. Signed jint & system bars styling
    assert android_mod.to_jint(0x80000000) == -2147483648
    assert android_mod.to_jint(0xFF0A0D14) == -16118508
    android_mod.set_system_bars_color(0xFF0A0D14, nav_color=0xFF101624)
    assert len(queued_runners) == 1
    queued_runners.pop().run()  # type: ignore[attr-defined]
    assert ("addFlags", -2147483648) in window_calls
    assert ("statusBar", -16118508) in window_calls
    assert ("navBar", -15722972) in window_calls
    assert ("vis", 0) in window_calls
    assert android_mod.hide_presplash is android_mod.remove_presplash

    # 3. Permissions callback retained until onRequestPermissionsResult and discarded after
    perm_res: list[tuple[list[str], list[bool]]] = []
    perms_mod.request_permissions(["android.permission.CAMERA"], lambda p, g: perm_res.append((p, g)))
    assert len(perms_mod._ACTIVE_CALLBACKS) == 1
    gc.collect()
    registered_perm_cbs.pop().onRequestPermissionsResult(1001, ["android.permission.CAMERA"], [0])  # type: ignore[attr-defined]
    assert perm_res == [(["android.permission.CAMERA"], [True])]
    assert len(perms_mod._ACTIVE_CALLBACKS) == 0


def test_bundle_packages_ignores_orphan_dir_without_init(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import importlib

    fake_site = tmp_path / "site_packages"
    orphan_dir = fake_site / "mypkg"
    orphan_dir.mkdir(parents=True)
    # Stale partial file without __init__.py (must not shadow real install on sys.path)
    (orphan_dir / "telemetry.py").write_text("OLD = True\n", encoding="utf-8")

    real_root = tmp_path / "editable_src"
    real_pkg = real_root / "mypkg"
    real_pkg.mkdir(parents=True)
    (real_pkg / "__init__.py").write_text("VERSION = '1.15.0'\n", encoding="utf-8")
    (real_pkg / "apk.py").write_text("class APK: pass\n", encoding="utf-8")

    monkeypatch.syspath_prepend(str(real_root))
    importlib.invalidate_caches()

    applibs = tmp_path / "applibs"
    res = KivyAppHelper.bundle_packages(applibs, ["mypkg"], site_packages=fake_site)
    assert "mypkg" in res["bundled"]
    assert (applibs / "mypkg" / "__init__.py").is_file()
    assert (applibs / "mypkg" / "apk.py").is_file()


def test_generate_sitecustomize_user_script_gets_full_patches() -> None:
    from pureapk.frameworks import _generate_sitecustomize_script

    out = _generate_sitecustomize_script(b"USER_FLAG = 123\n").decode("utf-8")
    compile(out, "sitecustomize.py", "exec")
    assert "_pureapk_patch_pyjnius" in out
    assert "PythonJavaClass" in out
    assert "__javacontext__" in out
    assert "_pureapk_patch_kivy_compat" in out
    assert "_pureapk_install_exceptiongroup_shim" in out
    assert "USER_FLAG = 123" in out


def test_pack_pygame_full_parity_and_binary_manifest(tmp_path: Path) -> None:
    import tarfile
    from pureapk.manifest import AxmlEncoder

    proj = tmp_path / "pg_parity"
    PygameAppHelper.init_project(proj, title="Space Parity")

    # Build a synthetic base Pygame runtime APK with binary AXML + libpygame.so
    rt_apk = tmp_path / "pg_runtime.apk"
    base_xml = PygameAppHelper.generate_manifest_xml("org.base.pg", "BasePG", version_code=1, version_name="1.0")
    bin_axml = AxmlEncoder.encode(base_xml)
    with zipfile.ZipFile(rt_apk, "w") as zf:
        zf.writestr("AndroidManifest.xml", bin_axml)
        zf.writestr("lib/arm64-v8a/libpygame.so", b"\x7fELF_PYGAME")
        zf.writestr("lib/arm64-v8a/libpython3.10.so", b"\x7fELF_PY310")
        zf.writestr("classes.dex", make_test_dex())

    fake_site = tmp_path / "site_pkg"
    (fake_site / "mypkg").mkdir(parents=True)
    (fake_site / "mypkg" / "__init__.py").write_text("VALUE = 42\n", encoding="utf-8")

    out_apk = tmp_path / "space_parity.apk"
    PygameAppHelper.pack_app(
        proj,
        out_apk,
        package_name="com.eminsk.spaceparity",
        app_title="Space Parity",
        runtime_apk=rt_apk,
        version_code=9,
        version_name="1.9.0",
        permissions=["CAMERA", "VIBRATE"],
        request_legacy_external_storage=True,
        min_sdk=24,
        target_sdk=33,
        packages=["mypkg"],
        seed_android_shim=True,
        site_packages=fake_site,
        release=True,
    )
    assert out_apk.exists()
    with APK(out_apk) as apk:
        assert apk.package_name == "com.eminsk.spaceparity"
        assert apk.version_code == 9
        assert apk.version_name == "1.9.0"
        assert "android.permission.CAMERA" in apk.permissions
        assert "android.permission.VIBRATE" in apk.permissions
        assert "org.renpy.android.PythonSDLActivity" in apk.activities
        uses_sdk = next(c for c in apk.manifest._root.children if c.tag == "uses-sdk")
        assert uses_sdk.attributes["minSdkVersion"].value == 24
        assert uses_sdk.attributes["targetSdkVersion"].value == 33
        app_elem = next(c for c in apk.manifest._root.children if c.tag == "application")
        assert app_elem.attributes["requestLegacyExternalStorage"].value == "true"

        tar_bytes = apk.read("assets/private.tar")
        with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:*") as tf:
            names = set(tf.getnames())
            assert "_applibs/mypkg/__init__.py" in names
            assert "_applibs/android/runnable.py" in names
            assert "_ACTIVE_RUNNABLES" in tf.extractfile("_applibs/android/runnable.py").read().decode("utf-8")  # type: ignore[union-attr]
            assert "sitecustomize.py" in names


def test_compile_py_bytecode_preserves_logical_dfile(tmp_path: Path) -> None:
    import marshal
    import subprocess
    from pureapk.frameworks import _compile_py_bytecode, _find_python

    src = tmp_path / "entry.py"
    src_bytes = b"value = 123\n"
    src.write_bytes(src_bytes)

    pyc_host = _compile_py_bytecode(src, "main.py", target_version=None, source_bytes=src_bytes)
    assert pyc_host is not None
    assert marshal.loads(pyc_host[16:]).co_filename == "main.py"

    py310 = _find_python("3.10")
    if py310:
        pyc_310 = _compile_py_bytecode(src, "main.py", target_version="3.10", source_bytes=src_bytes)
        assert pyc_310 is not None
        pyc_file = tmp_path / "entry_310.pyc"
        pyc_file.write_bytes(pyc_310)
        res = subprocess.run(
            [py310, "-c", "import marshal, sys; print(marshal.loads(open(sys.argv[1], 'rb').read()[16:]).co_filename)", str(pyc_file)],
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert res.returncode == 0, res.stderr
        assert res.stdout.strip() == "main.py"


def test_inject_sitecustomize_ignores_docstring_comments() -> None:
    from pureapk.frameworks import _inject_sitecustomize_into_main

    doc_src = (
        b'\xef\xbb\xbf"""App mentions sitecustomize in docs."""\n'
        b"# sitecustomize comment\n"
        b"print('hi')\n"
    )
    out = _inject_sitecustomize_into_main(doc_src).decode("utf-8")
    assert not out.startswith("\ufeff")
    assert "import sitecustomize as _psc" in out
    compile(out, "main.py", "exec")


def test_pyjnius_patch_isolates_immutable_javaclass(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys
    import types
    from pureapk.frameworks import _PYJNIUS_PATCH_CODE

    class _ImmutableExtMeta(type):
        def __setattr__(cls, name: str, val: object) -> None:
            raise TypeError(f"cannot set '{name}' attribute of immutable extension type")

    class _FakeJavaClass(metaclass=_ImmutableExtMeta):
        pass

    class _FakeMetaJavaClass(type):
        @classmethod
        def resolve_class(cls, class_dict: dict) -> None:
            class_dict["__cls_storage"] = {"resolved": True}

    _FakeReflectClass = type("Class", (), {"__cls_storage": {"sentinel": 42}})

    class _FakePythonJavaClass:
        pass

    fake_jnius = types.ModuleType("jnius")
    fake_jj = types.ModuleType("jnius.jnius")
    fake_jr = types.ModuleType("jnius.reflect")

    fake_jj.MetaJavaClass = _FakeMetaJavaClass  # type: ignore[attr-defined]
    fake_jj.JavaClass = _FakeJavaClass  # type: ignore[attr-defined]
    fake_jr.Class = _FakeReflectClass  # type: ignore[attr-defined]
    fake_jnius.PythonJavaClass = _FakePythonJavaClass  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "jnius", fake_jnius)
    monkeypatch.setitem(sys.modules, "jnius.jnius", fake_jj)
    monkeypatch.setitem(sys.modules, "jnius.reflect", fake_jr)

    ns: dict[str, object] = {}
    exec(_PYJNIUS_PATCH_CODE, ns)

    assert getattr(_FakeReflectClass, "_JavaClass__cls_storage") == {"sentinel": 42}
    assert getattr(_FakePythonJavaClass, "__javacontext__") == "app"


def test_kivy_compat_shim_sets_positive_metrics_from_display_metrics(monkeypatch: pytest.MonkeyPatch) -> None:
    import os
    import sys
    import types
    from pureapk.frameworks import _generate_sitecustomize_script

    sc_text = _generate_sitecustomize_script().decode("utf-8")
    assert sc_text.index("_pureapk_patch_pyjnius()") < sc_text.index("_pureapk_patch_kivy_compat()")
    assert "KIVY_METRICS_DENSITY" in sc_text

    # Simulate Android environment with DisplayMetrics returning densityDpi=480, density=3.0
    fake_dm = types.SimpleNamespace(densityDpi=480, density=3.0)
    fake_res = types.SimpleNamespace(getDisplayMetrics=lambda: fake_dm)
    fake_res_cls = types.SimpleNamespace(getSystem=lambda: fake_res)
    fake_jnius = types.ModuleType("jnius")
    fake_jnius.autoclass = lambda name: fake_res_cls if name == "android.content.res.Resources" else object  # type: ignore[attr-defined]

    monkeypatch.setenv("ANDROID_ARGUMENT", "/data/user/0/test/files/app")
    monkeypatch.delenv("KIVY_DPI", raising=False)
    monkeypatch.delenv("KIVY_METRICS_DENSITY", raising=False)
    monkeypatch.delenv("KIVY_METRICS_FONTSCALE", raising=False)
    monkeypatch.setitem(sys.modules, "jnius", fake_jnius)

    from pureapk.frameworks import _KIVY_COMPAT_SHIM_CODE

    ns: dict[str, object] = {}
    exec(_KIVY_COMPAT_SHIM_CODE, ns)
    assert os.environ["KIVY_DPI"] == "480.0"
    assert os.environ["KIVY_METRICS_DENSITY"] == "3.0"
    assert os.environ["KIVY_METRICS_FONTSCALE"] == "1.0"


def test_pygame_shim_seeding_surface_draw_and_activity_resolution(tmp_path: Path) -> None:
    import importlib
    import sys
    import tarfile
    from pureapk._pygame_shim import _PYGAME_INIT_CODE, ensure_pygame_shim
    from pureapk.dex import DexBuilder
    from pureapk.frameworks import _resolve_runtime_launcher_activity

    # 1. Generated pygame code must compile cleanly on Python syntax and run Surface/Rect/draw/events
    compile(_PYGAME_INIT_CODE, "_applibs/pygame/__init__.py", "exec")
    applibs = tmp_path / "_applibs"
    assert ensure_pygame_shim(applibs) is True
    assert (applibs / "pygame" / "__init__.py").is_file()

    saved_pg = {k: sys.modules.pop(k) for k in list(sys.modules) if k == "pygame" or k.startswith("pygame.")}
    sys.path.insert(0, str(applibs))
    try:
        pg = importlib.import_module("pygame")
        pg.init()
        surf = pg.Surface((64, 48), pg.SRCALPHA)
        surf.fill((10, 20, 30, 255))
        pg.draw.rect(surf, (255, 0, 0), pg.Rect(4, 4, 16, 16))
        pg.draw.circle(surf, (0, 255, 0), (40, 24), 8)
        assert surf.get_at((6, 6))[:3] == (255, 0, 0)
        assert surf.get_at((40, 24))[:3] == (0, 255, 0)
        assert pg.Rect(0, 0, 10, 10).colliderect(pg.Rect(5, 5, 10, 10)) is True
        pg.event.post(pg.Event(pg.MOUSEBUTTONDOWN, pos=(12, 14), button=1))
        evs = pg.event.get(pg.MOUSEBUTTONDOWN)
        assert len(evs) == 1 and evs[0].pos == (12, 14)
        v = pg.math.Vector2(3, 4)
        assert round(v.length(), 4) == 5.0
    finally:
        sys.path.remove(str(applibs))
        for k in list(sys.modules):
            if k == "pygame" or k.startswith("pygame."):
                sys.modules.pop(k, None)
        sys.modules.update(saved_pg)

    # 2. Packaging Pygame against Kivy runtime APK without native pygame auto-seeds _applibs/pygame
    #    and resolves PythonActivity when runtime DEX lacks PythonSDLActivity
    rt_dir = tmp_path / "kivy_rt_no_pg"
    (rt_dir / "lib" / "arm64-v8a").mkdir(parents=True)
    (rt_dir / "lib" / "arm64-v8a" / "libpython3.10.so").write_bytes(b"\x7fELF_PY310")
    (rt_dir / "classes.dex").write_bytes(
        DexBuilder.generate_bootstrap_dex(activity_classes=["org.kivy.android.PythonActivity"])
    )
    assert _resolve_runtime_launcher_activity(rt_dir) == "org.kivy.android.PythonActivity"

    proj = tmp_path / "pg_on_kivy_rt"
    PygameAppHelper.init_project(proj, title="RetroBall")
    out_apk = tmp_path / "retro_ball.apk"
    PygameAppHelper.pack_app(proj, out_apk, package_name="com.test.retroball", runtime_apk=rt_dir)

    with APK(out_apk) as apk:
        assert "org.kivy.android.PythonActivity" in apk.activities
        assert apk.verify()["launcher_activity_present"] is True
        with tarfile.open(fileobj=io.BytesIO(apk.read("assets/private.tar")), mode="r:*") as tf:
            names = set(tf.getnames())
            assert "_applibs/pygame/__init__.py" in names
            assert "sitecustomize.py" in names


def test_sitecustomize_sets_orientation_noflag_and_certifi(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import os
    import re
    import sys
    import types
    from pureapk.frameworks import _generate_sitecustomize_script, _KIVY_COMPAT_SHIM_CODE

    sc_portrait = _generate_sitecustomize_script(orientation="portrait").decode("utf-8")
    compile(sc_portrait, "sitecustomize_portrait.py", "exec")
    assert 'KIVY_ORIENTATION' in sc_portrait and "'Portrait'" in sc_portrait
    assert 'SDL_HINT_ORIENTATION' in sc_portrait and "'Portrait'" in sc_portrait

    sc_landscape = _generate_sitecustomize_script(b"USER_CUSTOM = 1\n", orientation="landscape").decode("utf-8")
    compile(sc_landscape, "sitecustomize_landscape.py", "exec")
    assert "LandscapeLeft LandscapeRight" in sc_landscape
    assert "USER_CUSTOM = 1" in sc_landscape

    ca_file = tmp_path / "cacert.pem"
    ca_file.write_text("dummy ca", encoding="utf-8")
    fake_certifi = types.ModuleType("certifi")
    fake_certifi.where = lambda: str(ca_file)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "certifi", fake_certifi)
    monkeypatch.setenv("ANDROID_ARGUMENT", "/data/user/0/test/files/app")
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.delenv("REQUESTS_CA_BUNDLE", raising=False)
    monkeypatch.delenv("KIVY_ORIENTATION", raising=False)
    monkeypatch.delenv("SDL_HINT_ORIENTATION", raising=False)

    ns: dict[str, object] = {}
    exec(_KIVY_COMPAT_SHIM_CODE, ns)
    assert hasattr(re, "NOFLAG")
    assert os.environ["SSL_CERT_FILE"] == str(ca_file)
    assert os.environ["REQUESTS_CA_BUNDLE"] == str(ca_file)
    assert "KIVY_ORIENTATION" in sc_portrait
    exec(
        sc_portrait.split("def _pureapk_install_exceptiongroup_shim")[0],
        {"__file__": str(tmp_path / "sitecustomize.py")},
    )
    assert os.environ["KIVY_ORIENTATION"] == "Portrait"
    assert os.environ["SDL_HINT_ORIENTATION"] == "Portrait"


def test_pack_kivy_preserves_cleartext_soft_input_and_queries(tmp_path: Path) -> None:
    proj = tmp_path / "app_proj"
    rt = tmp_path / "rt"
    (rt / "lib" / "arm64-v8a").mkdir(parents=True)
    (rt / "lib" / "arm64-v8a" / "libpython3.10.so").write_bytes(b"\x7fELF")
    from pureapk.dex import DexBuilder
    from pureapk.manifest import AxmlEncoder

    (rt / "classes.dex").write_bytes(DexBuilder.generate_bootstrap_dex())
    (rt / "AndroidManifest.xml").write_bytes(
        AxmlEncoder.encode(
            KivyAppHelper.generate_manifest_xml("org.test.rt", "RT", version_code=1, version_name="1.0")
        )
    )

    proj.mkdir()
    (proj / "main.py").write_text("print('ok')\n", encoding="utf-8")
    (proj / "AndroidManifest.xml").write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="com.demo.media"
    android:versionCode="7"
    android:versionName="2.1.0">
    <uses-permission android:name="android.permission.INTERNET" />
    <queries>
        <package android:name="is.xyz.mpv" />
        <package android:name="org.videolan.vlc" />
    </queries>
    <application
        android:label="Demo Media"
        android:usesCleartextTraffic="true"
        android:requestLegacyExternalStorage="true">
        <activity
            android:name="org.kivy.android.PythonActivity"
            android:windowSoftInputMode="adjustResize" />
    </application>
</manifest>
""",
        encoding="utf-8",
    )
    out_apk = tmp_path / "demo_media.apk"
    KivyAppHelper.pack_app(
        proj,
        out_apk,
        package_name="com.demo.media",
        app_title="Demo Media",
        runtime_apk=rt,
    )
    with APK(out_apk) as apk:
        xml_txt = apk.manifest._root.to_xml_string()
        assert 'package="com.demo.media"' in xml_txt
        assert 'android:versionCode="7"' in xml_txt
        assert 'usesCleartextTraffic="true"' in xml_txt
        assert 'is.xyz.mpv' in xml_txt
        assert 'org.videolan.vlc' in xml_txt
        assert 'windowSoftInputMode' in xml_txt


def test_patch_binary_axml_preserves_existing_queries_during_rename() -> None:
    from pureapk.manifest import AndroidManifest, AxmlEncoder

    xml_in = """<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="org.old.rt"
    android:versionCode="1"
    android:versionName="1.0">
    <queries>
        <package android:name="org.old.rt.player" />
    </queries>
    <application android:label="RT">
        <activity android:name="org.old.rt.MainActivity" />
    </application>
</manifest>
"""
    raw = AxmlEncoder.encode(xml_in)
    patched = AxmlEncoder.patch_binary_axml(raw, package_name="com.new.app")
    xml_out = AndroidManifest(patched).xml_string
    assert 'package="com.new.app"' in xml_out
    assert 'android:name="com.new.app.MainActivity"' in xml_out
    assert 'android:name="org.old.rt.player"' in xml_out


def test_pack_kivy_bundles_assets_inside_private_tar_for_native_runtime(tmp_path: Path) -> None:
    import tarfile
    from pureapk.dex import DexBuilder

    proj = tmp_path / "kivy_assets_proj"
    KivyAppHelper.init_project(proj, title="AssetsTest")
    (proj / "assets" / "sound").mkdir(parents=True)
    (proj / "assets" / "sprite.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (proj / "assets" / "sound" / "gem.wav").write_bytes(b"RIFFtest")
    (proj / "build_apk.bat").write_text("@echo off\n", encoding="utf-8")

    rt = tmp_path / "rt"
    (rt / "lib" / "arm64-v8a").mkdir(parents=True)
    (rt / "lib" / "arm64-v8a" / "libpython3.10.so").write_bytes(b"\x7fELF")
    (rt / "classes.dex").write_bytes(DexBuilder.generate_bootstrap_dex())

    out_apk = tmp_path / "assets_test.apk"
    KivyAppHelper.pack_app(proj, out_apk, runtime_apk=rt)

    with APK(out_apk) as apk:
        assert "assets/sprite.png" not in apk.filenames  # Not duplicated outside private.tar
        with tarfile.open(fileobj=io.BytesIO(apk.read("assets/private.tar")), mode="r:*") as tf:
            names = tf.getnames()
            assert "assets" in names
            assert "assets/sound" in names
            assert "assets/sprite.png" in names
            assert "assets/sound/gem.wav" in names
            assert names.index("assets") < names.index("assets/sprite.png")
            assert names.index("assets/sound") < names.index("assets/sound/gem.wav")
            assert "build_apk.bat" not in names


