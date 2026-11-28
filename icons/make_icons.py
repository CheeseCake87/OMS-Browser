"""Generate the OMS Browser app icon: a white spiral on a blue rounded square.

Writes, next to this script:

- ``oms-browser.svg``           the full-size design (source of truth)
- ``oms-browser-small.svg``     a simpler spiral that stays legible at 16-32 px
- ``oms-browser-<size>.png``    16-1024 px, used by Briefcase for Linux
- ``oms-browser.icns``          macOS (built with ``iconutil``)
- ``oms-browser.ico``           Windows
- ``../src/oms_browser/resources/icon.png``  window icon used at runtime

Needs ``rsvg-convert`` (``brew install librsvg``) and, for the .icns, macOS.
Run from anywhere: ``python3 icons/make_icons.py``.
"""

from __future__ import annotations

import math
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "oms-browser"
RUNTIME_ICON = HERE.parent / "src" / "oms_browser" / "resources" / "icon.png"

CANVAS = 1024
# macOS icon grid: an 824 px rounded square centred on a 1024 px canvas.
TILE = 824
TILE_RADIUS = 185
TOP_BLUE = "#3B8BFF"
BOTTOM_BLUE = "#1747B8"


def spiral_path(turns: float, outer_radius: float, steps: int = 600) -> str:
    """An Archimedean spiral (radius grows evenly per turn) as an SVG path.

    :param turns: How many times the spiral winds round.
    :type turns: float
    :param outer_radius: The radius at the outer end, in pixels.
    :type outer_radius: float
    :param steps: How many straight segments approximate the curve.
    :type steps: int
    :return: The SVG path data, centred on the canvas.
    :rtype: str
    """
    end = turns * 2 * math.pi
    raw = []
    for i in range(steps + 1):
        theta = end * i / steps
        r = outer_radius * theta / end
        # Start pointing up and wind clockwise outwards.
        raw.append((r * math.sin(theta), -r * math.cos(theta)))
    # A spiral is lopsided around its starting point, so centre its bounding
    # box on the canvas instead, to make it look centred.
    xs, ys = [x for x, _ in raw], [y for _, y in raw]
    dx = CANVAS / 2 - (min(xs) + max(xs)) / 2
    dy = CANVAS / 2 - (min(ys) + max(ys)) / 2
    return "M" + " L".join(f"{x + dx:.1f},{y + dy:.1f}" for x, y in raw)


def icon_svg(turns: float, stroke: float, outer_radius: float) -> str:
    """The icon as an SVG document.

    :param turns: How many times the spiral winds round.
    :type turns: float
    :param stroke: The spiral's line width, in pixels.
    :type stroke: float
    :param outer_radius: The radius at the spiral's outer end, in pixels.
    :type outer_radius: float
    :return: The SVG markup.
    :rtype: str
    """
    inset = (CANVAS - TILE) / 2
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS}" height="{CANVAS}" viewBox="0 0 {CANVAS} {CANVAS}">
  <defs>
    <linearGradient id="blue" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{TOP_BLUE}"/>
      <stop offset="1" stop-color="{BOTTOM_BLUE}"/>
    </linearGradient>
    <linearGradient id="shine" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#FFFFFF" stop-opacity="0.18"/>
      <stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <filter id="shadow" x="-10%" y="-10%" width="120%" height="125%">
      <feDropShadow dx="0" dy="12" stdDeviation="14" flood-color="#000000" flood-opacity="0.28"/>
    </filter>
  </defs>
  <rect x="{inset}" y="{inset}" width="{TILE}" height="{TILE}" rx="{TILE_RADIUS}" fill="url(#blue)" filter="url(#shadow)"/>
  <rect x="{inset}" y="{inset}" width="{TILE}" height="{TILE}" rx="{TILE_RADIUS}" fill="url(#shine)"/>
  <path d="{spiral_path(turns, outer_radius)}" fill="none" stroke="#FFFFFF" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round"/>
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
    small = HERE / f"{NAME}-small.svg"
    full.write_text(icon_svg(turns=3, stroke=50, outer_radius=300), encoding="utf-8")
    # Fewer, thicker turns so the spiral still reads at 16-32 px.
    small.write_text(icon_svg(turns=1.75, stroke=88, outer_radius=290), encoding="utf-8")

    def source(size: int) -> Path:
        return small if size <= 32 else full

    png = {}
    for size in (16, 24, 32, 48, 64, 128, 256, 512, 1024):
        png[size] = HERE / f"{NAME}-{size}.png"
        render(source(size), size, png[size])

    write_ico({s: png[s] for s in (16, 24, 32, 48, 64, 128, 256)}, HERE / f"{NAME}.ico")

    if shutil.which("iconutil"):
        with tempfile.TemporaryDirectory() as tmp:
            iconset = Path(tmp) / f"{NAME}.iconset"
            iconset.mkdir()
            for size in (16, 32, 128, 256, 512):
                render(source(size), size, iconset / f"icon_{size}x{size}.png")
                render(source(size * 2), size * 2, iconset / f"icon_{size}x{size}@2x.png")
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
