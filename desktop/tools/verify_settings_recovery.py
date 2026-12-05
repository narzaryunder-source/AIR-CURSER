"""Run the normal workspace entry point against a disposable damaged profile."""
import os
from pathlib import Path
import sys
import tempfile
import time
import traceback

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from aircursor_desktop import ui
from aircursor_desktop.lock import PasswordLock
from aircursor_desktop.workspace_auth import Gate


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        os.environ["AIRCURSOR_HOME"] = folder
        home = Path(folder)
        (home / "settings.json").write_bytes(b"")
        gate = Gate(home)
        with gate.state() as state:
            PasswordLock(state).set_password("Disposable test passphrase!")
        auth_bytes = gate.path.read_bytes()
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
        app = QApplication([])
        confirmed = False
        finished = False
        errors = []
        deadline = time.monotonic() + 20

        def check():
            nonlocal confirmed, finished
            try:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Timed out waiting for the recovery prompt or workspace")
                box = app.activeModalWidget()
                if box:
                    assert isinstance(box, QMessageBox) and box.windowTitle() == "Recover AirCursor settings"
                    confirmed = True
                    box.button(QMessageBox.StandardButton.Yes).click()
                    return
                for window in app.topLevelWidgets():
                    if isinstance(window, ui.Desktop) and window.isVisible():
                        assert confirmed and window.locked and window.host.paused
                        assert gate.path.read_bytes() == auth_bytes
                        assert [p.read_bytes() for p in home.glob("settings-damaged-*.bak")] == [b""]
                        timer.stop()
                        finished = True
                        window.close()
                        return
            except Exception:
                errors.append(traceback.format_exc())
                timer.stop()
                if app.activeModalWidget():
                    app.activeModalWidget().reject()
                app.quit()

        timer = QTimer(interval=100)
        timer.timeout.connect(check)
        timer.start()
        code = ui.main()
        if code or errors or not finished:
            raise RuntimeError("Settings recovery failed. " + "".join(errors))
        print("Recovered empty preferences through the startup dialog. Backup, sign-in and locked receiver verified.")


if __name__ == "__main__":
    main()
