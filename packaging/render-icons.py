#!/usr/bin/env python3
"""Renders resume-copier.svg into the hicolor icon tree (packaging/icons/hicolor)."""
import os
import shutil

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

HERE = os.path.dirname(os.path.abspath(__file__))
SIZES = (16, 22, 24, 32, 48, 64, 96, 128, 256, 512)

app = QGuiApplication([])
renderer = QSvgRenderer(os.path.join(HERE, "resume-copier.svg"))
out = os.path.join(HERE, "icons", "hicolor")
shutil.rmtree(out, ignore_errors=True)
for size in SIZES:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    renderer.render(p)
    p.end()
    d = os.path.join(out, f"{size}x{size}", "apps")
    os.makedirs(d)
    img.save(os.path.join(d, "resume-copier.png"))
d = os.path.join(out, "scalable", "apps")
os.makedirs(d)
shutil.copy(os.path.join(HERE, "resume-copier.svg"), os.path.join(d, "resume-copier.svg"))
print("rendered", len(SIZES), "sizes + scalable")
