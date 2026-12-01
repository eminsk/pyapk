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


def test_exceptiongroup_shim_and_bundle_packages(tmp_path: Path) -> None:
    import sys
    import types
    from pureapk.frameworks import _EXCEPTIONGROUP_SHIM_CODE

    ns: dict[str, object] = {}
    exec(_EXCEPTIONGROUP_SHIM_CODE, ns)
    # Test BaseExceptionGroup / ExceptionGroup class logic inside shim directly even on Py >=3.11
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
            assert "sitecustomize.pyc" not in names

            eg_src = tf.extractfile("_applibs/exceptiongroup.py").read().decode("utf-8")  # type: ignore[union-attr]
            ns: dict[str, object] = {}
            exec(eg_src, ns)
            eg_cls = ns["ExceptionGroup"]
            assert eg_cls("boom", [ValueError("x")]).subgroup(ValueError) is not None  # type: ignore[operator]

            packed_main = tf.extractfile("main.py").read().decode("utf-8")  # type: ignore[union-attr]
            compile(packed_main, "main.py", "exec")
            assert packed_main.index("from __future__ import annotations") < packed_main.index("import sitecustomize")
