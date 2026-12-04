# -*- coding: utf-8 -*-
"""Pure-Python Dalvik DEX 035 generator for Android WebViewClient & WebChromeClient bridges.

Emits a valid standalone multi-dex payload containing:
- ``<pkg>.WebViewCallback`` (Java interface implementable by PyJNIus ``PythonJavaClass``)
- ``<pkg>.BridgeWebViewClient`` (extends ``android.webkit.WebViewClient``)
- ``<pkg>.BridgeWebChromeClient`` (extends ``android.webkit.WebChromeClient``)

Requires zero JDK/javac/d8 toolchain dependencies.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import struct
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
import zlib


def _uleb128(value: int) -> bytes:
    out = bytearray()
    while True:
        b = value & 0x7F
        value >>= 7
        if value:
            b |= 0x80
        out.append(b)
        if not value:
            break
    return bytes(out)


def _align4(buf: bytearray) -> None:
    rem = len(buf) % 4
    if rem:
        buf.extend(b"\x00" * (4 - rem))


def _op_10x(op: int) -> bytes:
    return struct.pack("<H", op & 0xFF)


def _op_11n(op: int, dst: int, val4: int) -> bytes:
    return struct.pack("<H", (op & 0xFF) | ((dst & 0xF) << 8) | ((val4 & 0xF) << 12))


def _op_11x(op: int, reg: int) -> bytes:
    return struct.pack("<H", (op & 0xFF) | ((reg & 0xFF) << 8))


def _op_21t(op: int, reg: int, branch_off_units: int) -> bytes:
    return struct.pack("<Hh", (op & 0xFF) | ((reg & 0xFF) << 8), branch_off_units)


def _op_21c(op: int, reg: int, idx: int) -> bytes:
    return struct.pack("<HH", (op & 0xFF) | ((reg & 0xFF) << 8), idx)


def _op_22c(op: int, a: int, b: int, idx: int) -> bytes:
    return struct.pack("<HH", (op & 0xFF) | ((a & 0xF) << 8) | ((b & 0xF) << 12), idx)


def _op_35c(op: int, regs: Sequence[int], method_idx: int) -> bytes:
    argc = len(regs)
    padded = list(regs) + [0] * (5 - argc)
    g, c, d, e, f = padded[4], padded[0], padded[1], padded[2], padded[3]
    unit0 = (op & 0xFF) | ((g & 0xF) << 8) | ((argc & 0xF) << 12)
    unit2 = (c & 0xF) | ((d & 0xF) << 4) | ((e & 0xF) << 8) | ((f & 0xF) << 12)
    return struct.pack("<HHH", unit0, method_idx, unit2)


class _DexAsm:
    """Minimal symbol-collecting helper for single-DEX assembly."""

    __slots__ = ("strings", "types", "protos", "fields", "methods")

    def __init__(self) -> None:
        self.strings: set[str] = set()
        self.types: set[str] = set()
        self.protos: set[Tuple[str, Tuple[str, ...]]] = set()
        self.fields: set[Tuple[str, str, str]] = set()
        self.methods: set[Tuple[str, str, str, Tuple[str, ...]]] = set()

    @staticmethod
    def _shorty_char(t: str) -> str:
        return t[0] if t[0] not in ("L", "[") else "L"

    @classmethod
    def _shorty(cls, ret: str, params: Sequence[str]) -> str:
        return cls._shorty_char(ret) + "".join(cls._shorty_char(p) for p in params)

    def reg_type(self, desc: str) -> str:
        self.strings.add(desc)
        self.types.add(desc)
        return desc

    def reg_proto(self, ret: str, params: Sequence[str] = ()) -> Tuple[str, Tuple[str, ...]]:
        self.reg_type(ret)
        for p in params:
            self.reg_type(p)
        p_tup = tuple(params)
        self.strings.add(self._shorty(ret, p_tup))
        proto = (ret, p_tup)
        self.protos.add(proto)
        return proto

    def reg_field(self, cls: str, name: str, ftype: str) -> Tuple[str, str, str]:
        self.reg_type(cls)
        self.reg_type(ftype)
        self.strings.add(name)
        fld = (cls, name, ftype)
        self.fields.add(fld)
        return fld

    def reg_method(self, cls: str, name: str, ret: str, params: Sequence[str] = ()) -> Tuple[str, str, str, Tuple[str, ...]]:
        self.reg_type(cls)
        self.reg_proto(ret, params)
        self.strings.add(name)
        m = (cls, name, ret, tuple(params))
        self.methods.add(m)
        return m


def build_webview_bridge_dex(package_name: str = "org.pureapk.webkit") -> bytes:
    """Generates valid Dalvik DEX 035 bytes containing WebViewCallback and WebView bridges."""
    pkg_slash = package_name.strip(".").replace(".", "/")
    asm = _DexAsm()

    T_OBJ = "Ljava/lang/Object;"
    T_STR = "Ljava/lang/String;"
    T_BYTES = "[B"
    T_URI = "Landroid/net/Uri;"
    T_BMP = "Landroid/graphics/Bitmap;"
    T_IN = "Ljava/io/InputStream;"
    T_BAIS = "Ljava/io/ByteArrayInputStream;"
    T_WV = "Landroid/webkit/WebView;"
    T_WVC = "Landroid/webkit/WebViewClient;"
    T_WCC = "Landroid/webkit/WebChromeClient;"
    T_WRR = "Landroid/webkit/WebResourceRequest;"
    T_WRES = "Landroid/webkit/WebResourceResponse;"
    T_CB = f"L{pkg_slash}/WebViewCallback;"
    T_BWVC = f"L{pkg_slash}/BridgeWebViewClient;"
    T_BWCC = f"L{pkg_slash}/BridgeWebChromeClient;"

    src_file = "WebViewBridge.java"
    for s in (src_file, "text/plain", "utf-8"):
        asm.strings.add(s)

    for t in (T_OBJ, T_STR, T_BYTES, T_URI, T_BMP, T_IN, T_BAIS, T_WV, T_WVC, T_WCC, T_WRR, T_WRES, T_CB, T_BWVC, T_BWCC):
        asm.reg_type(t)

    f_wvc_cb = asm.reg_field(T_BWVC, "cb", T_CB)
    f_wcc_cb = asm.reg_field(T_BWCC, "cb", T_CB)

    m_wvc_init = asm.reg_method(T_WVC, "<init>", "V", ())
    m_wcc_init = asm.reg_method(T_WCC, "<init>", "V", ())
    m_wvc_super_intercept = asm.reg_method(T_WVC, "shouldInterceptRequest", T_WRES, (T_WV, T_WRR))
    m_wrr_geturl = asm.reg_method(T_WRR, "getUrl", T_URI, ())
    m_uri_tostring = asm.reg_method(T_URI, "toString", T_STR, ())
    m_bais_init = asm.reg_method(T_BAIS, "<init>", "V", (T_BYTES,))
    m_wres_init = asm.reg_method(T_WRES, "<init>", "V", (T_STR, T_STR, T_IN))

    m_cb_started = asm.reg_method(T_CB, "onPageStarted", "V", (T_STR,))
    m_cb_finished = asm.reg_method(T_CB, "onPageFinished", "V", (T_STR,))
    m_cb_progress = asm.reg_method(T_CB, "onProgressChanged", "V", ("I",))
    m_cb_title = asm.reg_method(T_CB, "onReceivedTitle", "V", (T_STR,))
    m_cb_override = asm.reg_method(T_CB, "shouldOverrideUrlLoading", "Z", (T_STR,))
    m_cb_block = asm.reg_method(T_CB, "shouldBlockUrl", "Z", (T_STR,))
    m_cb_err = asm.reg_method(T_CB, "onReceivedError", "V", ("I", T_STR, T_STR))

    m_bwvc_init = asm.reg_method(T_BWVC, "<init>", "V", (T_CB,))
    m_bwvc_started = asm.reg_method(T_BWVC, "onPageStarted", "V", (T_WV, T_STR, T_BMP))
    m_bwvc_finished = asm.reg_method(T_BWVC, "onPageFinished", "V", (T_WV, T_STR))
    m_bwvc_override_str = asm.reg_method(T_BWVC, "shouldOverrideUrlLoading", "Z", (T_WV, T_STR))
    m_bwvc_override_req = asm.reg_method(T_BWVC, "shouldOverrideUrlLoading", "Z", (T_WV, T_WRR))
    m_bwvc_intercept = asm.reg_method(T_BWVC, "shouldInterceptRequest", T_WRES, (T_WV, T_WRR))
    m_bwvc_err = asm.reg_method(T_BWVC, "onReceivedError", "V", (T_WV, "I", T_STR, T_STR))

    m_bwcc_init = asm.reg_method(T_BWCC, "<init>", "V", (T_CB,))
    m_bwcc_progress = asm.reg_method(T_BWCC, "onProgressChanged", "V", (T_WV, "I"))
    m_bwcc_title = asm.reg_method(T_BWCC, "onReceivedTitle", "V", (T_WV, T_STR))

    sorted_strings = sorted(asm.strings)
    s_idx = {s: i for i, s in enumerate(sorted_strings)}

    sorted_types = sorted(asm.types, key=lambda t: s_idx[t])
    t_idx = {t: i for i, t in enumerate(sorted_types)}

    sorted_protos = sorted(asm.protos, key=lambda p: (t_idx[p[0]], tuple(t_idx[x] for x in p[1])))
    p_idx = {p: i for i, p in enumerate(sorted_protos)}

    sorted_fields = sorted(asm.fields, key=lambda f: (t_idx[f[0]], s_idx[f[1]], t_idx[f[2]]))
    f_idx = {f: i for i, f in enumerate(sorted_fields)}

    sorted_methods = sorted(asm.methods, key=lambda m: (t_idx[m[0]], s_idx[m[1]], p_idx[(m[2], m[3])]))
    m_idx = {m: i for i, m in enumerate(sorted_methods)}

    class_defs_list = [
        (T_CB, 0x0601, T_OBJ),
        (T_BWVC, 0x0001, T_WVC),
        (T_BWCC, 0x0001, T_WCC),
    ]

    header_size = 112
    string_ids_off = header_size
    type_ids_off = string_ids_off + len(sorted_strings) * 4
    proto_ids_off = type_ids_off + len(sorted_types) * 4
    field_ids_off = proto_ids_off + len(sorted_protos) * 12
    method_ids_off = field_ids_off + len(sorted_fields) * 8
    class_defs_off = method_ids_off + len(sorted_methods) * 8
    data_off = (class_defs_off + len(class_defs_list) * 32 + 3) & ~3

    data_buf = bytearray()

    # 1. Type lists
    type_list_offs: Dict[Tuple[str, ...], int] = {}
    first_type_list_off = 0
    type_list_count = 0
    for _, params in sorted_protos:
        if params and params not in type_list_offs:
            _align4(data_buf)
            if first_type_list_off == 0:
                first_type_list_off = data_off + len(data_buf)
            type_list_offs[params] = data_off + len(data_buf)
            type_list_count += 1
            data_buf.extend(struct.pack("<I", len(params)))
            for p in params:
                data_buf.extend(struct.pack("<H", t_idx[p]))

    # 2. String data
    _align4(data_buf)
    first_string_data_off = data_off + len(data_buf)
    string_offsets: List[int] = []
    for s in sorted_strings:
        string_offsets.append(data_off + len(data_buf))
        sb = s.encode("utf-8")
        data_buf.extend(_uleb128(len(s)))
        data_buf.extend(sb)
        data_buf.append(0)

    # 3. Code items
    _align4(data_buf)
    first_code_off = data_off + len(data_buf)
    code_offs: Dict[Tuple[str, str, str, Tuple[str, ...]], int] = {}

    def add_code(method_key, regs: int, ins: int, outs: int, insns: bytes) -> None:
        _align4(data_buf)
        code_offs[method_key] = data_off + len(data_buf)
        data_buf.extend(struct.pack("<HHHHII", regs, ins, outs, 0, 0, len(insns) // 2))
        data_buf.extend(insns)

    add_code(
        m_bwvc_init,
        regs=2,
        ins=2,
        outs=1,
        insns=(
            _op_35c(0x70, [0], m_idx[m_wvc_init])
            + _op_22c(0x5B, 1, 0, f_idx[f_wvc_cb])
            + _op_10x(0x0E)
        ),
    )
    add_code(
        m_bwvc_started,
        regs=5,
        ins=4,
        outs=2,
        insns=(
            _op_22c(0x54, 0, 1, f_idx[f_wvc_cb])
            + _op_21t(0x38, 0, 5)
            + _op_35c(0x72, [0, 3], m_idx[m_cb_started])
            + _op_10x(0x0E)
        ),
    )
    add_code(
        m_bwvc_finished,
        regs=4,
        ins=3,
        outs=2,
        insns=(
            _op_22c(0x54, 0, 1, f_idx[f_wvc_cb])
            + _op_21t(0x38, 0, 5)
            + _op_35c(0x72, [0, 3], m_idx[m_cb_finished])
            + _op_10x(0x0E)
        ),
    )
    add_code(
        m_bwvc_override_str,
        regs=4,
        ins=3,
        outs=2,
        insns=(
            _op_22c(0x54, 0, 1, f_idx[f_wvc_cb])
            + _op_21t(0x38, 0, 7)
            + _op_35c(0x72, [0, 3], m_idx[m_cb_override])
            + _op_11x(0x0A, 0)
            + _op_11x(0x0F, 0)
            + _op_11n(0x12, 0, 0)
            + _op_11x(0x0F, 0)
        ),
    )
    add_code(
        m_bwvc_override_req,
        regs=5,
        ins=3,
        outs=2,
        insns=(
            _op_22c(0x54, 0, 2, f_idx[f_wvc_cb])
            + _op_21t(0x38, 0, 19)
            + _op_21t(0x38, 4, 17)
            + _op_35c(0x72, [4], m_idx[m_wrr_geturl])
            + _op_11x(0x0C, 1)
            + _op_21t(0x38, 1, 11)
            + _op_35c(0x6E, [1], m_idx[m_uri_tostring])
            + _op_11x(0x0C, 1)
            + _op_35c(0x72, [0, 1], m_idx[m_cb_override])
            + _op_11x(0x0A, 0)
            + _op_11x(0x0F, 0)
            + _op_11n(0x12, 0, 0)
            + _op_11x(0x0F, 0)
        ),
    )
    add_code(
        m_bwvc_intercept,
        regs=7,
        ins=3,
        outs=4,
        insns=(
            _op_22c(0x54, 0, 4, f_idx[f_wvc_cb])
            + _op_21t(0x38, 0, 38)
            + _op_21t(0x38, 6, 36)
            + _op_35c(0x72, [6], m_idx[m_wrr_geturl])
            + _op_11x(0x0C, 1)
            + _op_21t(0x38, 1, 30)
            + _op_35c(0x6E, [1], m_idx[m_uri_tostring])
            + _op_11x(0x0C, 1)
            + _op_35c(0x72, [0, 1], m_idx[m_cb_block])
            + _op_11x(0x0A, 0)
            + _op_21t(0x38, 0, 20)
            + _op_21c(0x22, 0, t_idx[T_WRES])
            + _op_21c(0x1A, 1, s_idx["text/plain"])
            + _op_21c(0x1A, 2, s_idx["utf-8"])
            + _op_21c(0x22, 3, t_idx[T_BAIS])
            + _op_11n(0x12, 4, 0)
            + _op_22c(0x23, 4, 4, t_idx[T_BYTES])
            + _op_35c(0x70, [3, 4], m_idx[m_bais_init])
            + _op_35c(0x70, [0, 1, 2, 3], m_idx[m_wres_init])
            + _op_11x(0x11, 0)
            + _op_35c(0x6F, [4, 5, 6], m_idx[m_wvc_super_intercept])
            + _op_11x(0x0C, 0)
            + _op_11x(0x11, 0)
        ),
    )
    add_code(
        m_bwvc_err,
        regs=6,
        ins=5,
        outs=4,
        insns=(
            _op_22c(0x54, 0, 1, f_idx[f_wvc_cb])
            + _op_21t(0x38, 0, 5)
            + _op_35c(0x72, [0, 3, 4, 5], m_idx[m_cb_err])
            + _op_10x(0x0E)
        ),
    )
    add_code(
        m_bwcc_init,
        regs=2,
        ins=2,
        outs=1,
        insns=(
            _op_35c(0x70, [0], m_idx[m_wcc_init])
            + _op_22c(0x5B, 1, 0, f_idx[f_wcc_cb])
            + _op_10x(0x0E)
        ),
    )
    add_code(
        m_bwcc_progress,
        regs=4,
        ins=3,
        outs=2,
        insns=(
            _op_22c(0x54, 0, 1, f_idx[f_wcc_cb])
            + _op_21t(0x38, 0, 5)
            + _op_35c(0x72, [0, 3], m_idx[m_cb_progress])
            + _op_10x(0x0E)
        ),
    )
    add_code(
        m_bwcc_title,
        regs=4,
        ins=3,
        outs=2,
        insns=(
            _op_22c(0x54, 0, 1, f_idx[f_wcc_cb])
            + _op_21t(0x38, 0, 5)
            + _op_35c(0x72, [0, 3], m_idx[m_cb_title])
            + _op_10x(0x0E)
        ),
    )

    total_code_items = len(code_offs)

    # 4. Class data items
    first_class_data_off = data_off + len(data_buf)
    class_data_offs: Dict[str, int] = {}

    def add_class_data(cls_desc: str, instance_fields, direct_methods, virtual_methods) -> None:
        class_data_offs[cls_desc] = data_off + len(data_buf)
        buf = bytearray()
        buf.extend(_uleb128(0))
        buf.extend(_uleb128(len(instance_fields)))
        buf.extend(_uleb128(len(direct_methods)))
        buf.extend(_uleb128(len(virtual_methods)))
        prev = 0
        for fld, acc in sorted(instance_fields, key=lambda x: f_idx[x[0]]):
            fid = f_idx[fld]
            buf.extend(_uleb128(fid - prev))
            buf.extend(_uleb128(acc))
            prev = fid
        for seq in (direct_methods, virtual_methods):
            prev = 0
            for mth, acc, c_off in sorted(seq, key=lambda x: m_idx[x[0]]):
                mid = m_idx[mth]
                buf.extend(_uleb128(mid - prev))
                buf.extend(_uleb128(acc))
                buf.extend(_uleb128(c_off))
                prev = mid
        data_buf.extend(buf)

    add_class_data(
        T_CB,
        (),
        (),
        [
            (m_cb_started, 0x0401, 0),
            (m_cb_finished, 0x0401, 0),
            (m_cb_progress, 0x0401, 0),
            (m_cb_title, 0x0401, 0),
            (m_cb_override, 0x0401, 0),
            (m_cb_block, 0x0401, 0),
            (m_cb_err, 0x0401, 0),
        ],
    )
    add_class_data(
        T_BWVC,
        [(f_wvc_cb, 0x0012)],
        [(m_bwvc_init, 0x10001, code_offs[m_bwvc_init])],
        [
            (m_bwvc_started, 0x0001, code_offs[m_bwvc_started]),
            (m_bwvc_finished, 0x0001, code_offs[m_bwvc_finished]),
            (m_bwvc_override_str, 0x0001, code_offs[m_bwvc_override_str]),
            (m_bwvc_override_req, 0x0001, code_offs[m_bwvc_override_req]),
            (m_bwvc_intercept, 0x0001, code_offs[m_bwvc_intercept]),
            (m_bwvc_err, 0x0001, code_offs[m_bwvc_err]),
        ],
    )
    add_class_data(
        T_BWCC,
        [(f_wcc_cb, 0x0012)],
        [(m_bwcc_init, 0x10001, code_offs[m_bwcc_init])],
        [
            (m_bwcc_progress, 0x0001, code_offs[m_bwcc_progress]),
            (m_bwcc_title, 0x0001, code_offs[m_bwcc_title]),
        ],
    )

    # 5. Map list
    _align4(data_buf)
    map_off = data_off + len(data_buf)
    map_items: List[Tuple[int, int, int]] = [
        (0x0000, 1, 0),
        (0x0001, len(sorted_strings), string_ids_off),
        (0x0002, len(sorted_types), type_ids_off),
        (0x0003, len(sorted_protos), proto_ids_off),
        (0x0004, len(sorted_fields), field_ids_off),
        (0x0005, len(sorted_methods), method_ids_off),
        (0x0006, len(class_defs_list), class_defs_off),
    ]
    if type_list_count:
        map_items.append((0x1001, type_list_count, first_type_list_off))
    map_items.extend([
        (0x2002, len(sorted_strings), first_string_data_off),
        (0x2001, total_code_items, first_code_off),
        (0x2000, len(class_defs_list), first_class_data_off),
        (0x1000, 1, map_off),
    ])
    data_buf.extend(struct.pack("<I", len(map_items)))
    for m_type, m_cnt, m_off in map_items:
        data_buf.extend(struct.pack("<HHII", m_type, 0, m_cnt, m_off))
    _align4(data_buf)

    data_size = len(data_buf)
    file_size = data_off + data_size

    s_ids_buf = b"".join(struct.pack("<I", off) for off in string_offsets)
    t_ids_buf = b"".join(struct.pack("<I", s_idx[t]) for t in sorted_types)
    p_ids_buf = b"".join(
        struct.pack("<III", s_idx[asm._shorty(ret, params)], t_idx[ret], type_list_offs[params] if params else 0)
        for ret, params in sorted_protos
    )
    f_ids_buf = b"".join(
        struct.pack("<HHI", t_idx[cls], t_idx[ftype], s_idx[name])
        for cls, name, ftype in sorted_fields
    )
    m_ids_buf = b"".join(
        struct.pack("<HHI", t_idx[cls], p_idx[(ret, params)], s_idx[name])
        for cls, name, ret, params in sorted_methods
    )
    c_defs_buf = bytearray()
    src_str_idx = s_idx[src_file]
    for cls_desc, acc, sup_desc in class_defs_list:
        c_defs_buf.extend(
            struct.pack("<IIIIIIII", t_idx[cls_desc], acc, t_idx[sup_desc], 0, src_str_idx, 0, class_data_offs[cls_desc], 0)
        )
    c_defs_buf.extend(b"\x00" * (data_off - (class_defs_off + len(c_defs_buf))))

    payload = (
        struct.pack(
            "<IIIIIIIIIIIIIIIIIIII",
            file_size,
            header_size,
            0x12345678,
            0,
            0,
            map_off,
            len(sorted_strings),
            string_ids_off,
            len(sorted_types),
            type_ids_off,
            len(sorted_protos),
            proto_ids_off,
            len(sorted_fields),
            field_ids_off,
            len(sorted_methods),
            method_ids_off,
            len(class_defs_list),
            class_defs_off,
            data_size,
            data_off,
        )
        + s_ids_buf
        + t_ids_buf
        + p_ids_buf
        + f_ids_buf
        + m_ids_buf
        + bytes(c_defs_buf)
        + bytes(data_buf)
    )
    sig = hashlib.sha1(payload).digest()
    sig_and_payload = sig + payload
    chk = zlib.adler32(sig_and_payload) & 0xFFFFFFFF
    return struct.pack("<8sI", b"dex\n035\x00", chk) + sig_and_payload


def next_free_dex_filename(existing_names: Iterable[str]) -> str:
    """Finds the next unused multi-dex slot (e.g. classes7.dex)."""
    used = {Path(n).name.lower() for n in existing_names if n.lower().endswith(".dex")}
    if "classes.dex" not in used:
        return "classes.dex"
    idx = 2
    while f"classes{idx}.dex" in used:
        idx += 1
    return f"classes{idx}.dex"
