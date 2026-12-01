"""Tests for pure Python Android Binary XML (AXML) encoder."""

from __future__ import annotations

from pathlib import Path
import pytest
from pureapk.cli import main
from pureapk.manifest import AndroidManifest, AxmlEncoder

SAMPLE_XML = """<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="org.example.coolapp"
    android:versionCode="205"
    android:versionName="2.5.0">
    <uses-sdk android:minSdkVersion="26" android:targetSdkVersion="34" />
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <application android:label="Cool App" android:icon="@mipmap/ic_launcher">
        <activity android:name="org.example.coolapp.MainActivity" android:exported="true" />
    </application>
</manifest>"""


def test_axml_encoder_basic() -> None:
    encoded = AxmlEncoder.encode(SAMPLE_XML)
    assert len(encoded) > 100
    assert encoded[:2] == b"\x03\x00"  # AXML header magic

    # Parse back with AndroidManifest
    manifest = AndroidManifest(encoded)
    assert manifest.package_name == "org.example.coolapp"
    assert manifest.version_code == 205
    assert manifest.version_name == "2.5.0"
    assert manifest.min_sdk_version == 26
    assert manifest.target_sdk_version == 34
    assert "android.permission.INTERNET" in manifest.permissions
    assert "android.permission.ACCESS_NETWORK_STATE" in manifest.permissions
    assert "org.example.coolapp.MainActivity" in manifest.activities
    assert manifest.application_label == "Cool App"


def test_axml_encoder_from_bytes() -> None:
    encoded = AxmlEncoder.encode(SAMPLE_XML.encode("utf-8"))
    manifest = AndroidManifest(encoded)
    assert manifest.package_name == "org.example.coolapp"
    assert manifest.version_code == 205


def test_cli_compile_manifest(tmp_path: Path) -> None:
    xml_file = tmp_path / "AndroidManifest.xml"
    xml_file.write_text(SAMPLE_XML, encoding="utf-8")
    out_axml = tmp_path / "AndroidManifest.bin"

    exit_code = main(["compile-manifest", str(xml_file), "-o", str(out_axml)])
    assert exit_code == 0
    assert out_axml.exists()

    manifest = AndroidManifest(out_axml.read_bytes())
    assert manifest.package_name == "org.example.coolapp"
    assert manifest.version_code == 205


def test_patch_binary_axml_with_legacy_storage_and_sdk_overrides() -> None:
    from pureapk.manifest import ANDROID_ATTR_RESOURCE_IDS, TYPE_INT_BOOLEAN, normalize_permission

    assert ANDROID_ATTR_RESOURCE_IDS["requestLegacyExternalStorage"] == 0x01010603
    assert normalize_permission("READ_EXTERNAL_STORAGE") == "android.permission.READ_EXTERNAL_STORAGE"

    encoded = AxmlEncoder.encode(SAMPLE_XML)
    patched = AxmlEncoder.patch_binary_axml(
        encoded,
        package_name="org.eminsk.upgraded",
        app_label="Upgraded App",
        version_code=11,
        version_name="1.5.0",
        permissions=["READ_EXTERNAL_STORAGE", "WRITE_EXTERNAL_STORAGE", "MANAGE_EXTERNAL_STORAGE"],
        min_sdk=23,
        target_sdk=33,
        request_legacy_external_storage=True,
        orientation="portrait",
    )

    m = AndroidManifest(patched)
    assert m.package_name == "org.eminsk.upgraded"
    assert m.version_code == 11
    assert m.version_name == "1.5.0"
    assert m.min_sdk_version == 23
    assert m.target_sdk_version == 33
    assert m.application_label == "Upgraded App"
    assert "android.permission.READ_EXTERNAL_STORAGE" in m.permissions
    assert "android.permission.WRITE_EXTERNAL_STORAGE" in m.permissions
    assert "android.permission.MANAGE_EXTERNAL_STORAGE" in m.permissions
    app_elem = next(c for c in m._root.children if c.tag == "application")
    attr = app_elem.attributes["requestLegacyExternalStorage"]
    assert attr.value == "true"
    assert attr.data_type == TYPE_INT_BOOLEAN
