"""Exercise the Windows taskbar registration and the bottom edge of the workspace."""

import ctypes
import json
from ctypes import wintypes
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aircursor_desktop import desktop_integration, session
from aircursor_desktop.settings import Settings
from aircursor_desktop.ui import Desktop


def wait_for(check):
    for _ in range(100):
        if check():
            return
        QTest.qWait(25)
    assert check()


def main():
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication([])
    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        os.environ["AIRCURSOR_HOME"] = folder
        settings = Settings()
        settings.set(low_memory=True, restore=False, auto_switch=False, start_fullscreen=False)
        window = Desktop(settings)
        assert window.install_workspace_hotkey()
        window.start(at_sign_in=True)
        assert window.isFullScreen()
        window.activateWindow()

        user = ctypes.windll.user32
        user.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        user.GetAncestor.restype = wintypes.HWND
        user.WindowFromPoint.argtypes = [wintypes.POINT]
        user.WindowFromPoint.restype = wintypes.HWND
        hwnd = int(window.winId())
        bounds = wintypes.RECT()
        assert user.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(bounds))
        point = wintypes.POINT((bounds.left + bounds.right) // 2, bounds.bottom - 2)

        def bottom_window():
            return user.GetAncestor(user.WindowFromPoint(point), 2)

        try:
            wait_for(lambda: hwnd in window.taskbar.windows)
            wait_for(lambda: bottom_window() == hwnd)
            window.open("Settings")
            panel = window.panels["Settings"]
            handle = int(panel.winId())
            wait_for(lambda: app.activeWindow() is panel and handle in window.taskbar.windows)
            wait_for(lambda: bottom_window() in (hwnd, handle))
            browser = window.open("Air Browser")
            browser.add()
            files = window.panels["Air Browser"]
            position = files.geometry()
            probe = QWidget()
            probe.show()
            try:
                assert not desktop_integration.set_hotkey(int(probe.winId()), True)
            finally:
                probe.close()
            window.activateWindow()
            wait_for(lambda: app.applicationState() == Qt.ApplicationState.ApplicationActive)
            start = perf_counter()
            window.shell.action("switch-windows")
            wait_for(lambda: user.IsIconic(wintypes.HWND(hwnd)) and not window.taskbar.windows
                     and not panel.isVisible() and not files.isVisible())
            to_windows = perf_counter() - start
            window.handle_session_message(session.SESSION_CHANGE, 7)
            window.handle_session_message(session.POWER_CHANGE, session.POWER_SUSPEND)
            window.toggle_workspace()
            assert window.locked and window.isMinimized()
            window.handle_session_message(session.POWER_CHANGE, 7)
            assert window.locked and window.isMinimized()
            window.handle_session_message(session.SESSION_CHANGE, 8)
            assert not window.locked and window.isMinimized()

            # Deliver the actual global key combination to Windows while AirCursor is minimized.
            start = perf_counter()
            for key in (0x11, 0x12, 0x10, ord("A")):
                user.keybd_event(key, 0, 0, 0)
            for key in (ord("A"), 0x10, 0x12, 0x11):
                user.keybd_event(key, 0, 2, 0)
            wait_for(lambda: not window.isMinimized() and panel.isVisible() and files.isVisible()
                     and hwnd in window.taskbar.windows)
            to_aircursor = perf_counter() - start
            assert window.isFullScreen() and browser.tabs.count() == 2 and files.geometry() == position
            window.switch_to_windows()
            wait_for(window.isMinimized)
            user.ShowWindow(wintypes.HWND(hwnd), 9)  # SW_RESTORE, also used for taskbar restore.
            wait_for(lambda: not window.isMinimized() and panel.isVisible() and files.isVisible())
            assert window.isFullScreen() and browser.tabs.count() == 2
            assert to_windows < 2 and to_aircursor < 2
            print(json.dumps({
                "switch_to_windows_ms": round(to_windows * 1000),
                "switch_to_aircursor_ms": round(to_aircursor * 1000),
            }), flush=True)
            window.exit_desktop()
            wait_for(lambda: not window.taskbar.windows)
            assert not window.isFullScreen()
            print("Full-screen bottom edge verified with workspace and Settings focused. Windowed exit cleared registrations.")
        finally:
            window.close()
            app.processEvents()


if __name__ == "__main__":
    main()
