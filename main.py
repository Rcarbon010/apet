# -*- coding: utf-8 -*-
"""龙娘桌宠 —— 透明背景桌宠（Win32 分层窗口 + Pillow 合成）。

DragonPet.exe              直接启动
DragonPet.exe --autostart on/off   写/删开机启动项
"""
from __future__ import annotations

import ctypes
import json
import os
import sys
import threading
import time

from pet.chat import ChatEngine
from pet.scene import (CANVAS_H, CANVAS_W, CHAR_H, KeyPoller, PetScene, UIState)
from pet.tray import TrayIcon
from pet.win32win import (IDM_AUTOSTART, IDM_CHAT, IDM_HIDE, IDM_MODE, IDM_MONITOR,
                          IDM_QUIT, LayeredWindow)


def _base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def _res_dir():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", _base_dir())
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = _base_dir()
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
ASSETS = os.path.join(_res_dir(), "assets")

DEFAULT_CONFIG = {
    "mode": "local",
    "monitor": True,
    "autostart": False,
    "hotkey_hide": "f8",
    "char_height_ratio": 0.45,      # 角色高度占屏幕高度的比例（"半个人大"）
    "deepseek": {"api_key": "", "model": "deepseek-chat",
                 "base_url": "https://api.deepseek.com"},
}

KEY_QUOTES = ["嗯？是按下了 {k} 呢～", "这个键，我记住啦：{k}", "{k} 吗？手感不错嘛。"]


def dbg(msg):
    if not os.environ.get("DRAGONPET_DEBUG"):
        return
    try:
        with open(os.path.join(BASE_DIR, "debug.log"), "a", encoding="utf-8") as f:
            f.write("%.3f %s\n" % (time.time(), msg))
    except Exception:
        pass


def enable_dpi_awareness():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def app_command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    exe = pyw if os.path.exists(pyw) else sys.executable
    return f'"{exe}" "{os.path.join(BASE_DIR, "main.py")}"'


