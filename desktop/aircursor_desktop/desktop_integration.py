"""Per-user Windows Startup shortcut and desktop-switching hotkey."""

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import shutil
import sys
import tempfile

HOTKEY_MESSAGE = 0x0312
HOTKEY_ID = 0x41C
STARTUP_LINK = "Start AirCursor at sign-in.lnk"


def set_hotkey(handle, enabled):
    user = ctypes.windll.user32
    if enabled:
        modifiers = 0x4007  # No repeat, Control, Alt, Shift
        return bool(user.RegisterHotKey(wintypes.HWND(handle), HOTKEY_ID, modifiers, ord("A")))
    return bool(user.UnregisterHotKey(wintypes.HWND(handle), HOTKEY_ID))


class StartupShortcut:
    """Use the installer-created shortcut so it always targets the packaged launcher."""

    def __init__(self):
        self.template = Path(sys.executable).parent.parent / STARTUP_LINK

    def path(self):
        folder = ctypes.create_unicode_buffer(260)
        startup_folder = 0x0007
        if ctypes.windll.shell32.SHGetFolderPathW(None, startup_folder, None, 0, folder) != 0:
            raise OSError("Windows could not find your Startup folder.")
        return Path(folder.value) / STARTUP_LINK

    def enabled(self):
        return self.path().is_file()

    def set_enabled(self, enabled):
        dest = self.path()
        if not enabled:
            dest.unlink(missing_ok=True)
            return
        dest.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=dest.parent, suffix=".tmp")
        os.close(fd)
        try:
            shutil.copyfile(self.template, temporary)
            os.replace(temporary, dest)
        finally:
            Path(temporary).unlink(missing_ok=True)
