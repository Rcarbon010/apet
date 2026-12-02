# -*- coding: utf-8 -*-
"""在指定区域放大 + 细网格，用于精确标定按键坐标。"""
import sys
from PIL import Image, ImageDraw, ImageFont

SRC, OUT = sys.argv[1], sys.argv[2]
x0, y0, x1, y1 = map(int, sys.argv[3:7])
z = float(sys.argv[7]) if len(sys.argv) > 7 else 2.0

im = Image.open(SRC).convert("RGB").crop((x0, y0, x1, y1))
w, h = int((x1 - x0) * z), int((y1 - y0) * z)
im = im.resize((w, h), Image.LANCZOS)
d = ImageDraw.Draw(im)
f = ImageFont.truetype(r"C:\Windows\Fonts\consola.ttf", 14)
for gx in range(x0 - x0 % 25, x1, 25):
    px = (gx - x0) * z
    major = gx % 100 == 0
    d.line([(px, 0), (px, h)], fill=(255, 60, 60) if major else (255, 150, 150), width=1)
    if major:
        d.text((px + 2, 2), str(gx), font=f, fill=(0, 255, 255))
for gy in range(y0 - y0 % 25, y1, 25):
    py = (gy - y0) * z
    major = gy % 100 == 0
    d.line([(0, py), (w, py)], fill=(255, 60, 60) if major else (255, 150, 150), width=1)
    if major:
        d.text((2, py + 1), str(gy), font=f, fill=(0, 255, 255))
im.save(OUT)
print("saved", OUT, im.size)
