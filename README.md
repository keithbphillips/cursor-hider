# Cursor Hider

A lightweight Windows system tray app that hides the mouse cursor while you type and restores it the moment you move the mouse.

## The problem

When you click into a text field and start typing, Windows leaves the I-beam cursor sitting right in the middle of your text. It's distracting and unnecessary — you're not using the mouse, so it should get out of the way.

## What it does

- Cursor disappears the instant you press any key
- Cursor reappears the instant you move the mouse or click
- Works globally across all applications (browsers, editors, Office, etc.)
- Sits silently in the system tray — zero UI in your way

![Tray icon: green = active, gray = paused](https://raw.githubusercontent.com/keithbphillips/cursor-hider/master/docs/tray-preview.png)

## Installation

**Option A — Run from source**

```
pip install -r requirements.txt
python cursor_hider.py
```

**Option B — Build a standalone exe (no Python required)**

```
build.bat
```

The exe is placed in `dist\CursorHider.exe`. Double-click it and it appears in your system tray.

## Usage

Right-click the tray icon for options:

| Option | Description |
|---|---|
| Hide cursor while typing | Toggle the feature on/off |
| Start with Windows | Add/remove from Windows startup |
| Quit | Exit and restore cursor |

The tray icon is **green** when active and **gray with a slash** when paused.

## How it works

Windows' `ShowCursor()` API only affects the calling thread — useless for a background app. Instead, Cursor Hider uses:

- **`SetSystemCursor()`** — replaces the system cursor bitmaps globally with a transparent one, affecting all running applications immediately
- **`SystemParametersInfo(SPI_SETCURSORS)`** — reloads all cursors from the current Windows scheme to restore them

Global keyboard and mouse hooks ([pynput](https://github.com/moses-palmer/pynput)) detect typing and movement without requiring focus.

## Recovery

If the app is force-killed while the cursor is hidden, cursors stay blank. To restore:

1. Open **Mouse Settings** → **Additional mouse settings** → **Pointers** tab
2. Click **Use Default** → **OK**

Or run this in PowerShell:

```powershell
Add-Type -TypeDefinition 'using System.Runtime.InteropServices; public class W { [DllImport("user32")] public static extern bool SystemParametersInfo(uint a, uint b, IntPtr c, uint d); }'
[W]::SystemParametersInfo(0x0057, 0, [IntPtr]::Zero, 0)
```

## Requirements

- Windows 10 or 11
- Python 3.8+ (if running from source)

## License

MIT
