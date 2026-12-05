"""Settings dialog: profile data folder, default start page and startup PIN."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import can_write
from .pin import SetPinDialog
from .profiles import DEFAULT_URL
from .settings import Settings, cloud_service, has_profiles, is_inside, normalize_url

SYNC_WARNING = (
    "Don't keep this folder in OneDrive, iCloud Drive, Dropbox, Google Drive "
    "or any other synced or backed-up folder. It holds your signed-in "
    "sessions, and anyone with a copy of it can use them without a password "
    "or MFA. To protect it fully, choose a folder on an encrypted drive, such as a "
    "BitLocker, FileVault or VeraCrypt volume. In simple terms, make sure your computer drive "
    "is encrypted, and don't share this folder around - like, email it or something."
)


class SettingsDialog(QDialog):
    """Lets the user choose the profile data folder, default start page and
    startup PIN.

    A new data folder takes effect the next time the app starts, when the
    current profiles can be moved there safely (nothing has them open).

    :param settings: The settings to show and update.
    :type settings: Settings
    :param data_dir: The data folder in use now.
    :type data_dir: Path
    :param default_dir: The default data folder.
    :type default_dir: Path
    :param parent: The parent window, if any.
    :type parent: QWidget | None
    """

    def __init__(
        self,
        settings: Settings,
        data_dir: Path,
        default_dir: Path,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.settings = settings
        self.data_dir = data_dir
        self.default_dir = default_dir
        # Set when the data folder changes, so the app needs a restart.
        self.restart_needed = False
        self.folder = Path(settings.data_dir) if settings.data_dir else default_dir
        # Saved only when the dialog is accepted.
        self.pin_hash = settings.pin_hash

        self.setStyleSheet(
            "QLineEdit { padding: 8px 10px; }"
            "QLabel { padding-top: 4px; }"
        )

        # --- Data folder ----------------------------------------------------
        self.folder_edit = QLineEdit()
        self.folder_edit.setReadOnly(True)
        browse_btn = QPushButton("Choose…")
        browse_btn.clicked.connect(self.choose_folder)
        self.default_btn = QPushButton("Use default")
        self.default_btn.setToolTip(str(default_dir))
        self.default_btn.clicked.connect(lambda: self.set_folder(default_dir))
        folder_row = QHBoxLayout()
        folder_row.setSpacing(6)
        folder_row.addWidget(self.folder_edit, 1)
        folder_row.addWidget(browse_btn)
        folder_row.addWidget(self.default_btn)

        # The box is a frame around the label: padding a word-wrapped label
        # directly makes Qt cut off its last line.
        warning_text = QLabel(SYNC_WARNING)
        warning_text.setWordWrap(True)
        warning_text.setStyleSheet("background: transparent; border: none;")
        warning = QFrame()
        warning.setObjectName("syncWarning")
        warning.setStyleSheet(
            "#syncWarning { background: rgba(255, 179, 0, 0.18);"
            "border: 1px solid rgba(255, 179, 0, 0.6); border-radius: 4px; }"
        )
        warning_layout = QVBoxLayout(warning)
        warning_layout.setContentsMargins(10, 6, 10, 10)
        warning_layout.addWidget(warning_text)

        self.cloud_label = QLabel()
        self.cloud_label.setWordWrap(True)
        self.cloud_label.setStyleSheet("color: #d32f2f; font-weight: 600;")

        self.move_check = QCheckBox("Move my profiles to the new folder")
        self.move_check.setChecked(True)
        self.move_check.setToolTip(
            "Profiles are moved the next time OMS Browser starts, then deleted "
            "from the old folder."
        )
        # A gray box (same translucent gray as the buttons) with the normal
        # text colour, so the note reads in both light and dark mode.
        self.move_note = QLabel()
        self.move_note.setWordWrap(True)
        self.move_note.setStyleSheet(
            "background: transparent; border: none; color: palette(window-text);"
        )
        self.move_note_box = QFrame()
        self.move_note_box.setObjectName("moveNote")
        self.move_note_box.setStyleSheet(
            "#moveNote { background: rgba(128, 128, 128, 0.22);"
            "border: 1px solid rgba(128, 128, 128, 0.35); border-radius: 4px; }"
        )
        move_note_layout = QVBoxLayout(self.move_note_box)
        move_note_layout.setContentsMargins(10, 6, 10, 10)
        move_note_layout.addWidget(self.move_note)

        # --- Default start page ---------------------------------------------
        self.url_edit = QLineEdit(settings.default_url)
        self.url_edit.setPlaceholderText(DEFAULT_URL)

        # --- Startup PIN ----------------------------------------------------
        self.pin_status = QLabel()
        self.pin_btn = QPushButton()
        self.pin_btn.clicked.connect(self.set_pin)
        self.remove_pin_btn = QPushButton("Remove PIN")
        self.remove_pin_btn.clicked.connect(self.remove_pin)
        pin_row = QHBoxLayout()
        pin_row.setSpacing(6)
        pin_row.addWidget(self.pin_status, 1)
        pin_row.addWidget(self.pin_btn)
        pin_row.addWidget(self.remove_pin_btn)
        pin_note = QLabel(
            "Asked for each time OMS Browser starts. It stops someone opening "
            "the app on an unlocked computer, but doesn't encrypt your profile "
            "data, so keep the folder above on an encrypted drive too."
        )
        pin_note.setWordWrap(True)
        pin_note.setStyleSheet("color: palette(placeholder-text);")

        # A plain column rather than a QFormLayout, which cuts off
        # word-wrapped labels.
        form = QVBoxLayout()
        form.setSpacing(8)
        form.addWidget(QLabel("Profile data folder"))
        form.addLayout(folder_row)
        form.addWidget(self.cloud_label)
        form.addWidget(self.move_check)
        form.addWidget(self.move_note_box)
        form.addWidget(warning)
        form.addSpacing(12)
        form.addWidget(QLabel("Start page for new profiles"))
        form.addWidget(self.url_edit)
        form.addSpacing(12)
        form.addWidget(QLabel("Startup PIN"))
        form.addLayout(pin_row)
        form.addWidget(pin_note)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        ok_btn = QPushButton("OK")
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self.accept)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addWidget(cancel_btn, 1)
        buttons.addWidget(ok_btn, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(20)
        layout.addLayout(form)
        layout.addLayout(buttons)
        # Size follows the content, so word-wrapped text is never cut off
        # when the folder notes appear or change.
        layout.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)

        self.set_folder(self.folder)
        self.show_pin()

    def show_pin(self) -> None:
        """Show whether a PIN is set, and the buttons that go with it.

        :rtype: None
        """
        has_pin = bool(self.pin_hash)
        self.pin_status.setText("PIN is on" if has_pin else "No PIN")
        self.pin_btn.setText("Change PIN…" if has_pin else "Set PIN…")
        self.remove_pin_btn.setVisible(has_pin)

    def set_pin(self) -> None:
        """Ask for a new PIN; it's saved when the dialog is accepted.

        :rtype: None
        """
        dlg = SetPinDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.pin_hash = dlg.pin_hash
            self.show_pin()

    def remove_pin(self) -> None:
        """Turn the PIN off; saved when the dialog is accepted.

        :rtype: None
        """
        self.pin_hash = None
        self.show_pin()

    def choose_folder(self) -> None:
        """Ask the user for a folder and show it as the new data folder.

        :rtype: None
        """
        chosen = QFileDialog.getExistingDirectory(
            self, "Choose a folder for profile data", str(self.folder)
        )
        if chosen:
            self.set_folder(Path(chosen))

    def set_folder(self, folder: Path) -> None:
        """Show ``folder`` as the data folder and update the warnings.

        :param folder: The folder to show.
        :type folder: Path
        :rtype: None
        """
        self.folder = folder
        self.folder_edit.setText(str(folder))
        self.folder_edit.setCursorPosition(0)
        self.default_btn.setEnabled(folder != self.default_dir)

        service = cloud_service(folder)
        self.cloud_label.setText(
            f"This folder looks like it's synced to {service}." if service else ""
        )
        self.cloud_label.setVisible(bool(service))

        changed = folder != self.data_dir
        can_move = changed and not has_profiles(folder)
        self.move_check.setVisible(can_move)
        if not changed:
            self.move_note.setText("")
        elif can_move:
            self.move_note.setText(
                "The new folder is used the next time OMS Browser starts. If "
                "you don't move your profiles, they stay in the current folder "
                "and you start with none."
            )
        else:
            self.move_note.setText(
                "This folder already has OMS Browser profiles. They're used the "
                "next time OMS Browser starts, and your current profiles stay in "
                f"{self.data_dir}."
            )
        self.move_note_box.setVisible(changed)

    def accept(self) -> None:
        """Check the choices, then save them and close the dialog.

        :rtype: None
        """
        folder = self.folder
        changed = folder != self.data_dir
        if changed:
            if is_inside(folder, self.data_dir):
                QMessageBox.warning(
                    self,
                    "Choose another folder",
                    "The new folder can't be inside the current profile data "
                    "folder. Choose a folder somewhere else.",
                )
                return
            if not can_write(folder):
                QMessageBox.warning(
                    self,
                    "Choose another folder",
                    f"OMS Browser can't save files in:\n\n{folder}",
                )
                return
            if service := cloud_service(folder):
                answer = QMessageBox.warning(
                    self,
                    "Synced folder",
                    f"This folder looks like it's synced to {service}:\n\n"
                    f"{folder}\n\nAnyone who can get to the synced copy can use "
                    "your signed-in sessions. Use it anyway?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return

        self.settings.pin_hash = self.pin_hash
        self.settings.default_url = normalize_url(self.url_edit.text()) or DEFAULT_URL
        if changed:
            self.settings.data_dir = None if folder == self.default_dir else str(folder)
            move = self.move_check.isChecked() and not has_profiles(folder)
            self.settings.move_from = str(self.data_dir) if move else None
            self.restart_needed = True
        else:
            # Back to the folder in use: cancel any change waiting for a restart.
            self.settings.data_dir = (
                None if folder == self.default_dir else str(folder)
            )
            self.settings.move_from = None
        self.settings.save()
        super().accept()
