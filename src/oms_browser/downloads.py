"""Asks where to save each browser download and reports its progress."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWebEngineCore import QWebEngineDownloadRequest
from PySide6.QtWidgets import QFileDialog, QWidget

State = QWebEngineDownloadRequest.DownloadState

DOWNLOAD_DIR = Path.home() / "Downloads"

# Folder the save dialog opens in; follows the last folder chosen this session.
last_dir = DOWNLOAD_DIR


def unique_path(directory: Path, filename: str) -> Path:
    """A path in ``directory`` for ``filename`` that isn't already taken.

    ``report.csv`` becomes ``report (1).csv`` if the name is already taken.

    :param directory: The folder the file will be saved in.
    :type directory: Path
    :param filename: The suggested file name; any folder part is ignored.
    :type filename: str
    :return: A path in ``directory`` where no file exists yet.
    :rtype: Path
    """
    path = directory / (Path(filename).name or "download")
    n = 1
    while path.exists():
        path = directory / f"{Path(filename).stem} ({n}){Path(filename).suffix}"
        n += 1
    return path


def size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return ""


def display(path: Path) -> str:
    """Folder path for messages, with the home folder shortened to ~.

    :param path: The folder to show.
    :type path: Path
    :return: The path, starting with ``~/`` if it is inside the home folder.
    :rtype: str
    """
    try:
        return "~/" + str(path.relative_to(Path.home()))
    except ValueError:
        return str(path)


def start_download(
    download: QWebEngineDownloadRequest,
    report: Callable[[str], None],
    parent: QWidget | None = None,
) -> None:
    """Ask where to save a download, then start it.

    Cancelling the dialog cancels the download.

    :param download: The download Chromium requested.
    :type download: QWebEngineDownloadRequest
    :param report: Receives status text as the download starts, progresses
        and finishes.
    :type report: Callable[[str], None]
    :param parent: The parent window for the save dialog.
    :type parent: QWidget | None
    :rtype: None
    """
    global last_dir
    if not last_dir.is_dir():
        last_dir = DOWNLOAD_DIR if DOWNLOAD_DIR.is_dir() else Path.home()
    suggested = unique_path(last_dir, download.downloadFileName())
    chosen, _filter = QFileDialog.getSaveFileName(parent, "Save download", str(suggested))
    if not chosen:
        download.cancel()
        report(f"Download cancelled: {suggested.name}")
        return
    target = Path(chosen)
    last_dir = target.parent
    download.setDownloadDirectory(str(target.parent))
    download.setDownloadFileName(target.name)

    def on_progress() -> None:
        got, total = download.receivedBytes(), download.totalBytes()
        if total > 0:
            report(f"Downloading {target.name}… {got * 100 // total}% of {size(total)}")
        else:
            report(f"Downloading {target.name}… {size(got)}")

    def on_finished() -> None:
        match download.state():
            case State.DownloadCompleted:
                report(f"Saved {target.name} to {display(target.parent)}")
            case State.DownloadCancelled:
                report(f"Download cancelled: {target.name}")
            case _:
                report(
                    f"Download failed: {target.name} "
                    f"({download.interruptReasonString()})"
                )

    download.receivedBytesChanged.connect(on_progress)
    download.isFinishedChanged.connect(on_finished)
    download.accept()
    report(f"Downloading {target.name}…")
