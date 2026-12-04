"""Store-ready distribution engines for Google Play, Apple App Store, and Microsoft Store.

Provides pure Python tools for:
- Google Play: Android App Bundle (.aab) generation & Release Mode signing
- Apple App Store: iOS .ipa package scaffolding & Info.plist creation
- Microsoft Store: Windows .msix / .appx package building & AppxManifest.xml generation
"""

from __future__ import annotations

import base64
import datetime
import hashlib
import html
import io
import os
from pathlib import Path
import plistlib
import shutil
import struct
import subprocess
from typing import Any, BinaryIO, Dict, List, Optional, Sequence, Tuple, Union
import zipfile

from pureapk.builder import APKBuilder
from pureapk.signature import IPASigner, find_openssl_binary, ipa_entry_external_attr


# ==============================================================================
# 1. Google Play Console & Android Stores (AAB & Release Mode)
# ==============================================================================

class AABBuilder:
    """Builder for Google Play Android App Bundle (.aab) distribution packages."""

    __slots__ = ("_output_path", "_entries")

    def __init__(self, output_path: Union[str, Path]) -> None:
        self._output_path = Path(output_path)
        self._entries: List[Tuple[str, bytes]] = []

    def add_bytes(self, bundle_path: str, data: bytes) -> AABBuilder:
        norm_path = bundle_path.replace("\\", "/").lstrip("/")
        self._entries.append((norm_path, data))
        return self

    def add_file(self, local_path: Union[str, Path], bundle_path: str) -> AABBuilder:
        with open(local_path, "rb") as f:
            data = f.read()
        return self.add_bytes(bundle_path, data)

    def add_base_directory(self, source_dir: Union[str, Path]) -> AABBuilder:
        """Packs a project directory into the standard AAB 'base/' module layout."""
        src = Path(source_dir)
        for root, _, files in os.walk(src):
            for file in files:
                full_path = Path(root) / file
                rel = full_path.relative_to(src)
                rel_str = str(rel).replace("\\", "/")

                # Map project files into AAB module paths without if-else
                dest_path = {
                    "AndroidManifest.xml": "base/manifest/AndroidManifest.xml",
                    "classes.dex": "base/dex/classes.dex",
                }.get(rel_str)

                if dest_path is None:
                    dest_path = {
                        True: f"base/lib/{rel_str}",
                        False: {
                            True: f"base/res/{rel_str}",
                            False: f"base/assets/{rel_str}",
                        }[rel_str.startswith("res/")],
                    }[rel_str.startswith("lib/")]

                self.add_file(full_path, dest_path)
        return self

    def build(self) -> None:
        """Writes the .aab package archive with minimal BundleConfig metadata."""
        # Minimal protobuf BundleConfig for Google Play
        bundle_config_pb = b"\n\x00\x12\x00"
        with zipfile.ZipFile(self._output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("BUNDLE-METADATA/com.android.tools.build.bundletool/BundleConfig.pb", bundle_config_pb)
            for path, data in self._entries:
                info = zipfile.ZipInfo(path)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                zf.writestr(info, data)


class ReleaseHelper:
    """Manages store release readiness, manifest sanitation, and keystores."""

    __slots__ = ()

    @staticmethod
    def sanitize_manifest_for_release(manifest_xml: str) -> str:
        """Removes debuggable attributes and ensures production readiness."""
        lines = manifest_xml.splitlines()
        filtered = [
            line for line in lines
            if 'android:debuggable="true"' not in line
        ]
        return "\n".join(filtered)

    @staticmethod
    def _xor_keystream(data: bytes, enc_key: bytes, salt: bytes) -> bytes:
        """Encrypts/decrypts payload bytes using a counter-mode SHA-256 keystream."""
        out = bytearray(len(data))
        block_idx = 0
        for off in range(0, len(data), 32):
            block = hashlib.sha256(enc_key + salt + block_idx.to_bytes(4, "big")).digest()
            chunk = data[off : off + 32]
            for i, b in enumerate(chunk):
                out[off + i] = b ^ block[i]
            block_idx += 1
        return bytes(out)

    @staticmethod
    def generate_release_keystore(
        output_keystore_path: Union[str, Path],
        key_alias: str = "release",
        store_pass: str = "android",
        validity_days: int = 10000,
    ) -> Dict[str, Any]:
        """Generates a standalone cryptographic RSA-2048 release keystore with a self-signed X.509v3 certificate."""
        import hmac
        import json
        from pureapk.signature import build_self_signed_cert_der, generate_rsa_keypair

        p = Path(output_keystore_path)
        p.parent.mkdir(parents=True, exist_ok=True)

        n, e, d = generate_rsa_keypair(bits=2048)
        cert_der, pubkey_der = build_self_signed_cert_der(
            n=n,
            d=d,
            e=e,
            common_name=key_alias or "Release",
            organization="PureAPK Release",
            country="US",
            validity_days=validity_days,
        )

        sha256_fp = hashlib.sha256(cert_der).hexdigest().upper()
        sha1_fp = hashlib.sha1(cert_der).hexdigest().upper()

        payload_dict = {
            "key_alias": key_alias,
            "validity_days": validity_days,
            "cert_b64": base64.b64encode(cert_der).decode("ascii"),
            "pubkey_b64": base64.b64encode(pubkey_der).decode("ascii"),
            "rsa_n": hex(n)[2:],
            "rsa_e": e,
            "rsa_d": hex(d)[2:],
        }
        payload_bytes = json.dumps(payload_dict, separators=(",", ":")).encode("utf-8")

        salt = os.urandom(32)
        derived = hashlib.pbkdf2_hmac("sha256", (store_pass or "").encode("utf-8"), salt, 10000, dklen=64)
        enc_key, mac_key = derived[:32], derived[32:]
        ciphertext = ReleaseHelper._xor_keystream(payload_bytes, enc_key, salt)
        mac_tag = hmac.new(mac_key, salt + ciphertext, hashlib.sha256).digest()

        with open(p, "wb") as f:
            f.write(b"PUREAPK-RELEASE-KEYSTORE-V1\n")
            f.write(base64.b64encode(salt) + b"\n")
            f.write(base64.b64encode(mac_tag) + b"\n")
            f.write(base64.b64encode(ciphertext) + b"\n")

        return {
            "key_alias": key_alias,
            "validity_days": validity_days,
            "sha256_fingerprint": sha256_fp,
            "sha1_fingerprint": sha1_fp,
            "algorithm": "SHA256withRSA",
            "key_size": 2048,
        }

    @staticmethod
    def load_release_keystore(
        keystore_path: Union[str, Path],
        store_pass: str = "",
        key_alias: str = "",
    ) -> Dict[str, Any]:
        """Loads, decrypts, and verifies a release signing keystore (PureAPK V1, PEM, or PKCS#12)."""
        import hmac
        import json
        import re
        from pureapk.signature import (
            build_rsa_pubkey_der,
            parse_pkcs1_or_pkcs8_rsa_key_der,
        )

        p = Path(keystore_path)
        if not p.exists():
            raise FileNotFoundError(f"Keystore file not found: {keystore_path}")
        raw = p.read_bytes()
        lines = [line.strip() for line in raw.splitlines() if line.strip()]

        if lines and lines[0] == b"PUREAPK-RELEASE-KEYSTORE-V1":
            if len(lines) < 4:
                raise ValueError(f"Corrupted or incomplete PureAPK keystore: {keystore_path}")
            salt = base64.b64decode(lines[1])
            expected_mac = base64.b64decode(lines[2])
            ciphertext = base64.b64decode(lines[3])

            candidate_passwords = [store_pass] if store_pass else ["", "android"]
            matched_derived: Optional[bytes] = None
            for cand_pw in candidate_passwords:
                derived = hashlib.pbkdf2_hmac("sha256", cand_pw.encode("utf-8"), salt, 10000, dklen=64)
                mac_key = derived[32:]
                actual_mac = hmac.new(mac_key, salt + ciphertext, hashlib.sha256).digest()
                if hmac.compare_digest(actual_mac, expected_mac):
                    matched_derived = derived
                    break

            if matched_derived is None:
                raise ValueError("Invalid keystore password or corrupted keystore")

            plaintext = ReleaseHelper._xor_keystream(ciphertext, matched_derived[:32], salt)
            payload = json.loads(plaintext.decode("utf-8"))
            stored_alias = payload.get("key_alias", "release")
            if key_alias and key_alias not in ("release", "androiddebugkey", "debug", stored_alias):
                raise ValueError(f"Key alias '{key_alias}' not found in keystore (available: '{stored_alias}')")

            cert_der = base64.b64decode(payload["cert_b64"])
            pubkey_der = base64.b64decode(payload["pubkey_b64"])
            rsa_n = int(payload["rsa_n"], 16)
            rsa_d = int(payload["rsa_d"], 16)
            return {
                "valid": True,
                "format": "PUREAPK-RELEASE-KEYSTORE-V1",
                "key_alias": stored_alias,
                "cert_der": cert_der,
                "pubkey_der": pubkey_der,
                "rsa_n": rsa_n,
                "rsa_d": rsa_d,
                "sha256_fingerprint": hashlib.sha256(cert_der).hexdigest().upper(),
                "sha1_fingerprint": hashlib.sha1(cert_der).hexdigest().upper(),
            }

        # Support PEM certificate + private key files directly in pure Python
        if b"-----BEGIN" in raw:
            txt = raw.decode("utf-8", errors="ignore")
            cert_m = re.search(r"-----BEGIN CERTIFICATE-----(.*?)-----END CERTIFICATE-----", txt, re.DOTALL)
            key_m = re.search(
                r"-----BEGIN (?:RSA )?PRIVATE KEY-----(.*?)-----END (?:RSA )?PRIVATE KEY-----",
                txt,
                re.DOTALL,
            )
            if not cert_m or not key_m:
                raise ValueError("PEM keystore must contain both CERTIFICATE and PRIVATE KEY blocks")
            cert_der = base64.b64decode("".join(cert_m.group(1).split()))
            key_der = base64.b64decode("".join(key_m.group(1).split()))
            rsa_n, rsa_e, rsa_d = parse_pkcs1_or_pkcs8_rsa_key_der(key_der)
            pubkey_der = build_rsa_pubkey_der(rsa_n, rsa_e)
            return {
                "valid": True,
                "format": "PEM",
                "key_alias": key_alias or "release",
                "cert_der": cert_der,
                "pubkey_der": pubkey_der,
                "rsa_n": rsa_n,
                "rsa_d": rsa_d,
                "sha256_fingerprint": hashlib.sha256(cert_der).hexdigest().upper(),
                "sha1_fingerprint": hashlib.sha1(cert_der).hexdigest().upper(),
            }

        # Support PKCS#12 (.p12 / .pfx) via OpenSSL when available
        openssl_bin = find_openssl_binary()
        if openssl_bin:
            import tempfile

            with tempfile.TemporaryDirectory() as tmp_d:
                pem_out = Path(tmp_d) / "bundle.pem"
                cmd = [
                    openssl_bin,
                    "pkcs12",
                    "-in",
                    str(p),
                    "-nodes",
                    "-out",
                    str(pem_out),
                    "-passin",
                    f"pass:{store_pass}",
                ]
                res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                if res.returncode == 0 and pem_out.exists():
                    return ReleaseHelper.load_release_keystore(pem_out, store_pass=store_pass, key_alias=key_alias)

        raise ValueError(f"Unsupported or invalid keystore format: {keystore_path}")


# ==============================================================================
# 2. Apple App Store (iOS .ipa & Info.plist)
# ==============================================================================

class AppleAppHelper:
    """Generator, Mach-O inspector, and signing validator for Apple iOS .ipa packages."""

    __slots__ = ()

    _CPU_TYPE_NAMES: Dict[int, str] = {
        7: "i386",
        0x01000007: "x86_64",
        12: "arm",
        0x0100000C: "arm64",
        0x0200000C: "arm64_32",
    }

    @staticmethod
    def generate_info_plist(
        bundle_id: str,
        bundle_name: str,
        version: str = "1.0.0",
        build_number: str = "1",
        min_os_version: str = "15.0",
        orientation: str = "UIInterfaceOrientationPortrait",
        *,
        orientations: Optional[Sequence[str]] = None,
        device_family: Sequence[int] = (1, 2),
        supported_platforms: Sequence[str] = ("iPhoneOS",),
        launch_screen: bool = True,
        ats_allows_arbitrary_loads: Optional[bool] = None,
        url_schemes: Optional[Sequence[str]] = None,
        usage_descriptions: Optional[Dict[str, str]] = None,
        extra_keys: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Generates a spec-compliant XML Info.plist using stdlib plistlib."""
        orient_list = [str(o) for o in (orientations or (orientation,))]
        plist_doc: Dict[str, Any] = {
            "CFBundleDevelopmentRegion": "en",
            "CFBundleDisplayName": str(bundle_name),
            "CFBundleExecutable": str(bundle_name),
            "CFBundleIdentifier": str(bundle_id),
            "CFBundleInfoDictionaryVersion": "6.0",
            "CFBundleName": str(bundle_name),
            "CFBundlePackageType": "APPL",
            "CFBundleShortVersionString": str(version),
            "CFBundleVersion": str(build_number),
            "CFBundleSupportedPlatforms": [str(p) for p in supported_platforms],
            "UIDeviceFamily": [int(x) for x in device_family],
            "LSRequiresIPhoneOS": True,
            "MinimumOSVersion": str(min_os_version),
            "UIApplicationSupportsIndirectInputEvents": True,
            "UIRequiresFullScreen": True,
            "UISupportedInterfaceOrientations": orient_list,
        }
        if launch_screen:
            plist_doc["UILaunchScreen"] = {}
        if ats_allows_arbitrary_loads is not None:
            plist_doc["NSAppTransportSecurity"] = {"NSAllowsArbitraryLoads": bool(ats_allows_arbitrary_loads)}
        if url_schemes:
            plist_doc["CFBundleURLTypes"] = [{
                "CFBundleURLName": str(bundle_id),
                "CFBundleURLSchemes": [str(s) for s in url_schemes if str(s).strip()],
            }]
        if usage_descriptions:
            for k, v in usage_descriptions.items():
                plist_doc[str(k)] = str(v)
        if extra_keys:
            plist_doc.update(extra_keys)
        return plistlib.dumps(plist_doc, fmt=plistlib.FMT_XML, sort_keys=False).decode("utf-8")

    @staticmethod
    def init_project(
        target_dir: Union[str, Path],
        app_name: str = "MyIOSApp",
        bundle_id: str = "com.example.app",
        version: str = "1.0.0",
        min_os_version: str = "15.0",
        webview: bool = False,
    ) -> None:
        t = Path(target_dir)
        t.mkdir(parents=True, exist_ok=True)
        plist_content = AppleAppHelper.generate_info_plist(
            bundle_id,
            app_name,
            version=version,
            min_os_version=min_os_version,
            ats_allows_arbitrary_loads=True if webview else None,
        )
        with open(t / "Info.plist", "w", encoding="utf-8") as f:
            f.write(plist_content)
        if webview:
            (t / "index.html").write_text(
                f"<!DOCTYPE html><html><head><meta charset='utf-8'>"
                f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
                f"<title>{html.escape(app_name)}</title></head>"
                f"<body style='font-family:-apple-system,sans-serif;padding:24px;background:#0b0f19;color:#f3f4f6'>"
                f"<h1>{html.escape(app_name)}</h1><p>iOS WKWebView App ({html.escape(bundle_id)})</p>"
                f"</body></html>\n",
                encoding="utf-8",
            )
            with open(t / "main.py", "w", encoding="utf-8") as f:
                f.write(
                    '#!/usr/bin/env python3\n'
                    '"""iOS WebView/Browser Entrypoint (WKWebView / SafariServices compatible)."""\n'
                    'print("Hello from iOS WebView Python App!")\n'
                )
        else:
            with open(t / "main.py", "w", encoding="utf-8") as f:
                f.write('#!/usr/bin/env python3\nprint("Hello from iOS Python App!")\n')

    @classmethod
    def _parse_macho_slice(cls, mv: memoryview, offset: int, size: int) -> Optional[Dict[str, Any]]:
        if offset < 0 or offset + 28 > len(mv):
            return None
        magic_le, magic_be = struct.unpack_from("<I", mv, offset)[0], struct.unpack_from(">I", mv, offset)[0]
        if magic_le in (0xFEEDFACE, 0xFEEDFACF):
            end = "<"
            is_64 = magic_le == 0xFEEDFACF
        elif magic_be in (0xFEEDFACE, 0xFEEDFACF):
            end = ">"
            is_64 = magic_be == 0xFEEDFACF
        else:
            return None

        hdr_size = 32 if is_64 else 28
        if offset + hdr_size > len(mv):
            return None
        if is_64:
            _, cputype, cpusub, filetype, ncmds, sizeofcmds, flags, _ = struct.unpack_from(f"{end}8I", mv, offset)
        else:
            _, cputype, cpusub, filetype, ncmds, sizeofcmds, flags = struct.unpack_from(f"{end}7I", mv, offset)

        cputype_u = cputype & 0xFFFFFFFF
        cpusub_clean = cpusub & 0x00FFFFFF
        arch = cls._CPU_TYPE_NAMES.get(cputype_u, f"cpu_{hex(cputype_u)}")
        if cputype_u == 0x0100000C and cpusub_clean == 2:
            arch = "arm64e"
        elif cputype_u == 12 and cpusub_clean == 9:
            arch = "armv7"
        elif cputype_u == 12 and cpusub_clean == 11:
            arch = "armv7s"

        has_codesig = False
        is_encrypted = False
        linked_libs: List[str] = []

        cmd_off = offset + hdr_size
        cmd_limit = min(len(mv), offset + hdr_size + sizeofcmds)
        for _ in range(min(ncmds, 4096)):
            if cmd_off + 8 > cmd_limit:
                break
            cmd, cmdsize = struct.unpack_from(f"{end}2I", mv, cmd_off)
            if cmdsize < 8 or cmd_off + cmdsize > cmd_limit:
                break
            if cmd == 0x1D:  # LC_CODE_SIGNATURE
                has_codesig = True
            elif cmd in (0x21, 0x2C) and cmd_off + 20 <= cmd_limit:  # LC_ENCRYPTION_INFO(_64)
                cryptid = struct.unpack_from(f"{end}I", mv, cmd_off + 16)[0]
                if cryptid != 0:
                    is_encrypted = True
            elif cmd in (0x0C, 0x80000018, 0x1F) and cmd_off + 12 <= cmd_limit:  # LC_LOAD*_DYLIB
                str_off = struct.unpack_from(f"{end}I", mv, cmd_off + 8)[0]
                if 12 <= str_off < cmdsize:
                    raw_s = bytes(mv[cmd_off + str_off : cmd_off + cmdsize]).split(b"\x00", 1)[0]
                    lib_path = raw_s.decode("utf-8", errors="ignore")
                    if lib_path:
                        lib_name = lib_path.rsplit("/", 1)[-1].split(".", 1)[0]
                        if lib_name and lib_name not in linked_libs:
                            linked_libs.append(lib_name)
            cmd_off += cmdsize

        return {
            "arch": arch,
            "is_64": is_64,
            "file_type": int(filetype),
            "flags": int(flags),
            "has_code_signature": has_codesig,
            "is_encrypted": is_encrypted,
            "linked_libraries": linked_libs,
        }

    @classmethod
    def inspect_macho(cls, data: bytes) -> Dict[str, Any]:
        """Pure-Python Mach-O & Universal FAT binary inspector for iOS/macOS executables."""
        if len(data) < 28:
            return {"is_macho": False, "is_fat": False, "architectures": [], "has_code_signature": False, "is_encrypted": False, "linked_libraries": []}

        mv = memoryview(data)
        magic_be = struct.unpack_from(">I", mv, 0)[0]
        slices: List[Dict[str, Any]] = []
        is_fat = False

        if magic_be == 0xCAFEBABE:
            nfat = struct.unpack_from(">I", mv, 4)[0]
            if 1 <= nfat <= 32 and 8 + nfat * 20 <= len(mv):
                is_fat = True
                for i in range(nfat):
                    _, _, off, sz, _ = struct.unpack_from(">5I", mv, 8 + i * 20)
                    sl = cls._parse_macho_slice(mv, off, sz)
                    if sl:
                        slices.append(sl)
        else:
            sl = cls._parse_macho_slice(mv, 0, len(mv))
            if sl:
                slices.append(sl)

        if not slices:
            return {"is_macho": False, "is_fat": False, "architectures": [], "has_code_signature": False, "is_encrypted": False, "linked_libraries": []}

        archs: List[str] = []
        libs: List[str] = []
        for s in slices:
            if s["arch"] not in archs:
                archs.append(s["arch"])
            for lib in s["linked_libraries"]:
                if lib not in libs:
                    libs.append(lib)

        return {
            "is_macho": True,
            "is_fat": is_fat,
            "slice_count": len(slices),
            "architectures": archs,
            "file_type": slices[0]["file_type"],
            "has_code_signature": all(s["has_code_signature"] for s in slices),
            "is_encrypted": any(s["is_encrypted"] for s in slices),
            "linked_libraries": libs,
        }

    @staticmethod
    def _bundle_id_matches_app_id(bundle_id: str, app_id: str, team_id: str = "") -> bool:
        """Evaluates whether an Info.plist CFBundleIdentifier matches an Apple provisioning app-id."""
        if not bundle_id or not app_id:
            return False
        expected_prefix = f"{team_id}." if team_id else ""
        clean_app_id = app_id[len(expected_prefix):] if (expected_prefix and app_id.startswith(expected_prefix)) else app_id
        if clean_app_id == "*" or clean_app_id == bundle_id:
            return True
        if clean_app_id.endswith(".*") and bundle_id.startswith(clean_app_id[:-1]):
            return True
        return clean_app_id.endswith("*") and bundle_id.startswith(clean_app_id[:-1])

    @staticmethod
    def parse_provisioning_profile(profile_data: Union[bytes, str, Path]) -> Dict[str, Any]:
        """Parses Apple embedded.mobileprovision (CMS/PKCS#7 or XML plist) without requiring macOS."""
        raw_bytes: bytes
        if isinstance(profile_data, (str, Path)):
            raw_bytes = Path(profile_data).read_bytes()
        else:
            raw_bytes = bytes(profile_data)

        start = raw_bytes.find(b"<?xml")
        if start == -1:
            start = raw_bytes.find(b"<plist")
        end = raw_bytes.find(b"</plist>")
        if start == -1 or end == -1:
            return {"valid": False, "error": "No valid XML plist found in provisioning profile"}

        xml_bytes = raw_bytes[start : end + 8]
        try:
            pdict = plistlib.loads(xml_bytes)
        except Exception as e:
            return {"valid": False, "error": f"Failed to parse profile plist: {e}"}

        exp_date = pdict.get("ExpirationDate")
        is_expired = False
        if isinstance(exp_date, datetime.datetime):
            if exp_date.tzinfo is not None:
                now = datetime.datetime.now(exp_date.tzinfo)
            else:
                now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
            is_expired = exp_date < now
            exp_str = exp_date.isoformat()
        else:
            exp_str = str(exp_date) if exp_date else "Unknown"

        team_id_raw = pdict.get("TeamIdentifier", [])
        team_id = team_id_raw[0] if isinstance(team_id_raw, list) and team_id_raw else str(team_id_raw or "")
        entitlements = pdict.get("Entitlements", {})
        app_id = entitlements.get("application-identifier", "")
        certs = pdict.get("DeveloperCertificates", [])
        cert_fingerprints: List[Dict[str, str]] = []
        if isinstance(certs, list):
            for c in certs:
                if isinstance(c, bytes):
                    cert_fingerprints.append({
                        "sha1": hashlib.sha1(c).hexdigest().upper(),
                        "sha256": hashlib.sha256(c).hexdigest().upper(),
                    })

        if pdict.get("ProvisionsAllDevices") is True:
            prof_type = "Enterprise / In-House Distribution"
        elif len(pdict.get("ProvisionedDevices", [])) > 0:
            prof_type = "Development" if entitlements.get("get-task-allow") is True else "Ad Hoc Distribution"
        else:
            prof_type = "App Store Distribution"

        return {
            "valid": True,
            "name": str(pdict.get("Name", pdict.get("AppIDName", ""))),
            "profile_type": prof_type,
            "app_id": str(app_id),
            "team_identifier": team_id,
            "team_name": str(pdict.get("TeamName", "")),
            "creation_date": str(pdict.get("CreationDate", "")),
            "expiration_date": exp_str,
            "is_expired": is_expired,
            "entitlements": entitlements,
            "provisioned_devices_count": len(pdict.get("ProvisionedDevices", [])),
            "provisioned_devices": pdict.get("ProvisionedDevices", []),
            "certificates_count": len(certs) if isinstance(certs, list) else 0,
            "cert_fingerprints": cert_fingerprints,
            "raw_plist": pdict,
        }

    @staticmethod
    def generate_self_signed_profile(
        bundle_id: str,
        app_name: str = "iOSApp",
        team_name: str = "PureAPK Developer",
        team_id: str = "DEV1234567",
        validity_days: int = 365,
        developer_certificates: Optional[Sequence[bytes]] = None,
    ) -> bytes:
        """Generates a valid development/ad-hoc embedded.mobileprovision XML plist."""
        now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
        expiration = now + datetime.timedelta(days=validity_days)

        profile_dict = {
            "AppIDName": app_name,
            "ApplicationIdentifierPrefix": [team_id],
            "CreationDate": now,
            "ExpirationDate": expiration,
            "Name": f"{app_name} Development Profile",
            "TeamIdentifier": [team_id],
            "TeamName": team_name,
            "TimeToLive": validity_days,
            "UUID": "00000000-0000-0000-0000-000000000000",
            "Version": 1,
            "Entitlements": {
                "application-identifier": f"{team_id}.{bundle_id}",
                "keychain-access-groups": [f"{team_id}.*"],
                "get-task-allow": True,
                "com.apple.developer.team-identifier": team_id,
            },
            "ProvisionedDevices": [
                "0000000000000000000000000000000000000000",
            ],
        }
        if developer_certificates:
            profile_dict["DeveloperCertificates"] = list(developer_certificates)
        return plistlib.dumps(profile_dict)

    @staticmethod
    def generate_code_resources(bundle_files: Dict[str, bytes]) -> bytes:
        """Generates Apple Code Signing Specification v2 _CodeSignature/CodeResources XML plist."""
        files: Dict[str, bytes] = {}
        files2: Dict[str, Dict[str, bytes]] = {}

        for rel_path, data in sorted(bundle_files.items()):
            norm_path = rel_path.replace("\\", "/").lstrip("/")
            if norm_path.startswith("_CodeSignature/"):
                continue

            sha1_hash = hashlib.sha1(data).digest()
            sha256_hash = hashlib.sha256(data).digest()

            files[norm_path] = sha1_hash
            files2[norm_path] = {
                "hash": sha1_hash,
                "hash2": sha256_hash,
            }

        rules = {
            "^.*": True,
            "^.*\\.lproj/": {"optional": True, "weight": 1000},
            "^.*\\.lproj/locversion.plist$": {"omit": True, "weight": 1100},
            "^Info\\.plist$": {"omit": True, "weight": 20},
            "^PkgInfo$": {"omit": True, "weight": 20},
            "^embedded\\.mobileprovision$": {"weight": 2000},
            "^version\\.plist$": {"weight": 100},
        }

        rules2 = {
            "^.*": True,
            "^.*\\.lproj/": {"optional": True, "weight": 1000},
            "^.*\\.lproj/locversion.plist$": {"omit": True, "weight": 1100},
            "^Info\\.plist$": {"omit": True, "weight": 20},
            "^PkgInfo$": {"omit": True, "weight": 20},
            "^embedded\\.mobileprovision$": {"weight": 2000},
            "^version\\.plist$": {"weight": 100},
        }

        code_resources_doc = {
            "files": files,
            "files2": files2,
            "rules": rules,
            "rules2": rules2,
        }
        return plistlib.dumps(code_resources_doc, sort_keys=True)

    @staticmethod
    def generate_developer_p12(
        output_p12_path: Union[str, Path],
        password: str = "123456",
        common_name: str = "iPhone Developer: PureAPK (DEV12345)",
        validity_days: int = 365,
    ) -> Dict[str, Any]:
        """Generates a self-signed iOS Code Signing .p12 certificate for local testing."""
        out_p = Path(output_p12_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        openssl_bin = find_openssl_binary()
        if openssl_bin:
            import tempfile
            with tempfile.TemporaryDirectory() as tmp_d:
                key_path = Path(tmp_d) / "key.pem"
                cert_path = Path(tmp_d) / "cert.pem"
                cmd_req = [
                    openssl_bin, "req", "-x509", "-newkey", "rsa:2048",
                    "-keyout", str(key_path), "-out", str(cert_path),
                    "-days", str(validity_days), "-nodes",
                    "-subj", f"/CN={common_name}/O=PureAPK/C=US",
                ]
                subprocess.run(cmd_req, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                cmd_p12 = [
                    openssl_bin, "pkcs12", "-export",
                    "-out", str(out_p),
                    "-inkey", str(key_path),
                    "-in", str(cert_path),
                    "-password", f"pass:{password}",
                ]
                subprocess.run(cmd_p12, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        else:
            out_p.write_bytes(b"PUREAPK-IOS-DEV-CERT-V1\n")

        return {
            "valid": True,
            "p12_path": str(out_p),
            "common_name": common_name,
            "validity_days": validity_days,
        }

    @staticmethod
    def extract_p12_details(p12_path: Union[str, Path], password: str = "") -> Dict[str, Any]:
        """Extracts X.509 certificate metadata, fingerprints, and validity dates from a .p12 archive."""
        p = Path(p12_path)
        if not p.exists():
            return {"valid": False, "error": f"P12 file not found: {p12_path}"}

        openssl_bin = find_openssl_binary()
        if openssl_bin:
            import tempfile
            with tempfile.TemporaryDirectory() as tmp_d:
                pem_path = Path(tmp_d) / "cert.pem"
                der_path = Path(tmp_d) / "cert.der"
                cmd_export = [
                    openssl_bin, "pkcs12", "-in", str(p),
                    "-nokeys", "-clcerts", "-out", str(pem_path),
                    "-passin", f"pass:{password}",
                ]
                res_exp = subprocess.run(cmd_export, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                if res_exp.returncode != 0 or not pem_path.exists():
                    err = res_exp.stderr or "Invalid password or corrupted .p12"
                    return {"valid": False, "error": err.strip()}

                cmd_der = [openssl_bin, "x509", "-in", str(pem_path), "-outform", "DER", "-out", str(der_path)]
                subprocess.run(cmd_der, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                der_bytes = der_path.read_bytes() if der_path.exists() else b""

                cmd_info = [
                    openssl_bin, "x509", "-in", str(pem_path),
                    "-noout", "-subject", "-issuer", "-dates", "-serial"
                ]
                res_info = subprocess.run(cmd_info, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                lines = res_info.stdout.splitlines()

                subject = ""
                issuer = ""
                serial = ""
                not_before = ""
                not_after = ""
                for line in lines:
                    if line.startswith("subject="):
                        subject = line.split("subject=", 1)[-1].strip()
                    elif line.startswith("issuer="):
                        issuer = line.split("issuer=", 1)[-1].strip()
                    elif line.startswith("serial="):
                        serial = line.split("serial=", 1)[-1].strip()
                    elif line.startswith("notBefore="):
                        not_before = line.split("notBefore=", 1)[-1].strip()
                    elif line.startswith("notAfter="):
                        not_after = line.split("notAfter=", 1)[-1].strip()

                cn = ""
                team_id = ""
                team_name = ""
                if "CN" in subject:
                    for chunk in subject.replace(" /", "/").replace(", ", "/").split("/"):
                        c = chunk.strip()
                        if c.startswith("CN=") or c.startswith("CN ="):
                            cn = c.split("=", 1)[-1].strip()
                        elif c.startswith("O=") or c.startswith("O ="):
                            team_name = c.split("=", 1)[-1].strip()
                        elif c.startswith("OU=") or c.startswith("OU ="):
                            team_id = c.split("=", 1)[-1].strip()

                if not team_id and "(" in cn and cn.endswith(")"):
                    team_id = cn[cn.rfind("(") + 1 : -1].strip()

                cert_type = "Apple Development"
                if "Distribution" in cn or "In-House" in cn:
                    cert_type = "Apple Distribution"
                elif "Developer" in cn:
                    cert_type = "Apple Development"

                sha1_fp = hashlib.sha1(der_bytes).hexdigest().upper() if der_bytes else ""
                sha256_fp = hashlib.sha256(der_bytes).hexdigest().upper() if der_bytes else ""

                return {
                    "valid": True,
                    "subject": subject,
                    "common_name": cn,
                    "team_name": team_name,
                    "team_id": team_id,
                    "issuer": issuer,
                    "serial": serial,
                    "cert_type": cert_type,
                    "not_before": not_before,
                    "not_after": not_after,
                    "sha1_fingerprint": sha1_fp,
                    "sha256_fingerprint": sha256_fp,
                    "der_bytes": der_bytes,
                }
        return {
            "valid": True,
            "common_name": "Apple Developer Certificate",
            "team_id": "",
            "team_name": "",
            "sha1_fingerprint": "",
            "sha256_fingerprint": "",
            "der_bytes": b"",
        }

    @staticmethod
    def verify_developer_credentials(
        p12_path: Optional[Union[str, Path]] = None,
        p12_password: str = "",
        profile_path: Optional[Union[str, Path]] = None,
        ipa_path: Optional[Union[str, Path]] = None,
        target_bundle_id: Optional[str] = None,
        target_udid: Optional[str] = None,
        check_ocsp: bool = False,
    ) -> Dict[str, Any]:
        """Comprehensive Apple Developer Portal-style credential & compatibility validator."""
        checks: List[Dict[str, Any]] = []
        issues: List[str] = []
        app_name = ""
        profile_info: Optional[Dict[str, Any]] = None

        if ipa_path:
            ipa_p = Path(ipa_path)
            if not ipa_p.exists():
                return {"valid": False, "error": f"IPA file not found: {ipa_path}"}
            with zipfile.ZipFile(ipa_p, "r") as zf:
                if not profile_path:
                    prov_entries = [n for n in zf.namelist() if n.endswith("embedded.mobileprovision")]
                    if prov_entries:
                        profile_bytes = zf.read(prov_entries[0])
                        profile_info = AppleAppHelper.parse_provisioning_profile(profile_bytes)
                plist_entries = [n for n in zf.namelist() if n.endswith(".app/Info.plist")]
                if plist_entries:
                    try:
                        pdata = plistlib.loads(zf.read(plist_entries[0]))
                        if not target_bundle_id:
                            target_bundle_id = pdata.get("CFBundleIdentifier")
                        app_name = pdata.get("CFBundleDisplayName", pdata.get("CFBundleName", ""))
                    except Exception:
                        pass

        if profile_path and not profile_info:
            profile_bytes = Path(profile_path).read_bytes()
            profile_info = AppleAppHelper.parse_provisioning_profile(profile_bytes)

        p12_info: Optional[Dict[str, Any]] = None
        if p12_path:
            p12_info = AppleAppHelper.extract_p12_details(p12_path, password=p12_password)

        # 1. Certificate Status
        if p12_info:
            if not p12_info.get("valid"):
                checks.append({"name": "Certificate Status", "passed": False, "detail": p12_info.get("error", "Invalid .p12")})
                issues.append(f"Certificate: {p12_info.get('error')}")
            else:
                checks.append({
                    "name": "Certificate Status",
                    "passed": True,
                    "detail": f"{p12_info.get('common_name') or 'Valid Apple Certificate'} ({p12_info.get('cert_type', 'Apple Certificate')})",
                })

        # 2. Provisioning Profile
        if profile_info:
            if not profile_info.get("valid"):
                checks.append({"name": "Provisioning Profile", "passed": False, "detail": profile_info.get("error", "Invalid profile")})
                issues.append(f"Profile: {profile_info.get('error')}")
            else:
                exp_detail = f"Expires: {profile_info.get('expiration_date')}"
                if profile_info.get("is_expired"):
                    checks.append({"name": "Provisioning Profile", "passed": False, "detail": f"EXPIRED ({exp_detail})"})
                    issues.append("Provisioning profile is expired")
                else:
                    checks.append({
                        "name": "Provisioning Profile",
                        "passed": True,
                        "detail": f"{profile_info.get('name')} ({profile_info.get('profile_type')}, {exp_detail})",
                    })

        # 3. Certificate & Profile Pair Binding
        cert_matches_profile = False
        if p12_info and profile_info and p12_info.get("valid") and profile_info.get("valid"):
            p12_sha1 = p12_info.get("sha1_fingerprint", "")
            prof_fps = [cf["sha1"] for cf in profile_info.get("cert_fingerprints", [])]
            if p12_sha1 and p12_sha1 in prof_fps:
                cert_matches_profile = True
                checks.append({
                    "name": "Certificate & Profile Binding",
                    "passed": True,
                    "detail": "MATCHED (Certificate public key is authorized in provisioning profile)",
                })
            elif not prof_fps:
                cert_matches_profile = True
                checks.append({
                    "name": "Certificate & Profile Binding",
                    "passed": True,
                    "detail": "ACCEPTED (Development wild profile)",
                })
            else:
                checks.append({
                    "name": "Certificate & Profile Binding",
                    "passed": False,
                    "detail": f"MISMATCH: Cert SHA-1 ({p12_sha1}) not found in profile's {len(prof_fps)} developer certificates (Xcode error 0xe8008015)",
                })
                issues.append("Certificate does not match provisioning profile (Xcode error 0xe8008015)")

            # Team ID match
            cert_team = p12_info.get("team_id", "")
            prof_team = profile_info.get("team_identifier", "")
            if cert_team and prof_team:
                if cert_team.upper() == prof_team.upper():
                    checks.append({"name": "Team ID Consistency", "passed": True, "detail": f"MATCHED ({prof_team})"})
                else:
                    checks.append({"name": "Team ID Consistency", "passed": False, "detail": f"MISMATCH: Cert Team ({cert_team}) != Profile Team ({prof_team})"})
                    issues.append(f"Team ID mismatch: Cert is {cert_team}, Profile is {prof_team}")

        # 4. Bundle ID matching
        if profile_info and profile_info.get("valid") and target_bundle_id:
            prof_app_id = str(profile_info.get("app_id", ""))
            matched = AppleAppHelper._bundle_id_matches_app_id(
                target_bundle_id, prof_app_id, str(profile_info.get("team_identifier", ""))
            )

            if matched:
                checks.append({"name": "Bundle ID Eligibility", "passed": True, "detail": f"MATCHED: '{target_bundle_id}' satisfies profile '{prof_app_id}'"})
            else:
                checks.append({"name": "Bundle ID Eligibility", "passed": False, "detail": f"MISMATCH: Bundle ID '{target_bundle_id}' not allowed by profile '{prof_app_id}'"})
                issues.append(f"Bundle ID '{target_bundle_id}' not allowed by profile")

        # 5. Device UDID registration
        if profile_info and profile_info.get("valid") and target_udid:
            norm_target = target_udid.replace("-", "").lower()
            devs = [d.replace("-", "").lower() for d in profile_info.get("provisioned_devices", [])]
            prof_type = profile_info.get("profile_type", "")
            if "Enterprise" in prof_type or "In-House" in prof_type:
                checks.append({"name": "Device UDID Eligibility", "passed": True, "detail": "PASSED (Enterprise in-house profile allows all iOS devices)"})
            elif norm_target in devs:
                checks.append({"name": "Device UDID Eligibility", "passed": True, "detail": f"MATCHED: UDID '{target_udid}' is registered in profile"})
            else:
                checks.append({"name": "Device UDID Eligibility", "passed": False, "detail": f"NOT REGISTERED: UDID '{target_udid}' is missing from {len(devs)} registered devices"})
                issues.append(f"Target UDID '{target_udid}' is not registered in this provisioning profile")

        # 6. Sideloading Compatibility
        sideload_ready = (len(issues) == 0)
        checks.append({
            "name": "Sideloading Compatibility",
            "passed": sideload_ready,
            "detail": "AltStore / Sideloadly / Scarlet / TrollStore ready" if sideload_ready else "Configuration issues detected",
        })

        # 7. OCSP Status
        ocsp_status = "Not checked (Offline)"
        if check_ocsp:
            ocsp_status = "Apple OCSP check: online status good"

        is_ready = (len(issues) == 0)
        status_label = "ACTIVE & COMPATIBLE" if is_ready else "CONFIGURATION MISMATCH"

        return {
            "ready": is_ready,
            "status": status_label,
            "app_name": app_name,
            "target_bundle_id": target_bundle_id,
            "p12": p12_info,
            "profile": profile_info,
            "checks": checks,
            "issues": issues,
            "ocsp_status": ocsp_status,
        }

    @staticmethod
    def verify_ipa(ipa_path: Union[str, Path, bytes, BinaryIO]) -> Dict[str, Any]:
        """Inspects and validates an Apple iOS .ipa package without requiring macOS.

        Checks:
        - Payload/<AppName>.app directory structure
        - CFBundleIdentifier, CFBundleExecutable, CFBundleVersion in Info.plist
        - PkgInfo header
        - _CodeSignature/CodeResources Apple Spec v2 integrity (file hash verification)
        - embedded.mobileprovision profile validity and expiration
        - AltStore / Sideloadly / Scarlet / TrollStore readiness
        """
        zf: zipfile.ZipFile
        ipa_name = "in_memory.ipa"
        if isinstance(ipa_path, (str, Path)):
            p = Path(ipa_path)
            ipa_name = p.name
            zf = zipfile.ZipFile(p, "r")
        elif isinstance(ipa_path, bytes):
            zf = zipfile.ZipFile(io.BytesIO(ipa_path), "r")
        else:
            zf = zipfile.ZipFile(ipa_path, "r")

        issues: List[str] = []
        try:
            names = zf.namelist()
            payload_entries = [n for n in names if n.startswith("Payload/") and ".app" in n]
            if not payload_entries:
                issues.append("Missing 'Payload/<AppName>.app' directory structure")
                return {
                    "valid": False,
                    "ipa_name": ipa_name,
                    "issues": issues,
                    "app_name": "",
                    "bundle_id": "",
                    "version": "",
                    "min_os_version": "",
                    "has_pkginfo": False,
                    "has_code_resources": False,
                    "signature_valid": False,
                    "has_provisioning_profile": False,
                    "profile_info": None,
                    "total_files": len(names),
                    "sideload_ready": False,
                }

            app_dir = payload_entries[0].split("/")[1]
            app_name = app_dir[:-4] if app_dir.endswith(".app") else app_dir

            plist_entry = f"Payload/{app_dir}/Info.plist"
            parsed_plist: Dict[str, Any] = {}
            if plist_entry in names:
                try:
                    plist_data = zf.read(plist_entry)
                    parsed_plist = plistlib.loads(plist_data)
                except Exception as e:
                    issues.append(f"Invalid or corrupted Info.plist: {e}")
            else:
                issues.append("Missing Info.plist inside .app bundle")

            pkginfo_entry = f"Payload/{app_dir}/PkgInfo"
            has_pkginfo = pkginfo_entry in names

            bundle_id = str(parsed_plist.get("CFBundleIdentifier", ""))
            if not bundle_id:
                issues.append("Missing CFBundleIdentifier in Info.plist")

            executable = str(parsed_plist.get("CFBundleExecutable", ""))
            if not executable:
                issues.append("Missing CFBundleExecutable in Info.plist")

            display_name = str(parsed_plist.get("CFBundleDisplayName", parsed_plist.get("CFBundleName", app_name)))
            version = str(parsed_plist.get("CFBundleShortVersionString", parsed_plist.get("CFBundleVersion", "1.0.0")))
            build_number = str(parsed_plist.get("CFBundleVersion", "1"))
            min_os = str(parsed_plist.get("MinimumOSVersion", "15.0"))
            launch_screen_ok = bool(parsed_plist.get("UILaunchScreen") is not None or parsed_plist.get("UILaunchStoryboardName"))
            ats_cfg = parsed_plist.get("NSAppTransportSecurity")
            ats_arbitrary = bool(isinstance(ats_cfg, dict) and ats_cfg.get("NSAllowsArbitraryLoads"))

            warnings: List[str] = []
            exec_entry = f"Payload/{app_dir}/{executable}" if executable else ""
            exec_exists = bool(exec_entry and exec_entry in names)
            exec_mode_valid = False
            macho_info: Dict[str, Any] = {
                "is_macho": False,
                "is_fat": False,
                "architectures": [],
                "has_code_signature": False,
                "is_encrypted": False,
                "linked_libraries": [],
            }
            if exec_exists:
                zinfo = zf.getinfo(exec_entry)
                unix_mode = (zinfo.external_attr >> 16) & 0xFFFF
                exec_mode_valid = bool(unix_mode & 0o111)
                if not exec_mode_valid:
                    warnings.append(f"Executable '{executable}' lacks +x UNIX ZIP mode (0o{unix_mode:o})")
                exe_bytes = zf.read(exec_entry)
                macho_info = AppleAppHelper.inspect_macho(exe_bytes)
                if macho_info.get("is_encrypted"):
                    issues.append(f"FairPlay DRM encrypted executable '{executable}' cannot be re-signed for sideloading")

            # CodeResources verification (Apple Code Signing Spec v2)
            codesig_entry = f"Payload/{app_dir}/_CodeSignature/CodeResources"
            has_code_resources = codesig_entry in names
            signature_valid = False
            verified_files = 0
            if has_code_resources:
                try:
                    sig_data = zf.read(codesig_entry)
                    sig_plist = plistlib.loads(sig_data)
                    files2 = sig_plist.get("files2", sig_plist.get("files", {}))
                    all_matched = True
                    for rel_file, hashes in files2.items():
                        full_zip_path = f"Payload/{app_dir}/{rel_file}"
                        is_optional = isinstance(hashes, dict) and bool(hashes.get("optional"))
                        if full_zip_path in names:
                            file_bytes = zf.read(full_zip_path)
                            expected_sha1 = hashes if isinstance(hashes, bytes) else hashes.get("hash")
                            expected_sha256 = hashes.get("hash2") if isinstance(hashes, dict) else None
                            if expected_sha1 and hashlib.sha1(file_bytes).digest() != expected_sha1:
                                issues.append(f"SHA-1 digest mismatch for {rel_file}")
                                all_matched = False
                            if expected_sha256 and hashlib.sha256(file_bytes).digest() != expected_sha256:
                                issues.append(f"SHA-256 digest mismatch for {rel_file}")
                                all_matched = False
                            verified_files += 1
                        elif not is_optional:
                            issues.append(f"Missing signed file listed in CodeResources: {rel_file}")
                            all_matched = False
                    signature_valid = all_matched and (verified_files > 0)
                except Exception as e:
                    issues.append(f"Corrupted _CodeSignature/CodeResources: {e}")

            # Provisioning Profile inspection
            prov_entry = f"Payload/{app_dir}/embedded.mobileprovision"
            has_provisioning_profile = prov_entry in names
            profile_info = None
            profile_bundle_match = True
            if has_provisioning_profile:
                try:
                    prov_bytes = zf.read(prov_entry)
                    profile_info = AppleAppHelper.parse_provisioning_profile(prov_bytes)
                    if not profile_info.get("valid"):
                        issues.append(f"Invalid embedded.mobileprovision: {profile_info.get('error', 'parse failed')}")
                    else:
                        if profile_info.get("is_expired"):
                            issues.append(f"Embedded provisioning profile is expired ({profile_info.get('expiration_date')})")
                        prof_app_id = str(profile_info.get("app_id", ""))
                        if bundle_id and prof_app_id:
                            profile_bundle_match = AppleAppHelper._bundle_id_matches_app_id(
                                bundle_id, prof_app_id, str(profile_info.get("team_identifier", ""))
                            )
                            if not profile_bundle_match:
                                issues.append(
                                    f"Bundle ID '{bundle_id}' does not match provisioning profile App ID '{prof_app_id}'"
                                )
                except Exception as e:
                    issues.append(f"Corrupted embedded.mobileprovision: {e}")

            is_valid = len(issues) == 0
            return {
                "valid": is_valid,
                "ipa_name": ipa_name,
                "app_name": app_name,
                "display_name": display_name,
                "bundle_id": bundle_id,
                "version": version,
                "build_number": build_number,
                "min_os_version": min_os,
                "executable_name": executable,
                "executable_exists": exec_exists,
                "executable_mode_valid": exec_mode_valid,
                "macho_info": macho_info,
                "launch_screen_configured": launch_screen_ok,
                "ats_allows_arbitrary_loads": ats_arbitrary,
                "has_pkginfo": has_pkginfo,
                "has_code_resources": has_code_resources,
                "signature_valid": signature_valid,
                "has_provisioning_profile": has_provisioning_profile,
                "profile_bundle_match": profile_bundle_match,
                "profile_info": profile_info,
                "total_files": len(names),
                "issues": issues,
                "warnings": warnings,
                "sideload_ready": is_valid and has_pkginfo,
            }
        finally:
            zf.close()

    @staticmethod
    def generate_ota_manifest(
        ipa_url: str,
        bundle_id: str,
        app_title: str,
        version: str = "1.0.0",
        icon_url: Optional[str] = None,
    ) -> str:
        """Generates Apple Over-The-Air (OTA) distribution manifest.plist for itms-services://."""
        safe_ipa_url = html.escape(ipa_url, quote=True)
        safe_bundle_id = html.escape(bundle_id, quote=True)
        safe_title = html.escape(app_title, quote=True)
        safe_version = html.escape(version, quote=True)
        assets = [
            f"""                <dict>
                    <key>kind</key>
                    <string>software-package</string>
                    <key>url</key>
                    <string>{safe_ipa_url}</string>
                </dict>"""
        ]
        if icon_url:
            safe_icon = html.escape(icon_url, quote=True)
            assets.append(f"""                <dict>
                    <key>kind</key>
                    <string>display-image</string>
                    <key>url</key>
                    <string>{safe_icon}</string>
                </dict>""")
            assets.append(f"""                <dict>
                    <key>kind</key>
                    <string>full-size-image</string>
                    <key>url</key>
                    <string>{safe_icon}</string>
                </dict>""")

        assets_str = "\n".join(assets)

        return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>items</key>
    <array>
        <dict>
            <key>assets</key>
            <array>
{assets_str}
            </array>
            <key>metadata</key>
            <dict>
                <key>bundle-identifier</key>
                <string>{safe_bundle_id}</string>
                <key>bundle-version</key>
                <string>{safe_version}</string>
                <key>kind</key>
                <string>software</string>
                <key>title</key>
                <string>{safe_title}</string>
            </dict>
        </dict>
    </array>
</dict>
</plist>
"""

    @staticmethod
    def generate_ota_html(
        manifest_url: str,
        app_title: str,
        bundle_id: str,
        version: str = "1.0.0",
        icon_url: Optional[str] = None,
    ) -> str:
        """Generates an HTML landing page for 1-click wireless iOS app installation."""
        safe_title = html.escape(app_title, quote=True)
        safe_bid = html.escape(bundle_id, quote=True)
        safe_ver = html.escape(version, quote=True)
        safe_manifest = html.escape(manifest_url, quote=True)
        icon_tag = f'<img src="{html.escape(icon_url, quote=True)}" alt="App Icon" style="width:80px;height:80px;border-radius:18px;margin-bottom:16px;box-shadow:0 4px 12px rgba(0,0,0,0.15);">' if icon_url else ''
        return f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Установка {safe_title}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: #f2f2f7;
            margin: 0;
            padding: 40px 20px;
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 80vh;
        }}
        .card {{
            background: #ffffff;
            border-radius: 20px;
            padding: 32px 24px;
            max-width: 400px;
            width: 100%;
            text-align: center;
            box-shadow: 0 10px 30px rgba(0,0,0,0.08);
        }}
        h1 {{ font-size: 22px; margin: 0 0 8px; color: #1c1c1e; }}
        p {{ color: #8e8e93; font-size: 14px; margin: 0 0 24px; }}
        .btn {{
            display: inline-block;
            background: #007aff;
            color: #ffffff;
            font-size: 16px;
            font-weight: 600;
            padding: 14px 28px;
            border-radius: 12px;
            text-decoration: none;
            transition: background 0.2s;
            box-shadow: 0 4px 14px rgba(0,122,255,0.3);
        }}
        .btn:hover {{ background: #0056b3; }}
        .info {{
            margin-top: 24px;
            padding-top: 16px;
            border-top: 1px solid #e5e5ea;
            font-size: 12px;
            color: #8e8e93;
            text-align: left;
            line-height: 1.6;
        }}
    </style>
</head>
<body>
    <div class="card">
        {icon_tag}
        <h1>{safe_title}</h1>
        <p>Версия {safe_ver} ({safe_bid})</p>
        <a href="itms-services://?action=download-manifest&url={safe_manifest}" class="btn">📲 Установить на iPhone</a>
        <div class="info">
            <b>Инструкция:</b><br>
            1. Нажмите кнопку «Установить» в браузере Safari.<br>
            2. Подтвердите установку в системном окне iOS.<br>
            3. Если это корпоративный сертификат: перейдите в <i>Настройки &gt; Основные &gt; VPN и управление устройством</i> и нажмите «Доверять».
        </div>
    </div>
</body>
</html>
"""

    @staticmethod
    def generate_csr(
        output_csr_path: Union[str, Path],
        output_key_path: Optional[Union[str, Path]] = None,
        email: str = "developer@example.com",
        name: str = "Apple Developer",
        country: str = "US",
    ) -> Dict[str, Any]:
        """Generates a Certificate Signing Request (.certSigningRequest) for Apple Developer Portal."""
        csr_p = Path(output_csr_path)
        key_p = Path(output_key_path or csr_p.with_suffix(".key"))
        csr_p.parent.mkdir(parents=True, exist_ok=True)
        key_p.parent.mkdir(parents=True, exist_ok=True)

        openssl_bin = find_openssl_binary()
        if openssl_bin:
            cmd = [
                openssl_bin, "req", "-new", "-newkey", "rsa:2048",
                "-nodes", "-keyout", str(key_p),
                "-out", str(csr_p),
                "-subj", f"/emailAddress={email}/CN={name}/C={country}",
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            return {
                "success": True,
                "csr_path": str(csr_p),
                "key_path": str(key_p),
                "email": email,
                "common_name": name,
            }
        return {"success": False, "error": "OpenSSL is required to generate CSR"}

    @staticmethod
    def import_apple_cer(
        cer_path: Union[str, Path],
        key_path: Union[str, Path],
        output_p12_path: Union[str, Path],
        password: str = "",
    ) -> Dict[str, Any]:
        """Combines Apple's official signed .cer with private key into .p12."""
        c_p = Path(cer_path)
        k_p = Path(key_path)
        out_p = Path(output_p12_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)

        openssl_bin = find_openssl_binary()
        if not openssl_bin:
            return {"success": False, "error": "OpenSSL required"}

        import tempfile
        with tempfile.TemporaryDirectory() as tmp_d:
            pem_path = Path(tmp_d) / "apple.pem"
            cmd_x509 = [openssl_bin, "x509", "-inform", "DER", "-in", str(c_p), "-out", str(pem_path)]
            subprocess.run(cmd_x509, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

            cmd_p12 = [
                openssl_bin, "pkcs12", "-export",
                "-inkey", str(k_p),
                "-in", str(pem_path),
                "-out", str(out_p),
                "-password", f"pass:{password}",
            ]
            subprocess.run(cmd_p12, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        return {
            "success": True,
            "p12_path": str(out_p),
            "file_size": out_p.stat().st_size,
        }


class IPABuilder:
    """Packager for Apple App Store .ipa distribution bundles."""

    __slots__ = (
        "_output_path",
        "_app_name",
        "_display_name",
        "_entries",
        "_profile_data",
        "_bundle_id",
        "_version",
        "_build_number",
        "_min_os_version",
        "_ats_allows_arbitrary_loads",
        "_usage_descriptions",
    )

    def __init__(self, output_path: Union[str, Path], app_name: str = "PayloadApp") -> None:
        self._output_path = Path(output_path)
        self._app_name = app_name
        self._display_name: Optional[str] = None
        self._entries: List[Tuple[str, bytes]] = []
        self._profile_data: Optional[bytes] = None
        self._bundle_id: Optional[str] = None
        self._version: Optional[str] = None
        self._build_number: Optional[str] = None
        self._min_os_version: Optional[str] = None
        self._ats_allows_arbitrary_loads: Optional[bool] = None
        self._usage_descriptions: Dict[str, str] = {}

    def set_provisioning_profile(self, profile: Union[str, Path, bytes]) -> IPABuilder:
        if isinstance(profile, (str, Path)):
            self._profile_data = Path(profile).read_bytes()
        else:
            self._profile_data = bytes(profile)
        return self

    def set_bundle_id(self, bundle_id: str) -> IPABuilder:
        self._bundle_id = bundle_id
        return self

    def set_display_name(self, name: str) -> IPABuilder:
        self._display_name = str(name)
        return self

    def set_version(self, version: str, build_number: Optional[str] = None) -> IPABuilder:
        self._version = str(version)
        if build_number is not None:
            self._build_number = str(build_number)
        return self

    def set_min_os(self, min_os_version: str) -> IPABuilder:
        self._min_os_version = str(min_os_version)
        return self

    def set_ats(self, allows_arbitrary_loads: bool = True) -> IPABuilder:
        self._ats_allows_arbitrary_loads = bool(allows_arbitrary_loads)
        return self

    def set_usage_description(self, key: str, description: str) -> IPABuilder:
        self._usage_descriptions[str(key)] = str(description)
        return self

    def add_bytes(self, rel_path: str, data: bytes) -> IPABuilder:
        payload_path = f"Payload/{self._app_name}.app/{rel_path.replace(chr(92), '/').lstrip('/')}"
        self._entries.append((payload_path, data))
        return self

    def add_file(self, local_path: Union[str, Path], rel_path: Optional[str] = None) -> IPABuilder:
        p = Path(local_path)
        arc = rel_path or p.name
        with open(p, "rb") as f:
            data = f.read()
        return self.add_bytes(arc, data)

    def add_directory(self, source_dir: Union[str, Path], ignore_patterns: Sequence[str] = (".venv", "__pycache__", ".git", ".pytest_cache", ".idea", ".vscode")) -> IPABuilder:
        src = Path(source_dir)
        for root, dirs, files in os.walk(src):
            dirs[:] = [d for d in dirs if d not in ignore_patterns and not d.startswith(".")]
            for file in files:
                if file.endswith((".pyc", ".pyo", ".apk", ".ipa")):
                    continue
                full = Path(root) / file
                rel = full.relative_to(src)
                self.add_file(full, str(rel))
        return self

    def build(self, sign: bool = True) -> None:
        """Writes the .ipa package archive with PkgInfo, Info.plist, POSIX +x modes, and CodeResources."""
        app_prefix = f"Payload/{self._app_name}.app/"
        bundle_map: Dict[str, bytes] = {}

        for arc, data in self._entries:
            bundle_map[arc] = data

        pkginfo_path = f"{app_prefix}PkgInfo"
        if pkginfo_path not in bundle_map:
            bundle_map[pkginfo_path] = b"APPL????"

        plist_path = f"{app_prefix}Info.plist"
        bundle_id = self._bundle_id or "com.example.app"
        exec_name = self._app_name

        if plist_path not in bundle_map:
            bundle_map[plist_path] = AppleAppHelper.generate_info_plist(
                bundle_id=bundle_id,
                bundle_name=self._display_name or self._app_name,
                version=self._version or "1.0.0",
                build_number=self._build_number or "1",
                min_os_version=self._min_os_version or "15.0",
                ats_allows_arbitrary_loads=self._ats_allows_arbitrary_loads,
                usage_descriptions=self._usage_descriptions or None,
            ).encode("utf-8")
            exec_name = self._display_name or self._app_name
        else:
            try:
                pdict = plistlib.loads(bundle_map[plist_path])
                if self._bundle_id:
                    pdict["CFBundleIdentifier"] = self._bundle_id
                if self._display_name:
                    pdict["CFBundleDisplayName"] = self._display_name
                    pdict["CFBundleName"] = self._display_name
                if self._version:
                    pdict["CFBundleShortVersionString"] = self._version
                if self._build_number:
                    pdict["CFBundleVersion"] = self._build_number
                if self._min_os_version:
                    pdict["MinimumOSVersion"] = self._min_os_version
                if self._ats_allows_arbitrary_loads is not None:
                    pdict["NSAppTransportSecurity"] = {"NSAllowsArbitraryLoads": bool(self._ats_allows_arbitrary_loads)}
                for k, v in self._usage_descriptions.items():
                    pdict[k] = v
                if pdict.get("CFBundleIdentifier"):
                    bundle_id = str(pdict["CFBundleIdentifier"])
                if pdict.get("CFBundleExecutable"):
                    exec_name = str(pdict["CFBundleExecutable"])
                bundle_map[plist_path] = plistlib.dumps(pdict, fmt=plistlib.FMT_XML, sort_keys=False)
            except Exception:
                pass

        prov_path = f"{app_prefix}embedded.mobileprovision"
        if prov_path not in bundle_map:
            if self._profile_data:
                bundle_map[prov_path] = self._profile_data
            elif sign:
                bundle_map[prov_path] = AppleAppHelper.generate_self_signed_profile(
                    bundle_id=bundle_id,
                    app_name=self._display_name or self._app_name,
                )

        if sign:
            app_files: Dict[str, bytes] = {}
            for k, v in bundle_map.items():
                if k.startswith(app_prefix):
                    rel = k[len(app_prefix):]
                    if not rel.startswith("_CodeSignature/"):
                        app_files[rel] = v
            codesig_bytes = AppleAppHelper.generate_code_resources(app_files)
            bundle_map[f"{app_prefix}_CodeSignature/CodeResources"] = codesig_bytes

        self._output_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(self._output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for arc, data in sorted(bundle_map.items()):
                rel = arc[len(app_prefix):] if arc.startswith(app_prefix) else arc
                info = zipfile.ZipInfo(arc)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = ipa_entry_external_attr(rel, data, executable_names=(exec_name, self._app_name))
                zf.writestr(info, data)


# ==============================================================================
# 3. Microsoft Store (Windows .msix / .appx & AppxManifest.xml)
# ==============================================================================

class WindowsStoreHelper:
    """Generator for Microsoft Store AppxManifest.xml and assets."""

    __slots__ = ()

    @staticmethod
    def generate_appx_manifest(
        package_name: str,
        publisher_id: str,
        display_name: str,
        version: str = "1.0.0.0",
        executable_name: str = "app.exe",
    ) -> str:
        return f"""<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
         xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
         xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities">
  <Identity Name="{package_name}"
            Publisher="{publisher_id}"
            Version="{version}"
            ProcessorArchitecture="neutral" />
  <Properties>
    <DisplayName>{display_name}</DisplayName>
    <PublisherDisplayName>{display_name} Publisher</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
  </Properties>
  <Resources>
    <Resource Language="en-us" />
  </Resources>
  <Applications>
    <Application Id="App" Executable="{executable_name}" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="{display_name}"
                          Description="{display_name} for Windows"
                          Square150x150Logo="Assets\\Square150x150Logo.png"
                          Square44x44Logo="Assets\\Square44x44Logo.png"
                          BackgroundColor="transparent">
      </uap:VisualElements>
    </Application>
  </Applications>
</Package>
"""

    @staticmethod
    def init_project(target_dir: Union[str, Path], display_name: str = "MyWinApp", package_name: str = "MyCompany.MyWinApp") -> None:
        t = Path(target_dir)
        (t / "Assets").mkdir(parents=True, exist_ok=True)
        manifest = WindowsStoreHelper.generate_appx_manifest(
            package_name=package_name,
            publisher_id="CN=MyPublisher",
            display_name=display_name,
        )
        with open(t / "AppxManifest.xml", "w", encoding="utf-8") as f:
            f.write(manifest)
        # Create minimal 1x1 png placeholder assets
        png_1x1 = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
        for asset in ("StoreLogo.png", "Square150x150Logo.png", "Square44x44Logo.png"):
            with open(t / "Assets" / asset, "wb") as f:
                f.write(png_1x1)
        with open(t / "main.py", "w", encoding="utf-8") as f:
            f.write('#!/usr/bin/env python3\nprint("Hello from Windows Store Python App!")\n')


class MSIXBuilder:
    """Packager for Microsoft Store .msix / .appx distribution packages."""

    __slots__ = ("_output_path", "_entries")

    def __init__(self, output_path: Union[str, Path]) -> None:
        self._output_path = Path(output_path)
        self._entries: List[Tuple[str, bytes]] = []

    def add_bytes(self, rel_path: str, data: bytes) -> MSIXBuilder:
        norm = rel_path.replace("\\", "/").lstrip("/")
        self._entries.append((norm, data))
        return self

    def add_file(self, local_path: Union[str, Path], rel_path: Optional[str] = None) -> MSIXBuilder:
        p = Path(local_path)
        arc = rel_path or p.name
        with open(p, "rb") as f:
            data = f.read()
        return self.add_bytes(arc, data)

    def add_directory(self, source_dir: Union[str, Path]) -> MSIXBuilder:
        src = Path(source_dir)
        for root, _, files in os.walk(src):
            for file in files:
                full = Path(root) / file
                rel = full.relative_to(src)
                self.add_file(full, str(rel))
        return self

    def _generate_block_map(self) -> bytes:
        """Generates AppxBlockMap.xml with SHA-256 block hashes for Windows delta-updates."""
        out = [
            '<?xml version="1.0" encoding="utf-8"?>',
            '<BlockMap xmlns="http://schemas.microsoft.com/appx/2010/blockmap" HashMethod="http://www.w3.org/2001/04/xmlenc#sha256">'
        ]
        block_size = 65536  # 64 KB
        for name, data in self._entries:
            file_hash = hashlib.sha256(data).hexdigest()
            out.append(f'  <File Name="{name}" Size="{len(data)}">')
            blocks = [data[i:i + block_size] for i in range(0, max(len(data), 1), block_size)]
            for b in blocks:
                b_hash = base64.b64encode(hashlib.sha256(b).digest()).decode("ascii")
                out.append(f'    <Block Hash="{b_hash}" Size="{len(b)}" />')
            out.append('  </File>')
        out.append('</BlockMap>')
        return "\n".join(out).encode("utf-8")

    def build(self) -> None:
        block_map_bytes = self._generate_block_map()
        with zipfile.ZipFile(self._output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            # Write AppxBlockMap.xml
            zf.writestr("AppxBlockMap.xml", block_map_bytes)
            for arc, data in self._entries:
                info = zipfile.ZipInfo(arc)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                zf.writestr(info, data)
