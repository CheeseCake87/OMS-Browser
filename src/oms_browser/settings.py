"""App settings: where profile data is kept and the default start page.

Settings are saved to ``settings.json`` in the default data folder
(``oms-browser-data``), which stays put even when profile data is kept
somewhere else. Without a settings file the app behaves exactly as before:
profile data stays in the default folder and new profiles start at
:data:`~oms_browser.profiles.DEFAULT_URL`.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .profiles import DEFAULT_URL

SETTINGS_FILE = "settings.json"

# What a data folder holds; moved together when the folder changes.
DATA_ITEMS = ("profiles.json", "profiles.json.bak", "browser")

# Folder names used by file sync services. A path containing one of these is
# most likely uploaded to the cloud.
CLOUD_FOLDERS = {
    "onedrive": "OneDrive",
    "icloud drive": "iCloud Drive",
    "mobile documents": "iCloud Drive",
    "cloudstorage": "a cloud storage service",
    "dropbox": "Dropbox",
    "google drive": "Google Drive",
    "googledrive": "Google Drive",
    "my drive": "Google Drive",
    "box": "Box",
    "box sync": "Box",
    "pcloud drive": "pCloud",
    "nextcloud": "Nextcloud",
    "owncloud": "ownCloud",
}


# The types each saved setting may have; anything else in the file is ignored.
VALUE_TYPES: dict[str, tuple[type, ...]] = {
    "data_dir": (str, type(None)),
    "default_url": (str,),
    "move_from": (str, type(None)),
    "sidebar_hidden": (bool,),
    "pin_hash": (str, type(None)),
}


@dataclass
class Settings:
    """Settings saved in ``settings.json``.

    :param file: Where the settings are saved.
    :type file: Path
    :param data_dir: The profile data folder chosen by the user, or None for
        the default folder.
    :type data_dir: str | None
    :param default_url: The start page for new profiles.
    :type default_url: str
    :param move_from: A data folder whose profiles should be moved into
        ``data_dir`` the next time the app starts, or None.
    :type move_from: str | None
    :param sidebar_hidden: Whether the profile list was hidden when the app
        was last used.
    :type sidebar_hidden: bool
    :param pin_hash: The hash of the PIN asked for at startup (see
        :mod:`oms_browser.pin`), or None for no PIN.
    :type pin_hash: str | None
    """

    file: Path = field(repr=False)
    data_dir: str | None = None
    default_url: str = DEFAULT_URL
    move_from: str | None = None
    sidebar_hidden: bool = False
    pin_hash: str | None = None

    @classmethod
    def load(cls, default_dir: Path) -> Settings:
        """Load the settings kept in the default data folder.

        A missing or unreadable settings file gives the default settings.

        :param default_dir: The default data folder.
        :type default_dir: Path
        :return: The saved settings, or the defaults.
        :rtype: Settings
        """
        file = default_dir / SETTINGS_FILE
        try:
            raw = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls(file)
        if not isinstance(raw, dict):
            return cls(file)
        values = {
            k: v
            for k, v in raw.items()
            if k in VALUE_TYPES and isinstance(v, VALUE_TYPES[k])
        }
        settings = cls(file, **values)
        if not settings.default_url:
            settings.default_url = DEFAULT_URL
        return settings

    def save(self) -> None:
        """Write the settings to ``settings.json``.

        :rtype: None
        """
        self.file.parent.mkdir(parents=True, exist_ok=True)
        values = asdict(self)
        del values["file"]
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(values, indent=2), encoding="utf-8")
        tmp.replace(self.file)


def normalize_url(text: str) -> str:
    """Tidy a typed start page, assuming ``https://`` when no scheme is given.

    :param text: The address as typed.
    :type text: str
    :return: The address with a scheme, or ``""`` if nothing was typed.
    :rtype: str
    """
    text = text.strip()
    if text and "://" not in text:
        text = "https://" + text
    return text


def cloud_service(path: Path) -> str | None:
    """Guess whether a folder is synced to the cloud, from its path.

    :param path: The folder to check.
    :type path: Path
    :return: The name of the sync service the path appears to belong to, or
        None if it doesn't look synced.
    :rtype: str | None
    """
    # Innermost first, so .../CloudStorage/OneDrive-X names OneDrive.
    for part in reversed(path.parts):
        name = part.lower()
        # OneDrive folders are often "OneDrive - Company Name".
        if name.startswith("onedrive"):
            return "OneDrive"
        if name.startswith("dropbox"):
            return "Dropbox"
        if name in CLOUD_FOLDERS:
            return CLOUD_FOLDERS[name]
    return None


def has_profiles(folder: Path) -> bool:
    """Whether a folder already holds OMS Browser profile data.

    :param folder: The folder to check.
    :type folder: Path
    :return: True if the folder contains a ``profiles.json``.
    :rtype: bool
    """
    return (folder / "profiles.json").is_file()


def is_inside(path: Path, folder: Path) -> bool:
    """Whether ``path`` is ``folder`` or somewhere inside it.

    :param path: The path to check.
    :type path: Path
    :param folder: The folder that might contain it.
    :type folder: Path
    :return: True if ``path`` is ``folder`` or inside it.
    :rtype: bool
    """
    try:
        path.resolve().relative_to(folder.resolve())
        return True
    except ValueError:
        return False


def move_data(source: Path, target: Path) -> None:
    """Move profile data from one folder to another.

    Everything is copied first and the originals are deleted only once the
    copy has succeeded, so a failure leaves the source untouched (a partial
    copy in ``target`` is removed).

    :param source: The folder the profile data is in now.
    :type source: Path
    :param target: The folder to move it to; it must not hold profiles yet.
    :type target: Path
    :raises OSError: If the data couldn't be copied.
    :rtype: None
    """
    items = [name for name in DATA_ITEMS if (source / name).exists()]
    target.mkdir(parents=True, exist_ok=True)
    copied: list[Path] = []
    try:
        for name in items:
            src, dst = source / name, target / name
            if src.is_dir():
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)
            copied.append(dst)
    except OSError:
        for dst in copied:
            if dst.is_dir():
                shutil.rmtree(dst, ignore_errors=True)
            else:
                dst.unlink(missing_ok=True)
        raise
    for name in items:
        src = source / name
        if src.is_dir():
            shutil.rmtree(src, ignore_errors=True)
        else:
            src.unlink(missing_ok=True)
