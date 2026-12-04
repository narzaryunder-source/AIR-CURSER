"""Opt-in visual Windows desktop integration with an independent fail-safe."""

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import sys
import time

from PySide6.QtCore import QObject, QProcess, QTimer, Qt
from PySide6.QtWidgets import QApplication, QBoxLayout, QLabel, QWidget

from .widgets import button


def taskbar_bands():
    """Return visible Explorer taskbar rectangles in native screen pixels."""
    user = ctypes.windll.user32
    user.FindWindowExW.argtypes = (wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR)
    user.FindWindowExW.restype = wintypes.HWND
    user.IsWindowVisible.argtypes = (wintypes.HWND,)
    user.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    user.MonitorFromRect.argtypes = (ctypes.POINTER(wintypes.RECT), wintypes.DWORD)
    user.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.c_void_p)
    user.MonitorFromRect.restype = wintypes.HMONITOR
    result = {}

    class Monitor(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("screen", wintypes.RECT),
                    ("work", wintypes.RECT), ("flags", wintypes.DWORD)]

    def collect(hwnd):
        if not user.IsWindowVisible(hwnd):
            return
        bounds = wintypes.RECT()
        if user.GetWindowRect(hwnd, ctypes.byref(bounds)):
            monitor = Monitor()
            monitor.size = ctypes.sizeof(monitor)
            handle = user.MonitorFromRect(ctypes.byref(bounds), 0)
            if handle and user.GetMonitorInfoW(handle, ctypes.byref(monitor)):
                screen = monitor.screen
                left, top = max(bounds.left, screen.left), max(bounds.top, screen.top)
                width = min(bounds.right, screen.right) - left
                height = min(bounds.bottom, screen.bottom) - top
                if min(width, height) >= 16:
                    result[hwnd] = (left, top, width, height, bool(monitor.flags & 1))

    for name in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
        hwnd = None
        while hwnd := user.FindWindowExW(None, hwnd, name, None):
            collect(hwnd)
    return result


class TaskbarBand(QWidget):
    def __init__(self, desktop, vertical):
        flags = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setObjectName("airTaskbarBand")
        self.setStyleSheet("QWidget#airTaskbarBand { background: #1c3345; }")
        direction = QBoxLayout.Direction.TopToBottom if vertical else QBoxLayout.Direction.LeftToRight
        layout = QBoxLayout(direction, self)
        layout.setContentsMargins(2, 0, 2, 0)
        layout.addWidget(button("Air", lambda: desktop.show_overlay("spotlight"), "AirCursor launcher"))
        layout.addStretch()
        layout.addWidget(button("↩" if vertical else "Return to Windows",
                                desktop.switch_to_windows, "Return to Windows"))

    def position(self, rectangle):
        user = ctypes.windll.user32
        user.SetWindowPos.argtypes = (
            wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT,
        )
        left, top, width, height, _ = rectangle
        if not self.isVisible():
            self.show()
        user.SetWindowPos(int(self.winId()), wintypes.HWND(-1), left, top, width, height, 0x0010 | 0x0040)


