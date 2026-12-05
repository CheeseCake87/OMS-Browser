"""An optional PIN asked for before OMS Browser opens.

The PIN is saved only as a salted scrypt hash in ``settings.json``. It stops
someone opening OMS Browser on a computer that's already unlocked; it doesn't
encrypt the profile data, so anyone who can read the data folder can still
copy the signed-in sessions. Keep the data folder on an encrypted drive too.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

from PySide6.QtCore import QRegularExpression, QTimer
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

MIN_LENGTH = 4
MAX_LENGTH = 32

# scrypt cost settings, saved with each hash so they can change later.
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1

# Seconds to wait after each wrong PIN: 1, 2, 4, … up to this.
MAX_DELAY = 30


def hash_pin(pin: str) -> str:
    """Hash a PIN for saving.

    :param pin: The PIN as typed.
    :type pin: str
    :return: ``scrypt$n$r$p$salt$hash``, with salt and hash in hex.
    :rtype: str
    """
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        pin.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P
    )
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${digest.hex()}"


def check_pin(pin: str, saved: str) -> bool:
    """Whether a typed PIN matches a saved hash.

    :param pin: The PIN as typed.
    :type pin: str
    :param saved: A hash made by :func:`hash_pin`.
    :type saved: str
    :return: True if the PIN matches; False if not, or if the saved hash
        can't be read.
    :rtype: bool
    """
    try:
        scheme, n, r, p, salt, digest = saved.split("$")
        if scheme != "scrypt":
            return False
        expected = bytes.fromhex(digest)
        actual = hashlib.scrypt(
            pin.encode(),
            salt=bytes.fromhex(salt),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
        )
    except ValueError:
        return False
    return hmac.compare_digest(actual, expected)


def pin_edit(placeholder: str) -> QLineEdit:
    """A hidden, digits-only box for typing a PIN.

    :param placeholder: Text shown while the box is empty.
    :type placeholder: str
    :return: The box.
    :rtype: QLineEdit
    """
    edit = QLineEdit()
    edit.setEchoMode(QLineEdit.EchoMode.Password)
    edit.setPlaceholderText(placeholder)
    edit.setMaxLength(MAX_LENGTH)
    edit.setValidator(
        QRegularExpressionValidator(QRegularExpression(rf"\d{{0,{MAX_LENGTH}}}"))
    )
    return edit


def dialog_layout(dialog: QDialog, form: QVBoxLayout, ok_text: str) -> QPushButton:
    """Lay out a PIN dialog: the form, then Cancel and OK buttons.

    :param dialog: The dialog to lay out.
    :type dialog: QDialog
    :param form: The dialog's labels and boxes.
    :type form: QVBoxLayout
    :param ok_text: The text on the OK button.
    :type ok_text: str
    :return: The OK button.
    :rtype: QPushButton
    """
    cancel_btn = QPushButton("Cancel" if ok_text != "Unlock" else "Quit")
    cancel_btn.clicked.connect(dialog.reject)
    ok_btn = QPushButton(ok_text)
    ok_btn.setDefault(True)
    ok_btn.clicked.connect(dialog.accept)
    buttons = QHBoxLayout()
    buttons.setSpacing(10)
    buttons.addWidget(cancel_btn, 1)
    buttons.addWidget(ok_btn, 1)

    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(20, 20, 20, 20)
    layout.setSpacing(20)
    layout.addLayout(form)
    layout.addLayout(buttons)
    layout.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
    dialog.setStyleSheet("QLineEdit { padding: 8px 10px; min-width: 260px; }")
    return ok_btn


class UnlockDialog(QDialog):
    """Asks for the PIN before OMS Browser opens.

    Each wrong PIN locks the box for longer (1, 2, 4, … up to
    :data:`MAX_DELAY` seconds), to slow down guessing.

    :param pin_hash: The saved PIN hash.
    :type pin_hash: str
    :param parent: The parent window, if any.
    :type parent: QWidget | None
    """

    def __init__(self, pin_hash: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("OMS Browser")
        self.pin_hash = pin_hash
        self.failures = 0
        self.wait_left = 0

        self.pin_edit = pin_edit("PIN")
        self.message = QLabel()
        self.message.setStyleSheet("color: #d32f2f;")
        self.message.setVisible(False)

        form = QVBoxLayout()
        form.setSpacing(8)
        form.addWidget(QLabel("Enter your PIN to open OMS Browser"))
        form.addWidget(self.pin_edit)
        form.addWidget(self.message)
        self.ok_btn = dialog_layout(self, form, "Unlock")

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.tick)

    def accept(self) -> None:
        """Open the app if the PIN is right; otherwise make the user wait.

        :rtype: None
        """
        if self.wait_left:
            return
        if check_pin(self.pin_edit.text(), self.pin_hash):
            super().accept()
            return
        self.failures += 1
        self.pin_edit.clear()
        self.wait_left = min(2 ** (self.failures - 1), MAX_DELAY)
        self.pin_edit.setEnabled(False)
        self.ok_btn.setEnabled(False)
        self.show_wait()
        self.timer.start()

    def tick(self) -> None:
        """Count down the wait after a wrong PIN.

        :rtype: None
        """
        self.wait_left -= 1
        if self.wait_left > 0:
            self.show_wait()
            return
        self.timer.stop()
        self.message.setText("Wrong PIN. Try again.")
        self.pin_edit.setEnabled(True)
        self.ok_btn.setEnabled(True)
        self.pin_edit.setFocus()

    def show_wait(self) -> None:
        """Show how long until the PIN can be tried again.

        :rtype: None
        """
        unit = "second" if self.wait_left == 1 else "seconds"
        self.message.setText(f"Wrong PIN. Try again in {self.wait_left} {unit}.")
        self.message.setVisible(True)


class SetPinDialog(QDialog):
    """Asks for a new PIN twice.

    After the dialog is accepted, :attr:`pin_hash` holds the new PIN's hash.

    :param parent: The parent window, if any.
    :type parent: QWidget | None
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Set PIN")
        self.pin_hash: str | None = None

        self.new_edit = pin_edit(f"New PIN ({MIN_LENGTH}–{MAX_LENGTH} digits)")
        self.confirm_edit = pin_edit("Type it again")
        self.message = QLabel()
        self.message.setStyleSheet("color: #d32f2f;")
        self.message.setVisible(False)
        note = QLabel(
            "If you forget your PIN, open settings.json in the default data "
            "folder and change the \"pin_hash\" value to null."
        )
        note.setWordWrap(True)

        form = QVBoxLayout()
        form.setSpacing(8)
        form.addWidget(QLabel("PIN to open OMS Browser"))
        form.addWidget(self.new_edit)
        form.addWidget(self.confirm_edit)
        form.addWidget(self.message)
        form.addWidget(note)
        dialog_layout(self, form, "Set PIN")

    def accept(self) -> None:
        """Check the PIN, then hash it and close the dialog.

        :rtype: None
        """
        pin = self.new_edit.text()
        if len(pin) < MIN_LENGTH:
            error = f"The PIN must be at least {MIN_LENGTH} digits."
        elif pin != self.confirm_edit.text():
            error = "The PINs don't match."
        else:
            self.pin_hash = hash_pin(pin)
            super().accept()
            return
        self.message.setText(error)
        self.message.setVisible(True)
