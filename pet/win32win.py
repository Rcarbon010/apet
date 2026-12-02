# -*- coding: utf-8 -*-
"""分层窗口（逐像素透明）+ 右键菜单，纯 ctypes Win32，不依赖 Tk/pywin32。

用法：
    win = LayeredWindow(width, height)
    win.on_click = lambda x, y: ...
    win.on_move = lambda x, y, dragging: ...
    win.on_menu = lambda cmd: ...
    win.set_image(pil_rgba)
    win.show()
    win.run()          # 阻塞式消息循环
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32

WS_POPUP = 0x80000000
WS_EX_LAYERED = 0x00080000
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
DIB_RGB_COLORS = 0
BI_RGB = 0
SRCCOPY = 0x00CC0020

WM_DESTROY = 0x0002
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205
WM_TIMER = 0x0113
WM_LBUTTONDBLCLK = 0x0203
WM_COMMAND = 0x0111
WM_NCHITTEST = 0x0084
HTTRANSPARENT = -1

MF_STRING = 0x0000
MF_SEPARATOR = 0x0800
MF_CHECKED = 0x0008
TPM_RETURNCMD = 0x0100
TPM_RIGHTBUTTON = 0x0002

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT,
                             wintypes.WPARAM, wintypes.LPARAM)


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT), ("style", wintypes.UINT), ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR),
        ("hIconSm", wintypes.HICON),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]


user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT,
                                  wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.CreateWindowExW.restype = wintypes.HWND
user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR,
                                   wintypes.DWORD, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, wintypes.HWND,
                                   wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND,
                               wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = ctypes.c_int
user32.GetDC.restype = wintypes.HDC
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.SetWindowPos.restype = wintypes.BOOL
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT,
                            ctypes.c_void_p]
user32.SetTimer.restype = ctypes.c_size_t
user32.UpdateLayeredWindow.argtypes = [
    wintypes.HWND, wintypes.HDC, ctypes.POINTER(wintypes.POINT),
    ctypes.POINTER(wintypes.SIZE), wintypes.HDC, ctypes.POINTER(wintypes.POINT),
    wintypes.COLORREF, ctypes.POINTER(BLENDFUNCTION), wintypes.DWORD]
user32.UpdateLayeredWindow.restype = wintypes.BOOL
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateDIBSection.restype = wintypes.HBITMAP
gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.POINTER(BITMAPINFOHEADER),
                                   wintypes.UINT, ctypes.POINTER(ctypes.c_void_p),
                                   wintypes.HANDLE, wintypes.DWORD]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]

IDM_CHAT, IDM_MODE, IDM_MONITOR, IDM_AUTOSTART, IDM_HIDE, IDM_QUIT = range(2001, 2007)


class LayeredWindow:
    def __init__(self, width, height, title="DragonPet"):
        self.w, self.h = int(width), int(height)
        self.title = title
        self.hwnd = None
        self.hdc_screen = None
        self.mem_dc = None
        self.dib = None
        self.bits = None
        self._old_bitmap = None
        self._alpha = None
        self._wndproc = WNDPROC(self._proc)
        self._cls = "DragonPetLayered"
        self.on_click = None       # (x, y)
        self.on_move = None        # (x, y, dragging)
        self.on_double = None
        self.on_menu = None        # (cmd_id) -> None
        self.on_timer = None       # () -> None
        self.menu_state = None     # () -> dict（勾选状态）
        self.debug = None          # 调试日志回调
        self._drag = None
        self.dragging = False
        self._moved = 0
        self._down_pos = None

    # ---------------- 创建 ----------------
    def create(self, x=0, y=0):
        hinst = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.style = 0
        wc.lpfnWndProc = self._wndproc
        wc.hInstance = hinst
        wc.hCursor = user32.LoadCursorW(None, ctypes.c_void_p(32512))
        wc.lpszClassName = self._cls
        user32.RegisterClassExW(ctypes.byref(wc))

        ex = WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        self.hwnd = user32.CreateWindowExW(ex, self._cls, self.title, WS_POPUP,
                                           x, y, self.w, self.h, None, None, hinst, None)
        self.hdc_screen = user32.GetDC(None)
        self.mem_dc = gdi32.CreateCompatibleDC(self.hdc_screen)
        self._make_dib()
        user32.SetTimer(self.hwnd, 1, 20, None)
        return self

    def _make_dib(self):
        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth = self.w
        bmi.biHeight = -self.h          # 负数 = 自上而下
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = BI_RGB
        bits = ctypes.c_void_p()
        self.dib = gdi32.CreateDIBSection(self.hdc_screen, ctypes.byref(bmi),
                                          DIB_RGB_COLORS, ctypes.byref(bits), None, 0)
        self.bits = bits
        self._old_bitmap = gdi32.SelectObject(self.mem_dc, self.dib)

    # ---------------- 绘制 ----------------
    def set_image(self, img):
        """img: PIL RGBA，尺寸必须等于窗口。"""
        if img.size != (self.w, self.h):
            img = img.resize((self.w, self.h))
        from PIL import Image, ImageChops
        # UpdateLayeredWindow 要求「预乘 alpha」：RGB 必须先乘上 alpha
        r, g, b, a = img.split()
        a3 = Image.merge("RGB", (a, a, a))
        rgb = ImageChops.multiply(Image.merge("RGB", (r, g, b)), a3)
        r2, g2, b2 = rgb.split()
        bgra = Image.merge("RGBA", (b2, g2, r2, a)).tobytes()
        ctypes.memmove(self.bits, bgra, len(bgra))
        self._alpha = a.tobytes()

        pt_src = wintypes.POINT(0, 0)
        size = wintypes.SIZE(self.w, self.h)
        pt_dst = wintypes.POINT(self.x, self.y)
        blend = BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
        user32.UpdateLayeredWindow(self.hwnd, self.hdc_screen, ctypes.byref(pt_dst),
                                   ctypes.byref(size), self.mem_dc, ctypes.byref(pt_src),
                                   0, ctypes.byref(blend), ULW_ALPHA)

    @property
    def x(self):
        r = wintypes.RECT()
        user32.GetWindowRect(self.hwnd, ctypes.byref(r))
        return r.left

    @property
    def y(self):
        r = wintypes.RECT()
        user32.GetWindowRect(self.hwnd, ctypes.byref(r))
        return r.top

    def move(self, x, y):
        # SWP_NOSIZE | SWP_NOZORDER
        user32.SetWindowPos(self.hwnd, None, int(x), int(y), 0, 0, 0x0001 | 0x0004)

    def show(self):
        user32.ShowWindow(self.hwnd, 5)      # SW_SHOW
        # SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
        user32.SetWindowPos(self.hwnd, None, 0, 0, 0, 0, 0x0002 | 0x0001 | 0x0010)

    def hide(self):
        user32.ShowWindow(self.hwnd, 0)      # SW_HIDE

    def is_visible(self):
        return bool(user32.IsWindowVisible(self.hwnd))

    def destroy(self):
        try:
            user32.KillTimer(self.hwnd, 1)
            user32.PostMessageW(self.hwnd, 0x0010, 0, 0)   # WM_CLOSE
        except Exception:
            pass

    # ---------------- 消息 ----------------
    def _proc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_TIMER:
                if self.on_timer:
                    self.on_timer()
                return 0
            if msg == WM_LBUTTONDOWN:
                pt = wintypes.POINT()
                user32.GetCursorPos(ctypes.byref(pt))     # 用屏幕坐标，避免窗口移动后坐标回授抖动
                r = wintypes.RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(r))
                self._drag = (pt.x, pt.y, r.left, r.top)
                self.dragging = True
                self._moved = 0
                return 0
            if msg == WM_MOUSEMOVE:
                x, y = lparam & 0xFFFF, (lparam >> 16) & 0xFFFF
                if self._drag:
                    pt = wintypes.POINT()
                    user32.GetCursorPos(ctypes.byref(pt))
                    dx = pt.x - self._drag[0]
                    dy = pt.y - self._drag[1]
                    self._moved = max(self._moved, abs(dx) + abs(dy))
                    self.move(self._drag[2] + dx, self._drag[3] + dy)
                elif self.on_move:
                    self.on_move(x, y, False)
                return 0
            if msg == WM_LBUTTONUP:
                x, y = lparam & 0xFFFF, (lparam >> 16) & 0xFFFF
                was_drag = self._moved > 4
                self._drag = None
                self.dragging = False
                if not was_drag and self.on_click:
                    self.on_click(x, y)
                return 0
            if msg == WM_LBUTTONDBLCLK:
                if self.on_double:
                    self.on_double(lparam & 0xFFFF, (lparam >> 16) & 0xFFFF)
                return 0
            if msg == WM_RBUTTONUP:
                state = self.menu_state() if self.menu_state else {}
                self.show_menu(lparam & 0xFFFF, (lparam >> 16) & 0xFFFF, state)
                return 0
            if msg == WM_COMMAND:
                cmd = wparam & 0xFFFF
                if self.on_menu:
                    self.on_menu(cmd)
                return 0
            if msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
        except Exception:
            pass
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    # ---------------- 菜单 ----------------
    def show_menu(self, cx=0, cy=0, state=None):
        state = state or {}
        hmenu = user32.CreatePopupMenu()
        items = [
            (IDM_CHAT, "和我聊天…", None),
            (0, "", None),
            (IDM_MODE, "聊天模式：" + ("本地离线" if state.get("mode", "local") == "local"
                                    else "DeepSeek 在线"), None),
            (IDM_MONITOR, "键盘监听", bool(state.get("monitor", True))),
            (IDM_AUTOSTART, "开机自动启动", bool(state.get("autostart", False))),
            (0, "", None),
            (IDM_HIDE, "隐藏（F8 唤回）", None),
            (IDM_QUIT, "退出", None),
        ]
        for cid, text, checked in items:
            if not text:
                user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
            elif checked is None:
                user32.AppendMenuW(hmenu, MF_STRING, cid, text)
            else:
                flags = MF_STRING | (MF_CHECKED if checked else 0)
                user32.AppendMenuW(hmenu, flags, cid, text)

        pt = wintypes.POINT(cx, cy)
        user32.ClientToScreen(self.hwnd, ctypes.byref(pt))
        user32.SetForegroundWindow(self.hwnd)
        cmd = user32.TrackPopupMenu(hmenu, TPM_RETURNCMD | TPM_RIGHTBUTTON,
                                    pt.x, pt.y, 0, self.hwnd, None)
        user32.PostMessageW(self.hwnd, 0, 0, 0)
        user32.DestroyMenu(hmenu)
        if cmd and self.on_menu:
            self.on_menu(cmd)

    def show_menu_at_cursor(self, state=None):
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        r = wintypes.RECT()
        user32.GetWindowRect(self.hwnd, ctypes.byref(r))
        self.show_menu(pt.x - r.left, pt.y - r.top, state or {})

    # ---------------- 循环 ----------------
    def run(self):
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
