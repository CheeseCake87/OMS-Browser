from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QColorDialog,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .browser import ProfileBrowser
from .profiles import DEFAULT_URL, Profile, ProfileStore

# Applied app-wide. Giving buttons a background and border replaces the
# native macOS bezel (which is inset inside the button), so every button
# fills its full area like the header colour button does. Browser
# navigation buttons (QToolButton) share the same look.
APP_STYLE = """
QPushButton, QToolButton {
    padding: 8px 10px;
    border: 1px solid rgba(128, 128, 128, 0.35);
    border-radius: 4px;
    /* Translucent gray, so it reads as a slight gray in light and dark mode. */
    background: rgba(128, 128, 128, 0.22);
    color: palette(button-text);
}
QPushButton:hover, QToolButton:hover { background: rgba(128, 128, 128, 0.32); }
QPushButton:pressed, QToolButton:pressed { background: rgba(128, 128, 128, 0.45); }
QToolButton { font-size: 16px; padding: 6px 14px; }
QPushButton:default { background: palette(highlight); color: palette(highlighted-text); border-color: palette(highlight); }
QPushButton:disabled, QToolButton:disabled { color: palette(mid); }
/* Tabs: styled fully (not just padded) so they don't fall back to a
   half-native look; uses the same translucent grays as the buttons. */
QTabBar::tab {
    padding: 10px 16px;
    border: none;
    border-right: 1px solid rgba(128, 128, 128, 0.25);
    background: transparent;
    color: palette(window-text);
}
QTabBar::tab:hover { background: rgba(128, 128, 128, 0.15); }
QTabBar::tab:selected { background: rgba(128, 128, 128, 0.30); }
"""


