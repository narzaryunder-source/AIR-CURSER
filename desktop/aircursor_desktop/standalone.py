"""Air Browser entry point for the signed-in Windows user."""
import os
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox
from . import session
from .browser import Browser
from .memory import low_memory
from .settings import Settings, data_dir


class BrowserWindow(Browser):
    watching_session = False
    gate = None

    def leave_session(self):
        if self.gate:
            try:
                self.gate.revoke()
            except (OSError, ValueError):
                pass
        QApplication.quit()

    def nativeEvent(self, event_type, message):
        if self.watching_session and event_type == b"windows_generic_MSG":
            import ctypes
            from ctypes import wintypes

            msg = wintypes.MSG.from_address(int(message))
            if ((msg.message == session.SESSION_CHANGE and msg.wParam in session.SESSION_AWAY)
                    or (msg.message == session.POWER_CHANGE and msg.wParam == session.POWER_SUSPEND)):
                self.leave_session()
        return super().nativeEvent(event_type, message)


def main():
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Air Browser")
    # Keep cookies, recovery data and preferences isolated from a concurrently open desktop.
    root = Path(data_dir()) / "StandaloneBrowser"
    auth_file = root.parent / "workspace-auth.json"
    if auth_file.exists():
        from .workspace_auth import Gate

        gate = Gate(root.parent)
        try:
            if not session.interactive_desktop() or not (gate.trusted() or gate.challenge()) or not session.interactive_desktop():
                return 1
        except (OSError, ValueError) as exc:
            QMessageBox.warning(None, "AirCursor sign-in", str(exc))
            return 1
    os.environ["AIRCURSOR_HOME"] = str(root)
    from .startup_settings import load_preferences
    try:
        settings = load_preferences()
    except OSError as exc:
        QMessageBox.critical(None, "Air Browser", f"Could not open browser preferences.\n{exc}")
        return 1
    if settings is None:
        return 0
    # The standalone profile is separate, but inherits the user's Windows memory preference.
    try:
        workspace_settings = Settings(root.parent / "settings.json")
    except (OSError, ValueError):
        workspace_settings = settings
    lightweight = low_memory(workspace_settings)
    window = BrowserWindow(settings, defer_restore=lightweight, lightweight=lightweight)
    if auth_file.exists():
        from .workspace_auth import Gate
        window.gate = Gate(root.parent)
    window.setWindowTitle("Air Browser")
    window.resize(1080, 720)
    window.show()
    if not lightweight:
        QTimer.singleShot(100, window, window.prepare_normal_profile)
    app.aboutToQuit.connect(window.close_private)
    timer = QTimer(window, interval=1000)
    timer.timeout.connect(lambda: None if session.interactive_desktop() else window.leave_session())
    if os.name == "nt":
        handle = int(window.winId())
        window.watching_session = session.watch(handle, True)
        if window.watching_session:
            app.aboutToQuit.connect(lambda: session.watch(handle, False))
        else:
            timer.start()
    if "--browser-smoke-test" in sys.argv:
        QTimer.singleShot(250, app.quit)
    return app.exec()
