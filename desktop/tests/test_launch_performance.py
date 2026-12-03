import os
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from aircursor_desktop import memory, session
from aircursor_desktop.settings import Settings


@pytest.mark.parametrize("total,available,choice,expected", [
    (4, 3, None, True), (8, 1, None, True), (8, 4, None, False),
    (4, 1, False, False), (16, 8, True, True),
])
def test_automatic_mode_respects_available_memory(tmp_path, monkeypatch, total, available, choice, expected):
    settings = Settings(str(tmp_path / "profile.json"))
    settings.set(low_memory=choice)
    monkeypatch.setattr(memory, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(memory.psutil, "virtual_memory", lambda: SimpleNamespace(total=total*2**30, available=available*2**30))
    assert memory.low_memory(settings) is expected


def test_shell_loads_and_releases_only_the_requested_overlay(tmp_path, monkeypatch):
    if os.name != "nt" and not os.getenv("DISPLAY"):
        monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from aircursor_desktop.ui import Desktop
    monkeypatch.setattr(session, "interactive_desktop", lambda: True)
    app = QApplication.instance() or QApplication([])
    desk = Desktop(Settings(str(tmp_path / "profile.json")))
    desk.work.run = lambda *_: None
    try:
        desk.show()
        root = desk.view.rootObject()
        names = {"spotlight": "search", "launcher": "launcher", "quick": "quick", "overview": "overview"}
        loaders = {name: root.findChild(QObject, ident + "Loader") for name, ident in names.items()}
        assert all(item.property("item") is None for item in loaders.values())
        for name, loader in loaders.items():
            desk.show_overlay(name)
            QTest.qWait(20)
            assert loader.property("item") and loader.width() > 0 and loader.height() > 0
            assert all(item.property("item") is None for key, item in loaders.items() if key != name)
            desk.show_overlay(name)
            assert loader.property("item") is None
    finally:
        desk.close()
        app.processEvents()
