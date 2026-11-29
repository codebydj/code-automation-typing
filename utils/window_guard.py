"""
DeskPilot - Active Foreground Window Guard
Detects the currently focused desktop application (via Win32 API on Windows)
to support automatic pausing whenever focus leaves VS Code or Notepad.
"""

import os
import sys
from pathlib import Path
from typing import Tuple

# Executables allowed to receive automated keystrokes when Auto-Pause Guard is ON
ALLOWED_EXECUTABLES = frozenset({
    "code.exe",
    "code - insiders.exe",
    "codium.exe",
    "notepad.exe",
    "notepad++.exe",
})

ALLOWED_TITLE_HINTS = (
    "visual studio code",
    "vs code",
    " - notepad",
    "notepad",
)


def get_active_window_info() -> Tuple[int, str, str]:
    """
    Return `(pid, exe_basename, window_title)` of the current OS foreground window.
    Safe cross-platform fallback returns `(0, "", "")`.
    """
    if sys.platform != "win32":
        return 0, "", ""

    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32

        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return 0, "", ""

        # Read window title
        title_len = user32.GetWindowTextLengthW(hwnd)
        title = ""
        if title_len > 0:
            buf = ctypes.create_unicode_buffer(title_len + 1)
            user32.GetWindowTextW(hwnd, buf, title_len + 1)
            title = buf.value or ""

        # Resolve owning process ID & executable basename
        pid_val = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid_val))
        pid = int(pid_val.value)

        exe_name = ""
        if pid > 0:
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            h_proc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if h_proc:
                try:
                    size = wintypes.DWORD(512)
                    path_buf = ctypes.create_unicode_buffer(512)
                    if kernel32.QueryFullProcessImageNameW(h_proc, 0, path_buf, ctypes.byref(size)):
                        exe_name = Path(path_buf.value).name
                finally:
                    kernel32.CloseHandle(h_proc)

        return pid, exe_name, title
    except Exception:
        return 0, "", ""


def is_allowed_typing_window() -> Tuple[bool, str]:
    """
    Check whether the active foreground window is VS Code or Notepad.
    Returns `(is_allowed, human_readable_app_label)`.
    """
    pid, exe_name, title = get_active_window_info()
    if pid == 0 and not exe_name and not title:
        # Unable to read foreground window; fail safe without false trigger
        return True, "Unknown"

    exe_lower = (exe_name or "").strip().lower()
    title_lower = (title or "").strip().lower()

    if exe_lower in ALLOWED_EXECUTABLES:
        pretty = "VS Code" if "code" in exe_lower or "codium" in exe_lower else "Notepad"
        return True, pretty

    # Fallback title match if OpenProcess was restricted
    if any(hint in title_lower for hint in ALLOWED_TITLE_HINTS):
        if "search" not in title_lower and "whatsapp" not in title_lower:
            return True, title.strip() or exe_name or "Allowed Editor"

    # Build clean label for status notification (e.g., WhatsApp, Windows Search, Edge)
    if "searchhost" in exe_lower or "searchapp" in exe_lower:
        label = "Windows Search"
    elif "startmenu" in exe_lower or "shellexperiencehost" in exe_lower:
        label = "Start Menu"
    elif pid == os.getpid():
        label = "DeskPilot"
    elif title.strip():
        clean_title = title.strip()
        label = (clean_title[:28] + "...") if len(clean_title) > 31 else clean_title
    elif exe_name:
        label = exe_name[:-4] if exe_lower.endswith(".exe") else exe_name
    else:
        label = "Other Application"

    return False, label
