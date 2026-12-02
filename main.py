# -*- coding: utf-8 -*-
"""龙娘桌宠 —— Windows 桌面程序入口。

pythonw main.py            正常启动（无控制台）
python  main.py --debug    带控制台，便于看报错
"""
from __future__ import annotations

import json
import os
import sys
import threading
import tkinter as tk
import tkinter.messagebox as mbox
from tkinter import simpledialog

from PIL import Image, ImageTk

from pet.chat import ChatEngine
from pet.core import KeyPoller, Scene, UIState
from pet.tray import TrayIcon

ROOT = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(ROOT, "config.json")
SCENE_PATH = os.path.join(ROOT, "assets", "scene.png")

DEFAULT_CONFIG = {
    "mode": "local",
    "monitor": True,
    "topmost": True,
    "autostart": False,
    "hotkey_hide": "f8",
    "window": {"width": 375, "height": 227},
    "deepseek": {
        "api_key": "",
        "model": "deepseek-chat",
        "base_url": "https://api.deepseek.com",
    },
}

KB_BOX = (760, 430, 1672, 941)          # 键盘区域，用于局部刷新
KEY_QUOTES = ["嗯？是按下了 {k} 呢～", "这个键，我记住啦：{k}", "{k} 吗？手感不错嘛。"]


def load_config():
    cfg = DEFAULT_CONFIG.copy()
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                saved = json.load(f)
            cfg.update(saved)
        except Exception:
            pass
    else:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_CONFIG, f, ensure_ascii=False, indent=2)
    return cfg


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


