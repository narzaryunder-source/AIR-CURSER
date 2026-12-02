"""Install, enable, disable and remove a harmless local browser extension."""

import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aircursor_desktop.browser import Browser
from aircursor_desktop.browser_extensions import extension_manifest
from aircursor_desktop.settings import Settings


def wait_for(check):
    for _ in range(150):
        if check():
            return
        QTest.qWait(20)
    assert check()


def main():
    app = QApplication([])
    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        os.environ["AIRCURSOR_HOME"] = folder
        source = Path(folder) / "extension"
        source.mkdir()
        (source / "manifest.json").write_text(
            json.dumps({"name": "AirCursor test", "version": "1.0", "manifest_version": 3}),
            encoding="utf-8",
        )
        assert extension_manifest(source)["name"] == "AirCursor test"
        browser = Browser(Settings())
        browser.prepare_normal_profile()
        manager = browser.normal.extensionManager()
        installed = []
        manager.installFinished.connect(lambda ext: installed.append((ext.id(), ext.isInstalled(), ext.error())))
        manager.installExtension(str(source))
        wait_for(lambda: installed)
        identifier, success, error = installed[0]
        assert success, error

        def test_extension():
            return next(ext for ext in manager.extensions() if ext.id() == identifier)

        assert not test_extension().isEnabled()
        manager.setExtensionEnabled(test_extension(), True)
        wait_for(lambda: test_extension().isEnabled())
        manager.setExtensionEnabled(test_extension(), False)
        wait_for(lambda: not test_extension().isEnabled())
        removed = []
        manager.uninstallFinished.connect(lambda ext: removed.append(ext.error()))
        manager.uninstallExtension(test_extension())
        wait_for(lambda: removed)
        assert not removed[0], removed[0]
        wait_for(lambda: not any(info.id() == identifier for info in manager.extensions()))
        browser.deleteLater()
        QTest.qWait(100)
        print("Installed, enabled, disabled and removed a real unpacked browser extension.")


if __name__ == "__main__":
    main()
