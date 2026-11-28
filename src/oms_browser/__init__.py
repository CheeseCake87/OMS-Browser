import os
import sys
from pathlib import Path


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
    """Where profiles and browser data are stored.

    - From source: ``oms-browser-data`` in the current working directory.
    - Packaged app: an ``oms-browser-data`` folder next to the app (OMS
      Browser.app, the Windows install folder, or the AppImage), so it travels
      with the app.
    - If that isn't writable (e.g. C:\\Program Files, /usr): the OS app-data
      folder, such as %APPDATA%\\OMS Browser or ~/.local/share/OMS Browser.

    :return: The folder to keep profiles and browser data in.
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


def main() -> None:
    from PySide6.QtWidgets import QApplication

    from .main_window import APP_STYLE, MainWindow
    from .profiles import ProfileStore

    app = QApplication(sys.argv)
    app.setApplicationName("OMS Browser")
    app.setStyleSheet(APP_STYLE)

    window = MainWindow(ProfileStore(find_data_dir()))
    window.show()
    sys.exit(app.exec())
