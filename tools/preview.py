# -*- coding: utf-8 -*-
"""离屏预览：不启动 Tk，直接把一帧画面渲染成 PNG，便于检查布局与按键标定。

用法：
    python tools/preview.py                 渲染 preview.png
    python tools/preview.py --keys          渲染按键标定图 keys_debug.png
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import ImageDraw, ImageFont

from pet.core import Scene, UIState

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCENE = os.path.join(ROOT, "assets", "scene.png")
OUT = os.path.join(ROOT, "preview.png")
DEBUG = os.path.join(ROOT, "keys_debug.png")


def main():
    scene = Scene(SCENE)
    st = UIState(mode="local", monitor=True,
                 keys={"w": 1.0, "d": 0.7, "k": 0.5, "space": 0.35},
                 bubble="嗯？是按下了 W 呢～", bubble_alpha=1.0)
    img = scene.compose(st)
    img.save(OUT)
    print("saved", OUT)

    if "--keys" in sys.argv:
        dbg = scene.base.copy()
        d = ImageDraw.Draw(dbg)
        f = ImageFont.truetype(r"C:\Windows\Fonts\consola.ttf", 13)
        for name, (x, y, hw, hh) in scene.centers.items():
            d.ellipse([x - 3, y - 3, x + 3, y + 3], outline=(0, 255, 120), width=2)
            d.rectangle([x - hw, y - hh, x + hw, y + hh], outline=(0, 200, 255))
            d.text((x - 8, y - 24), name[:4], font=f, fill=(255, 255, 0))
        dbg.save(DEBUG)
        print("saved", DEBUG)


if __name__ == "__main__":
    main()
