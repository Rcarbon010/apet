# -*- coding: utf-8 -*-
"""核心层：按键监听、键盘布局标定、画面合成（面板 / 气泡 / 按键发光）。

绘制用 Pillow 离屏合成，Tk 只负责显示一张图；
Scene(scale=...) 会按比例把底图和所有 UI 一起放大，保证 1080p 下文字仍然锐利。
"""
from __future__ import annotations

import ctypes
import os
import threading
import time
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

TXT = (238, 242, 250)
SUB = (150, 158, 176)
MINT = (74, 222, 158)

FONT_CN = r"C:\Windows\Fonts\msyh.ttc"
FONT_CN_B = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_ICON = r"C:\Windows\Fonts\seguisym.ttf"


def _font(path, size):
    try:
        return ImageFont.truetype(path, max(9, int(size)))
    except Exception:
        return ImageFont.load_default()


def text_w(font, s):
    try:
        return int(font.getlength(s))
    except Exception:
        return len(s) * 16


# ------------------------------------------------------------------ 虚拟键
VK = {
    0x1B: "esc", 0x09: "tab", 0x14: "caps", 0x10: "shift", 0x11: "ctrl", 0x12: "alt",
    0x20: "space", 0x0D: "enter", 0x08: "backspace", 0x5B: "win", 0x5D: "menu",
    0x25: "left", 0x26: "up", 0x27: "right", 0x28: "down",
    0x2E: "delete", 0x2D: "insert", 0x24: "home", 0x23: "end",
    0x21: "pageup", 0x22: "pagedown",
    0x70: "f1", 0x71: "f2", 0x72: "f3", 0x73: "f4", 0x74: "f5", 0x75: "f6",
    0x76: "f7", 0x77: "f8", 0x78: "f9", 0x79: "f10", 0x7A: "f11", 0x7B: "f12",
}
for _c in range(ord("A"), ord("Z") + 1):
    VK[_c] = chr(_c).lower()
for _c in range(ord("0"), ord("9") + 1):
    VK[_c] = chr(_c)
VK.update({0xC0: "`", 0xBD: "-", 0xBB: "=", 0xDB: "[", 0xDD: "]", 0xDC: "\\",
           0xBA: ";", 0xDE: "'", 0xBC: ",", 0xBE: ".", 0xBF: "/"})


class KeyPoller:
    """GetAsyncKeyState 轮询：不装钩子、不需要管理员权限。"""

    def __init__(self, on_down, on_up, interval=0.016):
        self.on_down, self.on_up, self.interval = on_down, on_up, interval
        self._stop = threading.Event()
        self._thread = None
        self._state = {}
        self.user32 = ctypes.windll.user32

    def start(self):
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()

    def _loop(self):
        u = self.user32
        while not self._stop.is_set():
            for vk, name in VK.items():
                down = bool(u.GetAsyncKeyState(vk) & 0x8000)
                was = self._state.get(name, False)
                if down and not was:
                    self._state[name] = True
                    try:
                        self.on_down(name)
                    except Exception:
                        pass
                elif not down and was:
                    self._state[name] = False
                    try:
                        self.on_up(name)
                    except Exception:
                        pass
            time.sleep(self.interval)


# ------------------------------------------------------------------ 键盘布局
ROWS = [
    [("esc", 1.35), ("f1", 1), ("f2", 1), ("f3", 1), ("f4", 1), ("f5", 1), ("f6", 1),
     ("f7", 1), ("f8", 1), ("f9", 1), ("f10", 1), ("f11", 1), ("f12", 1)],
    [("`", 1), ("1", 1), ("2", 1), ("3", 1), ("4", 1), ("5", 1), ("6", 1), ("7", 1),
     ("8", 1), ("9", 1), ("0", 1), ("-", 1), ("=", 1), ("backspace", 1.7)],
    [("tab", 1.5), ("q", 1), ("w", 1), ("e", 1), ("r", 1), ("t", 1), ("y", 1), ("u", 1),
     ("i", 1), ("o", 1), ("p", 1), ("[", 1), ("]", 1), ("\\", 1.2)],
    [("caps", 1.8), ("a", 1), ("s", 1), ("d", 1), ("f", 1), ("g", 1), ("h", 1), ("j", 1),
     ("k", 1), ("l", 1), (";", 1), ("'", 1), ("enter", 1.9)],
    [("shift", 2.3), ("z", 1), ("x", 1), ("c", 1), ("v", 1), ("b", 1), ("n", 1), ("m", 1),
     (",", 1), (".", 1), ("/", 1), ("shift", 2.2)],
    [("ctrl", 1.4), ("win", 1.2), ("alt", 1.2), ("space", 6.0), ("alt", 1.2),
     ("fn", 1.1), ("menu", 1.1), ("ctrl", 1.4)],
]


