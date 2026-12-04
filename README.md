<div align="center">

# ⚡ pureapk / pyapk

### Pure Python Android APK Engine, Multi-Store Packager & Toolchain
**Zero external dependencies, zero-copy memoryview parsing, 100% tests passing on CPython 3.8–3.16, Free-Threaded (No-GIL), and PyPy.**

[ 🇬🇧 English Documentation ](https://github.com/eminsk/pyapk#readme) | [ 🇷🇺 Документация на русском ](https://github.com/eminsk/pyapk/blob/main/README_RU.md)

[![GitHub Release](https://img.shields.io/github/v/release/eminsk/pyapk?logo=github&label=Release&color=0969da)](https://github.com/eminsk/pyapk/releases)
[![PyPI Version](https://img.shields.io/pypi/v/pureapk?logo=pypi&logoColor=white&label=PyPI&color=0969da&v=1.16.0)](https://pypi.org/project/pureapk/)
[![Conda Version](https://img.shields.io/conda/vn/m_n_nik/pureapk?logo=anaconda&logoColor=white&label=Conda&color=44A833)](https://anaconda.org/m_n_nik/pureapk)
[![PyPI Downloads](https://img.shields.io/pypi/dm/pureapk.svg?style=flat&logo=pypi)](https://pypi.org/project/pureapk/)
[![Debian / Ubuntu PPA](https://img.shields.io/badge/Debian%20%2F%20Ubuntu-APT%20PPA-E95420.svg?style=flat)](https://eminsk.github.io/ppa/)
[![Developer Portal](https://img.shields.io/badge/Developer%20Portal-eminsk.github.io-00F0FF.svg?style=flat)](https://eminsk.github.io/)
[![Python Versions](https://img.shields.io/badge/python-3.8_--_3.16-3776AB.svg?style=flat&logo=python&logoColor=white)](https://pypi.org/project/pureapk/)
[![Free-Threaded No-GIL](https://img.shields.io/badge/No--GIL-3.13t%20--%203.16t-brightgreen?style=flat)](https://peps.python.org/pep-0703/)
[![PyPy](https://img.shields.io/badge/PyPy-3.8_--_3.12-yellow.svg?style=flat&logo=pypy)](https://pypy.org/)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0%20external-success.svg?style=flat)](https://github.com/eminsk/pyapk)
[![Platforms](https://img.shields.io/badge/platform-Apple_macOS_%7C_Linux_%7C_Windows-lightgrey.svg?style=flat)](https://github.com/eminsk/pyapk)
[![Tests](https://img.shields.io/badge/tests-100%20passed%20(100%25)-2ea44f.svg?style=flat&logo=pytest&logoColor=white)](https://github.com/eminsk/pyapk)
[![CI Matrix](https://github.com/eminsk/pyapk/actions/workflows/ci.yml/badge.svg)](https://github.com/eminsk/pyapk/actions/workflows/ci.yml)
[![GitHub Stars](https://img.shields.io/github/stars/eminsk/pyapk?style=flat&logo=github)](https://github.com/eminsk/pyapk/stargazers)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat)](https://opensource.org/licenses/MIT)
[![Donate USDT](https://img.shields.io/badge/Donate-USDT_(TRC20)-26A17B?style=flat&logo=tether&logoColor=white)](https://tronscan.org/#/address/TDVbEdnpgNgoAhNcn1EwXxWHiR3RKLit5P)

> ### 🤝 Community, Issues & Support
> - 🐛 **Found a bug or malformed APK issue?** Please [Open an Issue](https://github.com/eminsk/pyapk/issues) — reports are tracked and resolved quickly!
> - 💬 **Questions, mobile packaging ideas, or store workflows?** Join our [GitHub Discussions](https://github.com/eminsk/pyapk/discussions).
> - ⭐ **Find pureapk useful?** Give it a star on GitHub — it helps more Python mobile engineers discover the library!
> - ☕ **Support development (USDT TRC-20):** `TDVbEdnpgNgoAhNcn1EwXxWHiR3RKLit5P` ([Verify on TronScan](https://tronscan.org/#/address/TDVbEdnpgNgoAhNcn1EwXxWHiR3RKLit5P))

[**Quickstart**](#-installation) • [**Compatibility**](#-universal-compatibility-matrix) • [**Python API**](#-python-api-usage) • [**Kivy & Pygame**](#-first-class-kivy--pygame-toolchains) • [**Store Publishing**](#-multi-store-publishing) • [**CLI Reference**](#-command-line-interface-cli)

</div>

---

## 🧩 Universal Compatibility Matrix

`pureapk` requires **zero external compiled C extensions** and runs on the pure Python standard library. It is verified across 54 automated matrix environments with a 100% test pass rate:

| Runtime / Implementation | Supported Versions | Execution Mode | Matrix CI Status |
|:---|:---|:---|:---:|
| **CPython (Standard)** | 3.8, 3.9, 3.10, 3.11, 3.12, 3.13, 3.14, 3.15, 3.16 (Alpha) | Standard Bytecode + GIL | ✅ 100% Passed (27/27) |
| **CPython (Free-Threaded)** | 3.13t, 3.14t, 3.15t, 3.16t (Alpha) | Multi-core No-GIL (PEP 703) | ✅ 100% Passed (12/12) |
| **PyPy (JIT Accelerated)** | pypy3.8, pypy3.9, pypy3.10, pypy3.11, pypy3.12 | Tracing JIT Runtime | ✅ 100% Passed (15/15) |
| **Operating Systems** | Windows (7, 8, 10, 11), Linux, macOS (Intel & Apple Silicon) | x86_64, ARM64 | ✅ 100% Passed |

---

## 🚀 Key Advantages

- 🛡️ **Zero External Dependencies**: Built entirely upon standard Python primitives (`struct`, `zipfile`, `hashlib`, `xml.etree`). No JVM, no Android SDK/NDK, no bloated Gradle wrappers required on host.
- 🚫 **Zero Java & Zero Android Studio**: Completely eliminates 15–20 GB of SDK, NDK, OpenJDK, and Gradle. All APK operations (binary AXML, DEX, 16KB alignment, v1/v2 signing) execute in 100% pure Python in seconds.
- 🔧 **Repackaging, Modding & Re-signing Existing APKs**: Extract any existing APK (`pureapk extract`), patch Python code/assets/manifest, inject wheels, automatically strip stale `META-INF/`, 16KB align for Android 15, and re-sign with a clean signature (`pureapk pack --sign`).
- ⚡ **Zero-Copy & Low Memory**: Uses `__slots__` exclusively across all core classes (no dynamic `__dict__` overhead) and `memoryview` slicing.
- 🎯 **Branch-Free Functional Architecture**: Implements clean functional programming patterns, dictionary dispatch tables, and iterator streams for predictable, hot-path execution.
- 🧵 **Free-Threaded / No-GIL Safe**: Designed for lock-free parallel parsing and thread-safe lazy property evaluation.
- 📱 **First-Class Kivy, Pygame & GUI Toolchains**: Direct project scaffolding, manifest synthesis, and APK packaging with 4-byte and 16KB (Android 15+) page alignment for resources and `.so` libraries (Android tag `0xd935`).
- 🧩 **Android Wheels & Cython Toolchain**: Native inspection and extraction of pre-compiled Android `.whl` wheels into `lib/<abi>/` directories and automated GitHub Actions CI generator for cloud C/Cython NDK builds without cluttering the local machine.
- 🏬 **Multi-Store Distribution**: Built-in generators for Google Play (`.aab` Android App Bundle), Apple App Store (`.ipa` with `Info.plist`), and Microsoft Store (`.msix` with `AppxBlockMap.xml`).
- 🛠️ **Dual CLI Entrypoints**: `pureapk` and `pyapk` commands installed with human and `--json` outputs.

---

## 📦 Installation

```bash
# Standard ultra-lightweight installation via PyPI (zero dependencies, ~35 KB)
pip install pureapk

# With optional framework extras for local desktop testing
pip install "pureapk[flet]"    # includes Flet / Flutter
pip install "pureapk[kivy]"    # includes Kivy
pip install "pureapk[pygame]"  # includes Pygame-CE
pip install "pureapk[toga]"    # includes BeeWare Toga
pip install "pureapk[all]"     # all UI & game frameworks

# Or install backwards-compatible alias
pip install pyapk

# With uv
uv add pureapk
```

### Install Pre-Built Universal Wheel Directly from GitHub
```bash
pip install https://github.com/eminsk/pyapk/releases/download/v1.16.0/pureapk-1.16.0-py3-none-any.whl
```

### Ubuntu / Debian (Official APT PPA)
```bash
# Set up eminsk APT repository
curl -sS https://eminsk.github.io/ppa/setup.sh | sudo bash

# Install pureapk
sudo apt install python3-pureapk

# Or install standalone .deb package directly
sudo dpkg -i python3-pureapk_1.16.0-1_all.deb
```

### Conda / Mamba / Pixi (Anaconda.org)
```bash
# Install via conda from personal channel
conda install -c m_n_nik pureapk

# Or using mamba / pixi
mamba install -c m_n_nik pureapk
pixi add --channel m_n_nik pureapk
```

---

## 💻 Python API Usage

### 1. Basic APK Inspection

```python
from pureapk import APK

with APK("path/to/application.apk") as apk:
    print("Package:      ", apk.package_name)
    print("Version Name: ", apk.version_name)
    print("Version Code: ", apk.version_code)
    print("Min SDK:      ", apk.min_sdk_version)
    print("Target SDK:   ", apk.target_sdk_version)
    print("Permissions:  ", apk.permissions)
    print("Activities:   ", apk.activities)
    print("Architectures:", apk.native_architectures)
```

### 2. Fast One-Liner Metadata Extraction

```python
import pureapk

metadata = pureapk.inspect("application.apk")
print(metadata["package_name"], metadata["version_name"])
```

### 3. Multi-DEX & Dalvik Analysis

```python
with APK("application.apk") as apk:
    dex = apk.dex
    print(f"Total DEX Files: {dex.dex_count}")
    print(f"Total Classes:   {dex.total_classes}")
    print(f"Total Methods:   {dex.total_methods}")
    print(f"Total Fields:    {dex.total_fields}")
    print(f"Total Strings:   {dex.total_strings}")
```

### 4. Signatures & Certificate Fingerprints

```python
with APK("application.apk") as apk:
    sig = apk.signature
    print("Is Signed:  ", sig.is_signed)
    print("Schemes:    ", sig.scheme_names)  # e.g. ('v1', 'v2', 'v3')

    for cert in sig.certificates:
        print("Cert File:  ", cert.filename)
        print("SHA-256:    ", cert.sha256)
        print("SHA-1:      ", cert.sha1)
        print("MD5:        ", cert.md5)
```

### 5. 16KB Page Alignment (Android 15 Ready) & zipalign

```python
from pureapk import APK
from pureapk.builder import zipalign

# Check Android 15 16KB alignment compliance
with APK("application.apk") as apk:
    print("Android 15 Ready (16KB):", apk.is_aligned_16k)
    align_info = apk.check_alignment()
    print("Is Aligned:", align_info["is_aligned"])
    print(".so Libraries:", align_info["aligned_so_files"], "/", align_info["total_so_files"])

# Align existing APK in pure Python (4B for files, 16KB for .so)
zipalign("unaligned.apk", "aligned.apk", so_alignment=16384, file_alignment=4)
```

### 6. Unpacking Android Wheels (.whl) into Projects

```python
from pureapk.wheels import AndroidWheelHelper

# Inspect wheel contents and target ABI
info = AndroidWheelHelper.inspect_wheel("numpy-2.1.0-cp312-android_aarch64.whl")
print(f"Package: {info['distribution_name']} {info['version']}, ABI: {info['detected_abi']}")
print(f"Native .so count: {info['native_libraries_count']}")

# Unpack: .so files go to lib/<abi>/, pure Python code to project root
AndroidWheelHelper.unpack_wheel("numpy-2.1.0-cp312-android_aarch64.whl", target_dir="./my_app")
```

### 7. Cloud CI Generator for Cython & Android NDK

```python
from pureapk.ci import GitHubCythonWorkflowHelper

# Scaffolds ready-to-run .github/workflows/build-native.yml and Cython template
res = GitHubCythonWorkflowHelper.scaffold_project("./my_app", cython=True)
print("Created CI workflow:", res["workflow_path"])
```

### 8. Modding, Patching & Re-signing Existing APKs

`pureapk` allows taking an existing APK, modifying its code or dependencies, and releasing a new signed version without Java or Android Studio:

```python
from pureapk import APK
from pureapk.builder import pack
from pureapk.wheels import AndroidWheelHelper

# 1. Extract existing APK into a workspace
with APK("my_app_v1.apk") as apk:
    apk.extract("./patched_app")

# 2. Add native libraries (.so) from an Android wheel
AndroidWheelHelper.unpack_wheel("cool_lib-android_aarch64.whl", target_dir="./patched_app")

# 3. Pack and sign new version v2:
#    - strips stale META-INF/ (removes old signatures)
#    - enforces Android 15 16KB page alignment on .so libraries
#    - generates fresh v1 (JAR) and v2 (APK Signing Block) signatures
pack(
    source_dir="./patched_app",
    output_apk="my_app_v2.apk",
    sign=True,
    auto_axml=True,
    so_alignment=16384,
)
```

### 9. Built-in Crash Diagnostics & Telemetry (`pureapk.telemetry`)

Silent crashes on mobile devices are difficult to diagnose. `pureapk` includes an end-to-end telemetry and diagnostics engine that is **automatically injected into every packaged Kivy and Pygame application**:

```python
from pureapk.telemetry import setup_crash_reporter, get_device_info

# Initialize crash reporter at the start of main.py
reporter = setup_crash_reporter(app_name="MyMobileApp")

# Device info with platform, python version, and Android hardware metadata
info = get_device_info()
print("Running on device:", info)

# Log events or telemetry
reporter.emit("INFO", "Application initialized successfully")
```

#### What Happens on Crash?
1. **Auto-Logging**: The full stack trace is immediately written to `/sdcard/Download/app_crash.log`, `/storage/emulated/0/Download/app_crash.log`, and `last_crash.txt`.
2. **Emergency UI Screen**: Instead of abruptly closing or showing a black screen, Kivy displays a recovery view with the full traceback and a **"📋 Copy Error Log"** button so users can copy the crash report in one tap.
3. **Kivy Logger Hook**: All `Logger.error()` and uncaught `EventLoop` exceptions are intercepted before Android kills the Activity.

### 10. Native Python Runtime Seeding (`prepare-runtime`)

Turn any skeleton project into a **100% self-contained runnable Android APK** with genuine Python 3.10, SDL2, and Kivy native libraries (`.so`), multi-DEX Dalvik bytecode, and compiled `resources.arsc`:

```bash
# Seed full native runtime from a base APK or runtime template
pureapk prepare-runtime --from-apk base_runtime.apk ./my_project

# Now pack and sign the complete runnable native app
pureapk pack-kivy ./my_project -o my_app.apk --release
```

Python API:
```python
from pureapk.frameworks import KivyAppHelper

# Seeds lib/arm64-v8a/libpython3.10.so, classes.dex, classes2.dex, and resources into the project
stats = KivyAppHelper.prepare_runtime("base_runtime.apk", "./my_project")
print(f"Extracted {stats['extracted_so']} native libraries and {len(stats['dex_files'])} DEX archives")
```

### 11. Android 10+ DisplayMetrics Scaling & PyJNIus Cython 3 Protection

Standard Kivy applications often crash or mis-scale (`dp()` returning negative values) on Android 10+ due to `Hardware.getDPI()` returning `-1`, Cython 3 PyJNIus attribute lookups, and missing splash dismissal guards. `pureapk` transparently fixes these inside the generated `sitecustomize.py` and `.pyc` compiler:
- **Android DisplayMetrics Pre-Resolution**: Reads `android.content.res.Resources.getSystem().getDisplayMetrics()` into `KIVY_DPI`, `KIVY_METRICS_DENSITY`, and `KIVY_METRICS_FONTSCALE` before Kivy imports `kivy.metrics`, while patching `MetricsBase.dpi`, `density`, and `fontscale` with safe `AliasProperty` fallbacks (`AttributeError: '_JavaClass__cls_storage'`).
- **Isolated PyJNIus Cython 3 Metaclass Patches**: Guards `MetaJavaClass`, `JavaClass.__getattr__`, `jnius.reflect.Class`, and `PythonJavaClass.__javacontext__ = "app"` inside independent `try/except` blocks so immutable Cython extension types never abort reflection fixes.
- **BOM-Safe AST Bootstrap & Logical `.pyc` Paths**: Strips UTF-8 BOMs (`utf-8-sig`) and checks top-level `import sitecustomize` via Python AST before bootstrap injection, while preserving logical `dfile` filenames in compiled `.pyc` tracebacks.
- **Splash Screen Dismissal Guard**: Intercepts `EventLoopBase.remove_android_splash()` to prevent crashes during splash window handoff.

### 12. Declarative Kivy & Pygame Manifest Overrides, Pure-Python SDL2 Pygame Shim & Python 3.10+ Runtime Fixes (v1.15.5+)

Both `pack-kivy` (`KivyAppHelper.pack_app()`) and `pack-pygame` (`PygameAppHelper.pack_app()`) provide unified binary `AndroidManifest.xml` patching on top of a base runtime APK, dependency bundling, pure-Python Pygame compatibility on SDL2/Kivy runtimes, and Python 3.10 runtime shims without external SDK tools:

```bash
pureapk pack-kivy ./my_app -o MyApp.apk -p com.example.myapp --title "My App" \
  --version-code 15 --version-name 1.5.0 \
  --permissions READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE \
  --legacy-storage --min-sdk 24 --target-sdk 34 \
  --packages pydantic,anyio --seed-android-shim --release

# Pygame apps work out of the box even on standard Kivy/SDL2 runtimes (via pureapk._pygame_shim),
# or supply --runtime-apk / PUREAPK_PYGAME_RUNTIME_APK for native pygame runtimes:
pureapk pack-pygame ./my_game -o MyGame.apk --runtime-apk ./base_runtime.apk \
  --version-code 4 --permissions VIBRATE,INTERNET --seed-android-shim --release
```

- **Binary AXML Runtime Manifest & Activity Patching**: Overrides package name, app label, `versionCode`, `versionName`, `minSdkVersion`, `targetSdkVersion`, `requestLegacyExternalStorage`, `usesCleartextTraffic`, `windowSoftInputMode`, `<queries>` package visibility entries, resolved `screenOrientation` (`--orientation` / `final_orient`), and missing `<uses-permission>` entries, and inspects runtime `classes*.dex` to resolve the exact launcher activity (`PythonSDLActivity` vs `PythonActivity`).
- **SDL2 Orientation & Python 3.10 Runtime Guards (`v1.15.5+`)**: Automatically injects `KIVY_ORIENTATION` / `SDL_HINT_ORIENTATION` into `sitecustomize.py` so Android SDL2 matches the locked orientation, backports `re.NOFLAG = 0`, and configures `SSL_CERT_FILE` / `REQUESTS_CA_BUNDLE` from bundled `certifi`.
- **Native App `assets/` & Script Filtering (`v1.15.5+`)**: Automatically bundles non-WebView native Python project `assets/` directories into `assets/private.tar` in USTAR format for p4a runtime extraction (while keeping top-level `private.tar`/`private.mp3`/`channel.txt` intact) and excludes `.bat`, `.cmd`, `.sh`, `.plist`, and `.spec` build scripts.
- **Pure-Python SDL2/Kivy Pygame Shim (`pureapk._pygame_shim`)**: Automatically seeds a pure-Python `pygame` compatibility layer into `_applibs/pygame/` (`Surface`, `Rect`, `Color`, `draw`, `transform`, `font`, `image`, `event`, `display`, `mouse`, `key`, `mixer`, `math.Vector2`, `time.Clock`) when packaging Pygame apps onto Kivy/SDL2 runtimes lacking native `pygame`.
- **Automatic `_applibs` Bundling (`--packages`)**: Packages selected pure-Python libraries into `_applibs` with automated bootstrap path registration and orphan directory protection.
- **Hardened Android Shims (`--seed-android-shim`)**: Seeds GC-safe PyJNIus `android.runnable`, `android.permissions`, `android.to_jint()`, `android.hide_presplash`, `android.set_system_bars_color(..., nav_color=...)`, plus `PythonJavaClass.__javacontext__ = "app"`, `exceptiongroup` shims, and `sitecustomize` startup guards.

### 13. Qt6 / PyQt6 / PySide6 & `QtWebEngineView` Android Browser Bridge (`v1.16.0+`)

`pureapk` (`_qt_shim` + `_webview_dex`) allows desktop/mobile Qt browser and GUI apps (`PyQt6`, `PySide6`, `PyQt5`, `PySide2`) to run directly inside standard Kivy/SDL2 Android runtimes backed by hardware-accelerated Chromium `android.webkit.WebView` without bundling bulky Qt binaries:

```bash
# Scaffold and package a QtWebEngine browser app (aliases: init-pyside/init-pyqt, pack-pyside/pack-pyqt)
pureapk init-pyqt my_qt_browser --title "Qt6 Browser"
pureapk pack-pyqt my_qt_browser/ -o qt_browser.apk -p com.example.qtbrowser --orientation portrait --release
```

- **Pure-Python Dalvik WebView DEX Bridge (`pureapk._webview_dex`)**: Generates a valid multi-DEX `classes*.dex` (`WebViewCallback`, `BridgeWebViewClient`, `BridgeWebChromeClient`) with zero JDK/d8 tools, enabling real Chromium `shouldBlockUrl` (AdBlock) interception on the IO thread, progress/title/URL/error callbacks, `DownloadListener`, and external `Intent` handling (`tel:`, `mailto:`, `tg:`).
- **Full Qt Browser Chrome & Multi-Tab Sync**: Supports `QMainWindow` (`addToolBar`, `setCentralWidget`, `statusBar`), `QToolBar` (`addAction`, `addWidget`, compact bars), `QTabWidget` / `QStackedWidget` per-tab WebView visibility isolation, `QWebEngineProfile.setUrlRequestInterceptor(...)`, `QLineEdit`, `QProgressBar`, `QDialog`/`QMessageBox`, `QThread`, thread-safe `pyqtSignal` -> `Clock` marshaling, white default WebView canvas (`AndroidColor.WHITE`), and explicit `FrameLayoutParams.setMargins(...)` JNI layout synchronization.

```python
from pureapk import PyQtAppHelper, build_webview_bridge_dex

PyQtAppHelper.pack_app(
    source_dir="./qt_browser",
    output_apk="QtBrowser.apk",
    package_name="com.example.qtbrowser",
    app_title="Qt6 Browser",
    orientation="portrait",
)
```


---

## 🎮 Supported Python GUI & Game Frameworks

`pureapk` provides first-class project scaffolding, manifest synthesis, and packaging for all major Python UI and game engines on **any operating system** (Windows 7/10/11, macOS, Linux) without needing Android Studio:

| Framework | Architecture & Use Case | Helper Class | Supported Targets |
| :--- | :--- | :--- | :--- |
| **Kivy** | Touch-friendly UI, business applications, custom widgets | `KivyAppHelper` | Android APK, Google Play AAB, iOS IPA, Windows MSIX |
| **Pygame** | 2D arcade games, simulations, retro titles | `PygameAppHelper` | Android APK, Google Play AAB, iOS IPA, Windows MSIX |
| **Flet** | Flutter-powered Material 3 / Cupertino cross-platform UI | `FletAppHelper` | Android APK, Google Play AAB, iOS IPA, Windows MSIX |
| **BeeWare (Toga)** | Native system widgets (`android.widget.*`, UIKit, WinUI) | `TogaAppHelper` | Android APK, Google Play AAB, iOS IPA, Windows MSIX |
| **Ren'Py** | Visual novels, branching interactive fiction & story games | `RenPyAppHelper` | Android APK, Google Play AAB, Windows MSIX |
| **WebView Apps** | HTML5/CSS/Tailwind UI + lightweight Python local backend | `WebViewAppHelper` | Android APK, Google Play AAB, iOS IPA, Windows MSIX |
| **PySide6 / PyQt** | Qt6/Qt5 widgets + Chromium `QtWebEngine` Android bridge | `PySideAppHelper` / `PyQtAppHelper` | Android APK, Google Play AAB, Windows MSIX |

```bash
# Scaffold mobile & desktop projects
pureapk init-kivy my_kivy_app --title "Kivy Mobile App"
pureapk init-pygame my_pygame_app --title "Space Shooter"
pureapk init-flet my_flet_app --title "Flet Mobile App"
pureapk init-toga my_toga_app --title "BeeWare Native App"
pureapk init-renpy my_novel --title "Interactive Story"
pureapk init-webview my_web_app --title "HTML5 Hybrid App"
pureapk init-pyside my_qt_app --title "PySide6 Mobile App"

# Package directly into APK (Debug or Store-Ready Release)
pureapk pack-kivy my_kivy_app -o app.apk --release
pureapk pack-pygame my_pygame_app -o shooter.apk --release
pureapk pack-flet my_flet_app -o flet.apk --release
pureapk pack-toga my_toga_app -o toga.apk --release
pureapk pack-renpy my_novel -o novel.apk --release
pureapk pack-webview my_web_app -o webview.apk --release
pureapk pack-pyside my_qt_app -o qtapp.apk --release
```

### 📦 Installing Pure Python Dependencies (`install-deps`)

Install any pure Python packages from PyPI directly into your project folder. `pureapk` will automatically compile them into bytecode (`.pyc`) and package them into `assets/private.tar`:

```bash
# Install individual packages (requests, urllib3, certifi, pydantic, etc.)
pureapk install-deps my_app requests certifi urllib3

# Or install from requirements.txt
pureapk install-deps my_app -r requirements.txt
```

---

## 🏬 Multi-Store Publishing

`pureapk` supports production store releases across mobile and desktop app store accounts:

### 1. Google Play Console (`.aab` & Release Keystores)
Google Play requires Android App Bundles (`.aab`) and production signing:
```bash
# Generate production release signing profile
pureapk generate-keystore -o release.keystore --alias production

# Build Google Play Android App Bundle (.aab)
pureapk pack-aab my_app/ -o application.aab
```

### 2. Apple App Store (`.ipa`, `Info.plist`, Mach-O & CodeResources Spec v2)
Scaffold, build, sign, inspect, and distribute Apple iOS `.ipa` bundles without requiring macOS hardware:
```bash
# Scaffold iOS project with UILaunchScreen-ready Info.plist (add --webview for WKWebView/ATS apps)
pureapk init-ios ios_project --title "MyIOSApp" --bundle-id "com.company.iosapp" --version 1.2.0 --min-ios 15.0

# Pack into Apple .ipa archive (preserves POSIX +x permissions for Mach-O/scripts & signs Spec v2 CodeResources)
pureapk pack-ipa ios_project/ -o application.ipa --title "MyIOSApp" --bundle-id "com.company.iosapp" --version 1.2.0 --allow-http

# Inspect IPA integrity, Mach-O slices (arm64/x86_64, FairPlay DRM, WebKit/UIKit), POSIX +x modes, & profile expiration
pureapk verify application.ipa

# Generate wireless Over-The-Air (OTA) manifest.plist & Safari install page
pureapk ipa-ota application.ipa --url https://example.com/application.ipa --html --manifest-url https://example.com/manifest.plist
```

Python API for Apple Mach-O & IPA validation:
```python
from pureapk import AppleAppHelper, IPABuilder, IPASigner

report = AppleAppHelper.verify_ipa("application.ipa")
print("Bundle ID:", report["bundle_id"], "Archs:", report["macho_info"]["architectures"])
print("Sideload Ready:", report["sideload_ready"], "Executable +x:", report["executable_mode_valid"])
```

### 3. Microsoft Windows Store (`.msix` & `AppxBlockMap.xml`)
Scaffold and package Windows Store apps with `AppxManifest.xml` and block maps:
```bash
# Scaffold Windows Store project
pureapk init-windows win_project --title "MyWinApp" --package "MyCompany.MyWinApp"

# Pack into Microsoft Store .msix package with 64KB block hashing
pureapk pack-msix win_project/ -o application.msix
```

### 4. Chinese Android Stores & Multi-Channel Distribution (Huawei, Xiaomi, OPPO, Vivo, Tencent, TapTap)
Google Play services are unavailable in mainland China. Apps are distributed through vendor stores requiring standalone release `.apk` packages (Google Play `.aab` is not accepted) with 64-bit compliance (`arm64-v8a`) and channel attribution:
```bash
# Pack tagged release APKs for Chinese app stores in a single command:
pureapk pack-kivy my_app/ -o my_app_huawei.apk --channel huawei --release
pureapk pack-kivy my_app/ -o my_app_xiaomi.apk --channel xiaomi --release
pureapk pack-kivy my_app/ -o my_app_oppo.apk --channel oppo --release
pureapk pack-kivy my_app/ -o my_app_vivo.apk --channel vivo --release
pureapk pack-kivy my_app/ -o my_app_tencent.apk --channel tencent --release
```
Your Python app can read the active channel at runtime without any external dependencies:
```python
from pathlib import Path

channel_file = Path("assets/channel.txt")
store_channel = channel_file.read_text().strip() if channel_file.exists() else "generic"
print(f"Running on store channel: {store_channel}")
```

---

## 🔑 Code Signing & Certificate Guide (Android, Apple, Windows)

Distribution to official app stores and local testing requires digital signatures. Here is a step-by-step guide for each platform.

### 1. 🤖 Android (Google Play, RuStore, Huawei AppGallery)

- **Debug Keystore (Local Device Testing)**:
  Used by default for rapid sideloading via USB or Wi-Fi (`adb install app.apk`).
- **Release Keystore (Production Stores & Users)**:
  Stores reject debug signatures. Create a production RSA-2048/4096 signing key:
  ```bash
  # Generate release signing profile via pureapk:
  pureapk generate-keystore -o release.keystore --alias production --password my_secret_pass

  # Or using standard keytool:
  keytool -genkey -v -keystore release.keystore -alias production -keyalg RSA -keysize 2048 -validity 10000
  ```
- **Verifying Signatures in pureapk**:
  ```bash
  pureapk verify my_app.apk
  # Inspect active schemes (v1, v2, v3, v4) and certificate fingerprints (SHA-256, SHA-1):
  pureapk info my_app.apk --json
  ```
- **Google Play App Signing**: When uploading an `.aab` bundle to Google Play Console, you sign with your **Upload Key**. Google Play manages and signs the final user-facing APKs with your master **App Signing Key**.

---

### 2. 🍏 Apple App Store & Sideloading (iOS & macOS)

- **Requirements**:
  1. **Apple Developer Program** account ($99/year) — or free Apple ID for local 7-day sideloading via AltStore/Sideloadly.
  2. **CSR & Certificate** (`.certSigningRequest` + `.cer` imported into `.p12` via `pureapk ipa-csr` and `pureapk ipa-import-cert`).
  3. **Provisioning Profile** (`embedded.mobileprovision`) matching your App ID (`com.company.myapp`) and device UDIDs (for Development / Ad Hoc).
- **Workflow with pureapk (cross-platform on Windows, Linux & macOS)**:
  1. Generate a CSR & import your Apple `.cer` into `.p12`:
     ```bash
     pureapk ipa-csr -o developer.certSigningRequest --email dev@company.com --name "Team Name"
     pureapk ipa-import-cert --cer ios_distribution.cer --key developer.key -o cert.p12 --password secret
     ```
  2. Scaffold & pack with XML-safe `Info.plist` (`UILaunchScreen`, `CFBundleURLTypes`, optional ATS `--allow-http`) and automatic POSIX `+x` executable mode preservation:
     ```bash
     pureapk init-ios my_app --title "CoolApp" --bundle-id "com.company.coolapp"
     pureapk pack-ipa my_app/ -o CoolApp.ipa --title "CoolApp" --version 1.0.0
     ```
  3. Sign / re-sign and validate credentials (detects Xcode error `0xe8008015`, expired profiles, wildcard App IDs, and FairPlay encryption):
     ```bash
     pureapk sign-ipa CoolApp.ipa -o Signed.ipa --p12 cert.p12 --password secret --profile embedded.mobileprovision
     pureapk ipa-check --p12 cert.p12 --password secret --profile embedded.mobileprovision --ipa Signed.ipa
     pureapk ipa-profile Signed.ipa
     ```
  4. Native Mach-O binary signing on macOS / Linux / Windows:
     - **macOS**: `codesign -s "Apple Distribution: Team Name (TEAM_ID)" --entitlements entitlements.plist Payload/CoolApp.app`
     - **Windows / Linux**: install open-source `zsign` (automatically used by `sign-ipa` when on `PATH`) or upload release builds via **Apple Transporter** to **App Store Connect**.

---

### 3. 🪟 Windows (Microsoft Store & Sideloading)

- **For Microsoft Store Submission**:
  - You **DO NOT** need to purchase an expensive Commercial Code Signing Certificate.
  - When registering at **Microsoft Partner Center** ($19 one-time fee), Microsoft assigns your account a unique **Publisher ID** (e.g. `CN=12345678-ABCD-EF01-...`).
  - Configure this ID when initializing your project:
    ```bash
    pureapk init-windows win_app --title "CoolApp" --package "MyCompany.CoolApp"
    pureapk pack-msix win_app/ -o CoolApp.msix
    ```
  - Upload `CoolApp.msix` to Partner Center. **Microsoft Store automatically signs the package with their trusted Authenticode certificate during the store ingestion process.**
- **For Local Sideloading (Testing outside Store)**:
  - Create a local self-signed certificate via PowerShell:
    ```powershell
    $cert = New-SelfSignedCertificate -Type Custom -Subject "CN=MyCompany" -KeyUsage DigitalSignature -FriendlyName "PureApk Dev Cert" -CertStoreLocation "Cert:\CurrentUser\My"
    Export-PfxCertificate -Cert $cert -FilePath dev_cert.pfx -Password (ConvertTo-SecureString -String "1234" -Force -AsPlainText)
    ```
  - Sign using `SignTool`:
    ```powershell
    signtool sign /fd SHA256 /a /f dev_cert.pfx /p 1234 CoolApp.msix
    ```

---

## 🖥️ Command Line Interface (CLI)

Both `pureapk` and `pyapk` commands are installed.

```bash
# Metadata Summary
pureapk info application.apk
pureapk info application.apk --json

# Dump Decoded AndroidManifest.xml
pureapk manifest application.apk
pureapk manifest application.apk --json

# List Declared Permissions
pureapk permissions application.apk

# Inspect DEX Headers & Method Counts
pureapk dex application.apk

# List Archive Files with CRC32
pureapk files application.apk

# Verify Integrity & Signature
pureapk verify application.apk

# Extract APK Contents
pureapk extract application.apk -o output_dir/

# Pack Directory to APK with 4-byte alignment
pureapk pack src_directory/ -o output.apk

# Seed Full Native Python Runtime (libpython, classes.dex, resources.arsc)
pureapk prepare-runtime --from-apk base_runtime.apk ./my_app

# Fast Framework Scaffolding & Packaging (Kivy, Pygame, Flet, Toga, Ren'Py, WebView)
pureapk init-flet my_app --title "Flet App"
pureapk pack-flet my_app/ -o flet.apk --release

pureapk init-toga my_app --title "Toga App"
pureapk pack-toga my_app/ -o toga.apk --release

pureapk init-renpy my_novel --title "Visual Novel"
pureapk pack-renpy my_novel/ -o novel.apk --release

pureapk init-webview my_web --title "WebView App"
pureapk pack-webview my_web/ -o web.apk --release

pureapk init-kivy my_kivy --title "Kivy App"
pureapk pack-kivy my_kivy/ -o kivy.apk --release

pureapk init-pygame my_game --title "Pygame App"
pureapk pack-pygame my_game/ -o game.apk --release

pureapk init-pyside my_qt --title "PySide App"
pureapk pack-pyside my_qt/ -o qt.apk --release
pureapk init-pyqt my_browser --title "PyQt6 Browser"
pureapk pack-pyqt my_browser/ -o qt_browser.apk --orientation portrait --release

# Install Dependencies directly into Application Folder
pureapk install-deps my_app/ requests certifi urllib3
pureapk install-deps my_app/ -r requirements.txt

# Sign APK with v1 (JAR) and v2 (APK Sig Block 42) Schemes
pureapk sign my_app.apk

# Compile Text AndroidManifest.xml into Binary AXML
pureapk compile-manifest AndroidManifest.xml -o AndroidManifest.axml

# Android 15 16KB Page Alignment & Verification
pureapk zipalign -c application.apk
pureapk zipalign application.apk -o aligned.apk

# Android Precompiled Wheel (.whl) Unpacker (lib/<abi>/ + Python modules)
pureapk unpack-wheel package-android_24_arm64_v8a.whl my_app/

# Generate Cloud CI for Cython & Android NDK (16KB aligned builds in GitHub Actions)
pureapk init-ci my_app/ --cython

# Full cycle of patching and re-signing an existing APK:
pureapk extract app_v1.apk ./workspace/
pureapk install-deps ./workspace/ requests
pureapk unpack-wheel numpy-android_aarch64.whl ./workspace/
pureapk pack ./workspace/ -o app_v2.apk --sign

# Build Android or Pure Python Wheels for Any Python Version (cp38 - cp314)
pureapk pack-wheel my_app/ -o dist/ -n my-app -v 1.0.0 --python-tag cp310 --abi arm64-v8a

# Build Universal Engine Wheels Decoupled from Local Environment
pureapk pack-wheel -o dist/ -n kivy-engine --framework kivy --python-tag cp310 --abi arm64-v8a

# Apple iOS IPA Packaging, Mach-O Verification, Signing & OTA Distribution (without macOS)
pureapk init-ios ios_app/ --title "MyIOSApp" --bundle-id "com.company.app" [--webview]
pureapk pack-ipa ios_app/ -o app.ipa --title "MyIOSApp" [--version 1.0.0 --min-ios 15.0 --allow-http]
pureapk verify my_app.ipa
pureapk sign-ipa my_app.ipa -o signed.ipa --profile embedded.mobileprovision --p12 dev.p12 --password secret
pureapk ipa-profile my_app.ipa
pureapk ipa-check --p12 dev.p12 --password secret --profile embedded.mobileprovision --ipa signed.ipa
pureapk ipa-ota signed.ipa --url https://example.com/signed.ipa --html --manifest-url https://example.com/manifest.plist
pureapk ipa-csr -o developer.certSigningRequest --email dev@company.com --name "Team Name"
pureapk ipa-import-cert --cer ios.cer --key developer.key -o dev.p12 --password secret

# Google Play AAB, Microsoft Store MSIX & Keystore
pureapk pack-aab project_dir/ -o app.aab
pureapk init-windows win_app/ --title "MyWinApp" --package "MyCompany.MyWinApp"
pureapk pack-msix win_app/ -o app.msix
pureapk generate-keystore -o release.keystore --alias production
```

---

## 🧪 Testing

The test suite achieves **100% test pass rate** across all Python implementations and operating systems:

```bash
# Run pytest with uv
uv run pytest tests/ -v

# Run with test coverage
uv run pytest --cov=pureapk tests/
```

---

## 📄 License

MIT License — Copyright (c) 2026 eminsk.
