"""Drive the installed workspace on an isolated Windows Actions desktop while FFmpeg records it."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback


def main():
    if os.name != "nt" or os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("AIRCURSOR_APPROVE_LIFECYCLE") != "1":
        raise SystemExit("Requires the approved disposable Windows recording job.")
    started = time.perf_counter()
    from PySide6.QtCore import QObject, QPoint, Qt, QTimer
    from PySide6.QtGui import QCursor
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QComboBox, QInputDialog, QMessageBox
    import psutil
    from aircursor_desktop import ui
    from aircursor_desktop.applications import find_tool
    from aircursor_desktop.settings import Settings

    # Use the installed package and normal entry point with an isolated profile.
    if Path(ui.__file__).resolve().parents[1] != Path(sys.executable).parent:
        raise RuntimeError("Recording requires the installed AirCursor runtime.")
    Settings().set(auto_switch=False, restore=False, start_fullscreen=False)
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication([])
    output = Path(os.environ["AIRCURSOR_DEMO_EVENTS"])
    origin = float(os.environ["AIRCURSOR_DEMO_EPOCH"])
    events = []
    failure = []

    def elapsed():
        return time.perf_counter() - origin

    def note(message):
        events.append([round(elapsed(), 3), message])
        print(message, flush=True)
        output.write_text(json.dumps(events), encoding="utf-8")

    def wait_to(seconds):
        QTest.qWait(max(1, int((seconds - elapsed()) * 1000)))

    def until(check, seconds):
        deadline = time.perf_counter() + seconds
        while not check() and time.perf_counter() < deadline:
            QTest.qWait(30)
        return bool(check())

    def show():
        d = next(w for w in app.topLevelWidgets() if isinstance(w, ui.Desktop))
        d.repaint()
        app.processEvents()
        note(f"Installed workspace opened in {time.perf_counter() - started:.2f} s from Python startup.")
        wait_to(7)
        d.open_settings("Appearance")
        wait_to(8.5)
        panel = d.panels["Settings"].content
        panel.findChild(QComboBox, "glassStyle").setCurrentText("Tinted")
        note("Tinted glass selected in Windows workspace settings.")
        wait_to(10)
        panel.select_page("Workspace")
        wait_to(11)
        d.panels["Settings"].close()
        t = time.perf_counter()
        d.enable_desktop_mode()
        assert until(lambda: d.desktop_mode.enabled, 5), "Recovery watchdog did not arm"
        note(f"Windows to Air macOS: {(time.perf_counter()-t)*1000:.0f} ms to watchdog-ready fullscreen.")
        wait_to(15)
        dock = d.view.rootObject().findChild(QObject, "workspaceDock")
        size = int(d.view.rootObject().property("dockSize"))
        def hover(index):
            local = dock.mapToScene(QPoint(11 + size//2 + index*(size+5), round(dock.height()/2))).toPoint()
            QCursor.setPos(d.view.mapToGlobal(local))
            QTest.mouseMove(d.view, local)
            return local
        for index in range(4):
            hover(index)
            QTest.qWait(500)
        target = hover(1)
        QTest.mouseClick(d.view, Qt.MouseButton.LeftButton, pos=target)
        assert until(lambda: "Air Browser" in d.panels, 3), "Dock did not open browser"
        browser = d.panels["Air Browser"].content
        note("Air Browser opened from the Dock. Loading GitHub over the public internet.")
        start = time.perf_counter()
        browser.address.setFocus()
        QTest.keyClicks(browser.address, "https://github.com/")
        QTest.keyClick(browser.address, Qt.Key.Key_Return)
        if until(lambda: "github" in browser.current().title().lower() and not browser.current().page().isLoading(), 14):
            note(f"GitHub navigation to load completion: {time.perf_counter()-start:.2f} s on this runner.")
        else:
            note("GitHub navigation did not finish within the 14 s observation window.")
        browser.current().page().runJavaScript("window.scrollBy({top:500,behavior:'smooth'})")
        wait_to(35)
        game = browser.add(os.environ["AIRCURSOR_DEMO_GAME"])
        assert until(lambda: game.title() == "2048" and not game.page().isLoading(), 8)
        note("Playing Gabriele Cirulli's open-source 2048 in Air Browser, served locally.")
        game.setFocus()
        for key in [Qt.Key.Key_Left, Qt.Key.Key_Up, Qt.Key.Key_Right, Qt.Key.Key_Down]*3:
            QTest.keyClick(game.focusProxy() or game, key)
            QTest.qWait(380)
        tiles = []
        game.page().runJavaScript("document.querySelectorAll('.tile').length", 0, tiles.append)
        assert until(lambda: tiles and tiles[0] > 2, 3), "Gameplay did not advance"
        wait_to(46)
        store = d.open("Air Store")
        note("Air Store: real Windows packages and publisher game listings.")
        wait_to(50)
        store.nav.setCurrentRow(1)
        wait_to(54)
        store.nav.setCurrentRow(2)
        store.query.setText("sharkdp.fd")
        note("Installing fd, the open-source file search utility, with Windows Package Manager.")
        def approve():
            dialog = app.activeModalWidget()
            if isinstance(dialog, QMessageBox) and dialog.windowTitle() == "Install package":
                dialog.button(QMessageBox.StandardButton.Yes).click()
        QTimer.singleShot(1250, approve)
        store.run("install", agreed=True)
        assert until(lambda: store.status.text().startswith("winget completed install"), 45), store.status.text()
        exe = find_tool("fd")
        version = subprocess.check_output([exe, "--version"], text=True,
                                          creationflags=subprocess.CREATE_NO_WINDOW).strip()
        note(f"Verified the installed application by running {version}.")
        QTest.qWait(2200)
        ai = d.open("Air AI")
        note("Air AI: discovering models through the official OpenRouter API.")
        ai.model_controls.show()
        ai.provider.setCurrentText("OpenRouter")
        ai.discover()
        until(lambda: ai.model.count() > 0, 6)
        if ai.model.count():
            note(f"OpenRouter returned {ai.model.count()} model choices.")
            ai.model.showPopup()
            QTest.qWait(1600)
            ai.model.hidePopup()
        def computer_connector():
            dialog = app.activeModalWidget()
            if isinstance(dialog, QInputDialog):
                dialog.setTextValue("Attach computer information")
                dialog.accept()
        QTimer.singleShot(1300, computer_connector)
        ai.connectors()
        assert ai.attachment and ai.attachment[0] == "Computer information"
        note("Air AI attached this Windows computer's information through its local connector.")
        wait_to(90)
        files = d.open("Files")
        files.go(Path(exe).parent)
        d.panels["Files"].snap(False)
        d.open("Air AI")
        d.panels["Air AI"].snap(True)
        note("Multitasking: Files and Air AI snapped side by side.")
        QTest.qWait(3300)
        d.show_overlay("overview")
        QTest.qWait(4200)
        d.view.rootObject().setProperty("overlay", "")
        d.open_settings("Hotspot")
        note("Hotspot diagnostics on hosted Windows. No physical phone or Wi-Fi hotspot is attached.")
        QTest.qWait(5000)
        wait_to(113)
        d.panels["Settings"].close()
        d.show_overlay("quick")
        QTest.qWait(3000)
        d.view.rootObject().setProperty("overlay", "")
        root = psutil.Process()
        processes = [root, *root.children(recursive=True)]
        def sample():
            rss = cpu = 0
            for process in processes:
                try:
                    with process.oneshot():
                        rss += process.memory_info().rss
                        times = process.cpu_times()
                        cpu += times.user + times.system
                except psutil.NoSuchProcess:
                    pass
            return rss, cpu
        t = time.perf_counter()
        _, before = sample()
        QTest.qWait(2500)
        rss, after = sample()
        note(f"Live process tree: {rss/2**20:.0f} MiB summed working set; {(after-before)/(time.perf_counter()-t)*100:.1f}% of one CPU core over 2.5 s.")
        wait_to(129)
        t = time.perf_counter()
        d.switch_to_windows()
        assert until(lambda: d.isMinimized() and not d.desktop_mode.enabled, 3)
        note(f"Returned to the Windows desktop in {(time.perf_counter()-t)*1000:.0f} ms. Running apps are preserved.")
        QTest.qWait(4500)
        d.close()

    def run():
        try:
            show()
        except Exception:
            traceback.print_exc()
            failure.append(True)
            app.quit()
    QTimer.singleShot(0, run)
    result = ui.main()
    return int(bool(failure)) or result

if __name__ == "__main__":
    sys.exit(main())