class ProfileDialog(QDialog):
    def __init__(self, parent=None, profile: Profile | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Edit profile" if profile else "New profile")
        self.color = profile.color if profile else None

        self.name_edit = QLineEdit(profile.name if profile else "")
        self.name_edit.setPlaceholderText("e.g. Contoso – Global Admin")
        self.url_edit = QLineEdit(profile.url if profile else DEFAULT_URL)

        self.setStyleSheet(
            "QLineEdit { padding: 8px 10px; }"
            "QLabel { padding-top: 4px; }"
        )

        # Labels sit above their fields, and every field spans the full width.
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setVerticalSpacing(8)
        form.addRow("Profile name", self.name_edit)
        form.addRow("Start page", self.url_edit)

        if profile:
            self.color_btn = QPushButton("Change…")
            self.color_btn.clicked.connect(self.pick_color)
            self.paint_color_btn()
            form.addRow("Header colour", self.color_btn)

        # OK / Cancel share the full width equally.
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
        self.resize(460, 0)

    def pick_color(self) -> None:
        c = QColorDialog.getColor(QColor(self.color), self, "Header colour")
        if c.isValid():
            self.color = c.name()
            self.paint_color_btn()

    def paint_color_btn(self) -> None:
        self.color_btn.setStyleSheet(f"background: {self.color}; color: white;")

    def accept(self) -> None:
        if not self.name_edit.text().strip():
            self.name_edit.setFocus()
            return
        super().accept()

    @property
    def name(self) -> str:
        return self.name_edit.text().strip()

    @property
    def url(self) -> str:
        return self.url_edit.text().strip() or DEFAULT_URL


class MainWindow(QMainWindow):
    def __init__(self, store: ProfileStore) -> None:
        super().__init__()
        self.store = store
        self.browsers: dict[str, ProfileBrowser] = {}

        self.setWindowTitle("OMS Browser")
        self.resize(1400, 900)

        # --- Left: profile list -------------------------------------------
        self.list = QListWidget()
        self.list.setStyleSheet("QListWidget::item { padding: 10px; }")
        self.list.currentItemChanged.connect(self.on_selected)
        self.list.itemDoubleClicked.connect(lambda _item: self.edit_profile())

        add_btn = QPushButton("Add")
        add_btn.clicked.connect(self.add_profile)
        edit_btn = QPushButton("Edit")
        edit_btn.clicked.connect(self.edit_profile)
        del_btn = QPushButton("Delete")
        del_btn.clicked.connect(self.delete_profile)

        buttons = QHBoxLayout()
        for b in (add_btn, edit_btn, del_btn):
            buttons.addWidget(b)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(6, 6, 6, 6)
        left_layout.addLayout(buttons)
        left_layout.addWidget(self.list, 1)


        # --- Right: one browser per opened profile ------------------------
        self.stack = QStackedWidget()
        self.placeholder = QLabel("Select or add a profile to get started.")
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder.setStyleSheet("color: gray; font-size: 15px;")
        self.stack.addWidget(self.placeholder)

        splitter = QSplitter()
        splitter.addWidget(left)
        splitter.addWidget(self.stack)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([260, 1140])
        self.setCentralWidget(splitter)

        # Tab shortcuts act on the profile currently shown (Ctrl = ⌘ on macOS).
        for keys, action in (
            (QKeySequence.StandardKey.AddTab, lambda b: b.new_tab()),
            (QKeySequence.StandardKey.Close, lambda b: b.close_current_tab()),
            (QKeySequence("Ctrl+L"), lambda b: b.focus_address()),
        ):
            shortcut = QShortcut(keys, self)
            shortcut.activated.connect(lambda a=action: self.with_browser(a))

        for profile in store.profiles:
            self.add_list_item(profile)
        if self.list.count():
            self.list.setCurrentRow(0)

    # --- list helpers -----------------------------------------------------

    def add_list_item(self, profile: Profile) -> QListWidgetItem:
        item = QListWidgetItem()
        item.setData(Qt.ItemDataRole.UserRole, profile.id)
        self.paint_item(item, profile)
        self.list.addItem(item)
        return item

    def paint_item(self, item: QListWidgetItem, profile: Profile) -> None:
        item.setText(f"●  {profile.name}")
        item.setForeground(QColor(profile.color))
        item.setToolTip(profile.url)

    def with_browser(self, action) -> None:
        browser = self.stack.currentWidget()
        if isinstance(browser, ProfileBrowser):
            action(browser)

    def current_profile(self) -> Profile | None:
        item = self.list.currentItem()
        if item is None:
            return None
        return self.store.get(item.data(Qt.ItemDataRole.UserRole))

    # --- actions ----------------------------------------------------------

    def on_selected(self, current: QListWidgetItem | None, _prev) -> None:
        if current is None:
            self.stack.setCurrentWidget(self.placeholder)
            return
        profile = self.store.get(current.data(Qt.ItemDataRole.UserRole))
        if profile is None:
            return
        browser = self.browsers.get(profile.id)
        if browser is None:
            # Browsers are created lazily and kept alive, so switching
            # between profiles doesn't reload pages or lose state.
            browser = ProfileBrowser(profile, self.store)
            browser.status_message.connect(
                lambda text: self.statusBar().showMessage(text, 8000)
            )
            self.browsers[profile.id] = browser
            self.stack.addWidget(browser)
        self.stack.setCurrentWidget(browser)
        self.setWindowTitle(f"OMS Browser — {profile.name}")

    def add_profile(self) -> None:
        dlg = ProfileDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        profile = self.store.add(dlg.name, dlg.url)
        item = self.add_list_item(profile)
        self.list.setCurrentItem(item)

    def edit_profile(self) -> None:
        profile = self.current_profile()
        if profile is None:
            return
        dlg = ProfileDialog(self, profile)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        profile.name, profile.url = dlg.name, dlg.url
        if dlg.color:
            profile.color = dlg.color
        self.store.update()
        self.paint_item(self.list.currentItem(), profile)
        if browser := self.browsers.get(profile.id):
            browser.refresh_header()
        self.setWindowTitle(f"OMS Browser — {profile.name}")

    def delete_profile(self) -> None:
        profile = self.current_profile()
        if profile is None:
            return
        answer = QMessageBox.question(
            self,
            "Delete profile",
            f"Delete “{profile.name}”?\n\n"
            "Its saved sign-in, cookies and cache will be removed.",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        if browser := self.browsers.pop(profile.id, None):
            self.stack.removeWidget(browser)
            browser.shutdown()
            browser.deleteLater()
        self.list.takeItem(self.list.currentRow())
        self.store.remove(profile)

    def closeEvent(self, event) -> None:
        for browser in self.browsers.values():
            browser.shutdown()
        self.browsers.clear()
        super().closeEvent(event)
