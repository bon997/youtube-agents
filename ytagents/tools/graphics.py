"""Pillow graphics: title cards, text slides and thumbnails (all generated, so license-free)."""

from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

FONT_CANDIDATES = [
    os.getenv("YTA_FONT", ""),
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]

NAVY = (14, 27, 48)
AMBER = (245, 166, 35)
WHITE = (255, 255, 255)


def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        if path and Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def _hex(color: str | tuple) -> tuple:
    if isinstance(color, tuple):
        return color
    c = color.lstrip("#")
    return tuple(int(c[i : i + 2], 16) for i in (0, 2, 4))


def _wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        words, cur = para.split(), ""
        for w in words:
            trial = f"{cur} {w}".strip()
            if draw.textlength(trial, font=fnt) <= max_width:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def text_card(
    text: str,
    dest: Path,
    *,
    subtitle: str = "",
    size: tuple[int, int] = (1920, 1080),
    bg: str | tuple = NAVY,
    accent: str | tuple = AMBER,
) -> Path:
    """Full-frame card for titles, checklists and key facts."""
    w, h = size
    img = Image.new("RGB", size, _hex(bg))
    d = ImageDraw.Draw(img)
    d.rectangle([0, h - 18, w, h], fill=_hex(accent))
    title_font = font(int(h * 0.09))
    lines = _wrap(d, text, title_font, int(w * 0.8))
    line_h = int(h * 0.11)
    block_h = line_h * len(lines) + (int(h * 0.08) if subtitle else 0)
    y = (h - block_h) // 2
    for line in lines:
        tw = d.textlength(line, font=title_font)
        d.text(((w - tw) / 2, y), line, font=title_font, fill=WHITE)
        y += line_h
    if subtitle:
        sub_font = font(int(h * 0.045))
        tw = d.textlength(subtitle, font=sub_font)
        d.text(((w - tw) / 2, y + 10), subtitle, font=sub_font, fill=_hex(accent))
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest)
    return dest


def thumbnail(
    headline: str,
    dest: Path,
    *,
    background: Path | None = None,
    accent: str | tuple = AMBER,
    badge: str = "",
) -> Path:
    """1280x720 thumbnail: background photo darkened on the left, big outlined headline, optional badge."""
    w, h = 1280, 720
    if background and Path(background).exists():
        img = ImageOps.fit(Image.open(background).convert("RGB"), (w, h))
    else:
        img = Image.new("RGB", (w, h), NAVY)
    # Left-to-right dark gradient so text stays readable
    shade = Image.new("L", (w, h))
    sd = ImageDraw.Draw(shade)
    for x in range(w):
        sd.line([(x, 0), (x, h)], fill=int(200 * max(0.0, 1 - x / (w * 0.75))))
    img = Image.composite(Image.new("RGB", (w, h), (0, 0, 0)), img, shade)
    d = ImageDraw.Draw(img)
    fnt = font(120)
    lines = _wrap(d, headline.upper(), fnt, int(w * 0.62))
    while len(lines) > 3 and fnt.size > 60:
        fnt = font(fnt.size - 10)
        lines = _wrap(d, headline.upper(), fnt, int(w * 0.62))
    y = (h - len(lines) * int(fnt.size * 1.08)) // 2
    for i, line in enumerate(lines):
        fill = _hex(accent) if i == len(lines) - 1 and len(lines) > 1 else WHITE
        d.text((60, y), line, font=fnt, fill=fill, stroke_width=8, stroke_fill=(0, 0, 0))
        y += int(fnt.size * 1.08)
    if badge:
        bf = font(48)
        bw = d.textlength(badge.upper(), font=bf) + 40
        d.rounded_rectangle([w - bw - 40, 40, w - 40, 110], radius=14, fill=_hex(accent))
        d.text((w - bw - 20, 50), badge.upper(), font=bf, fill=(0, 0, 0))
    img = img.filter(ImageFilter.UnsharpMask(radius=2, percent=60))
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, optimize=True)
    if dest.stat().st_size > 2_000_000:  # YouTube limit is 2 MB
        img.convert("RGB").save(dest.with_suffix(".jpg"), quality=90)
        return dest.with_suffix(".jpg")
    return dest
