"""Windows service lifecycle and native application windows, with a Qt Quick desktop surface."""

import codecs
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import psutil
from PySide6.QtCore import Q_ARG, QByteArray, QEvent, QMetaObject, Qt, QPoint, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QIcon, QKeySequence, QShortcut
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QInputDialog,
    QMainWindow,
    QMessageBox,
)
from .chrome import Panel, stylesheet
from .control import Preferences, PROFILES
from .design import ICONS, MaterialProvider
from .hotspot import AutoSwitch, Hotspot
from .inject import Controller, backend
from .memory import low_memory
from .server import RemoteHost
from .settings import Settings
from .scheduled import Scheduler
from .shell_icons import ShellIcons
from .surface import Shell
from .taskbar import Taskbar
from . import desktop_integration, session
from .widgets import Workers, asset


class Desktop(QMainWindow):
    message = Signal(str)
    receiver_changed = Signal()
    names = [n for n in ICONS if n not in ("Terminal", "Downloads", "Control Center")]

    def __init__(self, settings=None, *, safe_mode=False):
        if sys.platform == "win32":
            # Load the native Unicode codec before Qt and the network worker run concurrently.
            # The first DNS probe otherwise loads unicodedata.pyd on a background thread.
            codecs.lookup("idna")
        super().__init__()
        self.s = settings or Settings()
        self.auth_file = Path(self.s.path).with_name("workspace-auth.json")
        self.authenticated = False
        self.checked_ticket = False
        self.safe_mode = safe_mode
        self.base_low_memory = low_memory(self.s)
        self.adaptation = None
        self.session_memory = False
        self.session_busy = False
        self.adaptation_report = ""
        self.taskbar = Taskbar()
        self.restore_enabled = not safe_mode and self.s.get("restore", True)
        self.hot = Hotspot(self.s)
        self.windows_away = False
        self.windows_suspended = False
        self.startup_pending = True
        self.parked_panels = None
        self.parked_active = None
        self.workspace_hotkey = False
        self.desktop_mode = None
        self.resume_desktop_mode = False
        self.background = False
        self.clock_minute = None
        self.host = RemoteHost(Controller(backend()), self.receiver_changed.emit)
        self.host.ctl.speed = self.s.get("pointer_speed", 1.0)
        self.host.ctl.natural_scroll = self.s.get("natural_scroll", True)
        self.host.paused = True
        self.auto = AutoSwitch(self.hot, self.message.emit, every=self.probe_interval())
        self.work = Workers(self)
        self.ai_tasks = Scheduler(self.s, self)
        self.ai_tasks.error.connect(self.notify)
        self.ai_tasks.result_ready.connect(lambda chat: self.notify(f"Scheduled prompt completed · {chat['title']}"))
        self.panels, self.opened, self.clipboard, self.messages = {}, {}, [], []
        self.locked = True
        self.space = 2 if self.restore_enabled and self.s.get("active_space") == 2 else 1
        geometry = self.s.get("panel_geometry", {})
        self.saved_geometry = dict(geometry) if self.restore_enabled and isinstance(geometry, dict) else {}
        self.net_pending = False
        self.last_net = -1000
        self.metrics_pending = False
        self.cpu_sample = None
        self.network_text = "Checking connectivity…"
        self.metrics_text = ""
        self.battery = ""
        self.external = []
        self.last_windows = 0
        self.window_job = False
        self.network_start = None
        self.usage = None
        self.busy_until = 0
        self.hot.traffic_busy = lambda: time.monotonic() < self.busy_until
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.first_sample = QTimer(self, interval=150, singleShot=True)
        self.first_sample.timeout.connect(self.tick)
        self.layout_save_timer = QTimer(self, interval=300, singleShot=True)
        self.layout_save_timer.timeout.connect(self.save_layout)
        self.panel_restore_timer = QTimer(self, singleShot=True)
        self.panel_restore_timer.timeout.connect(self.restore_next_panel)
        self.panel_restore_queue = []
        self.return_timer = QTimer(self, interval=0, singleShot=True)
        self.return_timer.timeout.connect(self.restore_switched_panels)
        self.message.connect(self.notify)
        self.receiver_changed.connect(self.refresh_control)
        self.setWindowTitle("AirCursor · Safe Mode" if safe_mode else "AirCursor")
        self.setWindowIcon(QIcon(asset("aircursor.ico")))
        self.resize(1180, 740)
        self.setMinimumSize(640, 450)
        self.shell = Shell(self)
        self.material = MaterialProvider()
        self.view = QQuickWidget(self)
        self.view.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        self.view.setClearColor(QColor("#203445"))
        self.view.engine().addImageProvider("material", self.material)
        self.view.engine().addImageProvider("shell-icons", ShellIcons())
        self.view.rootContext().setContextProperty("shell", self.shell)
        self.view.setSource(QUrl.fromLocalFile(str(Path(__file__).parent / "qml/Shell.qml")))
        if self.view.status() == QQuickWidget.Status.Error:
            raise ValueError("\n".join(e.toString() for e in self.view.errors()))
        self.setCentralWidget(self.view)
        for key, fn in [
            ("F11", self.fullscreen),
            ("Ctrl+Space", lambda: self.show_overlay("spotlight")),
            ("Ctrl+Shift+L", self.lock_windows),
            ("Ctrl+1", lambda: self.switch_space(1)),
            ("Ctrl+2", lambda: self.switch_space(2)),
        ]:
            QShortcut(QKeySequence(key), self, activated=fn)
        self.apply_style()
        self.timer.start(15000)
        self.session_watching = False
        self.security_timer = QTimer(self, interval=1000)
        if os.name == "nt":
            self.taskbar_created = ctypes.windll.user32.RegisterWindowMessageW("TaskbarCreated")
            self.taskbar_timer = QTimer(self, interval=0, singleShot=True)
            self.taskbar_timer.timeout.connect(self.sync_taskbar)
            QApplication.instance().focusWindowChanged.connect(self.schedule_taskbar_sync)
            self.session_watching = session.watch(int(self.winId()), True)
            self.security_timer.timeout.connect(self.check_windows_session)
            self.security_timer.start()

    def showEvent(self, event):
        super().showEvent(event)
        if self.startup_pending:
            self.startup_pending = False
            self.check_windows_session()

    def start(self, *, at_sign_in=False):
        if not self.safe_mode and (at_sign_in or self.s.get("start_fullscreen", True)):
            self.showFullScreen()
        else:
            self.show()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self.schedule_taskbar_sync()
            if hasattr(self, "return_timer") and self.parked_panels is not None and not self.isMinimized():
                self.return_timer.start()

    def schedule_taskbar_sync(self, *_):
        if hasattr(self, "taskbar_timer"):
            self.taskbar_timer.start()

    def sync_taskbar(self):
        app = QApplication.instance()
        active = app.activeWindow()
        owned = (self, *self.panels.values())
        # An owned dialog can take focus without leaving the workspace.
        ancestor = active
        while ancestor is not None and ancestor not in owned:
            ancestor = ancestor.parentWidget()
        windows = set()
        if (self.isFullScreen() and self.isVisible() and not self.isMinimized()
                and not self.locked and ancestor is not None and active.screen() == self.screen()
                and app.applicationState() == Qt.ApplicationState.ApplicationActive):
            windows = {
                int(window.winId()) for window in owned
                if window.isVisible() and not window.isMinimized() and window.screen() == self.screen()
            }
            windows.add(int(active.winId()))
        self.taskbar.update(windows)
        if self.desktop_mode and self.desktop_mode.enabled:
            if self.isMinimized():
                self.desktop_mode.remove_surfaces()
            else:
                self.desktop_mode.sync_surfaces()

    def check_windows_session(self):
        if self.startup_pending:
            return
        if self.windows_away or self.windows_suspended:
            self.suspend_workspace()
            return
        interactive = session.interactive_desktop()
        if self.locked and interactive:
            if not self.auth_file.exists() or self.authenticated:
                self.workspace()
            elif not self.checked_ticket:
                self.checked_ticket = True
                try:
                    if self.auth_gate().trusted():
                        self.authenticated = True
                        self.workspace()
                except (OSError, ValueError):
                    pass
        elif not self.locked:
            if not interactive and not self.session_watching and self.auth_file.exists():
                self.suspend_workspace()
                return
            paused = not interactive or (os.name == "nt" and not self.session_watching)
            if paused != self.host.paused:
                self.host.paused = paused
            if self.ai_tasks.active != (interactive and not self.safe_mode):
                self.ai_tasks.activate(interactive and not self.safe_mode)

    def auth_gate(self):
        from .workspace_auth import Gate
        return Gate(self.auth_file.parent)

    def unlock_workspace(self):
        if (self.locked and self.auth_file.exists() and not self.windows_away and not self.windows_suspended
                and session.interactive_desktop()):
            try:
                if (self.auth_gate().challenge(self) and not self.windows_away
                        and not self.windows_suspended and session.interactive_desktop()):
                    self.authenticated = True
                    self.check_windows_session()
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Workspace sign-in", str(exc))

    def handle_session_message(self, message, event):
        if message == session.SESSION_CHANGE:
            if event in session.SESSION_AWAY:
                self.windows_away = True
            elif event in session.SESSION_BACK:
                self.windows_away = False
            else:
                return
        elif message == session.POWER_CHANGE:
            if event == session.POWER_SUSPEND:
                self.windows_suspended = True
            elif event in session.POWER_RESUME:
                self.windows_suspended = False
            else:
                return
        else:
            return
        self.check_windows_session()

    def nativeEvent(self, event_type, message):
        if os.name == "nt" and event_type == b"windows_generic_MSG" and hasattr(self, "security_timer"):
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == desktop_integration.HOTKEY_MESSAGE and msg.wParam == desktop_integration.HOTKEY_ID:
                QTimer.singleShot(0, self, self.toggle_workspace)
                return True, 0
            if msg.message and msg.message == self.taskbar_created:
                self.taskbar.windows.clear()
                self.schedule_taskbar_sync()
            self.handle_session_message(msg.message, msg.wParam)
        return super().nativeEvent(event_type, message)

    def lock_windows(self):
        if session.lock_workstation():
            self.windows_away = self.session_watching
            self.suspend_workspace()
        else:
            self.notify("Windows could not lock the current workstation.")

    def apply_style(self):
        QApplication.instance().setStyleSheet(stylesheet(self.shell.dark, self.shell.glassStyle))
        self.shell.changed.emit()

    def probe_interval(self):
        return 60 if self.s.get("profile") in ("Battery Saver", "Mobile Hotspot") else 15

    def dismiss_dialogs(self):
        for dialog in self.findChildren(QDialog):
            if dialog.isVisible():
                dialog.reject()

    def suspend_workspace(self):
        if self.locked:
            if self.windows_away or self.windows_suspended:
                self.dismiss_dialogs()
            return
        self.host.paused = True
        self.locked = True
        self.authenticated = False
        self.checked_ticket = True
        if self.auth_file.exists():
            try:
                self.auth_gate().revoke()
            except (OSError, ValueError):
                self.notify("Windows could not revoke the trusted AirCursor logon.")
        if self.desktop_mode:
            self.desktop_mode.pause()
        self.schedule_taskbar_sync()
        self.cpu_sample = None
        self.ai_tasks.activate(False)
        self.auto.stop()
        self.first_sample.stop()
        self.layout_save_timer.stop()
        self.panel_restore_timer.stop()
        self.panel_restore_queue.clear()
        # Block local entry and phone input before running cleanup that can touch the disk.
        self.shell.lockedChanged.emit()
        self.dismiss_dialogs()
        for panel in self.panels.values():
            panel.hide()
        try:
            self.persist()
        except OSError:
            self.shell.feedback.emit("AirCursor locked, but Windows could not save the session state.")
        self.clipboard.clear()
        self.material.previews.clear()
        self.external = []
        self.shell.previews.clear()
        self.shell.appsChanged.emit()
        self.shell.file_timer.stop()
        self.shell.file_query, self.shell.file_results = None, []
        if "Air Browser" in self.panels:
            self.panels["Air Browser"].content.close_private()
        if "Air AI" in self.panels:
            self.panels["Air AI"].content.clear_attachment()

    def workspace(self):
        self.locked = False
        self.schedule_taskbar_sync()
        if self.desktop_mode:
            self.desktop_mode.resume()
        self.host.paused = not self.session_watching and os.name == "nt"
        self.shell.lockedChanged.emit()
        self.ai_tasks.activate(not self.safe_mode)
        if (
            not self.safe_mode
            and sys.platform == "win32"
            and self.session_watching
            and self.s.get("remote_on")
            and not self.host.running
        ):
            try:
                self.host.start()
            except OSError as exc:
                self.notify(str(exc))
        self.refresh_hotspot_policy()
        self.profile(self.s.get("profile", "Balanced"), save=False)
        self.first_sample.start(1200 if self.low_memory else 150)
        if self.parked_panels is not None:
            if not self.isMinimized():
                self.return_timer.start()
        elif not self.safe_mode and self.s.get("restore", True):
            self.restore_panels()
        elif self.safe_mode:
            self.notify("Safe Mode is active. Saved windows and tabs will be available on a normal launch.")
        self.shell.appsChanged.emit()

    def restore_panels(self):
        saved = self.opened or self.s.get("session_panels", {})
        if not isinstance(saved, dict):
            self.notify("AirCursor skipped an unreadable workspace layout.")
            return
        self.opened = {
            name: space for name, space in saved.items() if name in self.names and space in (1, 2)
        }
        if saved.get("Control Center") in (1, 2):
            self.opened.setdefault("Settings", saved["Control Center"])
        self.queue_panel_restore()

    def queue_panel_restore(self):
        self.panel_restore_timer.stop()
        self.panel_restore_queue = [
            name for name, space in self.opened.items()
            if space == self.space and name not in ("Overview", "Launcher")
            and (not self.low_memory or name in self.panels)
        ]
        if self.s.get("stage", False):
            self.panel_restore_queue = self.panel_restore_queue[-1:]
        self.resume_panel_restore()

    def resume_panel_restore(self):
        if (not self.locked and not self.background and self.parked_panels is None
                and self.panel_restore_queue and not self.view.rootObject().property("overlay")):
            self.panel_restore_timer.start(32)

    def restore_next_panel(self):
        if (self.locked or self.background or self.parked_panels is not None
                or self.view.rootObject().property("overlay") or not self.panel_restore_queue):
            return
        name = self.panel_restore_queue.pop(0)
        if self.opened.get(name) == self.space:
            try:
                self.open(name, activate=False)
            except (OSError, TypeError, ValueError):
                self.opened.pop(name, None)
                self.notify(f"AirCursor skipped {name}. Open it again from the Dock.")
                self.shell.appsChanged.emit()
                self.layout_save_timer.start()
        self.resume_panel_restore()

    @property
    def low_memory(self):
        return self.base_low_memory or (self.session_memory and self.s.get("low_memory") is None)

    def conserving_cpu(self):
        return self.session_busy and self.s.get("profile") is None

    def effects(self):
        return not (self.safe_mode or self.low_memory or self.background or self.conserving_cpu()) and PROFILES.get(self.s.get("profile"), PROFILES["Balanced"])[1]

    def preference(self, key, value):
        updates = {key: value}
        if key == "browser_history_enabled" and not value:
            updates["browser_history"] = []
        self.s.set(**updates)
        if key == "low_memory":
            self.base_low_memory = low_memory(self.s)
            self.update_browser_memory()
            for panel in self.panels.values():
                panel.update_effects()
            if self.low_memory:
                self.panel_restore_timer.stop()
                self.panel_restore_queue.clear()
            self.shell.sceneChanged.emit()
            self.timer.start(self.refresh_interval())
        if key == "clipboard" and not value:
            self.clipboard.clear()
        if key == "browser_history_enabled" and not value:
            if "Air Browser" in self.panels:
                self.panels["Air Browser"].content.pending_history.clear()
        if key in ("appearance", "glass_style"):
            self.apply_style()
        elif key == "app_icons":
            self.shell.appsChanged.emit()
        elif key == "wallpaper":
            self.shell.sceneChanged.emit()
        else:
            self.shell.changed.emit()

    def save_layout(self):
        if not self.locked:
            try:
                self.persist()
            except OSError:
                self.notify("AirCursor could not save the workspace layout.")

    def persist(self):
        if self.safe_mode:
            return
        for name, panel in self.panels.items():
            if name in self.opened:
                self.saved_geometry[name] = bytes(panel.saveGeometry().toHex()).decode("ascii")
        state = dict(
            session_panels=dict(self.opened), active_space=self.space, panel_geometry=self.saved_geometry
        )
        if "Files" in self.opened and "Files" in self.panels:
            state["files_session"] = self.panels["Files"].content.session()
        if any(self.s.get(key) != value for key, value in state.items()):
            self.s.set(**state)

    def notify(self, message):
        if not self.locked:
            self.messages = ([message] + self.messages)[:50]
            self.shell.feedback.emit(message)
            self.shell.changed.emit()

    def refresh_control(self, *, update_shell=True):
        if not self.locked and not self.background:
            if update_shell:
                self.shell.changed.emit()
            panel = self.panels.get("Settings")
            if panel and panel.isVisible() and not panel.isMinimized():
                panel.content.controls.refresh()

    def open_settings(self, page):
        if settings := self.open("Settings"):
            settings.select_page(page)

    def show_overlay(self, name):
        if self.locked:
            return
        self.raise_()
        self.activateWindow()
        self.view.setFocus()
        self.shell.overlayRequested.emit(name)

    def pin(self, path):
        self.s.set(pins=list(dict.fromkeys([path] + self.s.get("pins", [])))[:4])
        self.shell.appsChanged.emit()

    def unpin(self, path):
        self.s.set(pins=[p for p in self.s.get("pins", []) if p != path])
        self.shell.appsChanged.emit()

    def fullscreen(self):
        if self.locked:
            return
        if self.isFullScreen():
            self.exit_desktop()
        else:
            self.showFullScreen()
            self.shell.changed.emit()

    def exit_desktop(self):
        if self.desktop_mode:
            self.desktop_mode.stop()
        if self.isFullScreen():
            self.showNormal()
            self.shell.changed.emit()

    def start_adaptation(self):
        if self.adaptation is None:
            from .adaptation import Adaptation

            self.adaptation = Adaptation(self)
            self.adaptation.begin()
        else:
            self.adaptation.show()
            self.adaptation.raise_()

    def update_browser_memory(self):
        if "Air Browser" in self.panels:
            browser = self.panels["Air Browser"].content
            browser.lightweight = self.browser_memory_override()
            browser.queue_idle_check()

    def browser_memory_override(self):
        return True if self.session_memory and self.s.get("low_memory") is None else None

    def update_session_tuning(self, memory, busy):
        self.session_memory, self.session_busy = memory, busy
        if self.low_memory:
            self.panel_restore_queue.clear()
            self.panel_restore_timer.stop()
        self.update_browser_memory()
        for panel in self.panels.values():
            panel.update_effects()
        self.shell.sceneChanged.emit()
        self.shell.changed.emit()
        if not self.locked:
            self.timer.start(self.refresh_interval())
            self.refresh_control(update_shell=False)

    def finish_adaptation(self, dialog, result):
        if dialog is not self.adaptation:
            return
        self.adaptation = None
        dialog.stop()
        if self.locked or not self.desktop_mode or not self.desktop_mode.enabled:
            return
        if result is None:
            self.adaptation_report = "Connection check ended with too few resource readings. Current settings retained."
        else:
            self.update_session_tuning(*result)
            changes = []
            if self.browser_memory_override():
                changes.append("low-memory workspace")
            if self.conserving_cpu():
                changes.append("reduced desktop effects and background polling")
            self.adaptation_report = ("Connection check complete · " +
                                      (", ".join(changes) if changes else "current performance settings retained"))
        self.refresh_control(update_shell=False)
        self.notify(self.adaptation_report)

    def end_adaptation(self):
        if self.adaptation is not None:
            dialog, self.adaptation = self.adaptation, None
            dialog.stop()
        had_report = bool(self.adaptation_report)
        self.adaptation_report = ""
        if self.session_memory or self.session_busy:
            self.update_session_tuning(False, False)
        elif had_report:
            self.refresh_control(update_shell=False)

    def enable_desktop_mode(self, *, adapt=False):
        if self.locked or self.safe_mode or os.name != "nt":
            return
        if self.desktop_mode is None:
            from .desktop_mode import DesktopMode

            self.desktop_mode = DesktopMode(self)
        self.desktop_mode.enable(adapt=adapt)

    def install_workspace_hotkey(self):
        if os.name == "nt" and not self.safe_mode and not self.workspace_hotkey:
            self.workspace_hotkey = desktop_integration.set_hotkey(int(self.winId()), True)
        return self.workspace_hotkey

    def switch_to_windows(self, *, emergency=False):
        if self.parked_panels is not None:
            if emergency and self.desktop_mode:
                self.resume_desktop_mode = False
                self.desktop_mode.stop()
            return
        if not emergency and (self.locked or QApplication.activeModalWidget() is not None):
            return
        self.resume_desktop_mode = bool(self.desktop_mode and self.desktop_mode.enabled and not emergency)
        if self.desktop_mode:
            self.desktop_mode.stop()
        if emergency:
            self.dismiss_dialogs()
        self.view.rootObject().setProperty("overlay", "")
        active = QApplication.activeWindow()
        self.parked_panels = [
            name for name, panel in self.panels.items()
            if self.opened.get(name) == self.space and panel.isVisible() and not panel.isMinimized()
        ]
        self.parked_active = next((name for name in self.parked_panels if self.panels[name] is active), None)
        self.panel_restore_timer.stop()
        for name in self.parked_panels:
            self.panels[name].hide()
        self.showMinimized()
        self.taskbar.update(set())

    def restore_switched_panels(self):
        if self.parked_panels is None or self.isMinimized() or self.locked:
            return
        names, self.parked_panels = self.parked_panels, None
        active, self.parked_active = self.parked_active, None
        for name in names:
            self.panels[name].present(activate=False)
        if active and QApplication.applicationState() == Qt.ApplicationState.ApplicationActive:
            self.panels[active].present()
        self.shell.changed.emit()
        self.schedule_taskbar_sync()
        if self.resume_desktop_mode:
            self.resume_desktop_mode = False
            self.enable_desktop_mode()
        self.resume_panel_restore()

    def toggle_workspace(self):
        if self.locked or self.windows_away or self.windows_suspended or not session.interactive_desktop():
            return
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
            self.show()
            self.raise_()
            self.activateWindow()
            self.return_timer.start()
        elif QApplication.applicationState() == Qt.ApplicationState.ApplicationActive:
            self.switch_to_windows()
        else:
            self.raise_()
            self.activateWindow()

    def switch_space(self, n):
        if self.locked:
            return
        self.space = n
        for panel in self.panels.values():
            panel.hide()
        self.queue_panel_restore()
        self.layout_save_timer.start()
        self.shell.changed.emit()

    def list_dialog(self, title, values):
        if not values:
            self.notify(title + " is empty.")
            return
        value, ok = QInputDialog.getItem(self, title, title, values, editable=False)
        if ok:
            return value

    def profile(self, value, save=True):
        if value == "Automatic":
            value = None
        elif value not in PROFILES:
            value = "Balanced"
        if save:
            self.s.set(profile=value)
        self.auto.every = self.probe_interval()
        self.timer.start(self.refresh_interval())
        if save:
            for panel in self.panels.values():
                panel.update_effects()
            self.shell.changed.emit()

    def has_hotspot_policy(self):
        return bool(self.hot.phone_ssid and self.s.get("auto_switch", True) and not self.safe_mode)

    def refresh_hotspot_policy(self):
        if not self.locked and self.has_hotspot_policy():
            self.auto.start()
        elif self.auto.thread:
            self.auto.stop()
        self.timer.start(self.refresh_interval())

    def refresh_interval(self):
        seconds = PROFILES.get(self.s.get("profile"), PROFILES["Balanced"])[0]
        if self.background:
            seconds = min(seconds, 8) if self.has_hotspot_policy() else 30
        if self.conserving_cpu() and not self.has_hotspot_policy():
            seconds = max(seconds, 12)
        if self.low_memory and not self.has_hotspot_policy():
            seconds = max(seconds, 30)
        return seconds * 1000

    def application_state(self, state):
        self.schedule_taskbar_sync()
        background = state != Qt.ApplicationState.ApplicationActive
        if self.background == background:
            return
        self.background = background
        if self.locked:
            return
        self.timer.start(self.refresh_interval())
        for panel in self.panels.values():
            panel.update_effects()
        self.shell.changed.emit()
        if background:
            self.panel_restore_timer.stop()
        else:
            self.resume_panel_restore()
            self.tick()

    @staticmethod
    def sample_metrics():
        ram = psutil.virtual_memory()
        cpu = psutil.cpu_times()
        io = psutil.net_io_counters()
        disk = shutil.disk_usage(Path.home())
        try:
            battery = psutil.sensors_battery()
        except (OSError, NotImplementedError):
            battery = None
        return ram, cpu, io, disk, battery, time.monotonic()

    def metrics_ready(self, data):
        self.metrics_pending = False
        if data is None or self.locked:
            return
        ram, cpu, io, disk, battery, t = data
        current_cpu = (sum(cpu) - getattr(cpu, "guest", 0) - getattr(cpu, "guest_nice", 0),
                       cpu.idle + getattr(cpu, "iowait", 0))
        cpu_text = "Sampling…"
        if self.cpu_sample:
            elapsed_cpu = current_cpu[0] - self.cpu_sample[0]
            idle_cpu = current_cpu[1] - self.cpu_sample[1]
            if elapsed_cpu > 0:
                cpu_text = f"{max(0, min(1, 1 - idle_cpu / elapsed_cpu)):.0%}"
        self.cpu_sample = current_cpu
        battery_text = f"{battery.percent:.0f}%" if battery else "Unavailable"
        previous_battery = self.battery
        self.battery = battery_text if battery else ""
        rates = self.observe_traffic(io, t)
        self.metrics_text = (
            f"CPU {cpu_text} · RAM {ram.used / 2**30:.1f} / {ram.total / 2**30:.1f} GiB\n"
            f"Disk free {disk.free / 2**30:.1f} GiB · Battery {battery_text}" + rates
        )
        self.refresh_control(update_shell=previous_battery != self.battery)

    def observe_traffic(self, io, t):
        rates = ""
        if self.usage and self.usage[0] and io:
            old, stamp = self.usage
            dt = max(0.001, t - stamp)
            if max(io.bytes_recv - old.bytes_recv, io.bytes_sent - old.bytes_sent) / dt > 128 * 1024:
                self.busy_until = t + 15
            rates = f"\n↓ {max(0, io.bytes_recv - old.bytes_recv) / dt / 1024:.1f} KiB/s   ↑ {max(0, io.bytes_sent - old.bytes_sent) / dt / 1024:.1f} KiB/s"
        self.usage = io, t
        if io and self.network_start is None:
            self.network_start = io
        if io and self.network_start:
            rates += f"\nThis session · received {max(0, io.bytes_recv - self.network_start.bytes_recv) / 2**20:.1f} MiB · sent {max(0, io.bytes_sent - self.network_start.bytes_sent) / 2**20:.1f} MiB"
        return rates

    def sample_network_status(self):
        wifi = ""
        try:
            info = self.hot.wifi()
            if info and info["ssid"]:
                wifi = f"{info['ssid']}  {info['signal']}\n"
        except OSError as exc:
            wifi = (
                "Windows Wi-Fi service is stopped.\n" if getattr(exc, "winerror", None) == 1062
                else "Windows could not read Wi-Fi status.\n"
            )
            # A PC can still reach the internet over Ethernet or USB tethering.
            self.hot.check_internet()
        else:
            if not (self.s.get("auto_switch", True) and self.hot.phone_ssid):
                self.hot.check_internet()
        health = self.hot.health
        state = health.state if health else "Checking internet…"
        latency = f" · {health.latency_ms} ms" if health and health.latency_ms is not None else ""
        return wifi + state + latency

    def tick(self):
        minute = int(time.time()) // 60
        if not self.background and minute != self.clock_minute:
            self.clock_minute = minute
            self.shell.changed.emit()
        if self.locked:
            return
        if self.background:
            if self.has_hotspot_policy() and not self.metrics_pending:
                self.metrics_pending = True

                def traffic_ready(data):
                    self.metrics_pending = False
                    if data is not None and not self.locked:
                        self.observe_traffic(*data)

                self.work.run(lambda: (psutil.net_io_counters(), time.monotonic()),
                              traffic_ready, lambda _: traffic_ready(None))
            return
        t = time.monotonic()
        if not self.metrics_pending:
            self.metrics_pending = True
            self.work.run(self.sample_metrics, self.metrics_ready, lambda _: self.metrics_ready(None))
        if not self.net_pending and t - self.last_net >= self.probe_interval():
            self.net_pending = True

            def done(result):
                self.net_pending = False
                self.last_net = time.monotonic()
                changed = result != self.network_text
                self.network_text = result
                self.refresh_control(update_shell=changed)

            self.work.run(self.sample_network_status, done, done)
        if (
            os.name == "nt"
            and not self.window_job
            and t - self.last_windows
            >= max(6, PROFILES.get(self.s.get("profile"), PROFILES["Balanced"])[0])
        ):
            from .windows import list_windows

            self.window_job = True

            def update(items):
                self.window_job = False
                self.last_windows = time.monotonic()
                if self.locked:
                    return
                previous = self.shell.dock_windows(self.external)
                self.external = items
                if previous != self.shell.dock_windows(items):
                    self.shell.appsChanged.emit()

            self.work.run(list_windows, update, lambda _: update([]))

    def open(self, name, *, activate=True):
        if name == "Control Center":
            self.show_overlay("quick")
            return
        if self.locked or name not in self.names:
            return
        if name in ("Overview", "Launcher"):
            self.show_overlay("overview" if name == "Overview" else "launcher")
            return
        if name in self.panel_restore_queue:
            self.panel_restore_queue.remove(name)
        if name not in self.panels:
            if name == "Air Browser":
                from .browser import Browser

                content = Browser(self.s, recovery_mode=self.safe_mode, defer_restore=not activate,
                                  lightweight=self.browser_memory_override())
            elif name == "Files":
                from .files import Files

                content = Files(self.s)
                if not self.safe_mode and self.s.get("restore", True) and name in self.opened:
                    content.restore_session(self.s.get("files_session", {}))
            elif name == "Air Store":
                from .store import Store

                content = Store(lambda: setattr(self.shell, "index", None))
            elif name == "Air AI":
                from .intelligence import Intelligence

                content = Intelligence(self.s, self.browse, self.terminal, scheduler=self.ai_tasks)
            else:
                content = Preferences(self)
            panel = self.panels[name] = Panel(self, name, content)
            area = self.screen().availableGeometry()
            nominal = (1040, 690) if name in ("Files", "Air Browser", "Air Store", "Air AI") else (810, 590)
            panel.resize(min(nominal[0], area.width() - 18), min(nominal[1], area.height() - 18))
            panel.move(
                area.center() - panel.rect().center() + QPoint(9 * len(self.panels), 5 * len(self.panels))
            )
            geometry = self.saved_geometry.get(name)
            if isinstance(geometry, str) and len(geometry) < 4096 and geometry.isascii():
                panel.restoreGeometry(QByteArray.fromHex(geometry.encode("ascii")))
        panel = self.panels[name]
        if name == "Air Browser" and activate:
            panel.content.user_opened()
        newly_open = name not in self.opened
        self.opened[name] = self.space
        if self.s.get("stage", False):
            if activate:
                self.panel_restore_queue.clear()
                self.opened[name] = self.opened.pop(name)
            for other in self.panels.values():
                if other != panel:
                    other.hide()
        panel.present(activate=activate)
        self.schedule_taskbar_sync()
        if name == "Settings":
            panel.content.controls.refresh()
        if newly_open:
            self.shell.appsChanged.emit()
        self.layout_save_timer.start()
        return panel.content

    def panel_closed(self, name):
        self.opened.pop(name, None)
        if name in self.panel_restore_queue:
            self.panel_restore_queue.remove(name)
        if name == "Air Browser":
            self.panels[name].content.close_panel()
        if not self.locked:
            self.shell.appsChanged.emit()
            self.layout_save_timer.start()

    def browse(self, url):
        browser = self.open("Air Browser")
        if browser is not None:
            browser.add(url)

    def terminal(self):
        if os.name == "nt":
            try:
                subprocess.Popen(
                    [os.environ.get("COMSPEC", "cmd.exe")],
                    cwd=Path.home(),
                    creationflags=subprocess.CREATE_NEW_CONSOLE,
                )
            except OSError as exc:
                self.notify(str(exc))
        else:
            self.notify("The Windows coding terminal is available on Windows.")

    def add_shortcut(self):
        value, _ = QFileDialog.getOpenFileName(self, "Add desktop shortcut")
        if value:
            self.s.set(
                desktop_items=list(
                    dict.fromkeys(self.s.get("desktop_items", ["Files", "Air Browser"]) + [value])
                )
            )
            self.shell.appsChanged.emit()

    def remember_clip(self):
        if not self.locked and self.s.get("clipboard", False):
            mime = QApplication.clipboard().mimeData()
            if (
                mime
                and mime.hasText()
                and not any(
                    "excludeclipboard" in f.lower() or "canincludeinclipboardhistory" in f.lower()
                    for f in mime.formats()
                )
            ):
                text = mime.text()
                if 0 < len(text) <= 2048:
                    self.clipboard = ([text] + [s for s in self.clipboard if s != text])[:20]

    def clip_history(self):
        value = self.list_dialog("Clipboard history", self.clipboard)
        if value:
            QApplication.clipboard().setText(value)

    def closeEvent(self, event):
        if not self.locked:
            try:
                self.persist()
                if "Air Browser" in self.panels:
                    self.panels["Air Browser"].content.save()
            except OSError:
                if sys.stderr is not None:
                    sys.stderr.write("AirCursor could not save the session before closing.\n")
        self.locked = True
        self.ai_tasks.activate(False)
        self.first_sample.stop()
        self.timer.stop()
        self.layout_save_timer.stop()
        self.panel_restore_timer.stop()
        self.security_timer.stop()
        self.return_timer.stop()
        if self.desktop_mode:
            self.desktop_mode.stop()
        if self.workspace_hotkey:
            desktop_integration.set_hotkey(int(self.winId()), False)
            self.workspace_hotkey = False
        if hasattr(self, "taskbar_timer"):
            QApplication.instance().focusWindowChanged.disconnect(self.schedule_taskbar_sync)
            self.taskbar_timer.stop()
            self.taskbar.update(set())
        if self.session_watching:
            session.watch(int(self.winId()), False)
        self.auto.stop()
        self.host.stop()
        for panel in self.panels.values():
            panel.hide()
        # Unload QML in Qt's event dispatcher. Synchronous teardown in this Python
        # callback can wait on a Qt image-loader thread which needs the GIL.
        queued = Qt.ConnectionType.QueuedConnection
        QMetaObject.invokeMethod(self.view, "setSource", queued, Q_ARG(QUrl, QUrl()))
        QMetaObject.invokeMethod(QApplication.instance(), "quit", queued)
        event.accept()