@dataclass
class KeyMap:
    """键盘行列 → 底图像素（四点双线性插值，兼容透视倾斜）。坐标为原图 1672×941 空间。"""
    tl: tuple = (903, 545)
    tr: tuple = (1600, 540)
    bl: tuple = (858, 720)
    br: tuple = (1578, 715)

    def pos(self, r, c):
        tl, tr, bl, br = self.tl, self.tr, self.bl, self.br
        x = ((1 - r) * (1 - c) * tl[0] + (1 - r) * c * tr[0]
             + r * (1 - c) * bl[0] + r * c * br[0])
        y = ((1 - r) * (1 - c) * tl[1] + (1 - r) * c * tr[1]
             + r * (1 - c) * bl[1] + r * c * br[1])
        return x, y

    def centers(self):
        out = {}
        for r, row in enumerate(ROWS):
            total = sum(w for _, w in row)
            x_left, _ = self.pos(r / 5.0, 0.0)
            x_right, _ = self.pos(r / 5.0, 1.0)
            span = abs(x_right - x_left)
            acc = 0.0
            for name, w in row:
                c = (acc + w / 2) / total
                x, y = self.pos(r / 5.0, c)
                out.setdefault(name, (x, y, max(9, span / total * w * 0.46), 13))
                acc += w
        return out


# ------------------------------------------------------------------ 状态
@dataclass
class UIState:
    running: bool = True
    mode: str = "local"
    monitor: bool = True
    bubble: str = ""
    bubble_alpha: float = 0.0
    keys: dict = field(default_factory=dict)