def write_autostart(enable: bool):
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
        self.chat = ChatEngine(self.cfg)

        sw = ctypes.windll.user32.GetSystemMetrics(0)
        sh = ctypes.windll.user32.GetSystemMetrics(1)

        ratio = float(self.cfg.get("char_height_ratio", 0.45))
        scale = min((sh * ratio) / CHAR_H, (sw * 0.42) / CANVAS_W, 1.6)
        scale = max(0.25, scale)

        self.scene = PetScene(os.path.join(ASSETS, "character.png"),
                              os.path.join(ASSETS, "keyboard.png"), scale=scale)
        self.win = LayeredWindow(self.scene.w, self.scene.h, "龙娘桌宠")
        x = max(0, sw - self.scene.w - int(36 * scale))
        y = max(0, sh - self.scene.h - int(72 * scale))
        self.win.create(x, y)
        dbg("screen=%dx%d scale=%.3f canvas=%dx%d pos=%d,%d" % (sw, sh, scale, self.scene.w, self.scene.h, x, y))

        self.win.on_click = self.on_click
        self.win.on_move = self.on_move
        self.win.on_double = lambda x, y: self.ask_chat()
        self.win.on_menu = self.on_menu
        self.win.menu_state = self.menu_state
        self.win.debug = dbg
        self.win.on_timer = self.on_timer

        self.dirty = True
        self._fade_until = 0.0
        self._bubble_until = 0.0
        self._hover = ""
        self._last_frame = 0.0

        self.poller = KeyPoller(self.on_key_down, lambda n: None).start()
        self._start_tray()
        self.show_bubble("龙娘上线啦～双击我聊天。", 4500)

    # ---------------- 渲染 ----------------
    def repaint(self):
        img = self.scene.compose(self.state)
        self.win.set_image(img)
        self.dirty = False

    def on_timer(self):
        now = time.time()
        changed = False
        # 按键亮度衰减
        if self.state.keys:
            for name in list(self.state.keys):
                v = self.state.keys[name] * 0.86
                if v < 0.03:
                    self.state.keys.pop(name, None)
                else:
                    self.state.keys[name] = v
                changed = True
        # 气泡淡出
        if self.state.bubble and now > self._bubble_until:
            self.state.bubble_alpha -= 0.07
            if self.state.bubble_alpha <= 0:
                self.state.bubble_alpha = 0.0
                self.state.bubble = ""
            changed = True
        if changed or self.dirty:
            self.repaint()

    # ---------------- 交互 ----------------
    def on_move(self, x, y, dragging):
        if dragging:
            return
        hover = self.scene.hit_button(x, y)
        if hover != self._hover:
            self._hover = hover
            self.state.hover_btn = hover
            self.dirty = True

    def on_click(self, x, y):
        btn = self.scene.hit_button(x, y)
        dbg("click %s,%s -> %r" % (x, y, btn))
        if btn == "min":
            self.hide()
            return
        if btn == "close":
            self.quit()
            return
        if btn == "gear":
            self.open_menu()
            return
        self.show_bubble("双击我说话呀～", 1500)

    def open_menu(self):
        self.win.show_menu_at_cursor(self.menu_state())

    def menu_state(self):
        return {"mode": self.state.mode, "monitor": self.state.monitor,
                "autostart": bool(self.cfg.get("autostart"))}

    def on_menu(self, cmd):
        if cmd == IDM_CHAT:
            self.ask_chat()
        elif cmd == IDM_MODE:
            self.toggle_mode()
        elif cmd == IDM_MONITOR:
            self.toggle_monitor()
        elif cmd == IDM_AUTOSTART:
            self.toggle_autostart()
        elif cmd == IDM_HIDE:
            self.hide()
        elif cmd == IDM_QUIT:
            self.quit()

    def toggle_mode(self):
        self.state.mode = "deepseek" if self.state.mode == "local" else "local"
        self.cfg["mode"] = self.state.mode
        save_config(self.cfg)
        self.dirty = True
        self.show_bubble("聊天模式：" + ("DeepSeek 在线" if self.state.mode == "deepseek"
                                        else "本地离线"), 2000)

    def toggle_monitor(self):
        self.state.monitor = not self.state.monitor
        self.cfg["monitor"] = self.state.monitor
        save_config(self.cfg)
        self.state.keys.clear()
        self.dirty = True
        self.show_bubble("键盘监听已" + ("开启" if self.state.monitor else "关闭"), 1800)

    def toggle_autostart(self):
        enable = not bool(self.cfg.get("autostart"))
        try:
            write_autostart(enable)
            self.cfg["autostart"] = enable
            save_config(self.cfg)
            self.show_bubble("开机自启已" + ("打开" if enable else "关闭"), 2000)
        except Exception as e:
            self.show_bubble("设置失败：" + str(e)[:20], 3000)

    def hide(self):
        self.win.hide()

    def show(self):
        self.win.show()

    def toggle_visible(self):
        if self.win.is_visible():
            self.hide()
        else:
            self.show()

    # ---------------- 按键 ----------------
    def on_key_down(self, name):
        if name == self.cfg.get("hotkey_hide", "f8"):
            self.toggle_visible()
            return
        if not self.state.monitor:
            return
        self.state.keys[name] = 1.0
        self.dirty = True
        if (len(name) == 1 or name in ("space", "enter", "esc", "tab", "backspace")) \
                and self.state.bubble_alpha <= 0.05:
            self.show_bubble(KEY_QUOTES[0].format(k=name.upper()), 1600)

    # ---------------- 气泡 ----------------
    def show_bubble(self, text, ms=4000):
        self.state.bubble = text
        self.state.bubble_alpha = 1.0
        self._bubble_until = time.time() + ms / 1000.0
        self.dirty = True

    # ---------------- 聊天 ----------------
    def ask_chat(self):
        try:
            import tkinter as tk
            from tkinter import simpledialog
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            text = simpledialog.askstring("和龙娘说句话", "想对我说什么？", parent=root)
            root.destroy()
        except Exception:
            return
        if not text:
            return
        self.show_bubble("…", 800)
        threading.Thread(target=self._chat_worker, args=(text,), daemon=True).start()

    def _chat_worker(self, text):
        answer = self.chat.reply(text)
        self.show_bubble(answer, 6000)

    # ---------------- 托盘 ----------------
    def _start_tray(self):
        try:
            self.tray = TrayIcon("龙娘桌宠",
                                 on_show=self.toggle_visible,
                                 on_autostart=self.toggle_autostart,
                                 on_quit=self.quit).start()
        except Exception:
            self.tray = None

    def quit(self):
        dbg("quit called")
        try:
            self.poller.stop()
        except Exception:
            pass
        try:
            if self.tray:
                self.tray.quit()
        except Exception:
            pass
        self.win.destroy()

    def run(self):
        self.repaint()
        self.win.show()
        self.win.run()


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
            print("autostart", "on" if val else "off")
        except Exception as e:
            print("failed:", e)
        return
    enable_dpi_awareness()
    DragonPet().run()


if __name__ == "__main__":
    main()
