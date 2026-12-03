"""Capture the running Qt application on a dedicated desktop with an isolated AirCursor profile."""

import argparse
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    target = args.output.resolve()
    target.mkdir(parents=True, exist_ok=True)
    from PySide6.QtCore import QPoint, QTimer
    from PySide6.QtGui import QCursor
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from aircursor_desktop.settings import Settings
    from aircursor_desktop.ui import Desktop

    app = QApplication([])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        os.environ["AIRCURSOR_HOME"] = folder
        s = Settings()
        s.set(auto_switch=False, restore=False, appearance="Light")
        d = Desktop(s)
        d.showFullScreen()
        QTest.qWait(350)
        if os.environ.get("AIRCURSOR_TEST_WATCHDOG"):
            d.enable_desktop_mode()
            for _ in range(100):
                if d.desktop_mode.enabled:
                    break
                QTest.qWait(25)
            assert d.desktop_mode.enabled
        screen = d.screen()

        def grab(name):
            print(f"Capturing {name}", flush=True)
            QTest.qWait(350)
            pix = screen.grabWindow(0)
            if pix.isNull() or not pix.save(str(target / name), quality=92):
                raise RuntimeError("Could not capture " + name)
            return pix

        assert not d.locked
        d.view.setFocus()
        grab("workspace.png")
        for style in ("Tinted", "Clear", "Regular"):
            d.preference("glass_style", style)
            if style != "Regular":
                d.show_overlay("quick")
                grab(f"control-center-{style.lower()}.jpg")
                d.view.rootObject().setProperty("overlay", "")
        w, h = d.width(), d.height()
        QCursor.setPos(d.mapToGlobal(QPoint(w // 2, h - 38)))
        QTest.mouseMove(d.view, QPoint(w // 2, h - 38))
        pix = grab("dock-and-menu.jpg")
        pix.copy(0, 0, pix.width(), 42).save(str(target / "menu-bar.png"))
        pix.copy((pix.width() - 800) // 2, pix.height() - 136, 800, 136).save(str(target / "dock.png"))
        QCursor.setPos(d.mapToGlobal(QPoint(8, h // 2)))
        for name, file in [
            ("Files", "files"),
            ("Air Browser", "browser"),
            ("Air Store", "store"),
            ("Air AI", "ai"),
            ("Settings", "settings"),
        ]:
            pane = d.open(name)
            if name == "Files":
                pane.go(ROOT / "assets")
            QTest.qWait(400)
            grab(file + ".jpg")
            if name == "Air Store":
                pane.nav.setCurrentRow(1)
                grab("pc-games.jpg")
            if name == "Settings":
                pane.select_page("Appearance")
                grab("settings-appearance.jpg")
                pane.select_page("Hotspot")
                grab("hotspot-settings.jpg")
            if name == "Files":
                d.show_overlay("overview")
                grab("overview.jpg")
                d.view.rootObject().setProperty("overlay", "")
            d.panels[name].close()
            QTest.qWait(240)
        for mode, file in [("quick", "control-center"), ("spotlight", "spotlight"), ("launcher", "launcher"), ("notifications", "notification-center")]:
            d.show_overlay(mode)
            grab(file + ".jpg")
            d.view.rootObject().setProperty("overlay", "")
        d.preference("appearance", "Dark")
        d.show_overlay("quick")
        grab("control-center-dark.jpg")
        d.view.rootObject().setProperty("overlay", "")
        d.suspend_workspace()
        grab("lock-view.jpg")
        d.check_windows_session()
        d.preference("low_memory", True)
        grab("workspace-low-memory.png")
        d.show_overlay("quick")
        grab("control-center-low-memory.jpg")
        d.view.rootObject().setProperty("overlay", "")
        # Use a disposable credential in the isolated capture profile.
        from secrets import token_urlsafe
        from aircursor_desktop.lock import PasswordLock
        with d.auth_gate().state() as state:
            PasswordLock(state).set_password(token_urlsafe(24))
        d.suspend_workspace()
        grab("authentication.jpg")
        def capture_prompt():
            try:
                grab("sign-in-dialog.jpg")
            finally:
                app.activeModalWidget().reject()
        QTimer.singleShot(350, capture_prompt)
        d.unlock_workspace()
        with d.auth_gate().state() as state:
            state.clear()
        d.check_windows_session()
        d.exit_desktop()
        d.resize(1366, 768)
        QTest.qWait(350)
        assert d.view.grabFramebuffer().save(str(target / "workspace-1366.png"))
        d.close()
        app.processEvents()


if __name__ == "__main__":
    main()