class DesktopMode(QObject):
    def __init__(self, desktop):
        super().__init__(desktop)
        self.desktop = desktop
        self.adapt_requested = False
        self.enabled = False
        self.requested = False
        self.reenter = False
        self.bands = {}
        self.positioned = {}
        self.last_ack = 0.0
        self.secondary = {}
        self.process = QProcess(self)
        self.process.started.connect(self.disarm_if_cancelled)
        self.process.readyReadStandardOutput.connect(self.read_messages)
        self.process.finished.connect(self.watchdog_stopped)
        self.process.errorOccurred.connect(self.watchdog_stopped)
        self.heartbeat = QTimer(self, interval=650)
        self.heartbeat.timeout.connect(self.pulse)
        self.surface_refresh = QTimer(self, interval=2000)
        self.surface_refresh.timeout.connect(self.sync_surfaces)
        self.timeout = QTimer(self, interval=3500, singleShot=True)
        self.timeout.timeout.connect(self.watchdog_stopped)

    def enable(self, *, adapt=False):
        self.adapt_requested |= adapt
        if self.enabled:
            self.desktop.showFullScreen()
            self.adapt_if_requested()
            return
        if self.requested:
            return
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.reenter = True
            return
        self.reenter = False
        packaged = Path(sys.executable).parent.parent / "AirCursor-Recovery.exe"
        executable = os.environ.get("AIRCURSOR_TEST_WATCHDOG") if not packaged.is_file() else None
        self.requested = True
        self.timeout.start()
        self.process.start(executable or str(packaged), [])

    def adapt_if_requested(self):
        if self.adapt_requested:
            self.adapt_requested = False
            self.desktop.start_adaptation()

    def disarm_if_cancelled(self):
        if not self.requested and not self.enabled:
            self.process.write(b"Q")

    def read_messages(self):
        for code in bytes(self.process.readAllStandardOutput()):
            if code == ord("R") and self.requested:
                if self.desktop.locked:
                    self.stop()
                    return
                self.timeout.stop()
                self.requested = False
                self.enabled = True
                self.desktop.showFullScreen()
                self.desktop.shell.changed.emit()
                self.last_ack = time.monotonic()
                self.heartbeat.start()
                self.surface_refresh.start()
                self.pulse()
                self.sync_surfaces()
                self.adapt_if_requested()
            elif code == ord("A"):
                self.last_ack = time.monotonic()
            elif code == ord("F"):
                self.watchdog_stopped()
            elif code == ord("E") and self.enabled:
                self.desktop.switch_to_windows(emergency=True)

    def stop(self):
        self.reenter = self.requested = self.enabled = self.adapt_requested = False
        self.desktop.end_adaptation()
        self.heartbeat.stop()
        self.surface_refresh.stop()
        self.timeout.stop()
        self.remove_surfaces()
        if self.process.state() == QProcess.ProcessState.Running:
            self.process.write(b"Q")
        self.desktop.shell.changed.emit()

    def watchdog_stopped(self, *_):
        if self.enabled:
            self.desktop.switch_to_windows(emergency=True)
            self.desktop.notify("Air macOS exited because Windows recovery became unavailable.")
        elif self.requested:
            self.stop()
            if self.process.state() == QProcess.ProcessState.Running:
                self.process.kill()
            self.desktop.notify("Air macOS could not start recovery. Check that Ctrl+Alt+Shift+Backspace is available.")
        elif self.reenter:
            QTimer.singleShot(0, self, self.enable)

    def remove_surfaces(self):
        for window in (*self.bands.values(), *self.secondary.values()):
            window.close()
            window.deleteLater()
        self.bands.clear()
        self.positioned.clear()
        self.secondary.clear()

    def resume(self):
        if self.enabled:
            self.last_ack = time.monotonic()
            self.pulse()
            self.sync_surfaces()

    def pause(self):
        self.adapt_requested = False
        self.desktop.end_adaptation()
        if self.enabled:
            self.process.write(b"P")
            self.remove_surfaces()

    def pulse(self):
        if not self.enabled:
            return
        if self.desktop.locked or self.desktop.windows_suspended:
            return
        if time.monotonic() - self.last_ack >= 4:
            self.watchdog_stopped()
            return
        self.process.write(b"H")

    def sync_surfaces(self):
        if (not self.enabled or self.desktop.locked or self.desktop.windows_suspended
                or not self.desktop.isFullScreen() or self.desktop.isMinimized()):
            return
        screens = {screen.name(): screen for screen in QApplication.screens() if screen != self.desktop.screen()}
        for name in self.secondary.keys() - screens.keys():
            window = self.secondary.pop(name)
            window.close()
            window.deleteLater()
        for name, screen in screens.items():
            if name not in self.secondary:
                background = QLabel()
                background.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                                          | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.WindowStaysOnBottomHint)
                background.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
                background.setStyleSheet("background: #203445;")
                self.secondary[name] = background
                background.setGeometry(screen.geometry())
                background.show()
            elif self.secondary[name].geometry() != screen.geometry():
                self.secondary[name].setGeometry(screen.geometry())

        bars = taskbar_bands()
        if self.desktop.taskbar.windows and self.desktop.screen() == QApplication.primaryScreen():
            bars = {hwnd: bounds for hwnd, bounds in bars.items() if not bounds[4]}
        for hwnd in self.bands.keys() - bars.keys():
            window = self.bands.pop(hwnd)
            window.close()
            window.deleteLater()
            self.positioned.pop(hwnd, None)
        for hwnd, rectangle in bars.items():
            old = self.positioned.get(hwnd)
            vertical = rectangle[2] < rectangle[3]
            if old is not None and vertical != (old[2] < old[3]):
                self.bands.pop(hwnd).deleteLater()
                old = None
            if hwnd not in self.bands:
                self.bands[hwnd] = TaskbarBand(self.desktop, vertical)
            if old != rectangle:
                self.bands[hwnd].position(rectangle)
                self.positioned[hwnd] = rectangle
