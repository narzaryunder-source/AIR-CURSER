"""Optional workspace authentication, shared by the desktop and standalone browser."""
from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import QLockFile, Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QInputDialog,
                               QLineEdit, QMessageBox, QVBoxLayout)

from . import second_factor, session, trust
from .lock import PasswordLock
from .settings import Settings
from .widgets import confirm, label, password


class Gate:
    def __init__(self, folder):
        self.path = Path(folder) / "workspace-auth.json"

    @contextmanager
    def state(self):
        lock = QLockFile(str(self.path) + ".lock")
        if not lock.tryLock(150):
            raise ValueError("Another AirCursor sign-in is in progress. Try again.")
        try:
            yield Settings(str(self.path))
        finally:
            lock.unlock()

    def required(self):
        return self.path.exists()

    def trusted(self):
        with self.state() as s:
            return trust.active(s)

    def revoke(self):
        if self.required():
            with self.state() as s:
                if s.get("trusted_logon"):
                    s.set(trusted_logon=None)

    def verify(self, master, code, *, use_code=False, remember=False):
        with self.state() as s:
            lock = PasswordLock(s)
            if not lock.has_password or not session.interactive_desktop():
                raise ValueError("Sign in to your Windows account to continue.")
            if use_code:
                if not second_factor.alternative(s):
                    raise ValueError("The master password is required.")
            elif not lock.check(master):
                wait = lock.wait_left()
                raise ValueError(f"Try again in {wait} seconds." if wait else "Incorrect master password.")
            result = None
            if use_code or (s.get("phone_factor") and not second_factor.alternative(s)):
                result = second_factor.verify(s, code)
            if remember and result in (None, "verified"):
                trust.remember(s)
            return s.get("password")["hash"], s.get("phone_factor", {}).get("secret")

    def challenge(self, parent=None, *, management=False):
        with self.state() as s:
            factor = bool(s.get("phone_factor"))
            alternative = second_factor.alternative(s)
        dlg = QDialog(parent)
        dlg.setWindowTitle("AirCursor sign-in")
        layout = QVBoxLayout(dlg)
        method = QComboBox()
        method.addItem("Master password")
        if alternative and not management:
            method.addItem("Authenticator or recovery code")
        layout.addWidget(method)
        secret = password("Master password")
        code = password("Authenticator or recovery code")
        layout.addWidget(secret)
        layout.addWidget(code)
        def fields():
            secret.setVisible(method.currentIndex() == 0)
            code.setVisible(method.currentIndex() == 1 or (factor and not alternative))
        method.currentIndexChanged.connect(fields)
        fields()
        remember = QCheckBox("Trust this Windows logon for up to eight hours")
        remember.setVisible(not management)
        layout.addWidget(remember)
        message = label("")
        layout.addWidget(message)
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        layout.addWidget(actions)
        result = []
        def submit():
            try:
                revision = self.verify(secret.text(), code.text(), use_code=method.currentIndex()==1,
                                       remember=remember.isChecked() and not management)
            except (OSError, ValueError) as exc:
                message.setText(str(exc))
                secret.clear()
                code.clear()
                return
            result.append(revision)
            dlg.accept()
        actions.accepted.connect(submit)
        actions.rejected.connect(dlg.reject)
        dlg.exec()
        secret.clear()
        code.clear()
        dlg.deleteLater()
        return result[0] if result else None

    def configure(self, parent):
        from .auth_dialogs import enroll, show_recovery

        try:
            existing = self.required()
            revision = self.challenge(parent, management=True) if existing else None
            if existing and not revision:
                return
            if existing:
                choice, ok = QInputDialog.getItem(parent, "Workspace sign-in", "Manage protection",
                    ["Change master password", "Enroll or replace authenticator", "Disable workspace sign-in"],
                    editable=False)
                if not ok:
                    return
            else:
                choice = "Set master password"

            if choice.startswith(("Set", "Change")):
                value, ok = QInputDialog.getText(parent, choice, "Master password (at least 15 characters)",
                                                QLineEdit.EchoMode.Password)
                if not ok:
                    return
                repeat, ok = QInputDialog.getText(parent, choice, "Confirm master password", QLineEdit.EchoMode.Password)
                if not ok:
                    return
            elif choice.startswith("Enroll"):
                import getpass
                seed, recovery = second_factor.enrollment()
                answer = enroll(parent, second_factor.enrollment_uri(seed, getpass.getuser()))
                if answer is None:
                    return
            elif not confirm(parent, "Disable workspace sign-in?", "Allow entry from your signed-in Windows account?"):
                return
            with self.state() as s:
                current = (s.get("password", {}).get("hash"), s.get("phone_factor", {}).get("secret"))
                if (existing and revision != current) or (not existing and self.required()):
                    raise ValueError("Workspace protection changed. Open the settings again.")
                if not parent.isVisible() or not session.interactive_desktop():
                    return
                if choice.startswith(("Set", "Change")):
                    PasswordLock(s).set_password(value, repeat)
                elif choice.startswith("Enroll"):
                    second_factor.enable(s, seed, recovery, answer[0], allow_alternative=answer[1])
                else:
                    s.clear()
            if choice.startswith("Enroll"):
                show_recovery(parent, recovery)
            else:
                QMessageBox.information(parent, "Workspace sign-in", "Workspace sign-in settings saved.")
        except (OSError, ValueError) as exc:
            QMessageBox.warning(parent, "Workspace sign-in", str(exc))
