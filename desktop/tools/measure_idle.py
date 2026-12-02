"""Measure a quiet workspace or Air macOS with fresh data on the same Windows machine."""

import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

import psutil


def main(source, mode):
    sys.path.insert(0, str(source))
    from PySide6.QtCore import QCoreApplication, QEvent, QEventLoop, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from aircursor_desktop.settings import Settings
    from aircursor_desktop.ui import Desktop

    app = QApplication([])
    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        os.environ["AIRCURSOR_HOME"] = folder
        settings = Settings()
        settings.set(auto_switch=False, restore=False, low_memory=mode != "standard")
        d = Desktop(settings)
        d.start()
        if mode == "desktop":
            d.enable_desktop_mode()
        QTest.qWait(1000)
        if mode == "desktop":
            assert d.desktop_mode and d.desktop_mode.enabled
        root = psutil.Process()
        processes = [root, *root.children(recursive=True)]

        def cpu():
            total = 0.0
            for process in processes:
                with process.oneshot():
                    t = process.cpu_times()
                    total += t.user + t.system
            return total

        before_cpu = cpu()
        before = perf_counter()
        interval = QEventLoop()
        QTimer.singleShot(5000, interval.quit)
        interval.exec()
        elapsed = perf_counter() - before
        cpu_percent = (cpu() - before_cpu) / elapsed * 100
        memory = sum(process.memory_info().rss for process in processes) / 2**20
        print(json.dumps({"mode": mode, "working_set_mib": round(memory, 1),
                          "cpu_percent_of_one_core": round(cpu_percent, 2),
                          "physical_ram_mib": round(psutil.virtual_memory().total / 2**20),
                          "processes": len(processes)}), flush=True)
        d.close()
        if d.desktop_mode:
            d.desktop_mode.process.waitForFinished(1500)
        d.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("standard", "low", "desktop"))
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    options = parser.parse_args()
    main(options.source, options.mode)
