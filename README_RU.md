<div align="center">

# ⚡ pureapk / pyapk

### Pure Python движок для Android APK, мульти-стор упаковщик и инструментарий
**Zero dependencies (0 внешних зависимостей), парсинг через zero-copy memoryview, 100% пройденных тестов на CPython 3.8–3.16, Free-Threaded (No-GIL) и PyPy.**

[ 🇬🇧 English Documentation ](https://github.com/eminsk/pyapk#readme) | [ 🇷🇺 Документация на русском ](https://github.com/eminsk/pyapk/blob/main/README_RU.md)

[![Версия релиза](https://img.shields.io/github/v/release/eminsk/pyapk?logo=github&label=Release&color=0969da)](https://github.com/eminsk/pyapk/releases)
[![Версия PyPI](https://img.shields.io/pypi/v/pureapk?logo=pypi&logoColor=white&label=PyPI&color=0969da&v=1.16.0)](https://pypi.org/project/pureapk/)
[![Версия Conda](https://img.shields.io/conda/vn/m_n_nik/pureapk?logo=anaconda&logoColor=white&label=Conda&color=44A833)](https://anaconda.org/m_n_nik/pureapk)
[![Скачивания PyPI](https://img.shields.io/pypi/dm/pureapk.svg?style=flat&logo=pypi)](https://pypi.org/project/pureapk/)
[![Debian / Ubuntu PPA](https://img.shields.io/badge/Debian%20%2F%20Ubuntu-APT%20PPA-E95420.svg?style=flat)](https://eminsk.github.io/ppa/)
[![Портал разработчика](https://img.shields.io/badge/Developer%20Portal-eminsk.github.io-00F0FF.svg?style=flat)](https://eminsk.github.io/)
[![Версии Python](https://img.shields.io/badge/python-3.8_--_3.16-3776AB.svg?style=flat&logo=python&logoColor=white)](https://pypi.org/project/pureapk/)
[![Free-Threaded No-GIL](https://img.shields.io/badge/No--GIL-3.13t%20--%203.16t-brightgreen?style=flat)](https://peps.python.org/pep-0703/)
[![PyPy](https://img.shields.io/badge/PyPy-3.8_--_3.12-yellow.svg?style=flat&logo=pypy)](https://pypy.org/)
[![Ноль зависимостей](https://img.shields.io/badge/зависимости-0%20внешних-success.svg?style=flat)](https://github.com/eminsk/pyapk)
[![Платформы](https://img.shields.io/badge/платформы-Apple_macOS_%7C_Linux_%7C_Windows-lightgrey.svg?style=flat)](https://github.com/eminsk/pyapk)
[![Тесты](https://img.shields.io/badge/тесты-100%20passed%20(100%25)-2ea44f.svg?style=flat&logo=pytest&logoColor=white)](https://github.com/eminsk/pyapk)
[![CI Матрица](https://github.com/eminsk/pyapk/actions/workflows/ci.yml/badge.svg)](https://github.com/eminsk/pyapk/actions/workflows/ci.yml)
[![GitHub Stars](https://img.shields.io/github/stars/eminsk/pyapk?style=flat&logo=github)](https://github.com/eminsk/pyapk/stargazers)
[![Лицензия: MIT](https://img.shields.io/badge/Лицензия-MIT-yellow.svg?style=flat)](https://opensource.org/licenses/MIT)
[![Поддержать (USDT)](https://img.shields.io/badge/Donate-USDT_(TRC20)-26A17B?style=flat&logo=tether&logoColor=white)](https://tronscan.org/#/address/TDVbEdnpgNgoAhNcn1EwXxWHiR3RKLit5P)

> ### 🤝 Сообщество, поддержка и обратная связь
> - 🐛 **Нашли ошибку или некорректный APK?** Пожалуйста, [откройте Issue](https://github.com/eminsk/pyapk/issues) — багрепорты рассматриваются и закрываются оперативно!
> - 💬 **Вопросы, идеи по мобильной сборке или сторам?** Загляните в [GitHub Discussions](https://github.com/eminsk/pyapk/discussions).
> - ⭐ **Полезна библиотека?** Поставьте звезду репозиторию на GitHub — это помогает другим Python-разработчикам узнать о проекте!
> - ☕ **Поддержать разработку (USDT TRC-20):** `TDVbEdnpgNgoAhNcn1EwXxWHiR3RKLit5P` ([Проверить на TronScan](https://tronscan.org/#/address/TDVbEdnpgNgoAhNcn1EwXxWHiR3RKLit5P))

[**Быстрый старт**](#-установка) • [**Совместимость**](#-универсальная-матрица-совместимости) • [**Python API**](#-использование-python-api) • [**Kivy и Pygame**](#-поддержка-kivy-и-pygame-без-лишней-обвязки) • [**Публикация в сторы**](#-подготовка-к-публикации-в-магазины-приложений) • [**Команды CLI**](#-консольная-утилита-cli)

</div>

---

## 🧩 Универсальная матрица совместимости

`pureapk` **не требует скомпилированных C-расширений** и работает исключительно на стандартной библиотеке Python. Протестирован в 54 независимых средах CI с результатом 100% пройденных тестов:

| Среда / Интерпретатор | Поддерживаемые версии | Режим исполнения | Статус в CI |
|:---|:---|:---|:---:|
| **CPython (Стандартный)** | 3.8, 3.9, 3.10, 3.11, 3.12, 3.13, 3.14, 3.15, 3.16 (Alpha) | Стандартный байткод + GIL | ✅ 100% Успешно (27/27) |
| **CPython (Free-Threaded)** | 3.13t, 3.14t, 3.15t, 3.16t (Alpha) | Многопоточность No-GIL (PEP 703) | ✅ 100% Успешно (12/12) |
| **PyPy (JIT Ускорение)** | pypy3.8, pypy3.9, pypy3.10, pypy3.11, pypy3.12 | Tracing JIT рантайм | ✅ 100% Успешно (15/15) |
| **Операционные системы** | Windows (7, 8, 10, 11), Linux, macOS (Intel и Apple Silicon) | x86_64, ARM64 | ✅ 100% Успешно |

---

## 🚀 Ключевые преимущества

- 🛡️ **Ноль внешних зависимостей (Zero Dependencies)**: Построен исключительно на примитивах стандартной библиотеки (`struct`, `zipfile`, `hashlib`, `xml.etree`). Больше не нужны гигабайты Android SDK, NDK, Java Virtual Machine и Gradle на хост-машине.
- 🚫 **Без Java и Android Studio**: Никакой установки 15–20 ГБ SDK, NDK, OpenJDK и Gradle. Все операции с APK (бинарный AXML, DEX, 16KB-выравнивание и подпись) выполняются на 100% чистом Python за секунды.
- 🔧 **Доработка и моддинг готовых APK**: Извлечение любого существующего APK (`pureapk extract`), замена кода/ресурсов/манифеста, добавление wheels, автоматическая очистка старого `META-INF/`, перевыравнивание под Android 15 и переподпись (`pureapk pack --sign`).
- ⚡ **Zero-Copy и минимальная память**: Во всех ключевых классах строго используется `__slots__` (без оверхеда динамического словаря `__dict__`) и срезы `memoryview`.
- 🎯 **Функциональная архитектура без циклов и ветвлений**: Чистые паттерны функционального программирования, таблицы диспетчеризации словарей и потоки итераторов для предсказуемого и быстрого исполнения в горячих путях.
- 🧵 **Безопасность в Free-Threaded (No-GIL)**: Поддержка параллельного парсинга без блокировок и потокобезопасная ленивая инициализация свойств.
- 📱 **Встроенный тулчейн для Kivy, Pygame и GUI**: Генерация каркасов проектов, создание манифестов и прямая упаковка в APK с 4-байтным и 16-килобайтным (Android 15+) ZIP-выравниванием ресурсов и библиотек `.so` (Android тег `0xd935`).
- 🧩 **Поддержка Android Wheels и Cython**: Нативная распаковка предсобранных `.whl` пакетов с раскладкой `.so` по каталогам `lib/<abi>/` и встроенный генератор GitHub Actions CI для облачной компиляции C/Cython под Android NDK без засорения локальной системы.
- 🏬 **Публикация в маркетплейсы**: Встроенная сборка пакетов для Google Play (`.aab` Android App Bundle), Apple App Store (`.ipa` с `Info.plist`) и Microsoft Store (`.msix` с `AppxBlockMap.xml`).
- 🛠️ **Двойной CLI**: Доступны алиасы команд `pureapk` и `pyapk` как с человекопонятным, так и со структурированным выводом в `--json`.

---

## 📦 Установка

```bash
# Стандартная чистая установка через PyPI (ноль зависимостей, всего ~35 КБ)
pip install pureapk

# С предустановленными библиотеками для локального запуска (опционально)
pip install "pureapk[flet]"    # вместе с Flutter/Flet
pip install "pureapk[kivy]"    # вместе с Kivy
pip install "pureapk[pygame]"  # вместе с Pygame-CE
pip install "pureapk[toga]"    # вместе с BeeWare Toga
pip install "pureapk[all]"     # всё включено

# Либо установка обратно-совместимого алиаса
pip install pyapk

# С помощью менеджера uv
uv add pureapk
```

### Установка готового универсального колеса прямо из GitHub Releases
```bash
pip install https://github.com/eminsk/pyapk/releases/download/v1.16.0/pureapk-1.16.0-py3-none-any.whl
```

### Установка в Ubuntu / Debian через официальный репозиторий APT (PPA)
```bash
# Подключение репозитория eminsk PPA
curl -sS https://eminsk.github.io/ppa/setup.sh | sudo bash

# Установка пакета pureapk
sudo apt install python3-pureapk

# Либо установка готового пакета .deb напрямую
sudo dpkg -i python3-pureapk_1.16.0-1_all.deb
```

### Установка через Conda / Mamba / Pixi (Anaconda.org)
```bash
# Установка через conda из персонального канала
conda install -c m_n_nik pureapk

# Либо через mamba / pixi
mamba install -c m_n_nik pureapk
pixi add --channel m_n_nik pureapk
```

---

## 💻 Использование Python API

### 1. Базовый анализ и инспекция APK

```python
from pureapk import APK

with APK("path/to/application.apk") as apk:
    print("Имя пакета:    ", apk.package_name)
    print("Версия:        ", apk.version_name)
    print("Код версии:    ", apk.version_code)
    print("Min SDK:       ", apk.min_sdk_version)
    print("Target SDK:    ", apk.target_sdk_version)
    print("Разрешения:    ", apk.permissions)
    print("Активити:      ", apk.activities)
    print("Архитектуры:   ", apk.native_architectures)
```

### 2. Быстрое извлечение метаданных в одну строчку

```python
import pureapk

metadata = pureapk.inspect("application.apk")
print(metadata["package_name"], metadata["version_name"])
```

### 3. Анализ Multi-DEX и Dalvik байткода

```python
with APK("application.apk") as apk:
    dex = apk.dex
    print(f"Всего DEX файлов: {dex.dex_count}")
    print(f"Всего классов:    {dex.total_classes}")
    print(f"Всего методов:    {dex.total_methods}")
    print(f"Всего полей:      {dex.total_fields}")
    print(f"Всего строк:      {dex.total_strings}")
```

### 4. Проверка подписей и отпечатков сертификатов

```python
with APK("application.apk") as apk:
    sig = apk.signature
    print("Подписан:   ", sig.is_signed)
    print("Схемы:      ", sig.scheme_names)  # например, ('v1', 'v2', 'v3')

    for cert in sig.certificates:
        print("Файл:       ", cert.filename)
        print("SHA-256:    ", cert.sha256)
        print("SHA-1:      ", cert.sha1)
        print("MD5:        ", cert.md5)
```

### 5. Проверка выравнивания 16 КБ (Android 15 Ready) и zipalign

```python
from pureapk import APK
from pureapk.builder import zipalign

# Проверка соответствия Android 15
with APK("application.apk") as apk:
    print("Android 15 Ready (16KB):", apk.is_aligned_16k)
    align_info = apk.check_alignment()
    print("Выровнено:", align_info["is_aligned"])
    print("Библиотек .so:", align_info["aligned_so_files"], "/", align_info["total_so_files"])

# Выравнивание существующего APK на чистом Python (4B для файлов, 16KB для .so)
zipalign("unaligned.apk", "aligned.apk", so_alignment=16384, file_alignment=4)
```

### 6. Распаковка Android Wheels (.whl) в проект

```python
from pureapk.wheels import AndroidWheelHelper

# Инспекция состава wheel
info = AndroidWheelHelper.inspect_wheel("numpy-2.1.0-cp312-android_aarch64.whl")
print(f"Пакет: {info['distribution_name']} {info['version']}, ABI: {info['detected_abi']}")
print(f"Найдено .so библиотек: {info['native_libraries_count']}")

# Распаковка: .so направляются в lib/<abi>/, а Python-код — в проект
AndroidWheelHelper.unpack_wheel("numpy-2.1.0-cp312-android_aarch64.whl", target_dir="./my_app")
```

### 7. Генерация облачного CI для Cython и NDK

```python
from pureapk.ci import GitHubCythonWorkflowHelper

# Генерация готового .github/workflows/build-native.yml и шаблонов Cython
res = GitHubCythonWorkflowHelper.scaffold_project("./my_app", cython=True)
print("Создан CI воркфлоу:", res["workflow_path"])
```

### 8. Доработка, модификация и переподпись готовых APK (Modding & Patching)

`pureapk` позволяет разобрать готовый APK, внести изменения и собрать новую подписанную версию без Java и Android Studio:

```python
from pureapk import APK
from pureapk.builder import pack
from pureapk.wheels import AndroidWheelHelper

# 1. Распаковываем существующий APK в рабочую папку
with APK("my_app_v1.apk") as apk:
    apk.extract("./patched_app")

# 2. Добавляем новые скомпилированные библиотеки (.so) из Android Wheel
AndroidWheelHelper.unpack_wheel("cool_lib-android_aarch64.whl", target_dir="./patched_app")

# 3. Собираем новую готовую версию v2:
#    - автоматически очищает старый META-INF/ (удаляет старую подпись)
#    - выравнивает .so библиотеки по границе 16 КБ (Android 15)
#    - генерирует свежие v1 и v2 цифровые подписи
pack(
    source_dir="./patched_app",
    output_apk="my_app_v2.apk",
    sign=True,
    auto_axml=True,
    so_alignment=16384,
)
```

### 9. Встроенная диагностика сбоев и телеметрия (`pureapk.telemetry`)

«Молчаливые» вылеты приложений на мобильных устройствах крайне сложны для отладки. В `pureapk` встроен полноценный модуль телеметрии и краш-репортинга, который **автоматически внедряется во все упаковываемые приложения Kivy и Pygame**:

```python
from pureapk.telemetry import setup_crash_reporter, get_device_info

# Инициализируем репортер в начале main.py
reporter = setup_crash_reporter(app_name="MyMobileApp")

# Метаданные устройства: платформа, версия Python, аппаратные характеристики
info = get_device_info()
print("Устройство:", info)

# Отправка событий или телеметрии
reporter.emit("INFO", "Приложение успешно инициализировано")
```

#### Что происходит при непредвиденном сбое?
1. **Автоматическая запись**: Полный стек ошибки мгновенно записывается в `/sdcard/Download/app_crash.log`, `/storage/emulated/0/Download/app_crash.log` и `last_crash.txt`.
2. **Аварийный экран восстановления**: Вместо чёрного экрана или резкого закрытия Kivy выводит визуальный интерфейс диагностики с полным описанием ошибки и кнопкой **«📋 Скопировать лог ошибки»** для моментальной отправки разработчику.
3. **Хук логов Kivy**: Ошибки `Logger.error()` и необработанные исключения главного цикла `EventLoop` перехватываются до того, как Android закроет процесс активности.

### 10. Внедрение нативного рантайма Python 3.10 (`prepare-runtime`)

Превратите любой проект-скелет в **100% самодостаточный исполняемый Android APK** с настоящим CPython 3.10, нативными библиотеками SDL2 и Kivy (`.so`), Dalvik multi-DEX байткодом и компилированными таблицами ресурсов `resources.arsc`:

```bash
# Разворачиваем полный нативный рантайм из базового шаблона или APK
pureapk prepare-runtime --from-apk base_runtime.apk ./my_project

# Теперь собираем и подписываем полноценное рабочее приложение
pureapk pack-kivy ./my_project -o my_app.apk --release
```

Через Python API:
```python
from pureapk.frameworks import KivyAppHelper

# Извлекает lib/arm64-v8a/libpython3.10.so, classes.dex, classes2.dex и ресурсы в проект
stats = KivyAppHelper.prepare_runtime("base_runtime.apk", "./my_project")
print(f"Извлечено {stats['extracted_so']} нативных библиотек и {len(stats['dex_files'])} DEX-файлов")
```

### 11. Масштабирование DisplayMetrics на Android 10+ и защита PyJNIus Cython 3

Приложения на Kivy на Android 10+ часто падают или получают отрицательные размеры `dp()`/`sp()` из-за `Hardware.getDPI() == -1`, изменений Cython 3 в PyJNIus и отсутствия защиты при закрытии заставки. `pureapk` автоматически устраняет эти проблемы в `sitecustomize.py` и компиляторе `.pyc`:
- **Чтение Android DisplayMetrics до инициализации Kivy**: Извлекает `android.content.res.Resources.getSystem().getDisplayMetrics()` в `KIVY_DPI`, `KIVY_METRICS_DENSITY` и `KIVY_METRICS_FONTSCALE` до импорта `kivy.metrics`, а также защищает `MetricsBase.dpi`, `density` и `fontscale` обёртками `AliasProperty` (`AttributeError: '_JavaClass__cls_storage'`).
- **Изолированные патчи метакласса PyJNIus Cython 3**: Выполняет патчи `MetaJavaClass`, `JavaClass.__getattr__`, `jnius.reflect.Class` и `PythonJavaClass.__javacontext__ = "app"` в раздельных блоках `try/except`, чтобы неизменяемые Cython-типы не срывали исправление рефлексии.
- **BOM-безопасная AST-инъекция и логические пути `.pyc`**: Декодирует `main.py` через `utf-8-sig`, проверяет верхнеуровневый `import sitecustomize` через AST и передаёт логический `dfile` при компиляции байткода для чистых стектрейсов.
- **Защита закрытия заставки**: Перехватывает `EventLoopBase.remove_android_splash()`, исключая сбой при переходе от сплеш-скрина к основному окну.

### 12. Переопределение манифеста Kivy и Pygame, pure-Python шим SDL2 Pygame и фиксы Python 3.10+ (v1.15.5+)

Команды `pack-kivy` (`KivyAppHelper.pack_app()`) и `pack-pygame` (`PygameAppHelper.pack_app()`) поддерживают единый бинарный патчинг `AndroidManifest.xml` базового рантайма, упаковку зависимостей и запуск Pygame-игр на Kivy/SDL2 рантаймах без Android SDK:

```bash
pureapk pack-kivy ./my_app -o MyApp.apk -p com.example.myapp --title "My App" \
  --version-code 15 --version-name 1.5.0 \
  --permissions READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE \
  --legacy-storage --min-sdk 24 --target-sdk 34 \
  --packages pydantic,anyio --seed-android-shim --release

# Pygame-приложения теперь запускаются даже поверх стандартных Kivy/SDL2 рантаймов (через pureapk._pygame_shim),
# либо используйте --runtime-apk / PUREAPK_PYGAME_RUNTIME_APK для сборок с нативным pygame:
pureapk pack-pygame ./my_game -o MyGame.apk --runtime-apk ./base_runtime.apk \
  --version-code 4 --permissions VIBRATE,INTERNET --seed-android-shim --release
```

- **Бинарный патч AXML манифеста и авто-определение Activity**: Переопределяет package name, заголовок приложения, `versionCode`, `versionName`, `minSdkVersion`, `targetSdkVersion`, `requestLegacyExternalStorage`, `usesCleartextTraffic`, `windowSoftInputMode`, видимость пакетов в `<queries>`, вычисленный `screenOrientation` (`--orientation` / `final_orient`), `<uses-permission>`, а также проверяет `classes*.dex` рантайма для точного выбора `PythonSDLActivity` или `PythonActivity`.
- **Защита ориентации SDL2 и совместимость Python 3.10 (`v1.15.5+`)**: Автоматически пробрасывает `KIVY_ORIENTATION` и `SDL_HINT_ORIENTATION` в `sitecustomize.py`, добавляет бэкпорт `re.NOFLAG = 0` и настраивает `SSL_CERT_FILE` / `REQUESTS_CA_BUNDLE` из встроенного `certifi`.
- **Упаковка `assets/` и фильтрация скриптов сборки (`v1.15.5+`)**: Автоматически помещает каталог `assets/` не-WebView нативных Python-приложений внутрь `assets/private.tar` в формате USTAR для распаковки рантаймом p4a (сохраняя верхнеуровневые `private.tar`/`private.mp3`/`channel.txt`), а также исключает файлы `.bat`, `.cmd`, `.sh`, `.plist` и `.spec`.
- **Pure-Python SDL2/Kivy шим Pygame (`pureapk._pygame_shim`)**: Автоматически помещает совместимую pure-Python реализацию `pygame` в `_applibs/pygame/` (`Surface`, `Rect`, `Color`, `draw`, `transform`, `font`, `image`, `event`, `display`, `mouse`, `key`, `mixer`, `math.Vector2`, `time.Clock`), если в рантайме отсутствует нативный модуль `pygame`.
- **Автоупаковка зависимостей в `_applibs` (`--packages`)**: Копирует указанные pure-Python пакеты из окружения, игнорируя осиротевшие каталоги без `__init__.py`.
- **Усиленные Android-прослойки (`--seed-android-shim`)**: Внедряет GC-безопасные `android.runnable`, `android.permissions`, `android.to_jint()`, `android.hide_presplash`, `android.set_system_bars_color(..., nav_color=...)`, `PythonJavaClass.__javacontext__ = "app"`, шим `exceptiongroup` и защиту `sitecustomize.py`.

### 13. Мост Qt6 / PyQt6 / PySide6 и `QtWebEngineView` для Android (`v1.16.0+`)

`pureapk` (`_qt_shim` + `_webview_dex`) позволяет запускать мобильные и десктопные Qt-браузеры и GUI-приложения (`PyQt6`, `PySide6`, `PyQt5`, `PySide2`) внутри стандартного рантайма Kivy/SDL2 на базе аппаратно-ускоренного Chromium `android.webkit.WebView` без сборки многосотмегабайтных нативных Qt-библиотек:

```bash
# Инициализация и упаковка QtWebEngine-браузера в APK (алиасы: init-pyside/init-pyqt, pack-pyside/pack-pyqt)
pureapk init-pyqt my_qt_browser --title "Qt6 Browser"
pureapk pack-pyqt my_qt_browser/ -o qt_browser.apk -p com.example.qtbrowser --orientation portrait --release
```

- **Pure-Python Dalvik WebView DEX-мост (`pureapk._webview_dex`)**: Генерирует валидный multi-DEX `classes*.dex` (`WebViewCallback`, `BridgeWebViewClient`, `BridgeWebChromeClient`) без JDK/d8, обеспечивая перехват запросов `shouldBlockUrl` (AdBlock) в IO-потоке Chromium, коллбэки прогресса/заголовка/URL/ошибок, `DownloadListener` и обработку внешних Intent (`tel:`, `mailto:`, `tg:`).
- **Полноценный браузерный интерфейс и вкладки**: Поддерживает `QMainWindow` (`addToolBar`, `setCentralWidget`, `statusBar`), `QToolBar` (`addAction`, `addWidget`), изоляцию Z-порядка `QTabWidget` / `QStackedWidget`, перехватчик `QWebEngineProfile.setUrlRequestInterceptor(...)`, `QLineEdit`, `QProgressBar`, `QDialog`/`QMessageBox`, `QThread`, потокобезопасные сигналы `pyqtSignal` -> `Clock`, светлый фон по умолчанию (`AndroidColor.WHITE`) и точные отступы в `FrameLayoutParams.setMargins(...)`.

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

## 🎮 Поддерживаемые Python GUI и игровые фреймворки

`pureapk` предоставляет готовую шаблонизацию проектов, синтез манифестов и прямую упаковку для всех ключевых Python-фреймворков на **любой операционной системе** (включая Windows 7/10/11, macOS, Linux) без необходимости ставить Android Studio:

| Фреймворк | Назначение и архитектура | Вспомогательный класс | Поддерживаемые форматы |
| :--- | :--- | :--- | :--- |
| **Kivy** | Сенсорный интерфейс, мобильные бизнес-клиенты, дашборды | `KivyAppHelper` | Android APK, Google Play AAB, iOS IPA, Windows MSIX |
| **Pygame** | 2D аркады, физические симуляции, ретро-игры | `PygameAppHelper` | Android APK, Google Play AAB, iOS IPA, Windows MSIX |
| **Flet** | Современный UI на Flutter (Material 3 / Cupertino) | `FletAppHelper` | Android APK, Google Play AAB, iOS IPA, Windows MSIX |
| **BeeWare (Toga)** | Нативные системные виджеты ОС (`android.widget.*`, WinUI) | `TogaAppHelper` | Android APK, Google Play AAB, iOS IPA, Windows MSIX |
| **Ren'Py** | Визуальные новеллы, текстовые квесты и сюжетные игры | `RenPyAppHelper` | Android APK, Google Play AAB, Windows MSIX |
| **WebView Apps** | HTML5/CSS/Tailwind UI + локальный Python бэкенд | `WebViewAppHelper` | Android APK, Google Play AAB, iOS IPA, Windows MSIX |
| **PySide6 / PyQt** | Qt6/Qt5 виджеты + Chromium `QtWebEngine` Android-мост | `PySideAppHelper` / `PyQtAppHelper` | Android APK, Google Play AAB, Windows MSIX |

```bash
# Инициализация структуры мобильных и десктопных проектов
pureapk init-kivy my_kivy_app --title "Моё Kivy Приложение"
pureapk init-pygame my_pygame_app --title "Space Shooter"
pureapk init-flet my_flet_app --title "Flet Mobile App"
pureapk init-toga my_toga_app --title "BeeWare Native App"
pureapk init-renpy my_novel --title "Интерактивная Новелла"
pureapk init-webview my_web_app --title "HTML5 Гибридное Приложение"
pureapk init-pyside my_qt_app --title "PySide6 Mobile App"

# Мгновенная упаковка в APK (для теста или релизный режим для сторов)
pureapk pack-kivy my_kivy_app -o app.apk --release
pureapk pack-pygame my_pygame_app -o shooter.apk --release
pureapk pack-flet my_flet_app -o flet.apk --release
pureapk pack-toga my_toga_app -o toga.apk --release
pureapk pack-renpy my_novel -o novel.apk --release
pureapk pack-webview my_web_app -o webview.apk --release
pureapk pack-pyside my_qt_app -o qtapp.apk --release
```

### 📦 Установка сторонних Python-зависимостей (`install-deps`)

Устанавливайте любые чистые Python-пакеты из PyPI прямо в папку проекта. `pureapk` автоматически скомпилирует их в байткод (`.pyc`) и упакует в `assets/private.tar`:

```bash
# Установка отдельных пакетов (requests, urllib3, certifi, pydantic и др.)
pureapk install-deps my_app requests certifi urllib3

# Или установка списка зависимостей из requirements.txt
pureapk install-deps my_app -r requirements.txt
```

---

## 🏬 Подготовка к публикации в магазины приложений

`pureapk` поддерживает подготовку пакетов для личных кабинетов разработчика:

### 1. Google Play Console (`.aab` и релизные ключи)
Google Play требует формат Android App Bundle (`.aab`) и подпись продакшн-ключом:
```bash
# Генерация профиля релизного ключа
pureapk generate-keystore -o release.keystore --alias production

# Сборка пакета Google Play Android App Bundle (.aab)
pureapk pack-aab my_app/ -o application.aab
```

### 2. Apple App Store (`.ipa`, `Info.plist`, Mach-O и `CodeResources` Spec v2)
Создание каркаса, сборка, переподпись, глубокий аудит Mach-O и беспроводная дистрибуция iOS `.ipa` без Mac:
```bash
# Создание проекта iOS с UILaunchScreen в Info.plist (добавьте --webview для WKWebView/ATS)
pureapk init-ios ios_project --title "MyIOSApp" --bundle-id "com.company.iosapp" --version 1.2.0 --min-ios 15.0

# Сборка в архив .ipa (сохраняет POSIX +x права на Mach-O/скриптах и генерирует CodeResources Spec v2)
pureapk pack-ipa ios_project/ -o application.ipa --title "MyIOSApp" --bundle-id "com.company.iosapp" --version 1.2.0 --allow-http

# Аудит целостности IPA, Mach-O слайсов (arm64/x86_64, FairPlay DRM, WebKit/UIKit), POSIX +x прав и срока профиля
pureapk verify application.ipa

# Генерация OTA-манифеста manifest.plist и HTML-страницы установки для Safari (itms-services://)
pureapk ipa-ota application.ipa --url https://example.com/application.ipa --html --manifest-url https://example.com/manifest.plist
```

Python API для проверки Mach-O и iOS `.ipa`:
```python
from pureapk import AppleAppHelper, IPABuilder, IPASigner

report = AppleAppHelper.verify_ipa("application.ipa")
print("Bundle ID:", report["bundle_id"], "Архитектуры:", report["macho_info"]["architectures"])
print("Готов к установке:", report["sideload_ready"], "Executable +x:", report["executable_mode_valid"])
```

### 3. Microsoft Windows Store (`.msix` и `AppxBlockMap.xml`)
Генерация `AppxManifest.xml`, хэширование 64 КБ блоков и упаковка MSIX:
```bash
# Создание проекта Windows Store
pureapk init-windows win_project --title "MyWinApp" --package "MyCompany.MyWinApp"

# Сборка в пакет Microsoft Store .msix с картой блоков
pureapk pack-msix win_project/ -o application.msix
```

### 4. Китайские магазины приложений и мульти-канальная сборка (Huawei, Xiaomi, OPPO, Vivo, Tencent, TapTap)
В Китае сервисы Google Play заблокированы. Приложения распространяются через магазины производителей устройств, где требуются классические релизные `.apk` (формат Google Play `.aab` не принимается), обязательная 64-битная архитектура (`arm64-v8a`) и канальные метки (多渠道打包):
```bash
# Сборка маркированных APK под каждый китайский маркет одной командой:
pureapk pack-kivy my_app/ -o my_app_huawei.apk --channel huawei --release
pureapk pack-kivy my_app/ -o my_app_xiaomi.apk --channel xiaomi --release
pureapk pack-kivy my_app/ -o my_app_oppo.apk --channel oppo --release
pureapk pack-kivy my_app/ -o my_app_vivo.apk --channel vivo --release
pureapk pack-kivy my_app/ -o my_app_tencent.apk --channel tencent --release
```
Ваш Python-код может мгновенно считывать канал прямо во время выполнения:
```python
from pathlib import Path

channel_file = Path("assets/channel.txt")
store_channel = channel_file.read_text().strip() if channel_file.exists() else "generic"
print(f"Запущено из магазина: {store_channel}")
```

---

## 🔑 Сертификаты и цифровая подпись: Полное руководство

Публикация в магазины и распространение на устройствах требует цифровой подписи. Ниже приведено пошаговое руководство для каждой платформы.

### 1. 🤖 Android (Google Play, RuStore, Huawei AppGallery)

- **Debug-ключ (для тестирования на телефоне)**:
  Используется по умолчанию для быстрой установки по проводу или через Wi-Fi (`adb install app.apk`).
- **Release-ключ (для сторов и пользователей)**:
  Магазины приложений отвергают debug-подписи. Для релиза создаётся надёжный RSA-2048/4096 ключ:
  ```bash
  # Создание ключа релизной подписи через pureapk:
  pureapk generate-keystore -o release.keystore --alias production --password my_secret_pass

  # Либо через стандартную утилиту keytool:
  keytool -genkey -v -keystore release.keystore -alias production -keyalg RSA -keysize 2048 -validity 10000
  ```
- **Проверка подписи в pureapk**:
  ```bash
  pureapk verify my_app.apk
  # Вывод всех схем подписи (v1, v2, v3, v4) и отпечатков SHA-256 / SHA-1:
  pureapk info my_app.apk --json
  ```
- **Google Play App Signing**: При загрузке `.aab` в Google Play Console вы подписываете бандл своим ключом загрузки (**Upload Key**), а Google автоматически подписывает готовые APK своим мастер-сертификатом.

---

### 2. 🍏 Apple App Store и Sideloading (iOS & macOS)

- **Что требуется**:
  1. Аккаунт **Apple Developer Program** ($99/год) либо обычный Apple ID для локальной установки на 7 дней (AltStore / Sideloadly).
  2. **CSR и Сертификат** (`.certSigningRequest` + конвертация выданного Apple `.cer` в `.p12` через `pureapk ipa-csr` и `pureapk ipa-import-cert`).
  3. **Provisioning Profile** (`embedded.mobileprovision`), привязанный к App ID (`com.company.myapp`) и UDID тестовых устройств.
- **Кроссплатформенный рабочий цикл в pureapk (Windows, Linux и macOS)**:
  1. Сгенерируйте CSR и импортируйте `.cer` в `.p12`:
     ```bash
     pureapk ipa-csr -o developer.certSigningRequest --email dev@company.com --name "Team Name"
     pureapk ipa-import-cert --cer ios_distribution.cer --key developer.key -o cert.p12 --password secret
     ```
  2. Инициализируйте и соберите `.ipa` с XML-безопасным `Info.plist` (`UILaunchScreen`, `CFBundleURLTypes`, `--allow-http`) и сохранением `+x` прав на бинарники:
     ```bash
     pureapk init-ios my_app --title "CoolApp" --bundle-id "com.company.coolapp"
     pureapk pack-ipa my_app/ -o CoolApp.ipa --title "CoolApp" --version 1.0.0
     ```
  3. Переподпись и проверка связки сертификат + профиль (выявляет ошибку Xcode `0xe8008015`, просроченные профили, wildcard App ID и FairPlay DRM):
     ```bash
     pureapk sign-ipa CoolApp.ipa -o Signed.ipa --p12 cert.p12 --password secret --profile embedded.mobileprovision
     pureapk ipa-check --p12 cert.p12 --password secret --profile embedded.mobileprovision --ipa Signed.ipa
     pureapk ipa-profile Signed.ipa
     ```
  4. Нативная подпись Mach-O и публикация:
     - **На macOS**: `codesign -s "Apple Distribution: Team Name (TEAM_ID)" --entitlements entitlements.plist Payload/CoolApp.app`
     - **На Windows/Linux**: при наличии `zsign` в `PATH` команда `sign-ipa` вызывает его автоматически; для публикации в App Store используйте **Apple Transporter** -> **App Store Connect**.

---

### 3. 🪟 Windows (Microsoft Store & Sideloading)

- **Для публикации в официальный Microsoft Store**:
  - Вам **НЕ нужно** покупать дорогостоящий сертификат Code Signing!
  - При регистрации в **Microsoft Partner Center** ($19 разово) вам присваивается уникальный **Publisher ID** (вид: `CN=12345678-ABCD-EF01-...`).
  - Укажите этот ID при генерации манифеста:
    ```bash
    pureapk init-windows win_app --title "CoolApp" --package "MyCompany.CoolApp"
    pureapk pack-msix win_app/ -o CoolApp.msix
    ```
  - Загрузите `CoolApp.msix` в Partner Center. **Microsoft Store автоматически подпишет ваш пакет своим доверенным сертификатом Authenticode во время публикации.**
- **Для локальной установки вне магазина (Sideloading)**:
  - Создайте бесплатный сертификат разработчика в PowerShell:
    ```powershell
    $cert = New-SelfSignedCertificate -Type Custom -Subject "CN=MyCompany" -KeyUsage DigitalSignature -FriendlyName "PureApk Dev Cert" -CertStoreLocation "Cert:\CurrentUser\My"
    Export-PfxCertificate -Cert $cert -FilePath dev_cert.pfx -Password (ConvertTo-SecureString -String "1234" -Force -AsPlainText)
    ```
  - Подпишите пакет с помощью `SignTool`:
    ```powershell
    signtool sign /fd SHA256 /a /f dev_cert.pfx /p 1234 CoolApp.msix
    ```

---

## 🖥️ Консольная утилита (CLI)

Устанавливаются команды `pureapk` и `pyapk`.

```bash
# Сводная информация об APK
pureapk info application.apk
pureapk info application.apk --json

# Декодирование бинарного AndroidManifest.xml
pureapk manifest application.apk
pureapk manifest application.apk --json

# Список объявленных разрешений (Permissions)
pureapk permissions application.apk

# Анализ DEX-файлов и количества методов
pureapk dex application.apk

# Список файлов в архиве с контрольными суммами CRC32
pureapk files application.apk

# Проверка целостности и подписи
pureapk verify application.apk

# Распаковка содержимого APK
pureapk extract application.apk -o output_dir/

# Сборка директории в APK с выравниванием по 4 байта
pureapk pack src_directory/ -o output.apk

# Внедрение полного нативного рантайма Python (libpython, classes.dex, resources.arsc)
pureapk prepare-runtime --from-apk base_runtime.apk ./my_app

# Быстрый старт проектов и упаковка (Kivy, Pygame, Flet, Toga, Ren'Py, WebView)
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

# Установка зависимостей прямо в папку приложения
pureapk install-deps my_app/ requests certifi urllib3
pureapk install-deps my_app/ -r requirements.txt

# Цифровая подпись APK схемами v1 (JAR) и v2 (APK Signing Block)
pureapk sign my_app.apk

# Компиляция текстового AndroidManifest.xml в бинарный AXML
pureapk compile-manifest AndroidManifest.xml -o AndroidManifest.axml

# Проверка и выравнивание по страницам 16 КБ (готовность к Android 15)
pureapk zipalign -c application.apk
pureapk zipalign application.apk -o aligned.apk

# Распаковка Android Wheels (.whl -> lib/<abi>/ + модули Python)
pureapk unpack-wheel package-android_24_arm64_v8a.whl my_app/

# Генерация облачного CI для Cython и Android NDK (сборка без засорения системы)
pureapk init-ci my_app/ --cython

# Полный цикл доработки и переподписи готового APK:
pureapk extract app_v1.apk ./workspace/
pureapk install-deps ./workspace/ requests
pureapk unpack-wheel numpy-android_aarch64.whl ./workspace/
pureapk pack ./workspace/ -o app_v2.apk --sign

# Apple iOS: сборка IPA, проверка Mach-O, переподпись, CSR и OTA (без macOS)
pureapk init-ios ios_app/ --title "MyIOSApp" --bundle-id "com.company.app" [--webview]
pureapk pack-ipa ios_app/ -o app.ipa --title "MyIOSApp" [--version 1.0.0 --min-ios 15.0 --allow-http]
pureapk verify my_app.ipa
pureapk sign-ipa my_app.ipa -o signed.ipa --profile embedded.mobileprovision --p12 dev.p12 --password secret
pureapk ipa-profile my_app.ipa
pureapk ipa-check --p12 dev.p12 --password secret --profile embedded.mobileprovision --ipa signed.ipa
pureapk ipa-ota signed.ipa --url https://example.com/signed.ipa --html --manifest-url https://example.com/manifest.plist
pureapk ipa-csr -o developer.certSigningRequest --email dev@company.com --name "Team Name"
pureapk ipa-import-cert --cer ios.cer --key developer.key -o dev.p12 --password secret

# Магазины Google Play (AAB), Microsoft Store (MSIX) и релизные ключи
pureapk pack-aab project_dir/ -o app.aab
pureapk init-windows win_app/ --title "MyWinApp" --package "MyCompany.MyWinApp"
pureapk pack-msix win_app/ -o app.msix
pureapk generate-keystore -o release.keystore --alias production
```

---

## 🧪 Тестирование

Тестовый набор обеспечивает **100% прохождение тестов**:

```bash
# Запуск pytest через uv
uv run pytest tests/ -v

# Запуск с измерением покрытия кода
uv run pytest --cov=pureapk tests/
```

---

## 📄 Лицензия

MIT License — Copyright (c) 2026 eminsk.
