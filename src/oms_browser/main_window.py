from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QKeySequence,
    QPainter,
    QPalette,
    QPen,
    QPixmap,
    QShortcut,
)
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
from .settings import Settings, cloud_service
from .settings_dialog import SettingsDialog

# Applied app-wide. Giving buttons a background and border replaces the
# native macOS bezel (which is inset inside the button), so every button
# fills its full area like the profile colour button does. Browser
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
QPushButton:disabled, QToolButton:disabled { color: palette(mid); background: rgba(128, 128, 128, 0.22); }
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


def app_style(palette: QPalette) -> str:
    """The app style sheet, with hover colours for the default button.

    The default (blue) button's colour comes from the system accent colour,
    which a style sheet can't lighten, so its hover and pressed colours are
    worked out here.

    :param palette: The application palette.
    :type palette: QPalette
    :return: The style sheet to apply to the application.
    :rtype: str
    """
    highlight = palette.color(QPalette.ColorRole.Highlight)
    return APP_STYLE + (
        f"QPushButton:default:hover {{ background: {highlight.lighter(115).name()};"
        f" border-color: {highlight.lighter(115).name()}; }}\n"
        f"QPushButton:default:pressed {{ background: {highlight.darker(115).name()};"
        f" border-color: {highlight.darker(115).name()}; }}\n"
    )


