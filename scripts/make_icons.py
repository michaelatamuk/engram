"""Render the brand SVG into the app icon set."""

from __future__ import annotations

from pathlib import Path

import pymupdf
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "web" / "public"
ICONS = PUBLIC / "icons"
SOURCE = ROOT / "docs" / "brand" / "mark.svg"


def render(size: int) -> Image.Image:
    with pymupdf.open(SOURCE) as doc:
        page = doc[0]
        scale = size / page.rect.width
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
    return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)


def save(image: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def main() -> None:
    save(render(512), ICONS / "icon-512.png")
    save(render(192), ICONS / "icon-192.png")
    save(render(512), ICONS / "icon-maskable-512.png")
    save(render(180), PUBLIC / "apple-touch-icon.png")
    save(render(96), ICONS / "mark-96.png")
    save(render(32), PUBLIC / "favicon-32.png")
    render(64).save(
        PUBLIC / "favicon.ico",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64)],
    )


if __name__ == "__main__":
    main()
