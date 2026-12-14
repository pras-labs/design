#!/usr/bin/env python3
"""Regenerate the raster logo files from the two SVGs in this folder.

Run from anywhere:  python3 assets/logo/build.py
Needs: playwright (with Chromium) and pillow.

Inputs (the only sources of truth):
  pras-labs-mark.svg     full mark, 64px and up
  pras-labs-favicon.svg  simplified mark, 16 to 48px

Outputs, all written next to this file:
  favicon-16x16.png, favicon-32x32.png, favicon-48x48.png, favicon.ico  (transparent)
  apple-touch-icon.png  180x180 on the light `bg` (iOS fills transparency with black)
  avatar-512.png        512x512 on the light `bg`, mark inside the circle crop
  og-image.png          1200x630 on the light `bg`, mark only (no wordmark in previews)

The mark uses three colors that are accent tokens: #0B6F63 (accent, light),
#084F47 (accent-strong, light), #35D0C0 (accent, dark). If those tokens change,
change the SVGs by hand and run this script again.
"""
import io
import struct
import urllib.parse
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
BG = (0xFB, 0xF9, 0xF4)  # `bg`, light theme


def render(page, svg_text, size):
    """Render an SVG to a transparent RGBA image of size x size."""
    page.set_viewport_size({"width": size, "height": size})
    uri = urllib.parse.quote(svg_text)
    page.set_content(
        '<body style="margin:0;background:transparent">'
        f'<img src="data:image/svg+xml;utf8,{uri}" width="{size}" height="{size}" '
        'style="display:block"></body>'
    )
    page.wait_for_timeout(120)
    png = page.screenshot(omit_background=True)
    return Image.open(io.BytesIO(png)).convert("RGBA")


def fit(mark, canvas_size, box_w, box_h, bg):
    """Crop the mark to its visible bounds, scale it to fit box_w x box_h, center it."""
    bbox = mark.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    mark = mark.crop(bbox)
    scale = min(box_w / mark.width, box_h / mark.height)
    mark = mark.resize((round(mark.width * scale), round(mark.height * scale)), Image.LANCZOS)
    cw, ch = canvas_size
    out = Image.new("RGBA", canvas_size, bg + (255,))
    out.alpha_composite(mark, ((cw - mark.width) // 2, (ch - mark.height) // 2))
    return out.convert("RGB")


def write_ico(path, pngs):
    """ICO with PNG-compressed entries, one per size (Pillow would rescale one image)."""
    data = [p for _, p in pngs]
    head = struct.pack("<HHH", 0, 1, len(data))
    offset = 6 + 16 * len(data)
    entries = b""
    for (size, _), blob in zip(pngs, data):
        entries += struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
    path.write_bytes(head + entries + b"".join(data))


def main():
    full = (HERE / "pras-labs-mark.svg").read_text()
    fav = (HERE / "pras-labs-favicon.svg").read_text()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        icons = []
        for size in (16, 32, 48):
            im = render(page, fav, size)
            buf = io.BytesIO()
            im.save(buf, "PNG")
            (HERE / f"favicon-{size}x{size}.png").write_bytes(buf.getvalue())
            icons.append((size, buf.getvalue()))
        write_ico(HERE / "favicon.ico", icons)

        big = render(page, full, 1024)
        browser.close()

    fit(big, (180, 180), 122, 122, BG).save(HERE / "apple-touch-icon.png")
    fit(big, (512, 512), 300, 300, BG).save(HERE / "avatar-512.png")
    fit(big, (1200, 630), 380, 380, BG).save(HERE / "og-image.png")


if __name__ == "__main__":
    main()
