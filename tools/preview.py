# -*- coding: utf-8 -*-
"""离屏预览：把透明背景的桌宠画在棋盘格上，检查版式（不启动窗口）。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image

from pet.scene import PetScene, UIState

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "preview.png")


def checker(size, cell=24):
    w, h = size
    img = Image.new("RGB", (w, h), (250, 250, 252))
    px = img.load()
    for y in range(h):
        for x in range(w):
            if ((x // cell) + (y // cell)) % 2:
                px[x, y] = (232, 234, 240)
    return img


def main():
    scale = float(sys.argv[1]) if len(sys.argv) > 1 else 0.85
    scene = PetScene(os.path.join(ROOT, "assets", "character.png"),
                     os.path.join(ROOT, "assets", "keyboard.png"), scale=scale)
    st = UIState(mode="local", monitor=True,
                 keys={"w": 1.0, "k": 0.7, "space": 0.4},
                 bubble="嗯？是按下了 W 呢～", bubble_alpha=1.0)
    frame = scene.compose(st)
    bg = checker(frame.size).convert("RGBA")
    bg.alpha_composite(frame)
    bg.convert("RGB").save(OUT)
    print("saved", OUT, frame.size, "scale", scale)


if __name__ == "__main__":
    main()
