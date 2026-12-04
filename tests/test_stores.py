"""Tests for store packaging features: Google Play (AAB), Apple App Store (IPA), Microsoft Store (MSIX)."""

import os
from pathlib import Path
import zipfile

from pureapk.stores import (
    AABBuilder,
    AppleAppHelper,
    IPABuilder,
    MSIXBuilder,
    ReleaseHelper,
    WindowsStoreHelper,
)
from pureapk.cli import main as cli_main


def test_aab_builder(tmp_path: Path) -> None:
    src = tmp_path / "app_src"
    src.mkdir()
    (src / "AndroidManifest.xml").write_text("<manifest />", encoding="utf-8")
    (src / "classes.dex").write_bytes(b"dex\n035\x00")
    (src / "main.py").write_text("print('test')", encoding="utf-8")

    out_aab = tmp_path / "app.aab"
    builder = AABBuilder(out_aab)
    builder.add_base_directory(src)
    builder.build()

    assert out_aab.exists()
    with zipfile.ZipFile(out_aab, "r") as zf:
        names = zf.namelist()
        assert "BUNDLE-METADATA/com.android.tools.build.bundletool/BundleConfig.pb" in names
        assert "base/manifest/AndroidManifest.xml" in names
        assert "base/dex/classes.dex" in names
        assert "base/assets/main.py" in names


def test_release_helper(tmp_path: Path) -> None:
    raw_manifest = (
        '<application android:debuggable="true" android:label="Test">\n'
        '  <activity android:name=".MainActivity" />\n'
        '</application>'
    )
    sanitized = ReleaseHelper.sanitize_manifest_for_release(raw_manifest)
    assert 'android:debuggable="true"' not in sanitized

    ks_path = tmp_path / "release.keystore"
    meta = ReleaseHelper.generate_release_keystore(ks_path, key_alias="mykey", store_pass="secret123")
    assert ks_path.exists()
    assert meta["key_alias"] == "mykey"
    assert len(meta["sha256_fingerprint"]) == 64
    assert len(meta["sha1_fingerprint"]) == 40


def test_apple_ipa_packaging(tmp_path: Path) -> None:
    ios_dir = tmp_path / "ios_project"
    AppleAppHelper.init_project(ios_dir, app_name="CoolApp", bundle_id="com.cool.app")
    assert (ios_dir / "Info.plist").exists()
    assert (ios_dir / "main.py").exists()

    ipa_path = tmp_path / "CoolApp.ipa"
    builder = IPABuilder(ipa_path, app_name="CoolApp")
    builder.add_directory(ios_dir)
    builder.build()

    assert ipa_path.exists()
    with zipfile.ZipFile(ipa_path, "r") as zf:
        names = zf.namelist()
        assert "Payload/CoolApp.app/PkgInfo" in names
        assert "Payload/CoolApp.app/Info.plist" in names
        assert "Payload/CoolApp.app/main.py" in names

    # Automated Apple IPA validation without macOS
    report = AppleAppHelper.verify_ipa(ipa_path)
    assert report["valid"] is True
    assert report["app_name"] == "CoolApp"
    assert report["bundle_id"] == "com.cool.app"
    assert report["has_pkginfo"] is True
    assert report["sideload_ready"] is True

    # Test CLI IPA verification
    assert cli_main(["verify", str(ipa_path), "--json"]) == 0
    assert cli_main(["verify-ipa", str(ipa_path)]) == 0
    assert cli_main([str(ipa_path)]) == 0


