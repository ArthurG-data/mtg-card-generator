"""Phase 4 printable card PNG renderer, contact-sheet gallery, MSE (.mse-set), and Scryfall JSON exporters."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
from typing import Any
import zipfile

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont, ImageOps

from models.color_model import parse_color_key
from utils.feature_extraction_utils import parse_list_field

_MANA_TOKEN_RE = re.compile(r"\{([^}]+)\}")

# Color palettes: (frame_bg, frame_accent, textbox_bg, art_top, art_bottom, sigil_color)
FRAME_PALETTES: dict[str, tuple[tuple[int, int, int], ...]] = {
    "W": ((236, 229, 206), (212, 198, 158), (249, 246, 236), (235, 212, 148), (112, 92, 62), (255, 246, 212)),
    "U": ((176, 208, 229), (98, 152, 196), (233, 243, 250), (34, 86, 140), (14, 32, 64), (168, 220, 255)),
    "B": ((166, 158, 168), (94, 82, 98), (228, 224, 230), (54, 34, 68), (16, 12, 22), (186, 150, 214)),
    "R": ((228, 168, 148), (192, 92, 68), (248, 236, 230), (164, 48, 28), (46, 16, 14), (255, 186, 118)),
    "G": ((176, 208, 178), (88, 142, 96), (234, 244, 234), (36, 102, 54), (16, 44, 26), (174, 236, 164)),
    "M": ((214, 186, 118), (176, 138, 56), (247, 241, 224), (118, 86, 46), (34, 24, 18), (248, 220, 136)),
    "A": ((188, 196, 202), (126, 136, 146), (236, 240, 244), (72, 86, 102), (26, 32, 42), (198, 214, 228)),
    "L": ((196, 182, 162), (138, 118, 94), (240, 234, 224), (126, 106, 76), (42, 52, 38), (226, 208, 174)),
}

PIP_STYLES: dict[str, tuple[tuple[int, int, int], tuple[int, int, int]]] = {
    "W": ((248, 242, 208), (42, 34, 20)),
    "U": ((156, 212, 244), (16, 46, 74)),
    "B": ((186, 174, 188), (24, 18, 26)),
    "R": ((244, 154, 128), (68, 20, 12)),
    "G": ((156, 212, 162), (18, 54, 26)),
    "C": ((204, 200, 196), (34, 32, 30)),
}

RARITY_BADGE_COLORS: dict[str, tuple[tuple[int, int, int], tuple[int, int, int]]] = {
    "common": ((28, 28, 30), (242, 242, 242)),
    "uncommon": ((168, 184, 196), (22, 28, 34)),
    "rare": ((218, 176, 68), (34, 24, 8)),
    "mythic": ((214, 78, 34), (255, 244, 232)),
}

_FONT_CANDIDATES = {
    "bold": (
        "/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerifBold.ttf",
    ),
    "regular": (
        "/usr/share/fonts/truetype/noto/NotoSerif-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerif.ttf",
    ),
    "italic": (
        "/usr/share/fonts/truetype/noto/NotoSerif-Italic.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerifItalic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    ),
    "sans_bold": (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ),
}


def _load_font(style: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in _FONT_CANDIDATES.get(style, ()):
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _clean_str(val: Any) -> str:
    if val is None:
        return ""
    try:
        if pd.isna(val):
            return ""
    except (TypeError, ValueError):
        pass
    return str(val).strip()


def _extract_colors(row: dict[str, Any]) -> list[str]:
    raw_colors = row.get("colors")
    if isinstance(raw_colors, list):
        return [str(c) for c in raw_colors if str(c) in "WUBRG"]
    raw_c = _clean_str(row.get("color", ""))
    if raw_c:
        try:
            return parse_color_key(raw_c)
        except ValueError:
            return []
    return []


def _choose_palette_key(primary_type: str, type_tags: list[str], colors: list[str]) -> str:
    if primary_type == "Land" or "Land" in type_tags:
        return "L"
    if len(colors) >= 2:
        return "M"
    if len(colors) == 1 and colors[0] in FRAME_PALETTES:
        return colors[0]
    if primary_type == "Artifact" or "Artifact" in type_tags:
        return "A"
    return "A"


def _draw_gradient_box(
    img: Image.Image,
    box: tuple[int, int, int, int],
    top_rgb: tuple[int, int, int],
    bot_rgb: tuple[int, int, int],
) -> None:
    x0, y0, x1, y1 = box
    w = max(1, x1 - x0)
    h = max(1, y1 - y0)
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    top_arr = np.array(top_rgb, dtype=np.float32)[None, :]
    bot_arr = np.array(bot_rgb, dtype=np.float32)[None, :]
    grad = np.clip(top_arr * (1.0 - t) + bot_arr * t, 0, 255).astype(np.uint8)
    arr = np.repeat(grad[:, None, :], w, axis=1)
    img.paste(Image.fromarray(arr, mode="RGB"), (x0, y0))


def _draw_procedural_art(
    img: Image.Image,
    box: tuple[int, int, int, int],
    palette_key: str,
    colors: list[str],
    primary_type: str,
    art_prompt: str,
    scale: float,
) -> None:
    x0, y0, x1, y1 = box
    _, _, _, art_top, art_bot, sigil = FRAME_PALETTES[palette_key]

    # Dual-color atmospheric blend for multicolor cards
    if palette_key == "M" and len(colors) >= 2:
        art_top = FRAME_PALETTES[colors[0]][3]
        art_bot = FRAME_PALETTES[colors[1]][4]

    _draw_gradient_box(img, box, art_top, art_bot)
    draw = ImageDraw.Draw(img, "RGBA")
    cx = (x0 + x1) // 2
    cy = (y0 + y1) // 2 - int(10 * scale)
    rad = int(min(x1 - x0, y1 - y0) * 0.34)

    # Soft radial aura rings
    for mult, alpha in ((1.35, 22), (1.05, 36), (0.72, 54)):
        r = int(rad * mult)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*sigil, alpha))

    # Color / type geometric motif
    stroke_w = max(2, int(2.5 * scale))
    if primary_type == "Land":
        # Layered mountain silhouettes
        peaks = [
            [(x0, y1), (x0 + int((x1 - x0) * 0.28), cy + int(10 * scale)), (x0 + int((x1 - x0) * 0.56), y1)],
            [(x0 + int((x1 - x0) * 0.36), y1), (x0 + int((x1 - x0) * 0.70), cy - int(18 * scale)), (x1, y1)],
        ]
        draw.polygon(peaks[0], fill=(24, 30, 26, 150))
        draw.polygon(peaks[1], fill=(18, 22, 20, 185))
    elif palette_key == "W":
        # Sunburst rays
        for k in range(12):
            ang = k * math.pi / 6.0
            rx = cx + int(math.cos(ang) * rad * 1.15)
            ry = cy + int(math.sin(ang) * rad * 1.15)
            draw.line((cx, cy, rx, ry), fill=(*sigil, 150), width=stroke_w)
        draw.ellipse((cx - rad // 2, cy - rad // 2, cx + rad // 2, cy + rad // 2), outline=(*sigil, 210), width=stroke_w)
    elif palette_key == "U":
        # Arcane astrolabe rings
        for f in (1.0, 0.68, 0.36):
            r = int(rad * f)
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(*sigil, 190), width=stroke_w)
        draw.line((cx - rad, cy, cx + rad, cy), fill=(*sigil, 140), width=stroke_w)
        draw.line((cx, cy - rad, cx, cy + rad), fill=(*sigil, 140), width=stroke_w)
    elif palette_key == "B":
        # Eclipsed moon crescent
        r = int(rad * 0.8)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*sigil, 175))
        off = int(r * 0.38)
        draw.ellipse((cx - r + off, cy - r - off // 3, cx + r + off, cy + r - off // 3), fill=(*art_top, 235))
    elif palette_key == "R":
        # Rising angular flame shard
        pts = [
            (cx, cy - rad),
            (cx + int(rad * 0.55), cy + int(rad * 0.15)),
            (cx + int(rad * 0.2), cy + int(rad * 0.05)),
            (cx + int(rad * 0.45), cy + int(rad * 0.85)),
            (cx, cy + int(rad * 0.48)),
            (cx - int(rad * 0.45), cy + int(rad * 0.85)),
            (cx - int(rad * 0.2), cy + int(rad * 0.05)),
            (cx - int(rad * 0.55), cy + int(rad * 0.15)),
        ]
        draw.polygon(pts, fill=(*sigil, 175), outline=(255, 224, 176, 210))
    elif palette_key == "G":
        # Interlocking canopy arches
        for dx in (-rad // 2, 0, rad // 2):
            r = int(rad * 0.65)
            draw.arc((cx + dx - r, cy - r, cx + dx + r, cy + r), 180, 360, fill=(*sigil, 200), width=stroke_w + 1)
        draw.line((cx, cy - rad // 2, cx, cy + rad), fill=(*sigil, 175), width=stroke_w + 1)
    else:
        # Diamond / filigree relic sigil (Multicolor & Artifact)
        pts = [(cx, cy - rad), (cx + rad, cy), (cx, cy + rad), (cx - rad, cy)]
        draw.polygon(pts, outline=(*sigil, 210), width=stroke_w + 1)
        r2 = int(rad * 0.55)
        pts2 = [(cx, cy - r2), (cx + r2, cy), (cx, cy + r2), (cx - r2, cy)]
        draw.polygon(pts2, fill=(*sigil, 80), outline=(*sigil, 210), width=stroke_w)

    # Subtle bottom art-prompt caption ribbon when an art prompt exists
    if art_prompt:
        caption_h = int(32 * scale)
        draw.rectangle((x0, y1 - caption_h, x1, y1), fill=(12, 14, 18, 165))
        cap_font = _load_font("italic", max(8, int(9.5 * scale)))
        max_cap_w = (x1 - x0) - int(16 * scale)
        snippet = art_prompt
        if draw.textlength(snippet, font=cap_font) > max_cap_w:
            while len(snippet) > 12 and draw.textlength(snippet.rstrip() + "...", font=cap_font) > max_cap_w:
                snippet = snippet[:-2]
            snippet = snippet.rstrip() + "..."
        draw.text((x0 + int(8 * scale), y1 - caption_h + int(8 * scale)), snippet, fill=(232, 232, 236, 240), font=cap_font)


def _draw_mana_pips(
    draw: ImageDraw.ImageDraw,
    mana_cost: str,
    right_x: int,
    center_y: int,
    pip_radius: int,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
) -> int:
    """Draw vector mana pips right-aligned inside the title bar; returns left-most X used."""
    tokens = _MANA_TOKEN_RE.findall(mana_cost or "")
    if not tokens:
        return right_x
    gap = max(2, pip_radius // 4)
    diameter = pip_radius * 2
    cursor_x = right_x
    for tok in reversed(tokens):
        cx = cursor_x - pip_radius
        cy = center_y
        bbox = (cx - pip_radius, cy - pip_radius, cx + pip_radius, cy + pip_radius)
        # Drop shadow
        draw.ellipse((bbox[0] + 1, bbox[1] + 2, bbox[2] + 1, bbox[3] + 2), fill=(24, 24, 24))
        if "/" in tok:
            parts = tok.split("/", 1)
            bg1 = PIP_STYLES.get(parts[0], PIP_STYLES["C"])[0]
            bg2 = PIP_STYLES.get(parts[1], PIP_STYLES["C"])[0]
            draw.pieslice(bbox, start=135, end=315, fill=bg1)
            draw.pieslice(bbox, start=315, end=135, fill=bg2)
            draw.ellipse(bbox, outline=(28, 28, 28), width=1)
            fg = (24, 24, 24)
            label = f"{parts[0]}/{parts[1]}"
        else:
            bg, fg = PIP_STYLES.get(tok, PIP_STYLES["C"])
            draw.ellipse(bbox, fill=bg, outline=(28, 28, 28), width=1)
            label = tok
        tb = draw.textbbox((0, 0), label, font=font)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        draw.text((cx - tw / 2, cy - th / 2 - tb[1] / 2), label, fill=fg, font=font)
        cursor_x -= diameter + gap
    return cursor_x


def _wrap_text_pixels(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        para = para.strip()
        if not para:
            continue
        words = para.split(" ")
        cur = words[0]
        for w in words[1:]:
            trial = f"{cur} {w}"
            if draw.textlength(trial, font=font) <= max_width:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def render_card_png(
    card_or_row: Any,
    output_path: str | Path | None = None,
    width: int = 500,
    art_image_path: str | Path | None = None,
    set_code: str = "POC",
    collector_str: str | None = None,
) -> Image.Image:
    """
    Render a high-resolution, print-ready MTG-frame card PNG using Pillow.

    Supports both `GeneratedCard` dataclass instances and `pd.Series` / `dict` rows.
    """
    if hasattr(card_or_row, "__dict__") and not isinstance(card_or_row, (dict, pd.Series)):
        row = vars(card_or_row)
    elif isinstance(card_or_row, pd.Series):
        row = card_or_row.to_dict()
    else:
        row = dict(card_or_row)

    scale = width / 500.0
    height = int(round(width * 1.4))

    card_name = _clean_str(row.get("card_name", "Unnamed Card"))
    mana_cost = _clean_str(row.get("mana_cost", ""))
    primary_type = _clean_str(row.get("primary_type", "Creature"))
    type_tags = parse_list_field(row.get("type_tags", []))
    type_line = _clean_str(row.get("type_line", primary_type))
    oracle_text = _clean_str(row.get("oracle_text", "")).replace("\u2212", "-")
    flavor_text = _clean_str(row.get("flavor_text", "")).replace("\u2212", "-")
    art_prompt = _clean_str(row.get("art_prompt", ""))
    rarity = _clean_str(row.get("rarity_name", "common")).lower()
    colors = _extract_colors(row)

    power = row.get("power")
    toughness = row.get("toughness")
    loyalty = row.get("loyalty")
    has_pt = power is not None and toughness is not None and not pd.isna(power) and not pd.isna(toughness)
    has_loyalty = loyalty is not None and not pd.isna(loyalty)

    palette_key = _choose_palette_key(primary_type, type_tags, colors)
    frame_bg, frame_accent, textbox_bg, _, _, _ = FRAME_PALETTES[palette_key]

    img = Image.new("RGB", (width, height), (14, 14, 16))
    draw = ImageDraw.Draw(img)

    # Outer frame rounded panel inside black MTG border
    pad = int(20 * scale)
    frame_box = (pad, pad, width - pad, height - int(34 * scale))
    draw.rounded_rectangle(frame_box, radius=int(14 * scale), fill=frame_bg, outline=frame_accent, width=max(2, int(3 * scale)))

    # Dual-color subtle inner accent border on 2-color gold cards
    if palette_key == "M" and len(colors) >= 2:
        c1 = FRAME_PALETTES[colors[0]][1]
        c2 = FRAME_PALETTES[colors[1]][1]
        mid_x = width // 2
        draw.line((frame_box[0] + int(12 * scale), frame_box[1] + 2, mid_x, frame_box[1] + 2), fill=c1, width=max(2, int(4 * scale)))
        draw.line((mid_x, frame_box[1] + 2, frame_box[2] - int(12 * scale), frame_box[1] + 2), fill=c2, width=max(2, int(4 * scale)))

    inner_x0 = pad + int(12 * scale)
    inner_x1 = width - pad - int(12 * scale)

    # 1. Title bar
    title_y0 = pad + int(10 * scale)
    title_y1 = title_y0 + int(42 * scale)
    draw.rounded_rectangle((inner_x0, title_y0, inner_x1, title_y1), radius=int(8 * scale), fill=textbox_bg, outline=(52, 48, 44), width=max(1, int(2 * scale)))

    pip_r = max(7, int(11 * scale))
    pip_font = _load_font("sans_bold", max(8, int(11 * scale)))
    pips_left = _draw_mana_pips(draw, mana_cost, inner_x1 - int(8 * scale), (title_y0 + title_y1) // 2, pip_r, pip_font)

    title_font_size = max(12, int(19 * scale))
    title_font = _load_font("bold", title_font_size)
    max_title_w = max(60, pips_left - inner_x0 - int(16 * scale))
    while title_font_size > 10 and draw.textlength(card_name, font=title_font) > max_title_w:
        title_font_size -= 1
        title_font = _load_font("bold", title_font_size)
    draw.text((inner_x0 + int(10 * scale), title_y0 + int(9 * scale)), card_name, fill=(22, 20, 18), font=title_font)

    # 2. Artwork frame
    art_y0 = title_y1 + int(8 * scale)
    art_y1 = art_y0 + int(272 * scale)
    art_box = (inner_x0 + int(4 * scale), art_y0, inner_x1 - int(4 * scale), art_y1)
    if art_image_path and Path(art_image_path).exists():
        art_img = Image.open(art_image_path).convert("RGB")
        fitted = ImageOps.fit(art_img, (art_box[2] - art_box[0], art_box[3] - art_box[1]))
        img.paste(fitted, (art_box[0], art_box[1]))
    else:
        _draw_procedural_art(img, art_box, palette_key, colors, primary_type, art_prompt, scale)
    draw = ImageDraw.Draw(img)
    draw.rectangle(art_box, outline=(36, 32, 28), width=max(2, int(2.5 * scale)))

    # 3. Type line bar + Rarity gem
    type_y0 = art_y1 + int(8 * scale)
    type_y1 = type_y0 + int(36 * scale)
    draw.rounded_rectangle((inner_x0, type_y0, inner_x1, type_y1), radius=int(8 * scale), fill=textbox_bg, outline=(52, 48, 44), width=max(1, int(2 * scale)))

    badge_bg, badge_fg = RARITY_BADGE_COLORS.get(rarity, RARITY_BADGE_COLORS["common"])
    gem_r = max(7, int(11 * scale))
    gem_cx = inner_x1 - int(16 * scale)
    gem_cy = (type_y0 + type_y1) // 2
    draw.ellipse((gem_cx - gem_r, gem_cy - gem_r, gem_cx + gem_r, gem_cy + gem_r), fill=badge_bg, outline=(24, 24, 24), width=1)
    gem_letter = rarity[0].upper() if rarity else "C"
    gem_font = _load_font("sans_bold", max(8, int(11 * scale)))
    gb = draw.textbbox((0, 0), gem_letter, font=gem_font)
    draw.text((gem_cx - (gb[2] - gb[0]) / 2, gem_cy - (gb[3] - gb[1]) / 2 - gb[1] / 2), gem_letter, fill=badge_fg, font=gem_font)

    type_font_size = max(10, int(15 * scale))
    type_font = _load_font("bold", type_font_size)
    max_type_w = max(60, gem_cx - gem_r - inner_x0 - int(18 * scale))
    while type_font_size > 9 and draw.textlength(type_line, font=type_font) > max_type_w:
        type_font_size -= 1
        type_font = _load_font("bold", type_font_size)
    draw.text((inner_x0 + int(10 * scale), type_y0 + int(8 * scale)), type_line, fill=(22, 20, 18), font=type_font)

    # 4. Rules & Flavor text box
    text_y0 = type_y1 + int(8 * scale)
    text_y1 = frame_box[3] - int(18 * scale)
    text_box = (inner_x0 + int(4 * scale), text_y0, inner_x1 - int(4 * scale), text_y1)
    draw.rectangle(text_box, fill=textbox_bg, outline=(52, 48, 44), width=max(1, int(2 * scale)))

    text_pad_x = int(12 * scale)
    text_pad_y = int(12 * scale)
    text_max_w = (text_box[2] - text_box[0]) - 2 * text_pad_x
    text_avail_h = (text_box[3] - text_box[1]) - int(36 * scale if (has_pt or has_loyalty) else 18 * scale)

    body_size = max(11, int(16.5 * scale))
    body_font = _load_font("regular", body_size)
    flav_font = _load_font("italic", max(9, body_size - 2))

    wrapped_rules = _wrap_text_pixels(draw, oracle_text, body_font, text_max_w) if oracle_text else []
    wrapped_flav = _wrap_text_pixels(draw, flavor_text, flav_font, text_max_w) if flavor_text else []

    # Shrink font gracefully if text is dense
    while body_size > 9:
        line_h = int(body_size * 1.35)
        flav_h = int(max(9, body_size - 2) * 1.30)
        total_h = len(wrapped_rules) * line_h + (int(14 * scale) + len(wrapped_flav) * flav_h if wrapped_flav else 0)
        if total_h <= text_avail_h:
            break
        body_size -= 1
        body_font = _load_font("regular", body_size)
        flav_font = _load_font("italic", max(8, body_size - 2))
        wrapped_rules = _wrap_text_pixels(draw, oracle_text, body_font, text_max_w) if oracle_text else []
        wrapped_flav = _wrap_text_pixels(draw, flavor_text, flav_font, text_max_w) if flavor_text else []

    cursor_y = text_y0 + text_pad_y
    line_h = int(body_size * 1.32)
    for ln in wrapped_rules:
        if cursor_y + line_h > text_y1 - int(10 * scale):
            break
        draw.text((text_box[0] + text_pad_x, cursor_y), ln, fill=(24, 22, 20), font=body_font)
        cursor_y += line_h

    if wrapped_flav and cursor_y + int(18 * scale) < text_y1 - int(22 * scale):
        if wrapped_rules:
            cursor_y += int(6 * scale)
            draw.line(
                (text_box[0] + text_pad_x, cursor_y, text_box[2] - text_pad_x, cursor_y),
                fill=(165, 158, 146),
                width=1,
            )
            cursor_y += int(6 * scale)
        flav_h = int(max(8, body_size - 2) * 1.28)
        for fl in wrapped_flav:
            if cursor_y + flav_h > text_y1 - int(14 * scale):
                break
            draw.text((text_box[0] + text_pad_x, cursor_y), fl, fill=(76, 70, 62), font=flav_font)
            cursor_y += flav_h

    # 5. Bottom-right P/T box (Creatures & Vehicles) or Loyalty shield (Planeswalkers)
    if has_pt:
        pt_label = f"{int(power)}/{int(toughness)}"
        pt_w, pt_h = int(76 * scale), int(34 * scale)
        pt_box = (inner_x1 - pt_w + int(2 * scale), frame_box[3] - pt_h + int(6 * scale), inner_x1 + int(2 * scale), frame_box[3] + int(6 * scale))
        draw.rounded_rectangle(pt_box, radius=int(8 * scale), fill=frame_bg, outline=(34, 30, 26), width=max(2, int(2.5 * scale)))
        pt_font = _load_font("bold", max(12, int(19 * scale)))
        pb = draw.textbbox((0, 0), pt_label, font=pt_font)
        draw.text(
            ((pt_box[0] + pt_box[2]) / 2 - (pb[2] - pb[0]) / 2, (pt_box[1] + pt_box[3]) / 2 - (pb[3] - pb[1]) / 2 - pb[1] / 2),
            pt_label,
            fill=(20, 18, 16),
            font=pt_font,
        )
    elif has_loyalty:
        loy_label = str(int(loyalty))
        lw, lh = int(58 * scale), int(38 * scale)
        lx0 = inner_x1 - lw + int(2 * scale)
        ly0 = frame_box[3] - lh + int(8 * scale)
        shield = [
            (lx0, ly0 + int(6 * scale)),
            (lx0 + lw // 2, ly0),
            (lx0 + lw, ly0 + int(6 * scale)),
            (lx0 + lw - int(5 * scale), ly0 + lh - int(8 * scale)),
            (lx0 + lw // 2, ly0 + lh),
            (lx0 + int(5 * scale), ly0 + lh - int(8 * scale)),
        ]
        draw.polygon(shield, fill=(28, 28, 32), outline=(218, 186, 118))
        loy_font = _load_font("sans_bold", max(12, int(17 * scale)))
        lb = draw.textbbox((0, 0), loy_label, font=loy_font)
        draw.text(
            (lx0 + lw / 2 - (lb[2] - lb[0]) / 2, ly0 + lh / 2 - (lb[3] - lb[1]) / 2 - lb[1] / 2),
            loy_label,
            fill=(248, 244, 232),
            font=loy_font,
        )

    # 6. Bottom collector footer inside matte black border
    foot_font = _load_font("sans_bold", max(8, int(10 * scale)))
    cnum = collector_str or _clean_str(row.get("collector_number", "001"))
    arch = _clean_str(row.get("archetype_tag", ""))
    footer_left = f"{cnum}  {gem_letter}  •  {set_code.upper()}  •  EN"
    draw.text((pad + int(6 * scale), height - int(24 * scale)), footer_left, fill=(214, 214, 220), font=foot_font)
    if arch:
        arch_short = arch[:28]
        aw = draw.textlength(arch_short, font=foot_font)
        draw.text((width - pad - int(6 * scale) - aw, height - int(24 * scale)), arch_short, fill=(168, 174, 186), font=foot_font)

    if output_path is not None:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(out, format="PNG")
    return img


def render_contact_sheet_png(
    df: pd.DataFrame,
    output_path: str | Path,
    max_cards: int = 8,
    cols: int = 4,
    card_width: int = 360,
    set_code: str = "POC",
    title: str | None = None,
) -> Path:
    """
    Render a curated multi-card PNG contact sheet showcasing diverse card types, rarities,
    subtypes (Vehicle/Equipment/Saga/Aura), Planeswalkers, and Signpost Uncommons.
    """
    selected_indices: list[Any] = []

    def _pick_one(mask: pd.Series) -> None:
        if len(selected_indices) >= max_cards:
            return
        candidates = df[mask & (~df.index.isin(selected_indices))]
        if len(candidates) > 0:
            selected_indices.append(candidates.index[0])

    tags_series = df["type_tags"].apply(parse_list_field) if "type_tags" in df.columns else pd.Series([[]] * len(df), index=df.index)
    has_rules = df["oracle_text"].fillna("").astype(str).str.strip() != "" if "oracle_text" in df.columns else pd.Series(True, index=df.index)
    _pick_one(df["primary_type"] == "Planeswalker")
    if "is_signpost" in df.columns:
        _pick_one((df["is_signpost"] == True) & has_rules)  # noqa: E712
        if len(selected_indices) < 2:
            _pick_one(df["is_signpost"] == True)  # noqa: E712
    _pick_one((df["primary_type"] == "Creature") & (df["rarity_name"] == "mythic") & has_rules)
    if not any((df.loc[i, "primary_type"] == "Creature") and (df.loc[i, "rarity_name"] == "mythic") for i in selected_indices):
        _pick_one((df["primary_type"] == "Creature") & (df["rarity_name"] == "mythic"))
    _pick_one(tags_series.apply(lambda t: "Vehicle" in t))
    _pick_one(tags_series.apply(lambda t: "Equipment" in t))
    _pick_one(tags_series.apply(lambda t: "Saga" in t))
    if not any("Saga" in tags_series.loc[i] for i in selected_indices):
        _pick_one(tags_series.apply(lambda t: "Aura" in t))
    _pick_one(df["primary_type"].isin(["Instant", "Sorcery"]) & (df["rarity_name"].isin(["rare", "uncommon"])))
    _pick_one(df["primary_type"] == "Land")

    # Fill any remaining slots across diverse primary types
    for idx in df.index:
        if len(selected_indices) >= max_cards:
            break
        if idx not in selected_indices:
            selected_indices.append(idx)

    n = len(selected_indices)
    cols = max(1, min(cols, n))
    rows = int(math.ceil(n / cols))
    card_h = int(round(card_width * 1.4))
    gap = 24
    margin = 36
    header_h = 64

    canvas_w = margin * 2 + cols * card_width + (cols - 1) * gap
    canvas_h = header_h + margin + rows * card_h + (rows - 1) * gap + margin
    sheet = Image.new("RGB", (canvas_w, canvas_h), (22, 26, 34))
    draw = ImageDraw.Draw(sheet)

    hdr_text = title or f"MTG Card Generator — Phase 4 Printable Card Showcase ({set_code.upper()}, {len(df)} Cards)"
    hdr_font = _load_font("sans_bold", 24)
    draw.text((margin, 20), hdr_text, fill=(238, 242, 248), font=hdr_font)

    total_str = str(len(df)).zfill(3)
    for pos, idx in enumerate(selected_indices):
        r_idx = pos // cols
        c_idx = pos % cols
        row = df.loc[idx]
        cnum = _clean_str(row.get("collector_number", str(pos + 1).zfill(3)))
        card_img = render_card_png(
            row,
            width=card_width,
            set_code=set_code,
            collector_str=f"{cnum}/{total_str}",
        )
        px = margin + c_idx * (card_width + gap)
        py = header_h + r_idx * (card_h + gap)
        sheet.paste(card_img, (px, py))

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, format="PNG")
    return out


def _mse_mana_cost(mana_cost: str) -> str:
    """Convert '{2}{W}{U}' -> '2WU' and '{W/U}' -> 'W/U' for MSE casting_cost field."""
    tokens = _MANA_TOKEN_RE.findall(mana_cost or "")
    return "".join(tokens)


def _mse_rule_text(oracle_text: str) -> str:
    """Wrap mana/tap symbols inside MSE <sym>...</sym> tags."""
    if not oracle_text:
        return ""
    return _MANA_TOKEN_RE.sub(lambda m: f"<sym>{m.group(1)}</sym>", oracle_text)


def _mse_indent_multiline(key: str, text: str) -> list[str]:
    if not text:
        return []
    lines = text.splitlines()
    if len(lines) == 1:
        return [f"\t{key}: {lines[0]}"]
    out = [f"\t{key}:"]
    for ln in lines:
        out.append(f"\t\t{ln}")
    return out


def export_mse_set(
    df: pd.DataFrame,
    output_path: str | Path,
    set_name: str = "Generated MTG Set",
    set_code: str = "GEN",
) -> Path:
    """
    Export a generated set to a Magic Set Editor 2 (`.mse-set`) ZIP archive
    containing a UTF-8 `set` manifest compatible with MSE's `m15-altered` stylesheet.
    """
    rarity_map = {
        "common": "common",
        "uncommon": "uncommon",
        "rare": "rare",
        "mythic": "mythic rare",
    }

    lines = [
        "mse_version: 2.0.2",
        "game: magic",
        "game_version: 2024-06-07",
        "stylesheet: m15-altered",
        "stylesheet_version: 2024-09-01",
        "set_info:",
        f"\ttitle: {set_name}",
        f"\tset_code: {set_code.upper()}",
        "\tset_language: EN",
        "\tcopyright: Generated by mtg-card-generator (Phase 4)",
    ]

    for pos, (_, row) in enumerate(df.iterrows(), start=1):
        tl = _clean_str(row.get("type_line", row.get("primary_type", "Creature")))
        if "—" in tl:
            super_type, sub_type = [p.strip() for p in tl.split("—", 1)]
        else:
            super_type, sub_type = tl, ""

        rar = rarity_map.get(_clean_str(row.get("rarity_name", "common")).lower(), "common")
        mc = _mse_mana_cost(_clean_str(row.get("mana_cost", "")))
        rules = _mse_rule_text(_clean_str(row.get("oracle_text", "")))
        flav = _clean_str(row.get("flavor_text", ""))
        cnum = _clean_str(row.get("collector_number", str(pos).zfill(3)))

        lines.append("card:")
        lines.append("\thas_styling: false")
        lines.append(f"\tname: {_clean_str(row.get('card_name', f'Card {pos}'))}")
        if mc:
            lines.append(f"\tcasting_cost: {mc}")
        lines.append(f"\tsuper_type: {super_type}")
        if sub_type:
            lines.append(f"\tsub_type: {sub_type}")
        lines.append(f"\trarity: {rar}")
        lines.extend(_mse_indent_multiline("rule_text", rules))
        lines.extend(_mse_indent_multiline("flavor_text", flav))

        power = row.get("power")
        toughness = row.get("toughness")
        if power is not None and toughness is not None and not pd.isna(power) and not pd.isna(toughness):
            lines.append(f"\tpower: {int(power)}")
            lines.append(f"\ttoughness: {int(toughness)}")

        loyalty = row.get("loyalty")
        if loyalty is not None and not pd.isna(loyalty):
            lines.append(f"\tloyalty: {int(loyalty)}")

        lines.append(f"\tcard_code_text: {cnum}")
        lines.append("\tillustrator: AI Art Prompt")

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    content = "\n".join(lines) + "\n"
    with zipfile.ZipFile(out, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("set", content.encode("utf-8"))
    return out


def export_scryfall_json(
    df: pd.DataFrame,
    output_path: str | Path,
    set_name: str = "Generated MTG Set",
    set_code: str = "GEN",
) -> Path:
    """Export the generated set to a structured Scryfall-compatible JSON file."""
    cards_out: list[dict[str, Any]] = []
    for pos, (_, row) in enumerate(df.iterrows(), start=1):
        power = row.get("power")
        toughness = row.get("toughness")
        loyalty = row.get("loyalty")
        rec: dict[str, Any] = {
            "object": "card",
            "set": set_code.lower(),
            "set_name": set_name,
            "collector_number": _clean_str(row.get("collector_number", str(pos).zfill(3))),
            "name": _clean_str(row.get("card_name", "")),
            "mana_cost": _clean_str(row.get("mana_cost", "")),
            "cmc": int(row["cmc"]) if not pd.isna(row.get("cmc")) else 0,
            "type_line": _clean_str(row.get("type_line", "")),
            "oracle_text": _clean_str(row.get("oracle_text", "")),
            "colors": _extract_colors(row.to_dict()),
            "rarity": _clean_str(row.get("rarity_name", "common")).lower(),
            "keywords": parse_list_field(row.get("keywords", [])),
            "type_tags": parse_list_field(row.get("type_tags", [])),
            "archetype_tag": _clean_str(row.get("archetype_tag", "")),
            "is_signpost": bool(row.get("is_signpost", False)),
            "flavor_text": _clean_str(row.get("flavor_text", "")),
            "art_prompt": _clean_str(row.get("art_prompt", "")),
        }
        if power is not None and toughness is not None and not pd.isna(power) and not pd.isna(toughness):
            rec["power"] = str(int(power))
            rec["toughness"] = str(int(toughness))
        if loyalty is not None and not pd.isna(loyalty):
            rec["loyalty"] = str(int(loyalty))
        cards_out.append(rec)

    payload = {
        "object": "list",
        "set_code": set_code.upper(),
        "set_name": set_name,
        "total_cards": len(cards_out),
        "data": cards_out,
    }
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return out
