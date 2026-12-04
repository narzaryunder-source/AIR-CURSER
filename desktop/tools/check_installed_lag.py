"""Exercise the installed workspace repeatedly on a fresh interactive Windows runner."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import threading
import faulthandler
import json
import os
from pathlib import Path
import sys
import tempfile
import time

def main():
    if os.name != "nt" or os.getenv("GITHUB_ACTIONS") != "true":
        raise SystemExit("Requires a disposable Windows Actions desktop.")
    faulthandler.enable()
    faulthandler.dump_traceback_later(25, exit=True)
    start = time.perf_counter()
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QComboBox
    from aircursor_desktop import ui
    from aircursor_desktop.settings import Settings

    if Path(ui.__file__).resolve().parents[1] != Path(sys.executable).parent:
        raise RuntimeError("Requires the installed build")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        os.environ["AIRCURSOR_HOME"] = folder
        Settings().set(auto_switch=False, restore=False, start_fullscreen=False)
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
        app = QApplication([])
        metrics, ticks, failed = {}, [], []
        timer = QTimer(interval=16)
        timer.timeout.connect(lambda: ticks.append(time.perf_counter()))
        timer.start()

        def measure(name, function):
            print(name, flush=True)
            begin = time.perf_counter()
            if name == "open_settings_ms":
                import cProfile, pstats
                profile = cProfile.Profile()
                result = profile.runcall(function)
                pstats.Stats(profile).strip_dirs().sort_stats("cumtime").print_stats(24)
                pstats.Stats(profile).strip_dirs().sort_stats("tottime").print_stats(12)
            else:
                result = function()
            metrics[name] = round((time.perf_counter() - begin) * 1000, 2)
            return result

        def run():
            try:
                d = next(w for w in app.topLevelWidgets() if isinstance(w, ui.Desktop))
                d.repaint()
                metrics["first_repaint_ms"] = round((time.perf_counter() - start) * 1000, 2)
                print("Waiting with workspace active", flush=True)
                QTest.qWait(2500)
                measure("open_settings_ms", lambda: d.open_settings("Appearance"))
                QTest.qWait(350)
                settings = d.panels["Settings"].content
                material = settings.findChild(QComboBox, "glassStyle")
                measure("change_glass_ms", lambda: material.setCurrentText("Tinted"))
                QTest.qWait(250)
                measure("workspace_settings_ms", lambda: settings.select_page("Workspace"))
                d.panels["Settings"].close()
                QTest.qWait(350)
                measure("open_browser_ms", lambda: d.open("Air Browser"))
                browser = d.panels["Air Browser"].content
                page = Path(folder) / "page.html"
                page.write_text("<title>AirCursor local navigation check</title><p>Hello Windows</p>")
                server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=folder))
                threading.Thread(target=server.serve_forever, daemon=True).start()
                app.aboutToQuit.connect(server.shutdown)
                app.aboutToQuit.connect(server.server_close)
                begin = time.perf_counter()
                browser.address.setText(f"http://127.0.0.1:{server.server_port}/page.html")
                QTest.keyClick(browser.address, Qt.Key.Key_Return)
                tab = browser.current()
                while tab.title() != "AirCursor local navigation check" and time.perf_counter()-begin < 5:
                    QTest.qWait(15)
                assert tab.title() == "AirCursor local navigation check"
                metrics["local_navigation_ms"] = round((time.perf_counter()-begin)*1000, 2)
                assert len(ticks) >= 5
                gaps = sorted(1000 * (b-a) for a,b in zip(ticks,ticks[1:]))
                metrics["max_timer_gap_ms"] = round(gaps[-1], 2)
                print(json.dumps(metrics), flush=True)
                assert max(metrics.values()) < 5000, metrics
                d.close()
            except BaseException as error:
                import traceback
                traceback.print_exc()
                failed.append(error)
                app.quit()
        QTimer.singleShot(0, run)
        result = ui.main()
        faulthandler.cancel_dump_traceback_later()
        return int(bool(failed)) or result

if __name__ == "__main__":
    sys.exit(main())
