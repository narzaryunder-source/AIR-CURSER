"""Drive the installed Enable Air macOS button with a real watchdog and sensor readings."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import traceback

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QPushButton
from aircursor_desktop import ui
from aircursor_desktop.settings import Settings


def main():
    if os.name != "nt" or Path(ui.__file__).resolve().parents[1] != Path(sys.executable).parent:
        raise SystemExit("Requires an installed Windows runtime.")
    out = Path("connection-evidence")
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        os.environ["AIRCURSOR_HOME"] = home
        Settings().set(auto_switch=False, restore=False)
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
        app = QApplication([])
        desk = ui.Desktop()
        desk.start()
        frames = Path("connection-frames")
        frames.mkdir(exist_ok=True)
        timestamps = []
        report = {}
        errors = []
        def check():
            dialog = desk.adaptation
            if dialog:
                now = time.monotonic()
                report.setdefault("visible_at", now)
                timestamps.append(now - report["visible_at"])
                assert dialog.grab().save(str(frames / f"{len(timestamps):04}.png"))
                report["samples"] = len(dialog.samples)
                if dialog.samples and dialog.progress.value() > 55 and "screenshot" not in report:
                    assert dialog.isVisible() and not dialog.isModal() and desk.desktop_mode.enabled
                    assert dialog.grab().save(str(out / "AirCursor-connection.png"))
                    report["screenshot"] = True
            elif desk.adaptation_report:
                duration = time.monotonic() - report["visible_at"]
                assert 29 <= duration < 60 and report["samples"] >= 3
                (frames / "timing.json").write_text(json.dumps(timestamps + [duration]))
                report["duration_s"] = round(duration, 2)
                report["preview_captures"] = len(timestamps)
                report["result"] = desk.adaptation_report
                del report["visible_at"]
                desk.start_adaptation()
                next(b for b in desk.adaptation.findChildren(QPushButton) if b.text() == "Return to Windows").click()
                assert desk.adaptation is None and desk.isMinimized() and not desk.desktop_mode.enabled
                assert not desk.session_memory and not desk.session_busy
                report["return_during_check"] = True
                (out / "AirCursor-connection.json").write_text(json.dumps(report, indent=2))
                print(json.dumps(report), flush=True)
                poll.stop()
                desk.close()
        def guard(fn):
            def run():
                try:
                    fn()
                except BaseException:
                    errors.append(traceback.format_exc())
                    poll.stop()
                    desk.close()
                    app.quit()
            return run
        poll = QTimer(interval=150)
        poll.timeout.connect(guard(check))
        def click():
            desk.open_settings("Workspace")
            settings = desk.panels["Settings"].content
            next(b for b in settings.findChildren(QPushButton) if b.text() == "Enable Air macOS").click()
            poll.start()
        QTimer.singleShot(800, guard(click))
        QTimer.singleShot(59000, app.quit)
        app.exec()
        if errors or not report.get("return_during_check"):
            raise RuntimeError("Connection check failed. " + "\n".join(errors))
if __name__ == "__main__":
    main()