def test_windows_msix_packaging(tmp_path: Path) -> None:
    win_dir = tmp_path / "win_project"
    WindowsStoreHelper.init_project(win_dir, display_name="CoolGame", package_name="CoolCo.CoolGame")
    assert (win_dir / "AppxManifest.xml").exists()
    assert (win_dir / "Assets" / "StoreLogo.png").exists()

    msix_path = tmp_path / "CoolGame.msix"
    builder = MSIXBuilder(msix_path)
    builder.add_directory(win_dir)
    builder.build()

    assert msix_path.exists()
    with zipfile.ZipFile(msix_path, "r") as zf:
        names = zf.namelist()
        assert "AppxManifest.xml" in names
        assert "AppxBlockMap.xml" in names
        assert "Assets/StoreLogo.png" in names
        # Verify block map has SHA-256 blocks
        block_map_data = zf.read("AppxBlockMap.xml").decode("utf-8")
        assert "<BlockMap" in block_map_data
        assert "HashMethod=" in block_map_data


def test_cli_store_commands(tmp_path: Path) -> None:
    # 1. generate-keystore
    ks = tmp_path / "test.keystore"
    assert cli_main(["generate-keystore", "-o", str(ks), "--alias", "testalias", "--json"]) == 0
    assert ks.exists()

    # 2. init-ios & pack-ipa (with modern options)
    ios_dir = tmp_path / "cli_ios"
    ipa_out = tmp_path / "cli_app.ipa"
    assert cli_main(["init-ios", str(ios_dir), "--title", "CliIosApp", "--bundle-id", "com.test.ios", "--webview"]) == 0
    assert (ios_dir / "index.html").is_file()
    assert cli_main([
        "pack-ipa", str(ios_dir), "-o", str(ipa_out),
        "--title", "CliIosApp", "--version", "2.2.0", "--build-number", "9", "--min-ios", "16.0", "--allow-http",
    ]) == 0
    assert ipa_out.exists()
    cli_rep = AppleAppHelper.verify_ipa(ipa_out)
    assert cli_rep["version"] == "2.2.0"
    assert cli_rep["build_number"] == "9"
    assert cli_rep["min_os_version"] == "16.0"
    assert cli_rep["ats_allows_arbitrary_loads"] is True

    # 3. init-windows & pack-msix
    win_dir = tmp_path / "cli_win"
    msix_out = tmp_path / "cli_app.msix"
    assert cli_main(["init-windows", str(win_dir), "--title", "CliWinApp", "--package", "Test.WinApp"]) == 0
    assert cli_main(["pack-msix", str(win_dir), "-o", str(msix_out)]) == 0
    assert msix_out.exists()

    # 4. pack-aab
    aab_out = tmp_path / "cli_app.aab"
    assert cli_main(["pack-aab", str(win_dir), "-o", str(aab_out)]) == 0
    assert aab_out.exists()


