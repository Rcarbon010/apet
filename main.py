# -*- coding: utf-8 -*-
"""龙娘桌宠 —— Windows 桌面程序入口。

pythonw main.py            正常启动（无控制台）
python  main.py            带控制台，便于看报错
"""
from __future__ import annotations

import ctypes
import json
import os
import sys
import threading
import tkinter as tk
import tkinter.messagebox as mbox
from tkinter import simpledialog

from PIL import ImageTk

from pet.chat import ChatEngine
from pet.core import KeyPoller, Scene, UIState
from pet.tray import TrayIcon


def _base_dir():
    """打包成 exe 后，资源在临时解包目录，配置要放在 exe 旁边。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def _res_dir():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", _base_dir())
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = _base_dir()
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
SCENE_PATH = os.path.join(_res_dir(), "assets", "scene.png")

DEFAULT_CONFIG = {
    "mode": "local",
    "monitor": True,
    "topmost": True,
    "autostart": False,
    "hotkey_hide": "f8",
    "height": 1080,          # 目标窗口高度（自动等比换算宽度）
    "deepseek": {
        "api_key": "",
        "model": "deepseek-chat",
        "base_url": "https://api.deepseek.com",
    },
}

KEY_QUOTES = ["嗯？是按下了 {k} 呢～", "这个键，我记住啦：{k}", "{k} 吗？手感不错嘛。"]


def enable_dpi_awareness():
    """让窗口按物理像素渲染，1080p 下文字不糊。"""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)   # PER_MONITOR_AWARE
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def app_command():
    """返回写进注册表的启动命令（打包后指向 exe 本身）。"""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    exe = pyw if os.path.exists(pyw) else sys.executable
    return f'"{exe}" "{os.path.join(BASE_DIR, "main.py")}"'


def write_autostart(enable: bool) -> bool:
    """写 / 删 HKCU Run 项，返回是否成功。"""
    import winreg
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                         r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                         winreg.KEY_SET_VALUE)
    try:
        if enable:
            winreg.SetValueEx(key, "DragonPet", 0, winreg.REG_SZ, app_command())
        else:
            try:
                winreg.DeleteValue(key, "DragonPet")
            except FileNotFoundError:
                pass
    finally:
        winreg.CloseKey(key)
    return True


def load_config():
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    else:
        save_config(cfg)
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

        self.root = tk.Tk()
        self.root.withdraw()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()

        # ---- 尺寸：默认高度 1080，屏幕装不下时等比缩 ----
        target_h = int(self.cfg.get("height", 1080))
        scale = min(target_h / 941.0, (sw - 80) / 1672.0, (sh - 90) / 941.0)
        scale = max(0.25, min(scale, 1.6))
        self.scene = Scene(SCENE_PATH, scale=scale)
        self.chat = ChatEngine(self.cfg)

        self.root.title("龙娘桌宠")
        self.root.overrideredirect(True)
        if self.cfg.get("topmost", True):
            self.root.attributes("-topmost", True)
        x = max(0, sw - self.scene.w - 24)
        y = max(0, sh - self.scene.h - 60)
        self.root.geometry(f"{self.scene.w}x{self.scene.h}+{x}+{y}")

        self.canvas = tk.Canvas(self.root, width=self.scene.w, height=self.scene.h,
                                highlightthickness=0, bd=0, bg="#000000")
        self.canvas.pack(fill="both", expand=True)
        self.tkimg = ImageTk.PhotoImage(self.scene.compose(self.state))
        self.canvas.create_image(0, 0, image=self.tkimg, anchor="nw")
        self.root.deiconify()

        self._drag = None
        self._bubble_job = None
        self._fade_job = None
        self._build_menu()
        self._bind()
        self._start_keys()
        self._start_tray()
        self._show_bubble("龙娘已上线～双击我聊天，右键看菜单。", 5200)

    # ------------------------------------------------------------ 菜单
    def _build_menu(self):
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="和我聊天…", command=self.ask_chat)
        self.menu.add_command(label="切换聊天模式", command=self.toggle_mode)
        self.mon_var = tk.BooleanVar(value=self.state.monitor)
        self.menu.add_checkbutton(label="键盘监听", command=self.toggle_monitor,
                                  variable=self.mon_var)
        self.auto_var = tk.BooleanVar(value=bool(self.cfg.get("autostart")))
        self.menu.add_checkbutton(label="开机自动启动", command=self.toggle_autostart,
                                  variable=self.auto_var)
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
    def refresh(self, box=None):
        self.tkimg.paste(self.scene.compose(self.state))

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
        self.refresh()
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
        self.refresh()
        self._fade_job = self.root.after(45, self._fade_tick) if alive else None

    # ------------------------------------------------------------ 交互
    def _panel_hit(self, x, y):
        px0, py0, px1, py1 = self.scene.panel_box
        if not (px0 <= x <= px1 and py0 <= y <= py1):
            return None
        k = self.scene.scale
        ly = y - py0
        if 96 * k <= ly <= 140 * k:
            return "mode"
        if 150 * k <= ly <= 200 * k and x - px0 > (px1 - px0) * 0.55:
            return "monitor"
        return None

    def on_press(self, e):
        hit = self._panel_hit(e.x, e.y)
        if hit == "mode":
            self.toggle_mode()
            return
        if hit == "monitor":
            self.toggle_monitor()
            return
        self._drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())

    def on_drag(self, e):
        if self._drag:
            self.root.geometry(f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")

    def on_release(self, e):
        self._drag = None

    # ------------------------------------------------------------ 面板
    def toggle_mode(self):
        self.state.mode = "deepseek" if self.state.mode == "local" else "local"
        self.cfg["mode"] = self.state.mode
        save_config(self.cfg)
        self.refresh()
        tip = "DeepSeek 在线模式" if self.state.mode == "deepseek" else "本地离线模式"
        self._show_bubble("聊天模式切成：" + tip, 2200)

    def toggle_monitor(self):
        self.state.monitor = not self.state.monitor
        self.cfg["monitor"] = self.state.monitor
        save_config(self.cfg)
        self.mon_var.set(self.state.monitor)
        self.state.keys.clear()
        self.refresh()
        self._show_bubble("键盘监听已" + ("开启" if self.state.monitor else "关闭"), 1800)

    # ------------------------------------------------------------ 气泡
    def _show_bubble(self, text, ms=4000):
        self.state.bubble = text
        self.state.bubble_alpha = 1.0
        self.refresh()
        if self._bubble_job:
            self.root.after_cancel(self._bubble_job)
        self._bubble_job = self.root.after(ms, self._hide_bubble)

    def _hide_bubble(self):
        self.state.bubble_alpha -= 0.22
        if self.state.bubble_alpha <= 0:
            self.state.bubble_alpha = 0.0
            self.state.bubble = ""
            self.refresh()
            return
        self.refresh()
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
            write_autostart(enable)
            self.cfg["autostart"] = enable
            save_config(self.cfg)
            self.auto_var.set(enable)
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
    if "--autostart" in sys.argv:
        i = sys.argv.index("--autostart")
        val = True
        if i + 1 < len(sys.argv):
            val = sys.argv[i + 1].lower() in ("1", "on", "true", "yes")
        try:
            write_autostart(val)
            cfg = load_config()
            cfg["autostart"] = val
            save_config(cfg)
            print("autostart", "on" if val else "off", "->", app_command())
        except Exception as e:
            print("failed:", e)
        return
    enable_dpi_awareness()
    if not os.path.exists(SCENE_PATH):
        print("缺少素材：", SCENE_PATH)
        return
    DragonPet().run()


if __name__ == "__main__":
    main()
