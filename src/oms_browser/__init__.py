import os
import sys
from pathlib import Path

from .settings import Settings, has_profiles, move_data

PACKAGE_DIR = Path(__file__).resolve().parent


def is_packaged() -> bool:
    """Whether this is a Briefcase-packaged app rather than a source checkout.

    Briefcase puts the app's code in an ``app`` folder on every platform;
    running from source it's in ``src``.

    :return: True when running as a packaged app.
    :rtype: bool
    """
    return PACKAGE_DIR.parent.name == "app"


def app_location() -> Path | None:
    """The folder the packaged app sits in, if it has one of its own.

    :return: The folder containing OMS Browser.app (macOS), the install
        folder (Windows) or the folder containing the AppImage (Linux); None
        for an app without a folder of its own, such as a Linux system
        package installed under /usr.
    :rtype: Path | None
    """
    if sys.platform == "darwin":
        # .../OMS Browser.app/Contents/Resources/app/oms_browser
        for parent in PACKAGE_DIR.parents:
            if parent.suffix == ".app":
                return parent.parent
    elif sys.platform == "win32":
        # <install dir>\app\oms_browser, next to "OMS Browser.exe"
        return PACKAGE_DIR.parent.parent
    elif appimage := os.environ.get("APPIMAGE"):
        return Path(appimage).parent
    return None  # e.g. a Linux system package installed under /usr


def can_write(folder: Path) -> bool:
    """Check whether a folder can be written to, creating it if needed.

    Really tries to write there, because os.access() ignores Windows
    permissions.

    :param folder: The folder to create and test.
    :type folder: Path
    :return: True if a file could be written to the folder.
    :rtype: bool
    """
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / ".write-test"
        probe.write_bytes(b"")
        probe.unlink()
        return True
    except OSError:
        return False


DATA_DIR_NAME = "oms-browser-data"


def find_data_dir() -> Path:
    """The default folder for profiles and browser data.

    The user can keep profile data somewhere else (see
    :mod:`oms_browser.settings`); the settings file itself always stays here.

    - From source: ``oms-browser-data`` in the current working directory.
    - Packaged app: an ``oms-browser-data`` folder next to the app (OMS
      Browser.app, the Windows install folder, or the AppImage), so it travels
      with the app.
    - If that isn't writable (e.g. C:\\Program Files, /usr): the OS app-data
      folder, such as %APPDATA%\\OMS Browser or ~/.local/share/OMS Browser.

    :return: The default data folder.
    :rtype: Path
    """
    if not is_packaged():
        return Path.cwd() / DATA_DIR_NAME
    location = app_location()
    if location is not None and can_write(location / DATA_DIR_NAME):
        return location / DATA_DIR_NAME

    from PySide6.QtCore import QStandardPaths

    return Path(
        QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    )


def open_data_dir(settings: Settings, default_dir: Path) -> Path | None:
    """Find the data folder to use, asking the user if it's missing.

    A folder the user chose may be on an encrypted or removable drive that
    isn't unlocked or connected yet, so it's never created here: the user is
    asked to try again, go back to the default folder, or quit.

    :param settings: The app settings.
    :type settings: Settings
    :param default_dir: The default data folder.
    :type default_dir: Path
    :return: The data folder, or None if the user chose to quit.
    :rtype: Path | None
    """
    from PySide6.QtWidgets import QMessageBox

    while settings.data_dir:
        folder = Path(settings.data_dir)
        if folder.is_dir():
            return folder
        box = QMessageBox(
            QMessageBox.Icon.Warning,
            "Profile data folder not found",
            f"OMS Browser keeps its profile data in:\n\n{folder}\n\nbut that "
            "folder can't be found. If it's on an encrypted or removable drive, "
            "unlock or connect the drive, then try again.",
        )
        retry = box.addButton("Try again", QMessageBox.ButtonRole.AcceptRole)
        default = box.addButton(
            "Use default folder", QMessageBox.ButtonRole.DestructiveRole
        )
        box.addButton(QMessageBox.StandardButton.Close)
        box.setDefaultButton(retry)
        box.exec()
        if box.clickedButton() is retry:
            continue
        if box.clickedButton() is not default:
            return None
        settings.data_dir = None
        settings.move_from = None
        settings.save()
    return default_dir


def finish_move(settings: Settings, data_dir: Path, default_dir: Path) -> Path:
    """Move profiles into a newly chosen data folder, if a move is waiting.

    Moves happen at startup, before any browser has the files open. If the
    move fails, the old folder stays in use.

    :param settings: The app settings.
    :type settings: Settings
    :param data_dir: The data folder the settings point to.
    :type data_dir: Path
    :param default_dir: The default data folder.
    :type default_dir: Path
    :return: The data folder to use.
    :rtype: Path
    """
    if not settings.move_from:
        return data_dir
    from PySide6.QtWidgets import QMessageBox

    source = Path(settings.move_from)
    settings.move_from = None
    if source != data_dir and has_profiles(source) and not has_profiles(data_dir):
        try:
            move_data(source, data_dir)
        except OSError as error:
            QMessageBox.critical(
                None,
                "Couldn't move profile data",
                f"Your profiles couldn't be moved to:\n\n{data_dir}\n\n{error}\n\n"
                f"They're still in {source}, and OMS Browser will keep using "
                "that folder.",
            )
            settings.data_dir = None if source == default_dir else str(source)
            data_dir = source
    settings.save()
    return data_dir


def main() -> None:
    """Start OMS Browser.

    :rtype: None
    """
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from .main_window import MainWindow, app_style
    from .profiles import ProfileStore

    app = QApplication(sys.argv)
    app.setApplicationName("OMS Browser")
    # Packaged apps get their icon from the bundle; this covers running from
    # source and the window/taskbar icon on Linux.
    app.setWindowIcon(QIcon(str(PACKAGE_DIR / "resources" / "icon.png")))
    app.setStyleSheet(app_style(app.palette()))

    default_dir = find_data_dir()
    settings = Settings.load(default_dir)
    if settings.pin_hash:
        from .pin import UnlockDialog

        if UnlockDialog(settings.pin_hash).exec() != UnlockDialog.DialogCode.Accepted:
            return
    data_dir = open_data_dir(settings, default_dir)
    if data_dir is None:
        return
    data_dir = finish_move(settings, data_dir, default_dir)

    window = MainWindow(ProfileStore(data_dir), settings, default_dir)
    # Quitting without closing the window first (e.g. from the Dock) skips
    # closeEvent, so tear the browsers down here too.
    app.aboutToQuit.connect(window.shutdown)
    window.show()
    sys.exit(app.exec())
