import os
import time

import pytest
from PySide6.QtGui import QColor, QImage

from aircursor_desktop import artwork, second_factor, session, trust
from aircursor_desktop.lock import PasswordLock
from aircursor_desktop.workspace_auth import Gate


def test_imported_art_survives_removing_original(tmp_path, monkeypatch):
    monkeypatch.setenv("AIRCURSOR_HOME", str(tmp_path))
    image = QImage(128, 72, QImage.Format.Format_RGB32)
    image.fill(QColor("#467fb0"))
    original = tmp_path / "my-background.png"
    assert image.save(str(original))
    scene = artwork.import_picture(original)
    icon = artwork.import_picture(original, icon=True)
    original.unlink()
    assert artwork.personal(scene)
    assert QImage(artwork.scene_path(scene)).size() == image.size()
    assert QImage(artwork.scene_path(scene, True)).width() < image.width()
    assert (artwork.art_folder() / (icon + ".png")).is_file()
    assert not artwork.personal("../" + scene)
    original.write_bytes(b"invalid image")
    with pytest.raises(ValueError):
        artwork.import_picture(original)


def test_master_code_replay_recovery_and_required_factor(tmp_path, monkeypatch):
    gate = Gate(tmp_path)
    assert not gate.required()
    if os.name != "nt":
        monkeypatch.setattr(trust, "protect", lambda data, decrypt=False: data)
    monkeypatch.setattr(session, "interactive_desktop", lambda: True)
    secret, recovery = second_factor.enrollment()
    master = "test-only master passphrase"
    current = int(time.time()) // 30
    with gate.state() as s:
        PasswordLock(s).set_password(master)
        second_factor.enable(s, secret, recovery, second_factor.code(secret, current - 1))
    assert gate.verify("", second_factor.code(secret, current), use_code=True)
    with pytest.raises(ValueError, match="fresh"):
        gate.verify("", second_factor.code(secret, current), use_code=True)
    with gate.state() as s:
        s.set(factor_retry=None, phone_factor={**s.get("phone_factor"), "alternative": False})
    with pytest.raises(ValueError, match="password"):
        gate.verify("", recovery[0], use_code=True)
    assert gate.verify(master, recovery[0], remember=True)
    with pytest.raises(ValueError, match="fresh"):
        gate.verify(master, recovery[0])
    assert not gate.trusted()
    monkeypatch.setattr(session, "interactive_desktop", lambda: False)
    with pytest.raises(ValueError, match="Windows account"):
        gate.verify(master, recovery[1])


@pytest.mark.skipif(os.name != "nt", reason="Windows DPAPI and logon identity")
def test_windows_trusted_login_lifecycle(tmp_path, monkeypatch):
    monkeypatch.setattr(session, "interactive_desktop", lambda: True)
    gate = Gate(tmp_path)
    master = "native test-only passphrase"
    with gate.state() as s:
        PasswordLock(s).set_password(master)
    gate.verify(master, "", remember=True)
    assert Gate(tmp_path).trusted()
    gate.revoke()
    assert not Gate(tmp_path).trusted()