class DragonPet:
    def __init__(self):
        self.cfg = load_config()
        self.state = UIState(mode=self.cfg.get("mode", "local"),
                             monitor=bool(self.cfg.get("monitor", True)))
        self.scene = Scene(SCENE_PATH)
        self.chat = ChatEngine(self.cfg)

        self.root = tk.Tk()
        self.root.title("龙娘桌宠")
        self.root.overrideredirect(True)
        if self.cfg.get("topmost", True):
            self.root.attributes("-topmost", True)

        # 目标窗口尺寸（默认按红线区域 375×227 等比缩放）
        box = self.cfg.get("window") or {}
        tw = int(box.get("width", 375))
        th = int(box.get("height", 227))
        self.scale = float(self.cfg.get("scale") or min(tw / self.scene.w, th / self.scene.h))
        self.vw = max(120, int(self.scene.w * self.scale))
        self.vh = max(80, int(self.scene.h * self.scale))

        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        x = max(0, sw - self.vw - 26)
        y = max(0, sh - self.vh - 70)
        self.root.geometry(f"{self.vw}x{self.vh}+{x}+{y}")

        self.canvas = tk.Canvas(self.root, width=self.vw, height=self.vh,
                                highlightthickness=0, bd=0, bg="#000000")
        self.canvas.pack(fill="both", expand=True)
        first = self.scene.compose(self.state)
        if self.scale < 0.999:
            first = first.resize((self.vw, self.vh), Image.BILINEAR)
        self.tkimg = ImageTk.PhotoImage(first)
        self.canvas.create_image(0, 0, image=self.tkimg, anchor="nw")

        self._drag = None
        self._hit_panel = None
        self._bubble_job = None
        self._fade_job = None
        self._build_menu()
        self._bind()
        self._start_keys()
        self._start_tray()
        self._show_bubble("龙娘已上线～双击我聊天，右键看菜单。", 5200)

    # ------------------------------------------------------------ 基础
    def _build_menu(self):
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="和我聊天…", command=self.ask_chat)
        self.mode_var = tk.StringVar()
        self.menu.add_command(label="切换聊天模式", command=self.toggle_mode)
        self.mon_var = tk.BooleanVar(value=self.state.monitor)
        self.menu.add_checkbutton(label="键盘监听", command=self.toggle_monitor,
                                  variable=self.mon_var)
        self.menu.add_checkbutton(label="开机自动启动",
                                  command=self.toggle_autostart,
                                  variable=tk.BooleanVar(value=bool(self.cfg.get("autostart"))))
        self.menu.add_separator()
        self.menu.add_separator()
        size_menu = tk.Menu(self.menu, tearoff=0)
        size_menu.add_command(label="小（角落 375×227）", command=lambda: self.set_scale(0.224))
        size_menu.add_command(label="中（约 750×422）", command=lambda: self.set_scale(0.45))
        size_menu.add_command(label="大（原始 1672×941）", command=lambda: self.set_scale(1.0))
        self.menu.add_cascade(label="显示尺寸", menu=size_menu)
        self.menu.add_separator()
        self.menu.add_command(label="隐藏（F8 唤回）", command=self.hide)
        self.menu.add_command(label="退出", command=self.quit)

    def _bind(self):
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root))
        self.canvas.bind("<Double-Button-1>", lambda e: self.ask_chat())

    # ------------------------------------------------------------ 刷新
    def _render(self):
        img = self.scene.compose(self.state)
        if self.scale < 0.999:
            img = img.resize((self.vw, self.vh), Image.BILINEAR)
        return img

    def refresh(self, box=None):
        # Pillow 12 的 PhotoImage.paste 只接受整图，这里统一整帧刷新
        self.tkimg.paste(self._render())

    def set_scale(self, s):
        """切换显示尺寸（小 / 中 / 大），保持窗口左上角不动。"""
        self.scale = max(0.15, min(1.0, float(s)))
        self.vw = max(120, int(self.scene.w * self.scale))
        self.vh = max(80, int(self.scene.h * self.scale))
        self.cfg["scale"] = self.scale
        save_config(self.cfg)
        x, y = self.root.winfo_x(), self.root.winfo_y()
        self.root.geometry(f"{self.vw}x{self.vh}+{x}+{y}")
        self.canvas.config(width=self.vw, height=self.vh)
        self.tkimg = ImageTk.PhotoImage(self._render())
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, image=self.tkimg, anchor="nw")

    def refresh_all(self):
        self.refresh(None)

    # ------------------------------------------------------------ 按键
    def _start_keys(self):
        self.poller = KeyPoller(self.on_key_down, self.on_key_up).start()

    def on_key_down(self, name):
        if name == self.cfg.get("hotkey_hide", "f8"):
            self.root.after(0, self.toggle_visible)
            return
        if not self.state.monitor:
            return
        self.root.after(0, self._glow, name)

    def on_key_up(self, name):
        pass

    def _glow(self, name):
        self.state.keys[name] = 1.0
        self.refresh(KB_BOX)
        if self._fade_job is None:
            self._fade_job = self.root.after(45, self._fade_tick)
        if len(name) == 1 or name in ("space", "enter", "esc", "tab", "backspace"):
            if self.state.bubble_alpha <= 0.05:
                self._show_bubble(KEY_QUOTES[0].format(k=name.upper()), 1800)

    def _fade_tick(self):
        alive = False
        for k in list(self.state.keys):
            v = self.state.keys[k] * 0.80
            if v < 0.03:
                self.state.keys.pop(k, None)
            else:
                self.state.keys[k] = v
                alive = True
        self.refresh(KB_BOX)
        if alive:
            self._fade_job = self.root.after(45, self._fade_tick)
        else:
            self._fade_job = None

    # ------------------------------------------------------------ 交互
    def _panel_hit(self, x, y):
        # 画布坐标 → 原图坐标
        x, y = x / self.scale, y / self.scale
        px0, py0, px1, py1 = self.scene.panel_box
        if not (px0 <= x <= px1 and py0 <= y <= py1):
            return None
        lx, ly = x - px0, y - py0
        if 96 <= ly <= 140:
            return "mode"
        if 150 <= ly <= 200 and lx > (px1 - px0) * 0.55:
            return "monitor"
        return None

    def on_press(self, e):
        hit = self._panel_hit(e.x, e.y)
        if hit == "mode":
            self._hit_panel = hit
            self.toggle_mode()
            return
        if hit == "monitor":
            self._hit_panel = hit
            self.toggle_monitor()
            return
        self._drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())

    def on_drag(self, e):
        if self._drag:
            self.root.geometry(f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")

    def on_release(self, e):
        self._drag = None
        self._hit_panel = None

    # ------------------------------------------------------------ 面板动作
    def toggle_mode(self):
        self.state.mode = "deepseek" if self.state.mode == "local" else "local"
        self.cfg["mode"] = self.state.mode
        save_config(self.cfg)
        self.refresh(self.scene.panel_box)
        tip = "DeepSeek 在线模式" if self.state.mode == "deepseek" else "本地离线模式"
        self._show_bubble("聊天模式切成：" + tip, 2200)

    def toggle_monitor(self):
        self.state.monitor = not self.state.monitor
        self.cfg["monitor"] = self.state.monitor
        save_config(self.cfg)
        if hasattr(self, "mon_var"):
            self.mon_var.set(self.state.monitor)
        self.state.keys.clear()
        self.refresh(KB_BOX)
        self.refresh(self.scene.panel_box)
        self._show_bubble("键盘监听已" + ("开启" if self.state.monitor else "关闭"), 1800)

    # ------------------------------------------------------------ 气泡
    def _show_bubble(self, text, ms=4000):
        self.state.bubble = text
        self.state.bubble_alpha = 1.0
        self.refresh(self._bubble_region())
        if self._bubble_job:
            self.root.after_cancel(self._bubble_job)
        self._bubble_job = self.root.after(ms, self._hide_bubble)

    def _bubble_region(self):
        x0, y0, x1, y1 = self.scene.bubble_box
        return (x0 - 60, y0 - 40, x1 + 60, y1 + 60)

    def _hide_bubble(self, step=0.0):
        self.state.bubble_alpha -= 0.22
        if self.state.bubble_alpha <= 0:
            self.state.bubble_alpha = 0.0
            self.state.bubble = ""
            self.refresh(self._bubble_region())
            return
        self.refresh(self._bubble_region())
        self._bubble_job = self.root.after(60, self._hide_bubble)

    # ------------------------------------------------------------ 聊天
    def ask_chat(self):
        text = simpledialog.askstring("和龙娘说句话", "想对我说什么？", parent=self.root)
        if not text:
            return
        self._show_bubble("…", 800)
        threading.Thread(target=self._chat_worker, args=(text,), daemon=True).start()

    def _chat_worker(self, text):
        answer = self.chat.reply(text)
        self.root.after(0, lambda: self._show_bubble(answer, 6000))

    # ------------------------------------------------------------ 窗口
    def hide(self):
        self.root.withdraw()

    def show(self):
        self.root.deiconify()
        self.root.attributes("-topmost", bool(self.cfg.get("topmost", True)))

    def toggle_visible(self):
        if self.root.state() == "withdrawn":
            self.show()
        else:
            self.hide()

    def toggle_autostart(self):
        enable = not bool(self.cfg.get("autostart"))
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                 r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                                 winreg.KEY_SET_VALUE)
            if enable:
                if getattr(sys, "frozen", False):
                    cmd = f'"{sys.executable}"'
                else:
                    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                    exe = pyw if os.path.exists(pyw) else sys.executable
                    cmd = f'"{exe}" "{os.path.join(ROOT, "main.py")}"'
                winreg.SetValueEx(key, "DragonPet", 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, "DragonPet")
                except FileNotFoundError:
                    pass
            winreg.CloseKey(key)
            self.cfg["autostart"] = enable
            save_config(self.cfg)
            self._show_bubble("开机自启已" + ("打开" if enable else "关闭"), 2000)
        except Exception as e:
            mbox.showerror("设置失败", str(e))

    # ------------------------------------------------------------ 托盘
    def _start_tray(self):
        try:
            self.tray = TrayIcon("龙娘桌宠",
                                 on_show=lambda: self.root.after(0, self.toggle_visible),
                                 on_autostart=lambda: self.root.after(0, self.toggle_autostart),
                                 on_quit=lambda: self.root.after(0, self.quit)).start()
        except Exception as e:
            self.tray = None
            print("托盘启动失败（不影响使用）：", e)

    def quit(self):
        try:
            self.poller.stop()
        except Exception:
            pass
        try:
            if self.tray:
                self.tray.quit()
        except Exception:
            pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    if not os.path.exists(SCENE_PATH):
        print("缺少素材：", SCENE_PATH)
        return
    app = DragonPet()
    app.run()


if __name__ == "__main__":
    main()
