"""
Cursor Hider — system tray app that hides the mouse cursor while you type
and restores it the moment the mouse moves or clicks.
"""

import atexit
import ctypes
import ctypes.wintypes
import os
import sys
import threading
import winreg

import pystray
from PIL import Image, ImageDraw
from pynput import keyboard
from pynput import mouse as pynput_mouse

APP_NAME = "CursorHider"
user32   = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

ERROR_ALREADY_EXISTS = 183
SPI_SETCURSORS = 0x0057
SM_CXCURSOR    = 13
SM_CYCURSOR    = 14

# All standard system cursor IDs
CURSOR_IDS = [
    32512,  # OCR_NORMAL       – arrow
    32513,  # OCR_IBEAM        – text I-beam  ← the main offender
    32514,  # OCR_WAIT         – hourglass
    32515,  # OCR_CROSS        – crosshair
    32516,  # OCR_UP           – up arrow
    32642,  # OCR_SIZENWSE
    32643,  # OCR_SIZENESW
    32644,  # OCR_SIZEWE
    32645,  # OCR_SIZENS
    32646,  # OCR_SIZEALL
    32648,  # OCR_NO
    32649,  # OCR_HAND
    32650,  # OCR_APPSTARTING
]

# Fix ctypes return types once at import time
user32.CreateCursor.restype = ctypes.wintypes.HANDLE
user32.CopyIcon.restype     = ctypes.wintypes.HANDLE


def ensure_single_instance():
    mutex = kernel32.CreateMutexW(None, True, APP_NAME + "_mutex")
    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        user32.MessageBoxW(
            0,
            "Cursor Hider is already running.\nCheck the system tray.",
            APP_NAME,
            0x40,
        )
        sys.exit(0)
    return mutex  # keep alive – GC would release it


class CursorHider:
    def __init__(self):
        self.enabled        = True
        self._visible       = True
        self._lock          = threading.Lock()
        self._blank         = self._make_blank_cursor()
        self._icon          = None
        self._kb_listener   = None
        self._mouse_listener = None

        # Restore cursors if the process exits unexpectedly
        atexit.register(self._restore)

    # ── blank cursor ──────────────────────────────────────────────────────────

    def _make_blank_cursor(self):
        """Create a fully transparent 1×1 cursor used as the invisible stand-in."""
        w = user32.GetSystemMetrics(SM_CXCURSOR)
        h = user32.GetSystemMetrics(SM_CYCURSOR)
        row_bytes = ((w + 15) // 16) * 2     # WORD-aligned row
        size      = row_bytes * h
        # AND=1 XOR=0 → transparent pixel (screen shows through)
        and_plane = (ctypes.c_byte * size)(*([0xFF] * size))
        xor_plane = (ctypes.c_byte * size)(*([0x00] * size))
        return user32.CreateCursor(None, 0, 0, w, h, and_plane, xor_plane)

    # ── cursor control ────────────────────────────────────────────────────────

    def _hide(self):
        """Replace every system cursor with the blank one (global, all apps)."""
        with self._lock:
            if self._visible and self.enabled and self._blank:
                for cid in CURSOR_IDS:
                    # SetSystemCursor destroys its argument, so pass a fresh copy
                    copy = user32.CopyIcon(self._blank)
                    if copy:
                        user32.SetSystemCursor(copy, cid)
                self._visible = False

    def _restore(self):
        """Reload all system cursors from the current cursor scheme."""
        with self._lock:
            if not self._visible:
                user32.SystemParametersInfoW(SPI_SETCURSORS, 0, None, 0)
                self._visible = True

    # ── global input hooks ────────────────────────────────────────────────────

    def _on_key_press(self, key):
        self._hide()

    def _on_mouse_move(self, x, y):
        self._restore()

    def _on_mouse_click(self, x, y, button, pressed):
        self._restore()

    # ── Windows autostart ─────────────────────────────────────────────────────

    def _exe_path(self) -> str:
        if getattr(sys, "frozen", False):
            return f'"{sys.executable}"'
        return f'"{sys.executable}" "{os.path.abspath(__file__)}"'

    def is_autostart(self) -> bool:
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_READ,
            ) as key:
                winreg.QueryValueEx(key, APP_NAME)
            return True
        except OSError:
            return False

    def set_autostart(self, enable: bool):
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0, winreg.KEY_SET_VALUE,
        ) as key:
            if enable:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, self._exe_path())
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass

    # ── tray icon ─────────────────────────────────────────────────────────────

    def _make_icon(self) -> Image.Image:
        size = 64
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d   = ImageDraw.Draw(img)

        bg = (34, 197, 94) if self.enabled else (107, 114, 128)
        d.ellipse([2, 2, 62, 62], fill=bg)

        # White arrow cursor silhouette
        arrow = [
            (16, 12), (16, 46), (24, 38),
            (30, 51), (36, 47), (30, 35), (44, 35),
        ]
        d.polygon(arrow, fill=(255, 255, 255))

        if not self.enabled:
            d.line([(10, 10), (54, 54)], fill=(220, 38, 38), width=5)

        return img

    def _refresh_icon(self):
        if self._icon:
            self._icon.icon  = self._make_icon()
            self._icon.title = "Cursor Hider — active" if self.enabled else "Cursor Hider — paused"
            self._icon.update_menu()

    # ── tray menu callbacks ───────────────────────────────────────────────────

    def _on_toggle(self, icon, item):
        self.enabled = not self.enabled
        if not self.enabled:
            self._restore()
        self._refresh_icon()

    def _on_toggle_autostart(self, icon, item):
        self.set_autostart(not self.is_autostart())
        icon.update_menu()

    def _on_quit(self, icon, item):
        self._restore()
        if self._kb_listener:
            self._kb_listener.stop()
        if self._mouse_listener:
            self._mouse_listener.stop()
        icon.stop()

    # ── entry point ───────────────────────────────────────────────────────────

    def run(self):
        self._kb_listener = keyboard.Listener(on_press=self._on_key_press)
        self._mouse_listener = pynput_mouse.Listener(
            on_move=self._on_mouse_move,
            on_click=self._on_mouse_click,
        )
        self._kb_listener.start()
        self._mouse_listener.start()

        self._icon = pystray.Icon(
            APP_NAME,
            self._make_icon(),
            "Cursor Hider — active",
            menu=pystray.Menu(
                pystray.MenuItem(
                    "Hide cursor while typing",
                    self._on_toggle,
                    checked=lambda _: self.enabled,
                    default=True,
                ),
                pystray.MenuItem(
                    "Start with Windows",
                    self._on_toggle_autostart,
                    checked=lambda _: self.is_autostart(),
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quit", self._on_quit),
            ),
        )
        self._icon.run()


if __name__ == "__main__":
    _mutex = ensure_single_instance()
    app = CursorHider()
    app.run()
