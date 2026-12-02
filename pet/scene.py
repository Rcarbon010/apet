# -*- coding: utf-8 -*-
"""场景合成：透明背景，只有角色 + 键盘 + 气泡 + 小按钮。

设计坐标（design px）先定义版式，再整体乘 scale，保证任何尺寸下都清晰。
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

TXT = (240, 244, 252)
SUB = (156, 164, 182)
MINT = (74, 222, 158)

FONT_CN = r"C:\Windows\Fonts\msyh.ttc"
FONT_CN_B = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_ICON = r"C:\Windows\Fonts\seguisym.ttf"

# ---------------- 版式常量（design px，基于 649×853 的角色） ----------------
CHAR_W, CHAR_H = 649, 853
KBD_W = 430                      # 键盘显示宽度（相对角色缩小）
KBD_X, KBD_Y = 300, 660          # 键盘左上角
CANVAS_W, CANVAS_H = 800, 884
BTN_Y = 838                      # 按钮条
KEY_ORIGIN = (790, 488)          # 原场景里键盘图的左上角（用于换算按键坐标）
KBD_ORIG_W = 882
BUBBLE_W, BUBBLE_H = 300, 132
BUBBLE_X, BUBBLE_Y = 452, 72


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
    def __init__(self, on_down, on_up, interval=0.016):
        self.on_down, self.on_up, self.interval = on_down, on_up, interval
        self._stop = threading.Event()
        self._state = {}
        self.user32 = ctypes.windll.user32

    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()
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

# 原场景图中键盘的四角（Esc / F12 / 左Ctrl / 右Ctrl 中心）
KEYMAP = {"tl": (903, 545), "tr": (1600, 540), "bl": (858, 720), "br": (1578, 715)}


def key_centers():
    """返回 {键名: (x, y, hw, hh)}，坐标系 = 原场景图 1672×941。"""
    tl, tr, bl, br = KEYMAP["tl"], KEYMAP["tr"], KEYMAP["bl"], KEYMAP["br"]
    out = {}
    for r, row in enumerate(ROWS):
        total = sum(w for _, w in row)
        def pos(rr, cc):
            x = ((1 - rr) * (1 - cc) * tl[0] + (1 - rr) * cc * tr[0]
                 + rr * (1 - cc) * bl[0] + rr * cc * br[0])
            y = ((1 - rr) * (1 - cc) * tl[1] + (1 - rr) * cc * tr[1]
                 + rr * (1 - cc) * bl[1] + rr * cc * br[1])
            return x, y
        x_left, _ = pos(r / 5.0, 0.0)
        x_right, _ = pos(r / 5.0, 1.0)
        span = abs(x_right - x_left)
        acc = 0.0
        for name, w in row:
            c = (acc + w / 2) / total
            x, y = pos(r / 5.0, c)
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
    hover_btn: str = ""


class PetScene:
    def __init__(self, char_path, kbd_path, scale: float = 1.0):
        self.scale = float(scale)
        k = self.scale

        char = Image.open(char_path).convert("RGBA")
        char = char.crop(char.getbbox())
        kbd = Image.open(kbd_path).convert("RGBA")
        kbd = kbd.crop(kbd.getbbox())

        self.char = char.resize((int(char.width * k), int(char.height * k)), Image.LANCZOS)
        kbd_w = int(KBD_W * k)
        self.kbd = kbd.resize((kbd_w, max(1, int(kbd.height * kbd_w / kbd.width))),
                              Image.LANCZOS)

        self.w = int(CANVAS_W * k)
        self.h = int(CANVAS_H * k)
        self.char_pos = (0, 0)
        self.kbd_pos = (int(KBD_X * k), int(KBD_Y * k))
        self.kbd_factor = (KBD_W * k) / KBD_ORIG_W

        # 按键坐标：原图 → 键盘图本地 → 画布
        self.centers = {}
        for name, (x, y, hw, hh) in key_centers().items():
            lx = (x - KEY_ORIGIN[0]) * self.kbd_factor + self.kbd_pos[0]
            ly = (y - KEY_ORIGIN[1]) * self.kbd_factor + self.kbd_pos[1]
            self.centers[name] = (lx, ly,
                                  max(4, hw * self.kbd_factor),
                                  max(4, hh * self.kbd_factor))

        self._glow_cache = {}
        self._f_cn = _font(FONT_CN, 15 * k)
        self._f_tiny = _font(FONT_CN, 12 * k)
        self._f_icon = _font(FONT_ICON, 14 * k)

        # 按钮：齿轮 / 最小化 / 关闭（右下角一条）
        bw = int(34 * k)
        gap = int(8 * k)
        y = int(BTN_Y * k)
        x0 = int((CANVAS_W - 22) * k) - bw * 3 - gap * 2
        self.buttons = {
            "gear": (x0, y, x0 + bw, y + bw),
            "min": (x0 + bw + gap, y, x0 + bw * 2 + gap, y + bw),
            "close": (x0 + (bw + gap) * 2, y, x0 + bw * 3 + gap * 2, y + bw),
        }
        self._shadow = self._make_shadow()

    # ---------------- 阴影 ----------------
    def _make_shadow(self):
        k = self.scale
        w, h = int(self.kbd_pos[0] + self.kbd.width), int(self.h - int(40 * k))
        sh = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        d = ImageDraw.Draw(sh)
        d.ellipse([int(self.w * 0.05), int(self.h - 70 * k),
                   int(self.w * 0.92), int(self.h - 6 * k)],
                  fill=(0, 0, 0, 70))
        return sh.filter(ImageFilter.GaussianBlur(18 * k))

    # ---------------- 按键发光（加强版：三层光晕 + 白热核心） ----------------
    def glow(self, name, inten=1.0):
        cached = self._glow_cache.get(name)
        if cached is not None:
            return cached
        k = self.scale
        cx, cy, hw, hh = self.centers.get(name, (0, 0, 6 * k, 6 * k))
        w = int(max(34 * k, hw * 6.2))
        h = int(max(24 * k, hh * 6.2))
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        # 外层大光晕
        for i in range(7, 0, -1):
            t = i / 7
            pad = int(2 * k * t)
            d.ellipse([pad, pad, w - pad, h - pad],
                      outline=(178, 92, 255, int(52 * (1 - t) + 18)),
                      width=max(2, int(7 * k * t)))
        # 中层填充
        d.ellipse([w * 0.14, h * 0.18, w * 0.86, h * 0.82], fill=(188, 104, 255, 120))
        d.ellipse([w * 0.24, h * 0.28, w * 0.76, h * 0.72], fill=(214, 150, 255, 150))
        # 白热核心 + 键帽描边
        d.rounded_rectangle([w * 0.28, h * 0.3, w * 0.72, h * 0.7],
                            radius=max(2, int(4 * k)),
                            fill=(240, 225, 255, 120),
                            outline=(255, 250, 255, 255), width=max(2, int(3 * k)))
        img = img.filter(ImageFilter.GaussianBlur(1.2 * k))
        self._glow_cache[name] = img
        return img
    # ---------------- 气泡（只用于聊天：显示我的输入 + 当前回复） ----------------
    def bubble(self, text, alpha=1.0):
        k = self.scale
        w, h = int(BUBBLE_W * k), int(BUBBLE_H * k)
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        a = int(246 * alpha)
        d.rounded_rectangle([0, 0, w - 1, h - int(14 * k)], radius=int(14 * k),
                            fill=(26, 26, 36, a),
                            outline=(126, 126, 152, int(210 * alpha)),
                            width=max(1, int(1.6 * k)))
        d.polygon([(int(52 * k), h - int(16 * k)), (int(86 * k), h - int(16 * k)),
                   (int(50 * k), h - 1)], fill=(26, 26, 36, a))

        f = _font(FONT_CN, max(11.5, 15 * k))
        lh = int(max(16, 21 * k))
        max_w = w - int(24 * k)
        rows = []
        for para in text.split("\n"):
            cur = ""
            for ch in para:
                if text_w(f, cur + ch) <= max_w:
                    cur += ch
                else:
                    rows.append(cur)
                    cur = ch
            rows.append(cur)
        rows = rows[:6]
        top = max(int(7 * k), (h - int(14 * k) - len(rows) * lh) // 2)
        for i, ln in enumerate(rows):
            color = (168, 214, 255, a) if ln.startswith("我：") else (244, 246, 252, a)
            d.text((int(13 * k), top + i * lh), ln, font=f, fill=color)
        return img
    # ---------------- 按钮条 ----------------
    def buttons_layer(self, st: UIState):
        k = self.scale
        img = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for name, box in self.buttons.items():
            x0, y0, x1, y1 = box
            hover = st.hover_btn == name
            fill = (58, 58, 76, 235) if hover else (30, 30, 42, 190)
            d.ellipse(box, fill=fill, outline=(150, 150, 180, 200 if hover else 120),
                      width=max(1, int(1.2 * k)))
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            s = (x1 - x0) * 0.22
            col = (245, 246, 252) if hover else (214, 218, 232)
            if name == "close":
                d.line([cx - s, cy - s, cx + s, cy + s], fill=col, width=max(2, int(2.2 * k)))
                d.line([cx - s, cy + s, cx + s, cy - s], fill=col, width=max(2, int(2.2 * k)))
            elif name == "min":
                d.line([cx - s, cy + s * 0.4, cx + s, cy + s * 0.4], fill=col,
                       width=max(2, int(2.2 * k)))
            else:
                d.text((cx, cy), "\u2699", font=self._f_icon, fill=col, anchor="mm")
        return img

    # ---------------- 合成 ----------------
    def _static(self):
        """阴影 + 人物 + 键盘 只合成一次，之后每帧 copy。"""
        if getattr(self, "_cache_static", None) is None:
            base = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
            base.alpha_composite(self._shadow)
            base.alpha_composite(self.char, self.char_pos)
            base.alpha_composite(self.kbd, self.kbd_pos)
            self._cache_static = base
        return self._cache_static

    def compose(self, st: UIState):
        img = self._static().copy()

        for name, inten in list(st.keys.items()):
            if inten <= 0.02:
                continue
            g = self.glow(name).copy()
            g.putalpha(g.getchannel("A").point(lambda v, k=inten: int(v * k)))
            cx, cy, _, _ = self.centers.get(name, (0, 0, 0, 0))
            img.alpha_composite(g, (int(cx - g.width / 2), int(cy - g.height / 2)))


        if st.bubble and st.bubble_alpha > 0.02:
            img.alpha_composite(self.bubble(st.bubble, st.bubble_alpha),
                                (int(BUBBLE_X * self.scale), int(BUBBLE_Y * self.scale)))

        img.alpha_composite(self.buttons_layer(st))
        return img

    def hit_button(self, x, y):
        for name, (x0, y0, x1, y1) in self.buttons.items():
            if x0 <= x <= x1 and y0 <= y <= y1:
                return name
        return ""

    def alpha_at(self, img, x, y):
        if 0 <= x < img.width and 0 <= y < img.height:
            return img.getpixel((int(x), int(y)))[3]
        return 0
