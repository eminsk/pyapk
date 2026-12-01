"""Tests for pureapk.telemetry crash diagnostics and reporting."""

import os
from pathlib import Path
import pytest

from pureapk.telemetry import (
    CrashReporter,
    get_device_info,
    setup_crash_reporter,
    make_kivy_emergency_screen,
)


def test_device_info():
    info = get_device_info()
    assert "platform" in info
    assert "python" in info
    assert "machine" in info
    assert "time" in info


def test_crash_reporter_instance(tmp_path):
    reporter = CrashReporter(app_name="testapp", webhook_url=None, auto_hook_kivy=False)
    test_log = tmp_path / "test_debug.log"
    reporter.log_paths = [str(test_log)]

    reporter.emit("INFO", "Test event 123", extra_val=42)
    assert test_log.exists()
    content = test_log.read_text(encoding="utf-8")
    assert "Test event 123" in content
    assert "INFO" in content

    # Test fatal logging
    try:
        raise ValueError("Simulated fatal crash")
    except ValueError as e:
        import sys
        reporter.fatal(*sys.exc_info(), where="in test_telemetry")

    crash_log = tmp_path / "test_debug_last_crash.txt"
    assert crash_log.exists()
    crash_content = crash_log.read_text(encoding="utf-8")
    assert "Simulated fatal crash" in crash_content
    assert "in test_telemetry" in crash_content


def test_setup_crash_reporter(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    CrashReporter._instance = None
    rep = setup_crash_reporter("myquickapp")
    assert rep.app_name == "myquickapp"
    assert CrashReporter.get_instance() is rep
    assert setup_crash_reporter("myquickapp") is rep


def test_crash_reporter_dedup_and_size_rotation(tmp_path):
    rep = CrashReporter(
        app_name="dedup",
        webhook_url=None,
        auto_hook_kivy=False,
        max_log_bytes=65_536,
    )
    log_path = tmp_path / "dedup.log"
    rep.log_paths = [str(log_path)]
    for _ in range(25):
        rep.emit("CRITICAL", "Frame error", traceback="Traceback: identical frame")
    text = log_path.read_text(encoding="utf-8")
    assert text.count("Traceback: identical frame") == 3
    assert "Suppressing further identical repeated tracebacks" in text


def test_device_info_uses_active_session_and_emergency_ui_is_ascii_safe() -> None:
    from pureapk import telemetry as _tm

    CrashReporter._instance = CrashReporter(app_name="sesscheck", auto_hook_kivy=False)
    CrashReporter._instance._session = "20261201-999999"
    try:
        info = get_device_info()
        assert info["session"] == "20261201-999999"
    finally:
        CrashReporter._instance = None

    import inspect
    src = inspect.getsource(make_kivy_emergency_screen)
    assert "⚠️" not in src
    assert "📋" not in src
    assert "✓" not in src
    assert "use_handles=False" in src
