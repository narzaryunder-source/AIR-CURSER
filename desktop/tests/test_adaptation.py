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


@pytest.fixture
def desktop(tmp_path, monkeypatch):
    if os.name != "nt" and not os.getenv("DISPLAY"):
        monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from aircursor_desktop.ui import Desktop
    app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("AIRCURSOR_HOME", str(tmp_path))
    desk = Desktop(Settings())
    desk.locked = False
    try:
        yield desk
    finally:
        desk.close()
        app.processEvents()


def test_return_to_automatic_profile(desktop):
    combo = desktop.open("Settings").controls.profile
    combo.setCurrentText("Quality")
    assert desktop.s.get("profile") == "Quality"
    desktop.update_session_tuning(False, True)
    assert not desktop.conserving_cpu()
    combo.setCurrentText("Automatic")
    assert desktop.conserving_cpu()
    assert Settings().get("profile") is None


def test_memory_change_rechecks_open_browser(desktop):
    from PySide6.QtWebEngineWidgets import QWebEngineView
    browser = desktop.open("Air Browser", activate=False)
    browser._view_type = QWebEngineView  # Exercise the open-engine timer without networking.
    browser.sleeper.stop()
    desktop.update_session_tuning(True, False)
    assert browser.lightweight is True
    assert browser.sleeper.isActive()


def test_end_check_clears_visible_report(desktop):
    controls = desktop.open("Settings").controls
    desktop.background = False
    desktop.adaptation_report = "Connection check complete"
    desktop.refresh_control()
    assert "Connection check complete" in controls.metrics.text()
    desktop.end_adaptation()
    assert "Connection check complete" not in controls.metrics.text()


def test_unknown_power_supply(monkeypatch):
    from aircursor_desktop import adaptation
    battery = SimpleNamespace(power_plugged=None, percent=14)
    monkeypatch.setattr(adaptation.psutil, "sensors_battery", lambda: battery)
    monkeypatch.setattr(adaptation.psutil, "cpu_percent", lambda **kwargs: 20)
    reading = adaptation.sample_resources()
    assert not reading.low_battery
    assert reading.power == "Power status unavailable"


def test_hide_continues_and_lock_discards_pending_reading(desktop, monkeypatch):
    from PySide6.QtWidgets import QPushButton
    from aircursor_desktop.desktop_mode import DesktopMode
    desktop.desktop_mode = DesktopMode(desktop)
    pending = []
    monkeypatch.setattr(desktop.work, "run", lambda task, done, failed: pending.append(done))
    desktop.start_adaptation()
    dialog = desktop.adaptation
    next(b for b in dialog.findChildren(QPushButton) if b.text() == "Use workspace now").click()
    assert not dialog.isVisible() and dialog.timer.isActive()
    pending.pop()(Sample(2, 6, 8, False, "Plugged in"))
    assert len(dialog.samples) == 1
    dialog.next_sample = 0
    dialog.tick()
    desktop.suspend_workspace()
    pending.pop()(Sample(100, .25, 8, True, "Battery"))
    assert not dialog.timer.isActive() and desktop.adaptation is None
    assert len(dialog.samples) == 1 and not desktop.session_memory


def test_last_second_caption(desktop, monkeypatch):
    from aircursor_desktop import adaptation
    dialog = adaptation.Adaptation(desktop)
    dialog.show()
    dialog.pending = True
    monkeypatch.setattr(adaptation.time, "monotonic", lambda: dialog.started + 29.2)
    dialog.tick()
    try:
        assert dialog.progress.format() == "1 second remaining"
    finally:
        dialog.stop()
