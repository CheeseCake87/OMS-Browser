"""Embedded Chromium browser for a single profile: a set of tabs."""

from __future__ import annotations

import shiboken6
from PySide6.QtCore import QUrl, Qt, Signal
from PySide6.QtWebEngineCore import (
    QWebEngineDownloadRequest,
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineProfileBuilder,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .downloads import start_download
from .profiles import Profile, ProfileStore

WindowType = QWebEnginePage.WebWindowType


def tool(text: str, tip: str, slot) -> QToolButton:
    btn = QToolButton()
    btn.setText(text)
    btn.setToolTip(tip)
    btn.clicked.connect(slot)
    return btn


class WebView(QWebEngineView):
    def __init__(self, browser: ProfileBrowser, parent=None) -> None:
        super().__init__(parent)
        self.browser = browser

    def createWindow(self, window_type: WindowType) -> QWebEngineView:
        # Links and pop-ups that ask for a new window (including Microsoft
        # sign-in pop-ups) open as a tab in the same profile, so they share
        # its signed-in session.
        background = window_type == WindowType.WebBrowserBackgroundTab
        return self.browser.new_tab(url=None, focus=not background).view


class BrowserTab(QWidget):
    """One tab: navigation bar + web view.

    :param browser: The profile browser that owns the tab and whose browser
        profile its page uses.
    :type browser: ProfileBrowser
    """

    def __init__(self, browser: ProfileBrowser) -> None:
        super().__init__()
        self.browser = browser

        self.view = WebView(browser, self)
        self.view.setPage(QWebEnginePage(browser.web_profile, self.view))

        self.back_btn = tool("◀", "Back", self.view.back)
        self.fwd_btn = tool("▶", "Forward", self.view.forward)
        self.reload_btn = tool("⟳", "Reload", self.view.reload)
        self.home_btn = tool("⌂", "Home", self.go_home)
        self.address = QLineEdit()
        self.address.setStyleSheet("padding: 8px 10px;")  # match button height
        self.address.returnPressed.connect(self.navigate_to_address)

        nav = QHBoxLayout()
        nav.setContentsMargins(8, 8, 8, 8)
        nav.setSpacing(6)
        for w in (self.back_btn, self.fwd_btn, self.reload_btn, self.home_btn):
            nav.addWidget(w)
        nav.addWidget(self.address, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(nav)
        layout.addWidget(self.view, 1)

        self.view.urlChanged.connect(self.on_url_changed)
        self.view.loadFinished.connect(self.update_nav_buttons)
        self.view.titleChanged.connect(lambda _t: browser.update_tab_label(self))
        self.view.iconChanged.connect(lambda _i: browser.update_tab_label(self))
        # A page calling window.close() (e.g. a finished sign-in pop-up).
        self.view.page().windowCloseRequested.connect(lambda: browser.close_tab(self))

        self.update_nav_buttons()

    def go_home(self) -> None:
        self.view.setUrl(QUrl(self.browser.profile.url))

    def select_address(self) -> None:
        """Focus and select the address, keeping its start in view.

        :rtype: None
        """
        self.address.setFocus()
        # Select from the end back to the start, so the cursor (and the
        # visible part of a long URL) ends up at the beginning.
        self.address.end(False)
        self.address.home(True)

    def navigate_to_address(self) -> None:
        text = self.address.text().strip()
        if not text:
            return
        url = QUrl.fromUserInput(text)
        if url.isValid():
            self.view.setUrl(url)
            self.view.setFocus()

    def on_url_changed(self, url: QUrl) -> None:
        self.address.setText(url.toString())
        self.address.setCursorPosition(0)  # show the start, not the end
        self.update_nav_buttons()
        self.browser.save_tabs()

    def update_nav_buttons(self, *_args) -> None:
        history = self.view.history()
        self.back_btn.setEnabled(history.canGoBack())
        self.fwd_btn.setEnabled(history.canGoForward())

    def release(self) -> None:
        """Schedule deletion of the page (before the profile) and the tab.

        :rtype: None
        """
        self.view.page().deleteLater()
        self.deleteLater()


class ProfileBrowser(QWidget):
    """Tabs for one profile, all sharing one isolated browser profile.

    :param profile: The profile to show; its saved tabs are restored.
    :type profile: Profile
    :param store: The store that saves the profile and provides its browser
        storage folder.
    :type store: ProfileStore
    :param parent: The parent widget, if any.
    :type parent: QWidget | None
    """

    # Status text for the main window (e.g. download progress).
    status_message = Signal(str)

    def __init__(self, profile: Profile, store: ProfileStore, parent=None) -> None:
        super().__init__(parent)
        self.profile = profile
        self.store = store
        # Suppresses saving while tabs are being restored or torn down.
        self.saving_paused = True
        # Set once shutdown() has deleted the pages and profile.
        self.is_shut_down = False

        storage = store.storage_dir(profile)
        storage.mkdir(parents=True, exist_ok=True)

        # A named, on-disk profile isolates cookies/cache per account. The
        # builder sets the paths up front, so Qt never writes to its default
        # location in the OS app-data folder.
        builder = QWebEngineProfileBuilder()
        builder.setPersistentStoragePath(str(storage / "storage"))
        builder.setCachePath(str(storage / "cache"))
        builder.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies
        )
        self.web_profile = builder.createProfile(profile.id, self)
        self.web_profile.downloadRequested.connect(self.on_download_requested)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.tabBar().setExpanding(False)
        self.tabs.tabCloseRequested.connect(
            lambda i: self.close_tab(self.tabs.widget(i))
        )
        self.tabs.setCornerWidget(
            tool("+", "New tab (⌘T)", lambda: self.new_tab()),
            Qt.Corner.TopRightCorner,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.tabs, 1)

        self.restore_tabs()

        # Keep the saved tab list up to date as tabs change.
        self.tabs.currentChanged.connect(self.save_tabs)
        self.tabs.tabBar().tabMoved.connect(self.save_tabs)

    # --- downloads --------------------------------------------------------

    def on_download_requested(self, download: QWebEngineDownloadRequest) -> None:
        start_download(download, self.status_message.emit, self.window())
        # A link that opens a new window just to download a file leaves a
        # tab behind that never loaded a page (empty history); close it.
        for i in range(self.tabs.count()):
            tab = self.tabs.widget(i)
            if tab.view.page() is download.page():
                if tab.view.history().count() == 0:
                    self.close_tab(tab)
                break

    # --- saved tabs -------------------------------------------------------

    def restore_tabs(self) -> None:
        self.saving_paused = True
        for url in self.profile.tabs:
            self.new_tab(url, focus=False)
        if self.tabs.count() == 0:
            self.new_tab()
        index = min(max(self.profile.current_tab, 0), self.tabs.count() - 1)
        self.tabs.setCurrentIndex(index)
        self.saving_paused = False

    def save_tabs(self, *_args) -> None:
        if self.saving_paused:
            return
        urls, current = [], 0
        for i in range(self.tabs.count()):
            url = self.tabs.widget(i).view.url().toString()
            if not url or url == "about:blank":
                continue  # e.g. a pop-up that hasn't loaded yet
            if i == self.tabs.currentIndex():
                current = len(urls)
            urls.append(url)
        if urls != self.profile.tabs or current != self.profile.current_tab:
            self.profile.tabs, self.profile.current_tab = urls, current
            self.store.update()

    # --- tabs -------------------------------------------------------------

    def current_tab(self) -> BrowserTab | None:
        return self.tabs.currentWidget()

    def new_tab(self, url: QUrl | str | None = "", focus: bool = True) -> BrowserTab:
        """Open a new tab in this profile.

        :param url: The page to load. ``""`` loads the profile's start page;
            ``None`` leaves it blank for Chromium to fill (used by
            ``createWindow``).
        :type url: QUrl | str | None
        :param focus: Whether to switch to the new tab.
        :type focus: bool
        :return: The new tab.
        :rtype: BrowserTab
        """
        tab = BrowserTab(self)
        index = self.tabs.addTab(tab, "New tab")
        if url == "":
            tab.go_home()
        elif url is not None:
            tab.view.setUrl(QUrl(url))
        if focus:
            self.tabs.setCurrentIndex(index)
            if url == "":
                tab.select_address()
        return tab

    def close_tab(self, tab: BrowserTab | None) -> None:
        index = self.tabs.indexOf(tab) if tab else -1
        if index < 0:
            return
        if self.tabs.count() == 1:
            # Always keep one tab open: closing the last one opens a fresh one.
            self.new_tab()
        self.tabs.removeTab(index)
        tab.release()
        self.save_tabs()

    def close_current_tab(self) -> None:
        self.close_tab(self.current_tab())

    def focus_address(self) -> None:
        if tab := self.current_tab():
            tab.select_address()

    def update_tab_label(self, tab: BrowserTab) -> None:
        index = self.tabs.indexOf(tab)
        if index < 0:
            return
        title = tab.view.title() or tab.view.url().toString() or "New tab"
        self.tabs.setTabText(index, title if len(title) <= 28 else title[:27] + "…")
        self.tabs.setTabToolTip(index, title)
        self.tabs.setTabIcon(index, tab.view.icon())

    def shutdown(self) -> None:
        """Delete every page, then the profile, as Qt WebEngine requires.

        Everything is deleted straight away rather than with deleteLater():
        when the app quits, the event loop can stop before deferred deletions
        run. The profile was then destroyed along with this widget while its
        pages still referenced it, crashing the app on quit ("shared QObject
        was deleted directly"). Safe to call more than once.

        :rtype: None
        """
        if self.is_shut_down:
            return
        self.is_shut_down = True
        self.saving_paused = True  # keep the saved tabs for next launch
        while self.tabs.count():
            tab = self.tabs.widget(0)
            self.tabs.removeTab(0)
            # Deleting the tab deletes its view and the view's page.
            shiboken6.delete(tab)
        shiboken6.delete(self.web_profile)
