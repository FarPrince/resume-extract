"""Material 3 color scheme generated from the desktop accent color.

Follows the M3 "tonal spot" recipe: the accent's hue drives a primary, secondary,
tertiary (hue + 60°) and two near-neutral tonal palettes, and each color role picks
a tone (perceptual lightness, CIE L*) from one of them. Hue and chroma are taken in
CIE LCh, which is close enough to M3's HCT for a UI palette and needs no dependencies.
"""
import math

from PySide6.QtCore import QEvent, QObject, Property, Signal
from PySide6.QtGui import QGuiApplication, QPalette

# (role, palette, light tone, dark tone)
ROLES = [
    ("primary", "p", 40, 80),
    ("fgPrimary", "p", 100, 20),
    ("primaryContainer", "p", 90, 30),
    ("fgPrimaryContainer", "p", 10, 90),
    ("secondaryContainer", "s", 90, 30),
    ("fgSecondaryContainer", "s", 10, 90),
    ("tertiary", "t", 40, 80),
    ("tertiaryContainer", "t", 90, 30),
    ("fgTertiaryContainer", "t", 10, 90),
    ("surface", "n", 98, 6),
    ("fgSurface", "n", 10, 90),
    ("fgSurfaceVariant", "nv", 30, 80),
    ("surfaceContainerLowest", "n", 100, 4),
    ("surfaceContainerLow", "n", 96, 10),
    ("surfaceContainer", "n", 94, 12),
    ("surfaceContainerHigh", "n", 92, 17),
    ("surfaceContainerHighest", "n", 90, 22),
    ("outline", "nv", 50, 60),
    ("outlineVariant", "nv", 80, 30),
    ("inverseSurface", "n", 20, 90),
    ("inverseOnSurface", "n", 95, 20),
]

_WHITE = (0.95047, 1.0, 1.08883)   # D65


def _srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def _lab_f(t):
    return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116


def _lab_f_inv(t):
    return t ** 3 if t ** 3 > 216 / 24389 else (116 * t - 16) / (24389 / 27)


def hex_to_lch(hex_color):
    r, g, b = (_srgb_to_linear(int(hex_color[i:i + 2], 16) / 255) for i in (1, 3, 5))
    x = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b
    fx, fy, fz = (_lab_f(v / w) for v, w in zip((x, y, z), _WHITE))
    L, a, bb = 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)
    return L, math.hypot(a, bb), math.degrees(math.atan2(bb, a)) % 360


def _lch_to_rgb(L, C, h):
    a, b = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    fy = (L + 16) / 116
    x, y, z = (_lab_f_inv(f) * w for f, w in zip((fy + a / 500, fy, fy - b / 200), _WHITE))
    return (3.2404542 * x - 1.5371385 * y - 0.4985314 * z,
            -0.9692660 * x + 1.8760108 * y + 0.0415560 * z,
            0.0556434 * x - 0.2040259 * y + 1.0572252 * z)


def tone(hue, chroma, t):
    """The color at lightness t (L*) with this hue, at the given chroma or the most
    the sRGB gamut allows at that lightness."""
    def fits(c):
        return all(-1e-4 <= v <= 1 + 1e-4 for v in _lch_to_rgb(t, c, hue))
    c = chroma
    if not fits(c):
        lo, hi = 0.0, chroma
        for _ in range(24):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if fits(mid) else (lo, mid)
        c = lo
    rgb = (_linear_to_srgb(min(1.0, max(0.0, v))) for v in _lch_to_rgb(t, c, hue))
    return "#" + "".join(f"{round(v * 255):02X}" for v in rgb)


def scheme(seed_hex, dark):
    _, seed_c, h = hex_to_lch(seed_hex)
    # Colorful accents get a vivid primary; a gray accent keeps the UI gray.
    pc = max(seed_c, 48.0) if seed_c >= 12 else seed_c
    palettes = {
        "p": (h, pc),
        "s": (h, pc / 3),
        "t": ((h + 60) % 360, pc / 2),
        "n": (h, min(6.0, seed_c / 6)),
        "nv": (h, min(10.0, seed_c / 4)),
    }
    out = {}
    for role, pal, light_t, dark_t in ROLES:
        ph, pchroma = palettes[pal]
        out[role] = tone(ph, pchroma, dark_t if dark else light_t)
    return out


class AccentScheme(QObject):
    """Light and dark Material schemes built from the desktop accent color, rebuilt
    whenever the desktop palette changes (e.g. Plasma's accent-from-wallpaper)."""
    changed = Signal()

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self._seed = ""
        self._light = {}
        self._dark = {}
        self._refresh()
        app.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.ApplicationPaletteChange and obj is QGuiApplication.instance():
            self._refresh()
        return False

    def _refresh(self):
        seed = QGuiApplication.palette().color(QPalette.ColorGroup.Active, QPalette.ColorRole.Accent).name()
        if seed != self._seed:
            self._seed = seed
            self._light = scheme(seed, False)
            self._dark = scheme(seed, True)
            self.changed.emit()

    def _get_seed(self):
        return self._seed

    def _get_light(self):
        return self._light

    def _get_dark(self):
        return self._dark

    seed = Property(str, _get_seed, notify=changed)
    light = Property("QVariantMap", _get_light, notify=changed)
    dark = Property("QVariantMap", _get_dark, notify=changed)