def main(*, safe_mode=False, at_sign_in=False):
    if QApplication.instance() is None:
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("AirCursor")
    app.setOrganizationName("AirCursor")
    app.setWindowIcon(QIcon(asset("aircursor.ico")))
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.restype = wintypes.HANDLE
        mutex = kernel.CreateMutexW(None, False, "Local\\AirCursor.Windows.Workspace")
        if not mutex:
            QMessageBox.critical(None, "AirCursor", "Windows could not open the workspace session.")
            return 1
        if ctypes.get_last_error() == 183:
            QMessageBox.information(
                None, "AirCursor", "Your AirCursor workspace is already open. Select it from the taskbar."
            )
            kernel.CloseHandle(wintypes.HANDLE(mutex))
            return 0
        app.aboutToQuit.connect(lambda: kernel.CloseHandle(wintypes.HANDLE(mutex)))
    from .startup_settings import load_preferences
    try:
        settings = load_preferences()
        if settings is None:
            return 0
        window = Desktop(settings, safe_mode=safe_mode)
    except (OSError, ValueError) as exc:
        QMessageBox.critical(None, "AirCursor", f"Could not open the workspace.\n{exc}")
        return 1
    app.clipboard().dataChanged.connect(window.remember_clip)
    app.styleHints().colorSchemeChanged.connect(lambda _: window.apply_style())
    if os.name == "nt":
        app.applicationStateChanged.connect(window.application_state)
    if os.name == "nt" and not safe_mode and not window.install_workspace_hotkey():
        QTimer.singleShot(0, window, lambda: window.notify(
            "Ctrl+Alt+Shift+A is unavailable. Use Switch to Windows and the AirCursor taskbar icon."
        ))
    window.start(at_sign_in=at_sign_in)
    if os.name == "nt":
        window.application_state(app.applicationState())
    return app.exec()
