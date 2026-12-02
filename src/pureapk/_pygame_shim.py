"""Pure-Python SDL2/Kivy-backed pygame runtime shim for Android runtimes lacking native pygame.

Allows standard `import pygame` 2D apps built with `PygameAppHelper.pack_app(...)` to run cleanly
on prebuilt Kivy/SDL2 Android runtimes (`kivy-runtime-py310.apk`) via OpenGL ES2 texture blitting,
CoreLabel text rendering, CoreImage loading, Audio playback, and Window touch/keyboard events.
"""

from __future__ import annotations

from pathlib import Path

_PYGAME_INIT_CODE = '''# -*- coding: utf-8 -*-
"""Lightweight pure-Python pygame compatibility layer backed by Kivy SDL2 / OpenGL ES2."""

from __future__ import annotations

import math as _stdlib_math
import os
import sys
import time as _stdlib_time
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

__version__ = "2.5.0-pureapk"
ver = __version__
vernum = (2, 5, 0)

# ---------------------------------------------------------------------------
# Pygame constants & locals
# ---------------------------------------------------------------------------

QUIT = 256
ACTIVEEVENT = 32768
KEYDOWN = 768
KEYUP = 769
MOUSEMOTION = 1024
MOUSEBUTTONDOWN = 1025
MOUSEBUTTONUP = 1026
FINGERDOWN = 1792
FINGERUP = 1793
FINGERMOTION = 1794
VIDEORESIZE = 32770
USEREVENT = 32850

SWSURFACE = 0x00000000
HWSURFACE = 0x00000001
RESIZABLE = 0x00000010
NOFRAME = 0x00000020
FULLSCREEN = 0x80000000
DOUBLEBUF = 0x40000000
SRCALPHA = 0x00010000

K_BACKSPACE = 8
K_TAB = 9
K_RETURN = 13
K_ESCAPE = 27
K_SPACE = 32
K_UP = 273
K_DOWN = 274
K_RIGHT = 275
K_LEFT = 276
K_0, K_1, K_2, K_3, K_4, K_5, K_6, K_7, K_8, K_9 = range(48, 58)
K_a, K_b, K_c, K_d, K_e, K_f, K_g, K_h, K_i, K_j, K_k, K_l, K_m = range(97, 110)
K_n, K_o, K_p, K_q, K_r, K_s, K_t, K_u, K_v, K_w, K_x, K_y, K_z = range(110, 123)
KMOD_NONE = 0


class error(RuntimeError):
    """Pygame exception type."""


_NAMED_COLORS: Dict[str, Tuple[int, int, int, int]] = {
    "black": (0, 0, 0, 255),
    "white": (255, 255, 255, 255),
    "red": (255, 0, 0, 255),
    "green": (0, 255, 0, 255),
    "blue": (0, 0, 255, 255),
    "yellow": (255, 255, 0, 255),
    "cyan": (0, 255, 255, 255),
    "magenta": (255, 0, 255, 255),
    "gray": (128, 128, 128, 255),
    "grey": (128, 128, 128, 255),
    "orange": (255, 165, 0, 255),
    "purple": (128, 0, 128, 255),
}


def _coerce_rgba(col: Any) -> Tuple[int, int, int, int]:
    if isinstance(col, Color):
        return (col.r, col.g, col.b, col.a)
    if isinstance(col, str):
        s = col.strip().lower()
        if s in _NAMED_COLORS:
            return _NAMED_COLORS[s]
        if s.startswith("#"):
            h = s[1:]
            if len(h) == 6:
                return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)
            if len(h) == 8:
                return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16))
        raise ValueError(f"Invalid color string: {col}")
    if isinstance(col, int):
        return ((col >> 16) & 0xFF, (col >> 8) & 0xFF, col & 0xFF, 255)
    seq = list(col)
    if len(seq) == 3:
        return (int(seq[0]) & 0xFF, int(seq[1]) & 0xFF, int(seq[2]) & 0xFF, 255)
    if len(seq) >= 4:
        return (int(seq[0]) & 0xFF, int(seq[1]) & 0xFF, int(seq[2]) & 0xFF, int(seq[3]) & 0xFF)
    raise ValueError(f"Invalid color value: {col!r}")


class Color:
    """RGBA color representation matching pygame.Color."""

    def __init__(self, r: Any, g: Optional[int] = None, b: Optional[int] = None, a: int = 255) -> None:
        if g is None:
            rr, gg, bb, aa = _coerce_rgba(r)
        else:
            rr, gg, bb, aa = int(r) & 0xFF, int(g) & 0xFF, int(b or 0) & 0xFF, int(a) & 0xFF
        self.r, self.g, self.b, self.a = rr, gg, bb, aa

    def __iter__(self):
        return iter((self.r, self.g, self.b, self.a))

    def __len__(self) -> int:
        return 4

    def __getitem__(self, idx: Union[int, slice]) -> Any:
        return (self.r, self.g, self.b, self.a)[idx]

    def __repr__(self) -> str:
        return f"Color({self.r}, {self.g}, {self.b}, {self.a})"


class Rect:
    """Axis-aligned rectangle compatible with pygame.Rect."""

    def __init__(self, left: Any, top: Optional[float] = None, width: Optional[float] = None, height: Optional[float] = None) -> None:
        if top is None:
            if isinstance(left, Rect):
                self.x, self.y, self.w, self.h = left.x, left.y, left.w, left.h
                return
            vals = list(left)
            if len(vals) == 2 and hasattr(vals[0], "__len__"):
                (x, y), (w, h) = vals[0], vals[1]
            else:
                x, y, w, h = vals[0], vals[1], vals[2], vals[3]
            self.x, self.y, self.w, self.h = int(x), int(y), int(w), int(h)
        elif width is None:
            (x, y), (w, h) = left, top
            self.x, self.y, self.w, self.h = int(x), int(y), int(w), int(h)
        else:
            self.x, self.y, self.w, self.h = int(left), int(top), int(width), int(height or 0)

    @property
    def width(self) -> int:
        return self.w

    @width.setter
    def width(self, val: int) -> None:
        self.w = int(val)

    @property
    def height(self) -> int:
        return self.h

    @height.setter
    def height(self, val: int) -> None:
        self.h = int(val)

    @property
    def left(self) -> int:
        return self.x

    @left.setter
    def left(self, val: int) -> None:
        self.x = int(val)

    @property
    def right(self) -> int:
        return self.x + self.w

    @right.setter
    def right(self, val: int) -> None:
        self.x = int(val) - self.w

    @property
    def top(self) -> int:
        return self.y

    @top.setter
    def top(self, val: int) -> None:
        self.y = int(val)

    @property
    def bottom(self) -> int:
        return self.y + self.h

    @bottom.setter
    def bottom(self, val: int) -> None:
        self.y = int(val) - self.h

    @property
    def size(self) -> Tuple[int, int]:
        return (self.w, self.h)

    @size.setter
    def size(self, val: Tuple[int, int]) -> None:
        self.w, self.h = int(val[0]), int(val[1])

    @property
    def topleft(self) -> Tuple[int, int]:
        return (self.x, self.y)

    @topleft.setter
    def topleft(self, val: Tuple[int, int]) -> None:
        self.x, self.y = int(val[0]), int(val[1])

    @property
    def centerx(self) -> int:
        return self.x + self.w // 2

    @centerx.setter
    def centerx(self, val: int) -> None:
        self.x = int(val) - self.w // 2

    @property
    def centery(self) -> int:
        return self.y + self.h // 2

    @centery.setter
    def centery(self, val: int) -> None:
        self.y = int(val) - self.h // 2

    @property
    def center(self) -> Tuple[int, int]:
        return (self.centerx, self.centery)

    @center.setter
    def center(self, val: Tuple[int, int]) -> None:
        self.centerx, self.centery = int(val[0]), int(val[1])

    def copy(self) -> "Rect":
        return Rect(self.x, self.y, self.w, self.h)

    def move(self, dx: int, dy: int) -> "Rect":
        return Rect(self.x + int(dx), self.y + int(dy), self.w, self.h)

    def move_ip(self, dx: int, dy: int) -> None:
        self.x += int(dx)
        self.y += int(dy)

    def inflate(self, dx: int, dy: int) -> "Rect":
        return Rect(self.x - int(dx) // 2, self.y - int(dy) // 2, max(0, self.w + int(dx)), max(0, self.h + int(dy)))

    def collidepoint(self, x: Union[int, Tuple[int, int]], y: Optional[int] = None) -> bool:
        if y is None:
            px, py = x[0], x[1]  # type: ignore[index]
        else:
            px, py = x, y  # type: ignore[assignment]
        return self.x <= px < self.right and self.y <= py < self.bottom

    def colliderect(self, other: Any) -> bool:
        o = other if isinstance(other, Rect) else Rect(other)
        return self.x < o.right and self.right > o.x and self.y < o.bottom and self.bottom > o.y

    def clip(self, other: Any) -> "Rect":
        o = other if isinstance(other, Rect) else Rect(other)
        nx = max(self.x, o.x)
        ny = max(self.y, o.y)
        nr = min(self.right, o.right)
        nb = min(self.bottom, o.bottom)
        if nr <= nx or nb <= ny:
            return Rect(nx, ny, 0, 0)
        return Rect(nx, ny, nr - nx, nb - ny)

    def __iter__(self):
        return iter((self.x, self.y, self.w, self.h))

    def __repr__(self) -> str:
        return f"<rect({self.x}, {self.y}, {self.w}, {self.h})>"


def _as_rect(r: Any) -> Rect:
    return r if isinstance(r, Rect) else Rect(r)


class Surface:
    """RGBA software framebuffer with fast row slicing and alpha blitting."""

    def __init__(self, size: Tuple[int, int], flags: int = 0, depth: int = 32) -> None:
        self._w = max(1, int(size[0]))
        self._h = max(1, int(size[1]))
        self._flags = flags
        self._alpha = 255
        self._buf = bytearray(self._w * self._h * 4)

    def get_size(self) -> Tuple[int, int]:
        return (self._w, self._h)

    def get_width(self) -> int:
        return self._w

    def get_height(self) -> int:
        return self._h

    def get_rect(self, **kwargs: Any) -> Rect:
        r = Rect(0, 0, self._w, self._h)
        for k, v in kwargs.items():
            setattr(r, k, v)
        return r

    def convert(self) -> "Surface":
        return self

    def convert_alpha(self) -> "Surface":
        return self

    def set_alpha(self, val: Optional[int]) -> None:
        self._alpha = 255 if val is None else max(0, min(255, int(val)))

    def get_alpha(self) -> int:
        return self._alpha

    def copy(self) -> "Surface":
        out = Surface((self._w, self._h), self._flags)
        out._buf[:] = self._buf
        out._alpha = self._alpha
        return out

    def fill(self, color: Any, rect: Any = None) -> Rect:
        px = bytes(_coerce_rgba(color))
        if rect is None:
            self._buf[:] = px * (self._w * self._h)
            return Rect(0, 0, self._w, self._h)
        clipped = _as_rect(rect).clip(Rect(0, 0, self._w, self._h))
        if clipped.w <= 0 or clipped.h <= 0:
            return clipped
        row_bytes = px * clipped.w
        stride = self._w * 4
        x_off = clipped.x * 4
        span = clipped.w * 4
        for row in range(clipped.y, clipped.bottom):
            off = row * stride + x_off
            self._buf[off : off + span] = row_bytes
        return clipped

    def set_at(self, pos: Tuple[int, int], color: Any) -> None:
        px, py = int(pos[0]), int(pos[1])
        if 0 <= px < self._w and 0 <= py < self._h:
            off = (py * self._w + px) * 4
            self._buf[off : off + 4] = bytes(_coerce_rgba(color))

    def get_at(self, pos: Tuple[int, int]) -> Color:
        px, py = int(pos[0]), int(pos[1])
        if not (0 <= px < self._w and 0 <= py < self._h):
            raise IndexError("pixel index out of range")
        off = (py * self._w + px) * 4
        return Color(self._buf[off], self._buf[off + 1], self._buf[off + 2], self._buf[off + 3])

    def _put_pixel_alpha(self, px: int, py: int, r: int, g: int, b: int, a: int) -> None:
        if not (0 <= px < self._w and 0 <= py < self._h) or a <= 0:
            return
        off = (py * self._w + px) * 4
        if a >= 255:
            self._buf[off] = r
            self._buf[off + 1] = g
            self._buf[off + 2] = b
            self._buf[off + 3] = 255
        else:
            inv = 255 - a
            self._buf[off] = (r * a + self._buf[off] * inv) // 255
            self._buf[off + 1] = (g * a + self._buf[off + 1] * inv) // 255
            self._buf[off + 2] = (b * a + self._buf[off + 2] * inv) // 255
            self._buf[off + 3] = min(255, self._buf[off + 3] + a)

    def blit(self, source: "Surface", dest: Any, area: Any = None) -> Rect:
        dx, dy = (dest.x, dest.y) if isinstance(dest, Rect) else (int(dest[0]), int(dest[1]))
        src_r = _as_rect(area).clip(Rect(0, 0, source._w, source._h)) if area is not None else Rect(0, 0, source._w, source._h)
        dst_r = Rect(dx, dy, src_r.w, src_r.h).clip(Rect(0, 0, self._w, self._h))
        if dst_r.w <= 0 or dst_r.h <= 0:
            return dst_r
        sx0 = src_r.x + (dst_r.x - dx)
        sy0 = src_r.y + (dst_r.y - dy)
        use_alpha = bool(source._flags & SRCALPHA) or source._alpha < 255
        s_stride = source._w * 4
        d_stride = self._w * 4
        span = dst_r.w * 4
        if not use_alpha:
            for row in range(dst_r.h):
                so = (sy0 + row) * s_stride + sx0 * 4
                do = (dst_r.y + row) * d_stride + dst_r.x * 4
                self._buf[do : do + span] = source._buf[so : so + span]
        else:
            s_buf, d_buf = source._buf, self._buf
            mul_a = source._alpha
            for row in range(dst_r.h):
                so = (sy0 + row) * s_stride + sx0 * 4
                do = (dst_r.y + row) * d_stride + dst_r.x * 4
                for col in range(dst_r.w):
                    si = so + col * 4
                    di = do + col * 4
                    sa = (s_buf[si + 3] * mul_a) // 255
                    if sa >= 255:
                        d_buf[di : di + 4] = s_buf[si : si + 4]
                        d_buf[di + 3] = 255
                    elif sa > 0:
                        inv = 255 - sa
                        d_buf[di] = (s_buf[si] * sa + d_buf[di] * inv) // 255
                        d_buf[di + 1] = (s_buf[si + 1] * sa + d_buf[di + 1] * inv) // 255
                        d_buf[di + 2] = (s_buf[si + 2] * sa + d_buf[di + 2] * inv) // 255
                        d_buf[di + 3] = min(255, d_buf[di + 3] + sa)
        return dst_r


# ---------------------------------------------------------------------------
# Draw, Transform, Font, Image & Math
# ---------------------------------------------------------------------------


class _DrawModule:
    def rect(self, surface: Surface, color: Any, rect: Any, width: int = 0, border_radius: int = 0) -> Rect:
        r = _as_rect(rect)
        if width <= 0:
            return surface.fill(color, r)
        t = max(1, int(width))
        surface.fill(color, Rect(r.x, r.y, r.w, min(t, r.h)))
        surface.fill(color, Rect(r.x, max(r.y, r.bottom - t), r.w, min(t, r.h)))
        surface.fill(color, Rect(r.x, r.y, min(t, r.w), r.h))
        surface.fill(color, Rect(max(r.x, r.right - t), r.y, min(t, r.w), r.h))
        return r

    def line(self, surface: Surface, color: Any, start_pos: Tuple[float, float], end_pos: Tuple[float, float], width: int = 1) -> Rect:
        rgba = _coerce_rgba(color)
        x0, y0 = int(round(start_pos[0])), int(round(start_pos[1]))
        x1, y1 = int(round(end_pos[0])), int(round(end_pos[1]))
        steps = max(1, abs(x1 - x0), abs(y1 - y0))
        half = max(0, (int(width) - 1) // 2)
        for i in range(steps + 1):
            t = i / float(steps)
            px = int(round(x0 + (x1 - x0) * t))
            py = int(round(y0 + (y1 - y0) * t))
            if half == 0:
                surface._put_pixel_alpha(px, py, *rgba)
            else:
                surface.fill(rgba, Rect(px - half, py - half, half * 2 + 1, half * 2 + 1))
        return Rect(min(x0, x1), min(y0, y1), abs(x1 - x0) + 1, abs(y1 - y0) + 1)

    def lines(self, surface: Surface, color: Any, closed: bool, points: Sequence[Tuple[float, float]], width: int = 1) -> None:
        if len(points) < 2:
            return
        for i in range(len(points) - 1):
            self.line(surface, color, points[i], points[i + 1], width=width)
        if closed and len(points) > 2:
            self.line(surface, color, points[-1], points[0], width=width)

    def circle(self, surface: Surface, color: Any, center: Tuple[float, float], radius: float, width: int = 0) -> Rect:
        cx, cy, rad = int(round(center[0])), int(round(center[1])), int(round(radius))
        if rad <= 0:
            return Rect(cx, cy, 0, 0)
        rgba = _coerce_rgba(color)
        r2 = rad * rad
        inner = max(0, rad - max(1, int(width)))
        inner2 = inner * inner
        for dy in range(-rad, rad + 1):
            py = cy + dy
            if not (0 <= py < surface._h):
                continue
            max_dx = int(_stdlib_math.sqrt(max(0, r2 - dy * dy)))
            if width <= 0:
                surface.fill(rgba, Rect(cx - max_dx, py, max_dx * 2 + 1, 1))
            else:
                min_dx = int(_stdlib_math.sqrt(max(0, inner2 - dy * dy))) if abs(dy) < inner else 0
                for px in range(cx - max_dx, cx - min_dx + 1):
                    surface._put_pixel_alpha(px, py, *rgba)
                for px in range(cx + min_dx, cx + max_dx + 1):
                    surface._put_pixel_alpha(px, py, *rgba)
        return Rect(cx - rad, cy - rad, rad * 2, rad * 2)

    def ellipse(self, surface: Surface, color: Any, rect: Any, width: int = 0) -> Rect:
        r = _as_rect(rect)
        rx, ry = max(1, r.w // 2), max(1, r.h // 2)
        cx, cy = r.x + rx, r.y + ry
        rgba = _coerce_rgba(color)
        for dy in range(-ry, ry + 1):
            py = cy + dy
            if not (0 <= py < surface._h):
                continue
            frac = 1.0 - (dy / float(ry)) ** 2
            if frac < 0:
                continue
            dx = int(rx * _stdlib_math.sqrt(frac))
            if width <= 0:
                surface.fill(rgba, Rect(cx - dx, py, dx * 2 + 1, 1))
            else:
                surface._put_pixel_alpha(cx - dx, py, *rgba)
                surface._put_pixel_alpha(cx + dx, py, *rgba)
        return r

    def polygon(self, surface: Surface, color: Any, points: Sequence[Tuple[float, float]], width: int = 0) -> Rect:
        if not points:
            return Rect(0, 0, 0, 0)
        xs = [int(p[0]) for p in points]
        ys = [int(p[1]) for p in points]
        if width > 0 or len(points) < 3:
            self.lines(surface, color, True, points, width=max(1, int(width or 1)))
            return Rect(min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)
        rgba = _coerce_rgba(color)
        min_y, max_y = max(0, min(ys)), min(surface._h - 1, max(ys))
        n = len(points)
        for y in range(min_y, max_y + 1):
            nodes: List[int] = []
            j = n - 1
            for i in range(n):
                yi, yj = points[i][1], points[j][1]
                xi, xj = points[i][0], points[j][0]
                if (yi < y <= yj) or (yj < y <= yi):
                    nodes.append(int(xi + (y - yi) / float(yj - yi) * (xj - xi)))
                j = i
            nodes.sort()
            for idx in range(0, len(nodes) - 1, 2):
                surface.fill(rgba, Rect(nodes[idx], y, max(1, nodes[idx + 1] - nodes[idx] + 1), 1))
        return Rect(min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)


draw = _DrawModule()


class _TransformModule:
    def scale(self, surface: Surface, size: Tuple[int, int]) -> Surface:
        nw, nh = max(1, int(size[0])), max(1, int(size[1]))
        out = Surface((nw, nh), surface._flags)
        sw, sh = surface._w, surface._h
        s_buf, d_buf = surface._buf, out._buf
        for y in range(nh):
            sy = (y * sh) // nh
            s_row = sy * sw * 4
            d_row = y * nw * 4
            for x in range(nw):
                sx = (x * sw) // nw
                si = s_row + sx * 4
                di = d_row + x * 4
                d_buf[di : di + 4] = s_buf[si : si + 4]
        return out

    smoothscale = scale

    def flip(self, surface: Surface, flip_x: bool, flip_y: bool) -> Surface:
        w, h = surface._w, surface._h
        out = Surface((w, h), surface._flags)
        stride = w * 4
        for y in range(h):
            sy = (h - 1 - y) if flip_y else y
            so = sy * stride
            do = y * stride
            if not flip_x:
                out._buf[do : do + stride] = surface._buf[so : so + stride]
            else:
                for x in range(w):
                    sx = w - 1 - x
                    out._buf[do + x * 4 : do + x * 4 + 4] = surface._buf[so + sx * 4 : so + sx * 4 + 4]
        return out


transform = _TransformModule()


class _MathModule:
    class Vector2:
        def __init__(self, x: Any = 0.0, y: Optional[float] = None) -> None:
            if y is None and hasattr(x, "__len__"):
                self.x, self.y = float(x[0]), float(x[1])
            else:
                self.x, self.y = float(x), float(0.0 if y is None else y)

        def length(self) -> float:
            return _stdlib_math.hypot(self.x, self.y)

        def normalize(self) -> "Vector2":
            ln = self.length()
            return _MathModule.Vector2(self.x / ln, self.y / ln) if ln > 0 else _MathModule.Vector2(0.0, 0.0)

        def distance_to(self, other: Any) -> float:
            o = _MathModule.Vector2(other)
            return _stdlib_math.hypot(self.x - o.x, self.y - o.y)

        def __add__(self, o: Any) -> "Vector2":
            v = _MathModule.Vector2(o)
            return _MathModule.Vector2(self.x + v.x, self.y + v.y)

        def __sub__(self, o: Any) -> "Vector2":
            v = _MathModule.Vector2(o)
            return _MathModule.Vector2(self.x - v.x, self.y - v.y)

        def __mul__(self, s: float) -> "Vector2":
            return _MathModule.Vector2(self.x * float(s), self.y * float(s))

        def __iter__(self):
            return iter((self.x, self.y))


math_mod = _MathModule()


class _Font:
    def __init__(self, name: Optional[str], size: int, bold: bool = False, italic: bool = False) -> None:
        self._name = name
        self._size = max(8, int(size))
        self._bold = bold
        self._italic = italic

    def render(self, text: str, antialias: bool, color: Any, background: Any = None) -> Surface:
        rgba = _coerce_rgba(color)
        try:
            from kivy.core.text import Label as CoreLabel

            kw: Dict[str, Any] = {
                "text": str(text),
                "font_size": self._size,
                "bold": self._bold,
                "italic": self._italic,
                "color": (rgba[0] / 255.0, rgba[1] / 255.0, rgba[2] / 255.0, rgba[3] / 255.0),
            }
            if self._name and os.path.isfile(str(self._name)):
                kw["font_name"] = str(self._name)
            lbl = CoreLabel(**kw)
            lbl.refresh()
            tex = lbl.texture
            if tex is not None and tex.width > 0 and tex.height > 0:
                surf = Surface((tex.width, tex.height), SRCALPHA)
                if background is not None:
                    surf.fill(background)
                pix = tex.pixels
                stride = tex.width * 4
                # Kivy texture pixels run bottom-to-top or top-to-bottom depending on provider; flip_vertical check
                for row in range(tex.height):
                    src_off = row * stride
                    dst_off = row * stride
                    surf._buf[dst_off : dst_off + stride] = pix[src_off : src_off + stride]
                return surf
        except Exception:
            pass
        fallback = Surface((max(8, len(str(text)) * max(6, self._size // 2)), self._size + 4), SRCALPHA)
        if background is not None:
            fallback.fill(background)
        return fallback

    def size(self, text: str) -> Tuple[int, int]:
        s = self.render(text, True, (255, 255, 255))
        return s.get_size()


class _FontModule:
    def init(self) -> None:
        pass

    def get_init(self) -> bool:
        return True

    def Font(self, name: Optional[str], size: int) -> _Font:
        return _Font(name, size)

    def SysFont(self, name: Optional[str], size: int, bold: bool = False, italic: bool = False) -> _Font:
        return _Font(None, size, bold=bold, italic=italic)


font = _FontModule()


class _ImageModule:
    def load(self, file_path: Any) -> Surface:
        from kivy.core.image import Image as CoreImage

        img = CoreImage(str(file_path))
        tex = img.texture
        if tex is None:
            raise error(f"Unable to load image: {file_path}")
        surf = Surface((tex.width, tex.height), SRCALPHA)
        pix = tex.pixels
        if len(pix) == tex.width * tex.height * 4:
            surf._buf[:] = pix
        return surf


image = _ImageModule()


# ---------------------------------------------------------------------------
# Events, Time, Display, Mouse, Key, Mixer backed by Kivy EventLoop
# ---------------------------------------------------------------------------


class Event:
    def __init__(self, event_type: int, **attrs: Any) -> None:
        self.type = int(event_type)
        self.dict = dict(attrs)
        for k, v in attrs.items():
            setattr(self, k, v)


class _EventModule:
    def __init__(self) -> None:
        self._queue: List[Event] = []

    def post(self, ev: Event) -> None:
        self._queue.append(ev)

    def pump(self) -> None:
        _pump_kivy()

    def get(self, eventtype: Any = None) -> List[Event]:
        _pump_kivy()
        if eventtype is None:
            out = self._queue
            self._queue = []
            return out
        types_set = {int(eventtype)} if isinstance(eventtype, int) else {int(x) for x in eventtype}
        keep: List[Event] = []
        matched: List[Event] = []
        for ev in self._queue:
            if ev.type in types_set:
                matched.append(ev)
            else:
                keep.append(ev)
        self._queue = keep
        return matched

    def poll(self) -> Event:
        evs = self.get()
        return evs[0] if evs else Event(0)

    def clear(self) -> None:
        self._queue.clear()


event = _EventModule()


class _MouseModule:
    def __init__(self) -> None:
        self.pos: Tuple[int, int] = (0, 0)
        self.buttons: Tuple[bool, bool, bool] = (False, False, False)

    def get_pos(self) -> Tuple[int, int]:
        return self.pos

    def get_pressed(self) -> Tuple[bool, bool, bool]:
        return self.buttons


mouse = _MouseModule()


class _KeyModule:
    def __init__(self) -> None:
        self._pressed: set = set()

    def get_pressed(self) -> Dict[int, bool]:
        pressed = self._pressed

        class _KeyState(dict):
            def __getitem__(self, item: int) -> int:
                return 1 if item in pressed else 0

        return _KeyState()


key = _KeyModule()


class _TimeModule:
    def __init__(self) -> None:
        self._t0 = _stdlib_time.monotonic()

    def get_ticks(self) -> int:
        return int((_stdlib_time.monotonic() - self._t0) * 1000.0)

    def wait(self, ms: int) -> int:
        sec = max(0.0, float(ms) / 1000.0)
        if sec > 0.0:
            _stdlib_time.sleep(sec)
        return int(ms)

    delay = wait

    class Clock:
        def __init__(self) -> None:
            self._last = _stdlib_time.monotonic()
            self._fps = 0.0
            self._dt_ms = 0

        def tick(self, framerate: float = 0) -> int:
            now = _stdlib_time.monotonic()
            elapsed = now - self._last
            if framerate and framerate > 0:
                target = 1.0 / float(framerate)
                rem = target - elapsed
                if rem > 0.001:
                    _stdlib_time.sleep(rem)
                now = _stdlib_time.monotonic()
                elapsed = now - self._last
            self._last = now
            self._dt_ms = int(elapsed * 1000.0)
            self._fps = (1.0 / elapsed) if elapsed > 0 else float(framerate or 60.0)
            return self._dt_ms

        tick_busy_loop = tick

        def get_fps(self) -> float:
            return self._fps

        def get_time(self) -> int:
            return self._dt_ms


time_mod = _TimeModule()


class _MixerSound:
    def __init__(self, file_path: Any) -> None:
        self._snd: Any = None
        try:
            from kivy.core.audio import SoundLoader

            self._snd = SoundLoader.load(str(file_path))
        except Exception:
            self._snd = None

    def play(self, loops: int = 0) -> None:
        if self._snd is not None:
            try:
                self._snd.loop = loops < 0
                self._snd.play()
            except Exception:
                pass

    def stop(self) -> None:
        if self._snd is not None:
            try:
                self._snd.stop()
            except Exception:
                pass


class _MixerModule:
    def init(self, *args: Any, **kwargs: Any) -> None:
        pass

    def quit(self) -> None:
        pass

    Sound = _MixerSound


mixer = _MixerModule()


class _DisplayState:
    def __init__(self) -> None:
        self.surface: Optional[Surface] = None
        self.texture: Any = None
        self.widget: Any = None
        self.rect_instr: Any = None
        self.viewport: Tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)
        self.ready = False
        self.splash_dismissed = False


_DISP = _DisplayState()


def _pump_kivy() -> None:
    if not _DISP.ready:
        return
    try:
        from kivy.base import EventLoop

        EventLoop.idle()
    except Exception:
        pass


def _map_window_to_surface(wx: float, wy: float) -> Tuple[int, int]:
    if _DISP.surface is None:
        return (int(wx), int(wy))
    ox, oy, sw, sh = _DISP.viewport
    surf_w, surf_h = _DISP.surface.get_size()
    px = int((wx - ox) * surf_w / max(1.0, sw))
    py = int(((oy + sh) - wy) * surf_h / max(1.0, sh))
    px = max(0, min(surf_w - 1, px))
    py = max(0, min(surf_h - 1, py))
    return (px, py)


class _DisplayModule:
    def init(self) -> None:
        pass

    def set_caption(self, title: str, icontitle: Optional[str] = None) -> None:
        try:
            from kivy.core.window import Window

            Window.set_title(str(title))
        except Exception:
            pass

    def get_surface(self) -> Optional[Surface]:
        return _DISP.surface

    def Info(self) -> Any:
        from kivy.core.window import Window

        w, h = _DISP.surface.get_size() if _DISP.surface else Window.size
        return type("VideoInfo", (), {"current_w": int(w), "current_h": int(h)})()

    def set_mode(self, size: Tuple[int, int] = (800, 600), flags: int = 0, depth: int = 0) -> Surface:
        os.environ.setdefault("KIVY_NO_ARGS", "1")
        from kivy.base import EventLoop
        from kivy.core.window import Window
        from kivy.graphics import Color as KColor, Rectangle as KRect
        from kivy.graphics.texture import Texture
        from kivy.uix.widget import Widget

        w = max(1, int(size[0]))
        h = max(1, int(size[1]))
        is_android = bool(os.environ.get("ANDROID_ARGUMENT") or os.environ.get("ANDROID_PRIVATE"))
        if not is_android and not _DISP.ready:
            Window.size = (w, h)

        EventLoop.ensure_window()
        Window.clearcolor = (0.04, 0.05, 0.08, 1.0)

        surf = Surface((w, h), flags, depth)
        tex = Texture.create(size=(w, h), colorfmt="rgba")
        tex.flip_vertical()

        if _DISP.widget is not None and _DISP.widget in Window.children:
            Window.remove_widget(_DISP.widget)

        root_w = Widget()
        with root_w.canvas:
            KColor(1, 1, 1, 1)
            rect_instr = KRect(texture=tex, pos=(0, 0), size=Window.size)

        def _sync_layout(*_args: Any) -> None:
            ww, wh = max(1.0, float(Window.width)), max(1.0, float(Window.height))
            scale = min(ww / float(w), wh / float(h))
            dw, dh = w * scale, h * scale
            ox, oy = (ww - dw) * 0.5, (wh - dh) * 0.5
            _DISP.viewport = (ox, oy, dw, dh)
            rect_instr.pos = (ox, oy)
            rect_instr.size = (dw, dh)

        def _on_td(_win: Any, touch: Any) -> bool:
            px, py = _map_window_to_surface(touch.x, touch.y)
            mouse.pos = (px, py)
            mouse.buttons = (True, False, False)
            event.post(Event(MOUSEBUTTONDOWN, pos=(px, py), button=1))
            event.post(Event(FINGERDOWN, x=px / float(w), y=py / float(h)))
            return True

        def _on_tm(_win: Any, touch: Any) -> bool:
            px, py = _map_window_to_surface(touch.x, touch.y)
            rel = (px - mouse.pos[0], py - mouse.pos[1])
            mouse.pos = (px, py)
            event.post(Event(MOUSEMOTION, pos=(px, py), rel=rel, buttons=mouse.buttons))
            event.post(Event(FINGERMOTION, x=px / float(w), y=py / float(h)))
            return True

        def _on_tu(_win: Any, touch: Any) -> bool:
            px, py = _map_window_to_surface(touch.x, touch.y)
            mouse.pos = (px, py)
            mouse.buttons = (False, False, False)
            event.post(Event(MOUSEBUTTONUP, pos=(px, py), button=1))
            event.post(Event(FINGERUP, x=px / float(w), y=py / float(h)))
            return True

        def _on_kd(_win: Any, kcode: int, *_rest: Any) -> bool:
            key._pressed.add(int(kcode))
            event.post(Event(KEYDOWN, key=int(kcode), mod=0, unicode=""))
            return False

        def _on_ku(_win: Any, kcode: int, *_rest: Any) -> bool:
            key._pressed.discard(int(kcode))
            event.post(Event(KEYUP, key=int(kcode), mod=0))
            return False

        def _on_close(*_args: Any) -> bool:
            event.post(Event(QUIT))
            return False

        Window.bind(size=_sync_layout, on_touch_down=_on_td, on_touch_move=_on_tm, on_touch_up=_on_tu)
        Window.bind(on_key_down=_on_kd, on_key_up=_on_ku, on_request_close=_on_close)
        Window.add_widget(root_w)
        _sync_layout()

        _DISP.surface = surf
        _DISP.texture = tex
        _DISP.widget = root_w
        _DISP.rect_instr = rect_instr
        _DISP.ready = True
        self.flip()
        return surf

    def flip(self) -> None:
        if not _DISP.ready or _DISP.surface is None or _DISP.texture is None:
            return
        _DISP.texture.blit_buffer(bytes(_DISP.surface._buf), colorfmt="rgba", bufferfmt="ubyte")
        if _DISP.widget is not None:
            _DISP.widget.canvas.ask_update()
        _pump_kivy()
        if not _DISP.splash_dismissed:
            _DISP.splash_dismissed = True
            try:
                from jnius import autoclass

                act = getattr(autoclass("org.kivy.android.PythonActivity"), "mActivity", None)
                if act is not None and hasattr(act, "removeLoadingScreen"):
                    act.removeLoadingScreen()
            except Exception:
                pass

    def update(self, rectangle_list: Any = None) -> None:
        self.flip()


display = _DisplayModule()


def init() -> Tuple[int, int]:
    display.init()
    font.init()
    return (4, 0)


def quit() -> None:
    _DISP.ready = False


locals_mod = sys.modules[__name__]
sys.modules["pygame.locals"] = locals_mod
sys.modules["pygame.time"] = time_mod
sys.modules["pygame.math"] = math_mod
sys.modules["pygame.draw"] = draw
sys.modules["pygame.transform"] = transform
sys.modules["pygame.font"] = font
sys.modules["pygame.image"] = image
sys.modules["pygame.event"] = event
sys.modules["pygame.display"] = display
sys.modules["pygame.mouse"] = mouse
sys.modules["pygame.key"] = key
sys.modules["pygame.mixer"] = mixer
time = time_mod
math = math_mod
locals = locals_mod
'''


def ensure_pygame_shim(applibs_dir: Path) -> bool:
    """Seeds pure-Python SDL2/Kivy-backed pygame runtime shim into _applibs/pygame/."""
    pg_dir = Path(applibs_dir) / "pygame"
    pg_dir.mkdir(parents=True, exist_ok=True)
    init_file = pg_dir / "__init__.py"
    if not init_file.exists() or init_file.read_text(encoding="utf-8", errors="ignore") != _PYGAME_INIT_CODE:
        init_file.write_text(_PYGAME_INIT_CODE, encoding="utf-8")
    return True
