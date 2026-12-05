"""Interactive recovery for the ordinary Windows preferences file only."""
import os
from pathlib import Path
import tempfile

from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QMessageBox

from .settings import Settings, data_dir


def load_preferences():
    path = Path(data_dir()) / "settings.json"
    try:
        return Settings(path)
    except ValueError:
        pass

    choice = QMessageBox.question(
        None, "Recover AirCursor settings",
        f"AirCursor cannot read {path}.\n\n"
        "Keep the damaged file as settings-damaged-*.json.bak in the same folder "
        "and open with fresh preferences? Your workspace sign-in stays in place.",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
        QMessageBox.StandardButton.Cancel,
    )
    if choice != QMessageBox.StandardButton.Yes:
        return None

    lock = QLockFile(str(path) + ".recovery.lock")
    if not lock.tryLock(1000):
        raise OSError("Settings recovery is already in progress. Reopen AirCursor to try again.")
    try:
        # Another launch or a manual repair may have restored the file during the prompt.
        try:
            return Settings(path)
        except ValueError:
            pass
        fd, backup = tempfile.mkstemp(prefix="settings-damaged-", suffix=".json.bak", dir=path.parent)
        os.close(fd)
        try:
            os.replace(path, backup)
        except OSError:
            os.unlink(backup)
            raise
        return Settings(path)
    finally:
        lock.unlock()
