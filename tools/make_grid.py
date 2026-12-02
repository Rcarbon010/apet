# -*- coding: utf-8 -*-
"""生成带坐标网格的调试图，用于标定键盘按键/面板位置。"""
import sys
from PIL import Image, ImageDraw, ImageFont

SRC = sys.argv[1]
MODE = sys.argv[2]
OUT = sys.argv[3]

im = Image.open(SRC).convert("RGB")
FONT = r"C:\Windows\Fonts\msyhbd.ttc"


def grid(img, step, label_step, offset=(0, 0)):
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT, 16)
    w, h = img.size
    for x in range(0, w, step):
        d.line([(x, 0), (x, h)], fill=(255, 80, 80), width=1)
        if x % label_step == 0:
            d.text((x + 2, 2), str(x + offset[0]), font=f, fill=(255, 255, 0))
    for y in range(0, h, step):
        d.line([(0, y), (w, y)], fill=(255, 80, 80), width=1)
        if y % label_step == 0:
            d.text((2, y + 1), str(y + offset[1]), font=f, fill=(255, 255, 0))
    return img


if MODE == "full":
    grid(im, 100, 100).save(OUT)
elif MODE == "kbd":
    box = (780, 430, 1672, 941)
    crop = im.crop(box).resize(((box[2] - box[0]) * 2, (box[3] - box[1]) * 2), Image.LANCZOS)
    g = grid(crop, 40, 80)
    # 把缩放坐标换算回原图坐标再标注
    d = ImageDraw.Draw(g)
    f = ImageFont.truetype(FONT, 18)
    for x in range(0, crop.size[0], 200):
        d.text((x + 4, 24), "x=%d" % (box[0] + x // 2), font=f, fill=(0, 255, 255))
    for y in range(0, crop.size[1], 200):
        d.text((4, y + 40), "y=%d" % (box[1] + y // 2), font=f, fill=(0, 255, 255))
    g.save(OUT)
print("ok", OUT)
