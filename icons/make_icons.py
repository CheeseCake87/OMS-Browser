"""Generate the OMS Browser app icons from ``_assets/logo.svg``.

Writes, next to this script:

- ``oms-browser.svg``           the logo placed on the macOS icon grid
- ``oms-browser-<size>.png``    16-1024 px, used by Briefcase for Linux
- ``oms-browser.icns``          macOS (built with ``iconutil``)
- ``oms-browser.ico``           Windows
- ``../src/oms_browser/resources/icon.png``  window icon used at runtime

Needs ``rsvg-convert`` (``brew install librsvg``) and, for the .icns, macOS.
Run from anywhere: ``python3 icons/make_icons.py``.
"""

from __future__ import annotations

import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "oms-browser"
LOGO = HERE.parent / "_assets" / "logo.svg"
RUNTIME_ICON = HERE.parent / "src" / "oms_browser" / "resources" / "icon.png"

CANVAS = 1024
# macOS icon grid: an 824 px rounded square centred on a 1024 px canvas.
TILE = 824


def icon_svg(logo: str) -> str:
    """The logo scaled onto the icon grid, with a soft drop shadow.

    The logo fills its own canvas edge to edge, so it is shrunk to the
    824 px tile to match the size of other macOS app icons.

    :param logo: The SVG markup of the logo.
    :type logo: str
    :return: The SVG markup of the icon.
    :rtype: str
    """
    root = re.search(r"<svg\b[^>]*>", logo)
    if root is None:
        raise ValueError(f"No <svg> element in {LOGO}")
    viewbox = re.search(r'viewBox="([^"]+)"', root.group(0))
    if viewbox is None:
        raise ValueError(f"The <svg> element in {LOGO} has no viewBox")
    min_x, min_y, width, height = (float(v) for v in viewbox.group(1).replace(",", " ").split())
    scale = TILE / max(width, height)
    inset = (CANVAS - TILE) / 2
    body = logo[root.end() : logo.rindex("</svg>")]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{CANVAS}" height="{CANVAS}" viewBox="0 0 {CANVAS} {CANVAS}" style="fill-rule:evenodd;clip-rule:evenodd;stroke-linejoin:round;stroke-miterlimit:2;">
  <defs>
    <filter id="shadow" x="-10%" y="-10%" width="120%" height="125%">
      <feDropShadow dx="0" dy="12" stdDeviation="14" flood-color="#000000" flood-opacity="0.28"/>
    </filter>
  </defs>
  <g filter="url(#shadow)">
    <g transform="translate({inset:g},{inset:g}) scale({scale:g}) translate({-min_x:g},{-min_y:g})">{body}</g>
  </g>
</svg>
"""


def render(svg: Path, size: int, out: Path) -> None:
    """Render an SVG to a square PNG.

    :param svg: The SVG file.
    :type svg: Path
    :param size: The width and height in pixels.
    :type size: int
    :param out: The PNG file to write.
    :type out: Path
    :rtype: None
    """
    subprocess.run(
        ["rsvg-convert", "-w", str(size), "-h", str(size), "-o", str(out), str(svg)],
        check=True,
    )


def write_ico(pngs: dict[int, Path], out: Path) -> None:
    """Write a Windows .ico holding PNG images (supported since Vista).

    :param pngs: PNG files by pixel size (at most 256).
    :type pngs: dict[int, Path]
    :param out: The .ico file to write.
    :type out: Path
    :rtype: None
    """
    sizes = sorted(pngs)
    data = [pngs[s].read_bytes() for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = b""
    for size, blob in zip(sizes, data):
        # Width/height 0 means 256.
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
    out.write_bytes(header + entries + b"".join(data))


def main() -> None:
    """Write every icon file.

    :rtype: None
    """
    full = HERE / f"{NAME}.svg"
    full.write_text(icon_svg(LOGO.read_text(encoding="utf-8")), encoding="utf-8")

    png = {}
    for size in (16, 24, 32, 48, 64, 128, 256, 512, 1024):
        png[size] = HERE / f"{NAME}-{size}.png"
        render(full, size, png[size])

    write_ico({s: png[s] for s in (16, 24, 32, 48, 64, 128, 256)}, HERE / f"{NAME}.ico")

    if shutil.which("iconutil"):
        with tempfile.TemporaryDirectory() as tmp:
            iconset = Path(tmp) / f"{NAME}.iconset"
            iconset.mkdir()
            for size in (16, 32, 128, 256, 512):
                render(full, size, iconset / f"icon_{size}x{size}.png")
                render(full, size * 2, iconset / f"icon_{size}x{size}@2x.png")
            subprocess.run(
                ["iconutil", "-c", "icns", str(iconset), "-o", str(HERE / f"{NAME}.icns")],
                check=True,
            )
    else:
        print("iconutil not found (macOS only): skipped the .icns")

    RUNTIME_ICON.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(png[256], RUNTIME_ICON)


if __name__ == "__main__":
    main()