# ------------------------------------------------------------------ 画面
class Scene:
    def __init__(self, scene_path, keymap: KeyMap | None = None,
                 panel_box=(1232, 44, 1660, 368), bubble_box=(678, 188, 908, 352),
                 scale: float = 1.0):
        self.scale = max(0.2, float(scale))
        k = self.scale
        img = Image.open(scene_path).convert("RGB")
        if abs(k - 1.0) > 1e-3:
            img = img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))),
                             Image.LANCZOS)
        self.base = img
        self.w, self.h = img.size
        self.km = keymap or KeyMap()
        self.centers = {n: (x * k, y * k, hw * k, hh * k)
                        for n, (x, y, hw, hh) in self.km.centers().items()}
        self.panel_box = tuple(int(v * k) for v in panel_box)
        self.bubble_box = tuple(int(v * k) for v in bubble_box)
        self._glow_cache = {}
        self._backdrop_cache = {}
        self._f_cn = _font(FONT_CN, 18 * k)
        self._f_cnb = _font(FONT_CN_B, 24 * k)
        self._f_small = _font(FONT_CN, 15 * k)
        self._f_tiny = _font(FONT_CN, 14 * k)
        self._f_icon = _font(FONT_ICON, 22 * k)

    # ---------------- 单键发光 ----------------
    def glow(self, name, scale=1.0):
        key = (name, round(scale, 2))
        if key in self._glow_cache:
            return self._glow_cache[key]
        k = self.scale
        cx, cy, hw, hh = self.centers.get(name, (0, 0, 20 * k, 12 * k))
        w = int(max(54 * k, hw * 3.4) * scale)
        h = int(max(34 * k, hh * 3.4) * scale)
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for i in range(8, 0, -1):
            t = i / 8
            pad = int(4 * k * t)
            d.ellipse([pad, pad, w - pad, h - pad],
                      outline=(178, 90, 255, int(32 * (1 - t) + 10)),
                      width=max(2, int(8 * k * t)))
        d.ellipse([w * 0.18, h * 0.22, w * 0.82, h * 0.78], fill=(186, 100, 255, 74))
        d.rounded_rectangle([w * 0.3, h * 0.3, w * 0.7, h * 0.7], radius=max(3, int(5 * k)),
                            outline=(250, 224, 255, 240), width=max(2, int(2 * k)))
        img = img.filter(ImageFilter.GaussianBlur(radius=1.6 * k))
        self._glow_cache[key] = img
        return img

    # ---------------- 背景打磨 ----------------
    def backdrop(self, box, blur=10.0, dark=0.45, radius=16):
        key = (box, blur, dark, radius)
        cached = self._backdrop_cache.get(key)
        if cached is not None:
            return cached
        patch = self.base.crop(box).filter(ImageFilter.GaussianBlur(blur * self.scale))
        patch = Image.eval(patch, lambda v: int(v * (1 - dark))).convert("RGBA")
        mask = Image.new("L", patch.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            [0, 0, patch.width - 1, patch.height - 1],
            radius=int(radius * self.scale), fill=255)
        patch.putalpha(mask)
        self._backdrop_cache[key] = patch
        return patch

    # ---------------- 控制面板 ----------------
    def panel(self, st: UIState):
        k = self.scale
        x0, y0, x1, y1 = self.panel_box
        w, h = x1 - x0, y1 - y0
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius=int(20 * k),
                            fill=(20, 20, 28, 250), outline=(82, 82, 104, 170),
                            width=max(1, int(k)))
        pad = int(26 * k)

        d.text((pad, int(20 * k)), "\u2699", font=self._f_icon, fill=(232, 236, 246))
        d.text((pad + int(36 * k), int(19 * k)), "桌宠控制", font=self._f_cnb, fill=TXT)

        y = int(78 * k)
        d.ellipse([pad + int(2 * k), y + int(5 * k), pad + int(16 * k), y + int(19 * k)],
                  fill=MINT if st.running else (150, 150, 160))
        d.text((pad + int(28 * k), y), "状态：" + ("运行中" if st.running else "已暂停"),
               font=self._f_cn, fill=TXT)

        y = int(122 * k)
        d.text((pad, y), "聊天模式：", font=self._f_cn, fill=TXT)
        chip_x = pad + int(108 * k)
        chip_w = w - chip_x - pad
        d.rounded_rectangle([chip_x, y - int(7 * k), chip_x + chip_w, y + int(33 * k)],
                            radius=int(9 * k), fill=(46, 46, 60, 240),
                            outline=(88, 88, 110, 190), width=max(1, int(k)))
        label = "本地互动（离线）" if st.mode == "local" else "DeepSeek（在线）"
        d.text((chip_x + int(14 * k), y - int(1 * k)), label, font=self._f_small,
               fill=(230, 234, 244))
        ax, ay = chip_x + chip_w - int(20 * k), y + int(13 * k)
        d.line([ax - int(5 * k), ay - int(3 * k), ax, ay + int(4 * k)], fill=SUB,
               width=max(1, int(2 * k)))
        d.line([ax, ay + int(4 * k), ax + int(5 * k), ay - int(3 * k)], fill=SUB,
               width=max(1, int(2 * k)))

        d.line([pad, int(176 * k), w - pad, int(176 * k)], fill=(72, 72, 90, 170),
               width=max(1, int(k)))

        y = int(194 * k)
        d.text((pad, y), "\u2328", font=self._f_icon, fill=(232, 236, 246))
        d.text((pad + int(34 * k), y), "键盘监听", font=self._f_cn, fill=TXT)
        sw_w, sw_h = int(50 * k), int(26 * k)
        sx = w - pad - sw_w
        sy = y - int(3 * k)
        on = st.monitor
        d.rounded_rectangle([sx, sy, sx + sw_w, sy + sw_h], radius=sw_h // 2,
                            fill=(150, 84, 232) if on else (72, 72, 86))
        kx = sx + sw_w - sw_h + int(3 * k) if on else sx + int(3 * k)
        d.ellipse([kx, sy + int(3 * k), kx + sw_h - int(6 * k), sy + sw_h - int(3 * k)],
                  fill=(250, 250, 252))

        d.text((pad, int(250 * k)), "\u24d8", font=self._f_icon, fill=SUB)
        d.text((pad + int(26 * k), int(251 * k)), "按下键盘，看看对应按键吧！",
               font=self._f_tiny, fill=SUB)
        return img

    # ---------------- 气泡 ----------------
    def bubble(self, text, alpha=1.0):
        k = self.scale
        x0, y0, x1, y1 = self.bubble_box
        w, h = x1 - x0, y1 - y0
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        a = int(250 * alpha)
        tail_h = int(16 * k)
        d.rounded_rectangle([0, 0, w - 1, h - tail_h], radius=int(16 * k),
                            fill=(28, 28, 38, a), outline=(104, 104, 126, int(200 * alpha)),
                            width=max(1, int(2 * k)))
        d.polygon([(int(48 * k), h - tail_h - int(2 * k)),
                   (int(88 * k), h - tail_h - int(2 * k)),
                   (int(54 * k), h - 2)], fill=(28, 28, 38, a))

        f = self._f_cn
        max_w = w - int(36 * k)
        lines, cur = [], ""
        for ch in text.replace("\r", ""):
            if ch == "\n":
                lines.append(cur)
                cur = ""
                continue
            if text_w(f, cur + ch) <= max_w:
                cur += ch
            else:
                lines.append(cur)
                cur = ch
        if cur or not lines:
            lines.append(cur)
        lines = lines[:5]
        lh = int(27 * k)
        block_h = len(lines) * lh
        top = max(int(10 * k), (h - tail_h - block_h) // 2)
        for i, ln in enumerate(lines):
            d.text((int(18 * k), top + i * lh), ln, font=f, fill=(240, 244, 252, a))
        return img

    # ---------------- 合成一帧 ----------------
    def compose(self, st: UIState, box=None):
        if box is None:
            img = self.base.copy()
            ox = oy = 0
        else:
            ox, oy = box[0], box[1]
            img = self.base.crop(box)

        def paste(overlay, pos):
            img.paste(overlay, (int(pos[0] - ox), int(pos[1] - oy)), overlay)

        for name, inten in list(st.keys.items()):
            if inten <= 0.02:
                continue
            g = self.glow(name, scale=0.85 + 0.3 * inten).copy()
            g.putalpha(g.getchannel("A").point(lambda v, k=inten: int(v * k)))
            cx, cy, _, _ = self.centers.get(name, (0, 0, 0, 0))
            paste(g, (int(cx - g.width / 2), int(cy - g.height / 2)))

        px0, py0, _, _ = self.panel_box
        paste(self.backdrop(self.panel_box, radius=20), (px0, py0))
        paste(self.panel(st), (px0, py0))

        if st.bubble and st.bubble_alpha > 0.02:
            paste(self.bubble(st.bubble, st.bubble_alpha),
                  (self.bubble_box[0], self.bubble_box[1]))

        return img