def test_ipa_signer_and_code_resources(tmp_path: Path) -> None:
    from pureapk.signature import IPASigner

    # 1. Test generate_self_signed_profile & parse_provisioning_profile
    prof_bytes = AppleAppHelper.generate_self_signed_profile(
        bundle_id="com.company.magic",
        app_name="MagicApp",
        team_name="Magic Studio",
        team_id="MGC12345",
    )
    assert b"MagicApp Development Profile" in prof_bytes
    parsed_prof = AppleAppHelper.parse_provisioning_profile(prof_bytes)
    assert parsed_prof["valid"] is True
    assert parsed_prof["name"] == "MagicApp Development Profile"
    assert parsed_prof["team_identifier"] == "MGC12345"
    assert parsed_prof["is_expired"] is False

    # 2. Test generate_developer_p12
    p12_path = tmp_path / "developer.p12"
    p12_res = AppleAppHelper.generate_developer_p12(p12_path, password="secret", common_name="Apple Developer: Test")
    assert p12_path.exists()
    assert p12_res["valid"] is True

    # 3. Test generate_code_resources
    files_map = {
        "Info.plist": b"<plist><dict/></plist>",
        "PkgInfo": b"APPL????",
        "main.py": b"print('Hello iOS')",
        "assets/icon.png": b"\x89PNG\r\n\x1a\n",
    }
    cr_bytes = AppleAppHelper.generate_code_resources(files_map)
    import plistlib
    cr_dict = plistlib.loads(cr_bytes)
    assert "files" in cr_dict
    assert "files2" in cr_dict
    assert "Info.plist" in cr_dict["files2"]
    assert "main.py" in cr_dict["files2"]
    assert "hash" in cr_dict["files2"]["main.py"]
    assert "hash2" in cr_dict["files2"]["main.py"]

    # 4. Build unsigned/raw IPA
    raw_ipa = tmp_path / "Unsigned.ipa"
    builder = IPABuilder(raw_ipa, app_name="MagicApp")
    builder.add_bytes("main.py", b"print('Magic iOS')")
    builder.add_bytes("assets/data.json", b'{"key": "value"}')
    builder.build(sign=False)
    assert raw_ipa.exists()

    # 5. Sign IPA with IPASigner
    signed_ipa = tmp_path / "Signed.ipa"
    prof_file = tmp_path / "embedded.mobileprovision"
    prof_file.write_bytes(prof_bytes)

    res = IPASigner.sign_ipa(
        raw_ipa,
        output_ipa=signed_ipa,
        p12_path=p12_path,
        p12_password="secret",
        mobileprovision_path=prof_file,
        bundle_id="com.company.magic",
        app_name="MagicApp Pro",
    )
    assert res["success"] is True
    assert signed_ipa.exists()
    assert res["has_code_resources"] is True
    assert res["has_provisioning_profile"] is True

    # 6. Verify signed IPA
    verify_rep = AppleAppHelper.verify_ipa(signed_ipa)
    assert verify_rep["valid"] is True
    assert verify_rep["has_pkginfo"] is True
    assert verify_rep["has_code_resources"] is True
    assert verify_rep["signature_valid"] is True
    assert verify_rep["has_provisioning_profile"] is True
    assert verify_rep["profile_info"]["team_identifier"] == "MGC12345"
    assert verify_rep["sideload_ready"] is True

    # 7. Test CLI commands: sign-ipa & ipa-profile & ipa-check
    cli_signed = tmp_path / "cli_signed.ipa"
    assert cli_main(["sign-ipa", str(raw_ipa), "-o", str(cli_signed), "--bundle-id", "com.cli.app", "--json"]) == 0
    assert cli_signed.exists()
    assert cli_main(["ipa-profile", str(cli_signed), "--json"]) == 0
    assert cli_main(["ipa-profile", str(prof_file)]) == 0

    # 8. Test Apple Developer Portal credentials validation & ipa-check
    cred_rep = AppleAppHelper.verify_developer_credentials(
        p12_path=p12_path,
        p12_password="secret",
        profile_path=prof_file,
        target_bundle_id="com.company.magic",
        target_udid="0000000000000000000000000000000000000000",
    )
    assert cred_rep["ready"] is True
    assert cred_rep["status"] == "ACTIVE & COMPATIBLE"
    assert len(cred_rep["checks"]) >= 5

    # Test CLI ipa-check command
    assert cli_main(["ipa-check", "--ipa", str(signed_ipa)]) == 0
    assert cli_main(["ipa-check", "--p12", str(p12_path), "--password", "secret", "--profile", str(prof_file), "--bundle-id", "com.company.magic", "--json"]) == 0

    # 9. Test Apple OTA Manifest & Web Installer Generation
    ota_xml = AppleAppHelper.generate_ota_manifest(
        ipa_url="https://example.com/MagicApp.ipa",
        bundle_id="com.company.magic",
        app_title="MagicApp Pro",
        version="2.0.0",
        icon_url="https://example.com/icon.png",
    )
    assert "software-package" in ota_xml
    assert "https://example.com/MagicApp.ipa" in ota_xml
    assert "com.company.magic" in ota_xml
    assert "MagicApp Pro" in ota_xml

    ota_html = AppleAppHelper.generate_ota_html(
        manifest_url="https://example.com/manifest.plist",
        app_title="MagicApp Pro",
        bundle_id="com.company.magic",
        version="2.0.0",
        icon_url="https://example.com/icon.png",
    )
    assert "itms-services://?action=download-manifest" in ota_html
    assert "https://example.com/manifest.plist" in ota_html
    assert "MagicApp Pro" in ota_html

    # Test CLI ipa-ota
    ota_manifest_file = tmp_path / "ota_manifest.plist"
    assert cli_main([
        "ipa-ota", str(signed_ipa),
        "-o", str(ota_manifest_file),
        "--url", "https://example.com/app.ipa",
        "--html",
        "--json",
    ]) == 0
    assert ota_manifest_file.exists()
    assert (tmp_path / "index.html").exists()

    # 10. Test Apple CSR Generation
    csr_file = tmp_path / "developer.certSigningRequest"
    key_file = tmp_path / "developer.key"
    csr_res = AppleAppHelper.generate_csr(
        output_csr_path=csr_file,
        output_key_path=key_file,
        email="john@appledev.com",
        name="John Apple",
    )
    assert csr_res["success"] is True
    assert csr_file.exists()
    assert key_file.exists()

    # Test CLI ipa-csr
    cli_csr = tmp_path / "cli.certSigningRequest"
    assert cli_main(["ipa-csr", "-o", str(cli_csr), "--email", "test@apple.com", "--json"]) == 0
    assert cli_csr.exists()


