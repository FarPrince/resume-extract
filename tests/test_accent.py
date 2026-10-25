import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as T
from PySide6.QtGui import QColor, QGuiApplication, QPalette

from palette import hex_to_lch, scheme

fails = []


def check(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + (f"   [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(label)


def luminance(hex_color):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# --- generated schemes stay readable whatever the accent
PAIRS = [("primary", "fgPrimary"), ("primaryContainer", "fgPrimaryContainer"),
         ("secondaryContainer", "fgSecondaryContainer"), ("tertiaryContainer", "fgTertiaryContainer"),
         ("surface", "fgSurface"), ("surfaceContainerHighest", "fgSurfaceVariant"),
         ("inverseSurface", "inverseOnSurface")]
for seed in ("#5e4d83", "#3daee9", "#e93d58", "#f6c90e", "#1d9a4a", "#808080", "#000000", "#ffffff"):
    for dark in (False, True):
        s = scheme(seed, dark)
        worst = min((contrast(s[bg], s[fg]), f"{bg}/{fg}") for bg, fg in PAIRS)
        check(f"{seed} {'dark' if dark else 'light'}: text contrast >= 4.5", worst[0] >= 4.5, f"{worst[1]} {worst[0]:.2f}")

s = scheme("#5e4d83", False)
check("primary keeps the accent's hue", abs(hex_to_lch(s["primary"])[2] - hex_to_lch("#5e4d83")[2]) < 8)
gray = scheme("#808080", False)
check("a gray accent gives a gray UI", hex_to_lch(gray["primary"])[1] < 12, gray["primary"])

# --- the running app follows the desktop accent, live
app, engine, ctl, win = T.boot(theme="light")
check("accent seed comes from the desktop palette",
      app._accent.seed == QGuiApplication.palette().color(QPalette.ColorRole.Accent).name())

pal = QGuiApplication.palette()
pal.setColor(QPalette.ColorRole.Accent, QColor("#1d9a4a"))
pal.setColor(QPalette.ColorRole.Highlight, QColor("#1d9a4a"))
QGuiApplication.setPalette(pal)
T.pump(200)
check("changing the desktop accent regenerates the scheme", app._accent.seed == "#1d9a4a", app._accent.seed)
green_primary = app._accent.light["primary"]
check("new primary is green", 120 < hex_to_lch(green_primary)[2] < 170, green_primary)

# the window repaints with it: find a pixel of the section header (primaryContainer)
img = win.grabWindow()
want = QColor(app._accent.light["primaryContainer"])
hit = any(img.pixelColor(x, 130) == want for x in range(30, 1200, 7))
check("the window repaints in the new accent", hit, want.name())

print()
print("FAILURES:", fails if fails else "none")
