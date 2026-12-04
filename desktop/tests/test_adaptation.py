import os
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication

from aircursor_desktop.adaptation import Sample, recommendation
from aircursor_desktop.settings import Settings


@pytest.mark.parametrize("cpu,free,total,battery,expected", [
    (80, 5, 8, False, (False, True)),
    (7, 1, 16, False, (True, False)),
    (3, 3, 4, False, (True, False)),
    (20, 9, 16, True, (False, True)),
    (30, 5, 8, False, (False, False)),
])
def test_decide_from_readings(cpu, free, total, battery, expected):
    data = Sample(cpu, free, total, battery, "test")
    assert recommendation([data, data]) is None
    assert recommendation([data, Sample(99, .3, total, True, "test"), data]) == expected


def test_session_tuning_and_cancel(tmp_path, monkeypatch):
    if os.name != "nt" and not os.getenv("DISPLAY"):
        monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from aircursor_desktop.ui import Desktop
    app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("AIRCURSOR_HOME", str(tmp_path))
    d = Desktop(Settings())
    d.locked = False
    d.desktop_mode = SimpleNamespace(enabled=True)
    pending = []
    monkeypatch.setattr(d.work, "run", lambda task, done, failed: pending.append(done))
    try:
        d.start_adaptation()
        dialog = d.adaptation
        assert dialog.isVisible() and not dialog.isModal() and len(pending) == 1
        d.start_adaptation()
        assert d.adaptation is dialog
        d.end_adaptation()
        pending.pop()(Sample(100, 0.5, 8, True, "Battery"))
        assert not dialog.samples and not d.session_busy
        d.start_adaptation()
        d.finish_adaptation(d.adaptation, (True, True))
        assert d.low_memory and d.conserving_cpu() and not d.effects()
        assert d.refresh_interval() == 30_000
        assert d.s.get("low_memory") is None and d.s.get("profile") is None
        d.preference("low_memory", False)
        d.profile("Quality")
        assert not d.low_memory and not d.conserving_cpu() and d.browser_memory_override() is None
        d.end_adaptation()
        assert not d.session_busy and not d.session_memory and d.s.get("profile") == "Quality"
    finally:
        d.desktop_mode = None
        d.close()
        app.processEvents()