def _make_minimal_macho64(cputype: int = 0x0100000C, signed: bool = True, encrypted: bool = False, lib: bytes = b"/System/Library/Frameworks/WebKit.framework/WebKit\x00") -> bytes:
    """Constructs a minimal valid 64-bit Mach-O binary slice for pure-Python verification tests."""
    import struct

    cmds = bytearray()
    ncmds = 0
    # LC_LOAD_DYLIB (0x0C): cmd(4), cmdsize(4), name_offset(4=24), ts(4), cur_ver(4), compat_ver(4), name
    padded_lib = lib + (b"\x00" * ((8 - len(lib) % 8) % 8))
    lc_dylib_size = 24 + len(padded_lib)
    cmds.extend(struct.pack("<6I", 0x0C, lc_dylib_size, 24, 2, 0x00010000, 0x00010000))
    cmds.extend(padded_lib)
    ncmds += 1
    if encrypted:
        cmds.extend(struct.pack("<5I", 0x2C, 20, 4096, 4096, 1))  # LC_ENCRYPTION_INFO_64 cryptid=1
        cmds.extend(b"\x00\x00\x00\x00")
        ncmds += 1
    if signed:
        cmds.extend(struct.pack("<4I", 0x1D, 16, 4096, 512))  # LC_CODE_SIGNATURE
        ncmds += 1

    hdr = struct.pack("<8I", 0xFEEDFACF, cputype, 0, 2, ncmds, len(cmds), 0x00200085, 0)
    return hdr + bytes(cmds) + b"\x00" * 128


