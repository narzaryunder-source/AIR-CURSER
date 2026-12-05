import os

import pytest

from aircursor_desktop import startup_settings
from aircursor_desktop.settings import Settings


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16"])
def test_windows_encoded_preferences_load_intact(tmp_path, monkeypatch, encoding):
    monkeypatch.setenv("AIRCURSOR_HOME", str(tmp_path))
    path = tmp_path / "settings.json"
    raw = '{"phone_ssid":"Café","remote_on":false}'.encode(encoding)
    path.write_bytes(raw)
    assert startup_settings.load_preferences().get("phone_ssid") == "Café"
    assert path.read_bytes() == raw


@pytest.mark.parametrize("raw", [b"", b" ", b'{"unfinished":', b"[]", b"\xff"])
def test_recovery_preserves_original_and_auth(tmp_path, monkeypatch, raw):
    monkeypatch.setenv("AIRCURSOR_HOME", str(tmp_path))
    path = tmp_path / "settings.json"
    auth = tmp_path / "workspace-auth.json"
    path.write_bytes(raw)
    auth.write_bytes(b"broken sign-in record")
    box = startup_settings.QMessageBox
    monkeypatch.setattr(box, "question", lambda *_: box.StandardButton.Yes)
    recovered = startup_settings.load_preferences()
    assert recovered.data == {}
    recovered.set(appearance="Dark")
    assert startup_settings.load_preferences().get("appearance") == "Dark"
    assert [p.read_bytes() for p in tmp_path.glob("settings-damaged-*.bak")] == [raw]
    assert auth.read_bytes() == b"broken sign-in record"
    with pytest.raises(ValueError):
        Settings(auth)


def test_cancel_and_failed_backup_preserve_preferences(tmp_path, monkeypatch):
    monkeypatch.setenv("AIRCURSOR_HOME", str(tmp_path))
    path = tmp_path / "settings.json"
    path.write_bytes(b"damaged")
    box = startup_settings.QMessageBox
    monkeypatch.setattr(box, "question", lambda *_: box.StandardButton.Cancel)
    assert startup_settings.load_preferences() is None
    monkeypatch.setattr(box, "question", lambda *_: box.StandardButton.Yes)
    def denied(*_):
        raise PermissionError("file in use")
    monkeypatch.setattr(os, "replace", denied)
    with pytest.raises(PermissionError):
        startup_settings.load_preferences()
    assert path.read_bytes() == b"damaged"
    assert list(tmp_path.glob("*.bak")) == []


def test_repaired_during_prompt(tmp_path, monkeypatch):
    monkeypatch.setenv("AIRCURSOR_HOME", str(tmp_path))
    path = tmp_path / "settings.json"
    path.write_bytes(b"broken")
    def repaired(*_):
        path.write_bytes(b'{"phone_ssid":"saved"}')
        return startup_settings.QMessageBox.StandardButton.Yes
    monkeypatch.setattr(startup_settings.QMessageBox, "question", repaired)
    assert startup_settings.load_preferences().get("phone_ssid") == "saved"
    assert list(tmp_path.glob("*.bak")) == []
