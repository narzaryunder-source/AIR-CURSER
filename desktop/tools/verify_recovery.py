"""Check emergency return and automatic recovery using real native processes."""

import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def worker(scenario):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QWidget
    from aircursor_desktop.settings import Settings
    from aircursor_desktop.ui import Desktop

    app = QApplication([])
    settings = Settings()
    settings.set(start_fullscreen=False, restore=False, auto_switch=False, low_memory=True)
    desktop = Desktop(settings)
    desktop.start()
    desktop.enable_desktop_mode()
    mode = desktop.desktop_mode
    started = time.monotonic()
    announced = False
    probe = None
    switched_at = 0.0
    to_windows = None
    return_at = 0.0

    def tick():
        nonlocal announced, probe, switched_at, to_windows, return_at
        if scenario == "conflict":
            if not mode.requested:
                assert not mode.enabled and not desktop.isFullScreen()
                print("conflict handled", flush=True)
                desktop.close()
            return
        if mode.enabled and mode.last_ack > started and not announced:
            announced = True
            print(json.dumps({"hwnd": int(desktop.winId())}), flush=True)
            if scenario in {"hang", "emergency_hang"}:
                time.sleep(20)
            if scenario == "crash":
                os._exit(71)
            if scenario == "watchdog":
                mode.process.kill()
            if scenario == "roundtrip":
                desktop.open("Air Browser").add()
                desktop.open("Settings")
                probe = QWidget()
                probe.setWindowTitle("External window used by the integration test")
                probe.show()
                probe.activateWindow()
                return
        if scenario == "roundtrip" and probe is not None:
            if not switched_at:
                desktop.sync_taskbar()
                for band in mode.bands.values():
                    assert band.isVisible()
                switched_at = time.perf_counter()
                desktop.switch_to_windows()
                return
            if to_windows is None and desktop.isMinimized():
                to_windows = time.perf_counter() - switched_at
                assert not mode.bands and probe.isVisible()
                return_at = time.perf_counter()
                desktop.toggle_workspace()
                return
            if (to_windows is not None and mode.enabled and not desktop.isMinimized()
                    and desktop.panels["Settings"].isVisible()
                    and desktop.panels["Air Browser"].isVisible()):
                to_air = time.perf_counter() - return_at
                assert probe.isVisible() and desktop.panels["Air Browser"].content.tabs.count() == 2
                assert to_windows < 2 and to_air < 2, (to_windows, to_air)
                print(json.dumps({"to_windows_ms":round(to_windows * 1000),
                                  "back_to_aircursor_ms":round(to_air * 1000)}), flush=True)
                desktop.close()
            return
        if announced and not mode.enabled:
            assert desktop.isMinimized() and not mode.bands and not mode.secondary
            print("desktop returned", flush=True)
            desktop.close()

    timer = QTimer(interval=100)
    timer.timeout.connect(tick)
    timer.start()
    QTimer.singleShot(18000, app.quit)
    return app.exec()


def emergency():
    user = ctypes.windll.user32
    for key in (0x11, 0x12, 0x10, 0x08):
        user.keybd_event(key, 0, 0, 0)
    for key in (0x08, 0x10, 0x12, 0x11):
        user.keybd_event(key, 0, 2, 0)


def verify(scenario, folder):
    env = dict(os.environ, AIRCURSOR_HOME=folder)
    with subprocess.Popen([sys.executable, __file__, scenario], env=env, stdout=subprocess.PIPE, text=True) as proc:
        lines = queue.Queue()
        thread = threading.Thread(target=lambda: [lines.put(line.strip()) for line in proc.stdout], daemon=True)
        thread.start()
        try:
            first = lines.get(timeout=12)
            if scenario == "conflict":
                assert first == "conflict handled", first
                assert proc.wait(timeout=7) == 0
                print("Hotkey conflict leaves standard mode available.", flush=True)
                return
            hwnd = json.loads(first)["hwnd"]
            started = time.monotonic()
            if scenario.startswith("emergency"):
                time.sleep(0.08)
                emergency()
            if scenario == "roundtrip":
                print(lines.get(timeout=10), flush=True)
                expected = 0
            elif scenario in {"emergency", "watchdog"}:
                assert lines.get(timeout=10) == "desktop returned"
                expected = 0
            else:
                expected = 71 if scenario == "crash" else 70
            assert proc.wait(timeout=10) == expected
            assert not ctypes.windll.user32.IsWindow(wintypes.HWND(hwnd))
            print(json.dumps({"recovery": scenario, "milliseconds": round((time.monotonic() - started) * 1000)}),
                  flush=True)
        finally:
            if proc.poll() is None:
                proc.kill()


def main():
    user = ctypes.windll.user32
    identifier = 0x61
    assert user.RegisterHotKey(None, identifier, 0x4007, 0x08)
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            verify("conflict", folder)
    finally:
        user.UnregisterHotKey(None, identifier)

    for scenario in ("emergency", "watchdog", "crash", "hang", "emergency_hang", "roundtrip"):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            verify(scenario, folder)
        # The watchdog exits after observing its parent's process handle.
        time.sleep(0.3)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        sys.exit(worker(sys.argv[1]))
    main()
