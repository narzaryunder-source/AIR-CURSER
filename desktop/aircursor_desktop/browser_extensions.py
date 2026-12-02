"""User-managed local Chromium extensions for an ordinary browser profile."""

import json
from pathlib import Path

from PySide6.QtWidgets import QDialog, QFileDialog, QListWidget, QVBoxLayout

from .widgets import button, confirm, label, row


def extension_manifest(folder):
    with (Path(folder) / "manifest.json").open("rb") as source:
        raw = source.read(256 * 1024 + 1)
    if len(raw) > 256 * 1024:
        raise ValueError("The extension manifest exceeds 256 KiB.")
    manifest = json.loads(raw)
    if not isinstance(manifest, dict) or manifest.get("manifest_version") not in (2, 3):
        raise ValueError("Choose an unpacked Chromium extension with a compatible manifest.")
    return manifest


def show_extensions(browser):
    browser.prepare_normal_profile()
    manager = browser.normal.extensionManager()
    dialog = QDialog(browser)
    dialog.setWindowTitle("Air Browser extensions")
    dialog.resize(580, 360)
    layout = QVBoxLayout(dialog)
    advice = label("Install compatible unpacked extensions from publishers you trust. Enable them for the current browser session.")
    advice.setWordWrap(True)
    layout.addWidget(advice)
    listing = QListWidget()
    layout.addWidget(listing, 1)
    status = label("")
    status.setWordWrap(True)
    layout.addWidget(status)
    items = []

    def refresh():
        identifier = items[listing.currentRow()].id() if 0 <= listing.currentRow() < len(items) else None
        listing.clear()
        items[:] = [ext for ext in manager.extensions() if ext.isInstalled()]
        for ext in items:
            state = "Enabled" if ext.isEnabled() else "Disabled"
            listing.addItem(f"{ext.name()} · {state}")
        if items:
            listing.setCurrentRow(next((i for i, ext in enumerate(items) if ext.id() == identifier), 0))

    def install():
        folder = QFileDialog.getExistingDirectory(dialog, "Select unpacked extension")
        if not folder:
            return
        try:
            manifest = extension_manifest(folder)
        except (OSError, ValueError) as exc:
            status.setText(str(exc))
            return
        permissions = [str(entry)[:120] for field in ("permissions", "host_permissions")
                       if isinstance(values := manifest.get(field), list) for entry in values[:10]]
        details = ", ".join(permissions) or "No explicit permissions listed"
        name = str(manifest.get("name") or Path(folder).name)[:160]
        if confirm(dialog, "Install browser extension?",
                   f"{name}\n\nDeclared permissions: {details}\n\n"
                   "Extensions can read or change pages they are allowed to access. "
                   "Install only if you trust the publisher."):
            manager.installExtension(folder)

    def toggle():
        i = listing.currentRow()
        if i < 0:
            return
        ext = items[i]
        if ext.isEnabled() or confirm(dialog, "Enable browser extension?", f"Allow {ext.name()} to run in regular tabs?"):
            manager.setExtensionEnabled(ext, not ext.isEnabled())
            refresh()

    def remove():
        i = listing.currentRow()
        if i >= 0 and confirm(dialog, "Remove browser extension?", f"Remove {items[i].name()} from this browser profile?"):
            manager.uninstallExtension(items[i])

    def completed(ext):
        status.setText(ext.error() or f"Updated {ext.name()}.")
        refresh()

    row(layout, button("Add unpacked…", install), button("Enable or disable", toggle),
        button("Remove…", remove), button("Done", dialog.accept))
    manager.installFinished.connect(completed)
    manager.uninstallFinished.connect(completed)
    refresh()
    try:
        dialog.exec()
    finally:
        manager.installFinished.disconnect(completed)
        manager.uninstallFinished.disconnect(completed)
        dialog.deleteLater()