def test_apple_macho_posix_permissions_and_profile_checks(tmp_path: Path) -> None:
    import plistlib
    from pureapk.signature import IPASigner

    # 1. XML escaping + modern iOS Info.plist fields (UILaunchScreen, ATS, URL schemes)
    plist_xml = AppleAppHelper.generate_info_plist(
        bundle_id="com.acme.browser",
        bundle_name="Pro & Safe <Browser>",
        version="2.4.0",
        build_number="42",
        min_os_version="16.0",
        ats_allows_arbitrary_loads=True,
        url_schemes=["probrowser", "https"],
        usage_descriptions={"NSCameraUsageDescription": "QR scanning"},
    )
    parsed = plistlib.loads(plist_xml.encode("utf-8"))
    assert parsed["CFBundleDisplayName"] == "Pro & Safe <Browser>"
    assert parsed["UILaunchScreen"] == {}
    assert parsed["NSAppTransportSecurity"]["NSAllowsArbitraryLoads"] is True
    assert parsed["CFBundleURLTypes"][0]["CFBundleURLSchemes"] == ["probrowser", "https"]
    assert parsed["NSCameraUsageDescription"] == "QR scanning"

    # 2. Mach-O executable + POSIX +x preservation across IPABuilder & IPASigner
    ios_src = tmp_path / "WebBrowserApp"
    AppleAppHelper.init_project(ios_src, app_name="WebBrowserApp", bundle_id="com.acme.web", version="2.0.0", webview=True)
    assert (ios_src / "index.html").is_file()
    macho_arm64 = _make_minimal_macho64(cputype=0x0100000C, signed=True, encrypted=False)
    (ios_src / "WebBrowserApp").write_bytes(macho_arm64)

    ipa_out = tmp_path / "WebBrowserApp.ipa"
    b = IPABuilder(ipa_out, app_name="WebBrowserApp")
    b.set_bundle_id("com.acme.web").set_version("2.1.0", "21").set_min_os("16.0").set_ats(True)
    b.add_directory(ios_src)
    b.build(sign=True)

    rep = AppleAppHelper.verify_ipa(ipa_out)
    assert rep["valid"] is True
    assert rep["version"] == "2.1.0"
    assert rep["build_number"] == "21"
    assert rep["min_os_version"] == "16.0"
    assert rep["launch_screen_configured"] is True
    assert rep["executable_exists"] is True
    assert rep["executable_mode_valid"] is True
    assert rep["macho_info"]["is_macho"] is True
    assert rep["macho_info"]["architectures"] == ["arm64"]
    assert rep["macho_info"]["has_code_signature"] is True
    assert rep["macho_info"]["is_encrypted"] is False
    assert "WebKit" in rep["macho_info"]["linked_libraries"]

    # Re-signing preserves +x mode and wildcard provisioning profile doesn't overwrite bundle_id with '*'
    wild_prof = AppleAppHelper.generate_self_signed_profile(bundle_id="com.acme.*", app_name="WebBrowserApp", team_id="TEAM999999")
    wild_path = tmp_path / "wild.mobileprovision"
    wild_path.write_bytes(wild_prof)
    resigned = tmp_path / "WebBrowserApp_resigned.ipa"
    sres = IPASigner.sign_ipa(ipa_out, output_ipa=resigned, mobileprovision_path=wild_path)
    assert sres["success"] is True
    rep2 = AppleAppHelper.verify_ipa(resigned)
    assert rep2["valid"] is True
    assert rep2["bundle_id"] == "com.acme.web"
    assert rep2["profile_bundle_match"] is True
    assert rep2["executable_mode_valid"] is True

    # 3. Expired profile & mismatched bundle ID detection
    expired_prof = AppleAppHelper.generate_self_signed_profile(bundle_id="com.other.app", app_name="Other", validity_days=-10)
    bad_prof = tmp_path / "expired.mobileprovision"
    bad_prof.write_bytes(expired_prof)
    bad_ipa = tmp_path / "Bad.ipa"
    IPASigner.sign_ipa(ipa_out, output_ipa=bad_ipa, mobileprovision_path=bad_prof, bundle_id="com.acme.web")
    bad_rep = AppleAppHelper.verify_ipa(bad_ipa)
    assert bad_rep["valid"] is False
    assert bad_rep["profile_bundle_match"] is False
    assert any("expired" in iss.lower() for iss in bad_rep["issues"])
    assert any("does not match" in iss.lower() for iss in bad_rep["issues"])

    # 4. FairPlay encrypted binary rejection
    enc_src = tmp_path / "EncApp"
    AppleAppHelper.init_project(enc_src, app_name="EncApp", bundle_id="com.acme.enc")
    (enc_src / "EncApp").write_bytes(_make_minimal_macho64(signed=True, encrypted=True))
    enc_ipa = tmp_path / "Enc.ipa"
    IPABuilder(enc_ipa, app_name="EncApp").set_bundle_id("com.acme.enc").add_directory(enc_src).build(sign=True)
    enc_rep = AppleAppHelper.verify_ipa(enc_ipa)
    assert enc_rep["valid"] is False
    assert enc_rep["macho_info"]["is_encrypted"] is True
    assert any("fairplay" in iss.lower() for iss in enc_rep["issues"])