def sidebar_icon(color: QColor) -> QIcon:
    """A "sidebar" icon: a window outline with a panel down its left side.

    Drawn rather than loaded from a file, in the button text colour so it
    shows in light and dark mode.

    :param color: The colour to draw it in.
    :type color: QColor
    :return: The icon, drawn at 2x for high-resolution screens.
    :rtype: QIcon
    """
    scale = 2
    pixmap = QPixmap(18 * scale, 18 * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(scale, scale)
    painter.setPen(QPen(color, 1.5))
    painter.drawRoundedRect(QRectF(1.75, 3.25, 14.5, 11.5), 2.5, 2.5)
    painter.drawLine(QPointF(6.5, 3.25), QPointF(6.5, 14.75))
    painter.end()
    pixmap.setDevicePixelRatio(scale)
    return QIcon(pixmap)


class ProfileDialog(QDialog):
    def __init__(
        self,
        parent=None,
        profile: Profile | None = None,
        default_url: str = DEFAULT_URL,
    ) -> None:
        super().__init__(parent)
        self.default_url = default_url
        self.setWindowTitle("Edit profile" if profile else "New profile")
        self.color = profile.color if profile else None

        self.name_edit = QLineEdit(profile.name if profile else "")
        self.name_edit.setPlaceholderText("e.g. Contoso – Global Admin")
        self.url_edit = QLineEdit(profile.url if profile else default_url)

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
            form.addRow("Profile colour", self.color_btn)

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
        c = QColorDialog.getColor(QColor(self.color), self, "Profile colour")
        if c.isValid():
            self.color = c.name()
            self.paint_color_btn()

    def paint_color_btn(self) -> None:
        color = QColor(self.color)
        self.color_btn.setStyleSheet(
            f"QPushButton {{ background: {color.name()}; color: white; }}"
            f"QPushButton:hover {{ background: {color.lighter(120).name()}; }}"
            f"QPushButton:pressed {{ background: {color.darker(120).name()}; }}"
        )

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
        return self.url_edit.text().strip() or self.default_url


class MainWindow(QMainWindow):
    def __init__(
        self, store: ProfileStore, settings: Settings, default_dir: Path
    ) -> None:
        super().__init__()
        self.store = store
        self.settings = settings
        self.default_dir = default_dir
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

        # Icon-only button that hides the profile list (and its buttons),
        # leaving just itself so the list can be shown again.
        self.sidebar_btn = QPushButton()
        self.sidebar_btn.setIcon(
            sidebar_icon(self.palette().color(QPalette.ColorRole.ButtonText))
        )
        self.sidebar_btn.setToolTip("Hide profiles")
        self.sidebar_btn.setAccessibleName("Hide profiles")
        self.sidebar_btn.clicked.connect(
            lambda: self.set_sidebar_hidden(not self.sidebar_hidden)
        )

        buttons = QHBoxLayout()
        buttons.addWidget(self.sidebar_btn)
        for b in (add_btn, edit_btn, del_btn):
            buttons.addWidget(b, 1)

        settings_btn = QPushButton("Settings")
        settings_btn.clicked.connect(self.open_settings)
        # Hidden along with the list when the sidebar is collapsed.
        self.sidebar_widgets = (add_btn, edit_btn, del_btn, self.list, settings_btn)

        self.left = QWidget()
        left_layout = QVBoxLayout(self.left)
        left_layout.setContentsMargins(6, 6, 6, 6)
        left_layout.addLayout(buttons)
        left_layout.addWidget(self.list, 1)
        # Takes up the space when the list is hidden, keeping the button at
        # the top.
        left_layout.addStretch(0)
        left_layout.addWidget(settings_btn)


        # --- Right: one browser per opened profile ------------------------
        self.stack = QStackedWidget()
        # Shown when no profile is selected: a message and a Settings button.
        message = QLabel(
            "Add a profile to get started, or select a profile storage folder."
        )
        message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        message.setWordWrap(True)
        message.setStyleSheet("color: gray; font-size: 15px;")
        placeholder_settings_btn = QPushButton("Open settings")
        placeholder_settings_btn.clicked.connect(self.open_settings)
        self.placeholder = QWidget()
        placeholder_layout = QVBoxLayout(self.placeholder)
        placeholder_layout.setSpacing(16)
        placeholder_layout.addStretch(1)
        placeholder_layout.addWidget(message)
        placeholder_layout.addWidget(
            placeholder_settings_btn, alignment=Qt.AlignmentFlag.AlignCenter
        )
        placeholder_layout.addStretch(1)
        self.stack.addWidget(self.placeholder)

        self.splitter = QSplitter()
        self.splitter.addWidget(self.left)
        self.splitter.addWidget(self.stack)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([260, 1140])
        self.setCentralWidget(self.splitter)
        # The sidebar width to go back to when it's shown again.
        self.sidebar_width = 260
        self.sidebar_hidden = False
        if settings.sidebar_hidden:
            self.set_sidebar_hidden(True, save=False)

        # Tab shortcuts act on the profile currently shown (Ctrl = ⌘ on macOS).
        for keys, action in (
            (QKeySequence.StandardKey.AddTab, lambda b: b.new_tab()),
            (QKeySequence.StandardKey.Close, lambda b: b.close_current_tab()),
            (QKeySequence("Ctrl+L"), lambda b: b.focus_address()),
        ):
            shortcut = QShortcut(keys, self)
            shortcut.activated.connect(lambda a=action: self.with_browser(a))

        # Settings: ⌘, on macOS, Ctrl+, elsewhere (Qt has no Windows default).
        settings_shortcut = QShortcut(QKeySequence("Ctrl+,"), self)
        settings_shortcut.activated.connect(self.open_settings)

        if service := cloud_service(store.data_dir):
            self.statusBar().showMessage(
                f"Warning: your profile data folder looks like it's synced to "
                f"{service}. Choose another folder in Settings."
            )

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
        self.setWindowTitle(f"OMS Browser: {profile.name}")

    def add_profile(self) -> None:
        dlg = ProfileDialog(self, default_url=self.settings.default_url)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        profile = self.store.add(dlg.name, dlg.url)
        item = self.add_list_item(profile)
        self.list.setCurrentItem(item)

    def edit_profile(self) -> None:
        profile = self.current_profile()
        if profile is None:
            return
        dlg = ProfileDialog(self, profile, self.settings.default_url)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        profile.name, profile.url = dlg.name, dlg.url
        if dlg.color:
            profile.color = dlg.color
        self.store.update()
        self.paint_item(self.list.currentItem(), profile)
        self.setWindowTitle(f"OMS Browser: {profile.name}")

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

    def set_sidebar_hidden(self, hide: bool, save: bool = True) -> None:
        """Hide the profile list, or show it again.

        Hidden, the sidebar shrinks to just the toggle button. The choice is
        saved, so the list stays hidden (or shown) next time.

        :param hide: True to hide the list, False to show it.
        :type hide: bool
        :param save: Whether to save the new state to the settings.
        :type save: bool
        :rtype: None
        """
        if hide == self.sidebar_hidden:
            return
        self.sidebar_hidden = hide
        if hide:
            self.sidebar_width = self.splitter.sizes()[0] or self.sidebar_width
        for widget in self.sidebar_widgets:
            widget.setVisible(not hide)
        total = sum(self.splitter.sizes())
        if hide:
            margins = self.left.layout().contentsMargins()
            width = self.sidebar_btn.sizeHint().width() + margins.left() + margins.right()
            self.left.setFixedWidth(width)
            self.splitter.setSizes([width, total - width])
        else:
            self.left.setMinimumWidth(0)
            self.left.setMaximumWidth(16777215)  # QWIDGETSIZE_MAX
            self.splitter.setSizes([self.sidebar_width, total - self.sidebar_width])
        label = "Show profiles" if hide else "Hide profiles"
        self.sidebar_btn.setToolTip(label)
        self.sidebar_btn.setAccessibleName(label)
        if save:
            self.settings.sidebar_hidden = hide
            self.settings.save()

    def open_settings(self) -> None:
        dlg = SettingsDialog(self.settings, self.store.data_dir, self.default_dir, self)
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.restart_needed:
            return
        answer = QMessageBox.question(
            self,
            "Restart OMS Browser",
            "OMS Browser will use the new profile data folder the next time it "
            "starts. Quit now?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.close()

    def shutdown(self) -> None:
        """Delete every profile's pages and browser profile before quitting.

        :rtype: None
        """
        for browser in self.browsers.values():
            browser.shutdown()
        self.browsers.clear()

    def closeEvent(self, event) -> None:
        self.shutdown()
        super().closeEvent(event)
