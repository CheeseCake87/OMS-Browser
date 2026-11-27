import os
import sys
from pathlib import Path


PACKAGE_DIR = Path(__file__).resolve().parent


def is_packaged() -> bool:
    """Briefcase puts the app's code in an ``app`` folder on every platform;
    running from source it's in ``src``."""
    return PACKAGE_DIR.parent.name == "app"


def app_location() -> Path | None:
    """The folder the packaged app sits in, if it has one of its own."""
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
    """Really try to write there: os.access() ignores Windows permissions."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / ".write-test"
        probe.write_bytes(b"")
        probe.unlink()
        return True
    except OSError:
        return False


def find_data_dir() -> Path:
    """Where profiles and browser data are stored.

    - From source: ``data`` in the current working directory.
    - Packaged app: a ``data`` folder next to the app (OMS Browser.app, the
      Windows install folder, or the AppImage), so it travels with the app.
    - If that isn't writable (e.g. C:\\Program Files, /usr): the OS app-data
      folder, such as %APPDATA%\\OMS Browser or ~/.local/share/OMS Browser.
    """
    if not is_packaged():
        return Path.cwd() / "data"
    location = app_location()
    if location is not None and can_write(location / "data"):
        return location / "data"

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
