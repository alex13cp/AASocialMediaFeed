"""Adhigam Avenue branded draft graphics and optional silent reels.

The layouts intentionally echo the supplied Canva work: warm editorial ivory,
deep cinematic teal, gold accents, strong typography and the tree emblem. This
module only creates local review assets; it never publishes anything.
"""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parent
DEFAULT_LOGO = ROOT / "assets" / "adhigam-avenue-logo.png"
DEFAULT_OPENING = ROOT / "assets" / "animated-logo-opening.mp4"
DEFAULT_ICF_BADGE = ROOT / "assets" / "icf-level1.png"
DEFAULTS = {
    "ink": "#0A3030",
    "deep": "#071A20",
    "forest": "#123F3B",
    "gold": "#D2A64A",
    "amber": "#F4B83F",
    "sage": "#9AB5A5",
    "ivory": "#F7F2E8",
    "paper": "#FFFDF8",
    "coral": "#D8663B",
    "white": "#FFFFFF",
}


class MediaFactError(RuntimeError):
    """A required fact (date, price, contact, credential) did not fit its artwork box."""


def _font(size, config, role="body"):
    from PIL import ImageFont
    configured = {
        "body": config.get("font_path"),
        "headline": config.get("headline_font_path"),
        "serif": config.get("serif_font_path"),
    }.get(role)
    families = {
        "body": ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"),
        "headline": ("C:/Windows/Fonts/bahnschrift.ttf", "C:/Windows/Fonts/arialbd.ttf"),
        "serif": ("C:/Windows/Fonts/georgiab.ttf", "C:/Windows/Fonts/timesbd.ttf"),
    }
    for candidate in (configured, *families.get(role, families["body"]), "DejaVuSans.ttf"):
        if candidate:
            try:
                return ImageFont.truetype(str(candidate), size)
            except OSError:
                pass
    return ImageFont.load_default(size=size)


def _wrap(draw, text, font, width):
    lines = []
    for paragraph in str(text).splitlines() or [""]:
        if not paragraph.strip():
            lines.append("")
            continue
        line = ""
        for word in paragraph.split():
            proposal = line + (" " if line else "") + word
            if draw.textlength(proposal, font=font) <= width:
                line = proposal
                continue
            if line:
                lines.append(line)
                line = ""
            for char in word:
                if line and draw.textlength(line + char, font=font) > width:
                    lines.append(line)
                    line = ""
                line += char
        lines.append(line)
    return "\n".join(lines)


def _block(draw, text, box, color, brand, warnings, max_size=56, min_size=24,
           role="body", spacing=10, align="left", stroke_width=0, stroke_fill=None,
           required=False):
    if not text:
        return
    x, y, width, height = box
    shortened = False
    for size in range(max_size, min_size - 1, -2):
        font = _font(size, brand, role)
        wrapped = _wrap(draw, text, font, width)
        bounds = draw.multiline_textbbox((0, 0), wrapped, font=font, spacing=spacing,
                                         align=align, stroke_width=stroke_width)
        if bounds[3] - bounds[1] <= height:
            break
    else:
        lines = wrapped.splitlines()
        while lines:
            shortened = True
            lines[-1] = lines[-1].rstrip("…") + "…"
            while len(lines[-1]) > 1 and draw.textlength(lines[-1], font=font) > width:
                lines[-1] = lines[-1][:-2] + "…"
            wrapped = "\n".join(lines)
            bounds = draw.multiline_textbbox((0, 0), wrapped, font=font, spacing=spacing,
                                             align=align, stroke_width=stroke_width)
            if bounds[3] - bounds[1] <= height:
                break
            lines.pop()
    if shortened and required:
        # A cut-off price, date or contact line would be a wrong fact, not a style issue.
        raise MediaFactError(f"Required fact did not fit the artwork: {str(text)[:80]!r}.")
    if shortened:
        warnings.append("Text was shortened to fit; review the exported artwork.")
    text_width = bounds[2] - bounds[0]
    text_x = x
    if align == "center":
        text_x = x + max(0, (width - text_width) / 2)
    elif align == "right":
        text_x = x + max(0, width - text_width)
    draw.multiline_text((text_x, y - bounds[1]), wrapped, font=font, fill=color,
                        spacing=spacing, align=align, stroke_width=stroke_width,
                        stroke_fill=stroke_fill or color)


def _palette(brand, warnings):
    from PIL import ImageColor
    aliases = {
        "ink": brand.get("primary"),
        "forest": brand.get("primary"),
        "ivory": brand.get("background"),
    }
    colors = {}
    for key, default in DEFAULTS.items():
        try:
            colors[key] = ImageColor.getrgb(brand.get(key) or aliases.get(key) or default)
        except (ValueError, TypeError):
            colors[key] = ImageColor.getrgb(default)
            warnings.append(f"Invalid brand colour for {key}; the Adhigam default was used.")
    return colors


def _asset_path(value, fallback=None):
    if value:
        path = Path(str(value)).expanduser()
        return path if path.is_absolute() else ROOT / path
    return fallback


def _paste_logo(image, brand, box, warnings, opacity=255):
    from PIL import Image, ImageEnhance, ImageOps
    path = _asset_path(brand.get("logo_path"), DEFAULT_LOGO)
    if not path or not path.is_file():
        warnings.append("Adhigam logo unavailable; add assets/adhigam-avenue-logo.png.")
        return False
    try:
        with Image.open(path) as source:
            mark = source.convert("RGBA")
            alpha = mark.getchannel("A")
            bbox = alpha.getbbox()
            if bbox:
                mark = mark.crop(bbox)
            mark = ImageOps.contain(mark, (box[2], box[3]))
            if opacity < 255:
                mark.putalpha(ImageEnhance.Brightness(mark.getchannel("A")).enhance(opacity / 255))
            x = box[0] + (box[2] - mark.width) // 2
            y = box[1] + (box[3] - mark.height) // 2
            image.paste(mark, (x, y), mark)
        return True
    except (OSError, ValueError):
        warnings.append("Adhigam logo could not be opened; verify logo_path.")
        return False


def _paste_hero(image, brand, box, overlay, warnings):
    """Place an optional approved portrait/photo; no synthetic trainer is invented."""
    from PIL import Image, ImageOps
    path = _asset_path(brand.get("hero_image_path"))
    if not path:
        return False
    if not path.is_file():
        warnings.append("Configured hero image is unavailable; the graphic treatment was used.")
        return False
    try:
        with Image.open(path) as source:
            hero = ImageOps.fit(source.convert("RGB"), (box[2], box[3]), centering=(0.5, 0.35))
            hero = hero.convert("RGBA")
            hero.alpha_composite(Image.new("RGBA", hero.size, overlay))
            image.paste(hero, (box[0], box[1]), hero)
        return True
    except (OSError, ValueError):
        warnings.append("Configured hero image could not be opened.")
        return False


def _paste_icf_badge(image, brand, box, warnings):
    """Place the supplied Level 1 accreditation mark without recolouring it."""
    from PIL import Image, ImageOps
    path = _asset_path(brand.get("icf_level1_badge_path"), DEFAULT_ICF_BADGE)
    try:
        with Image.open(path) as source:
            mark = source.convert("RGBA")
            bbox = mark.getchannel("A").getbbox()
            if bbox:
                mark = mark.crop(bbox)
            mark = ImageOps.contain(mark, (box[2], box[3]))
            x = box[0] + (box[2] - mark.width) // 2
            y = box[1] + (box[3] - mark.height) // 2
            image.paste(mark, (x, y), mark)
    except (OSError, ValueError, TypeError):
        warnings.append("ICF Level 1 badge unavailable; verify the badge file before posting.")


def _header(image, draw, brand, colors, warnings, dark=False, compact=False):
    height = image.height
    logo_size = 82 if compact else (112 if height > 1500 else 92)
    top = 42 if compact else (62 if height > 1500 else 48)
    _paste_logo(image, brand, (66, top, logo_size, logo_size), warnings)
    name_color = colors["white"] if dark else colors["forest"]
    _block(draw, (brand.get("name") or "Adhigam Avenue").upper(),
           (66 + logo_size + 22, top + 12, 560, 44), name_color, brand, warnings,
           30 if compact else 34, 22, "headline", spacing=4)
    descriptor = brand.get("descriptor") or "COACH EDUCATION • LEADERSHIP • GROWTH"
    _block(draw, descriptor, (66 + logo_size + 22, top + 57, 650, 32),
           colors["gold"], brand, warnings, 18, 14, "headline", spacing=2)
    draw.line((66, top + logo_size + 22, 1014, top + logo_size + 22),
              fill=colors["gold"], width=3)
    draw.line((66, top + logo_size + 29, 350, top + logo_size + 29),
              fill=colors["sage"], width=2)
    return top + logo_size + 56


def _contact_footer(image, draw, brand, colors, warnings, dark=False):
    h = image.height
    footer_h = 118 if h > 1500 else 104
    y = h - footer_h
    fill = colors["deep"] if dark else colors["paper"]
    text = colors["white"] if dark else colors["forest"]
    draw.rectangle((0, y, 1080, h), fill=fill)
    draw.rectangle((0, y, 1080, y + 7), fill=colors["gold"])
    website = brand.get("website") or "adhigamavenue.com"
    email = brand.get("email") or "info@adhigamavenue.com"
    phone_us = brand.get("phone_us") or "+1-(571) 578-7791"
    phone_india = brand.get("phone_india") or "+91-9022725030"
    _block(draw, website.upper(), (62, y + 16, 455, 30), text, brand, warnings,
           22, 17, "headline", spacing=3, required=True)
    _block(draw, email, (550, y + 16, 467, 30), text, brand, warnings,
           22, 16, "body", spacing=3, align="right", required=True)
    _block(draw, "USA " + phone_us, (62, y + 54, 455, 30), text, brand, warnings,
           21, 16, "body", spacing=3, required=True)
    _block(draw, "India " + phone_india, (550, y + 54, 467, 30), text, brand, warnings,
           21, 16, "body", spacing=3, align="right", required=True)
    return y


def _decorative_orbits(draw, center, colors, scale=1.0, dark=False):
    cx, cy = center
    ring = colors["gold"]
    subtle = colors["sage"] if dark else (220, 210, 188)
    for radius, width in ((182, 3), (145, 2), (104, 2)):
        r = int(radius * scale)
        draw.arc((cx - r, cy - r, cx + r, cy + r), 198, 515,
                 fill=ring if radius == 182 else subtle, width=width)
    draw.line((cx - int(210 * scale), cy, cx + int(210 * scale), cy), fill=subtle, width=2)
    draw.line((cx, cy - int(210 * scale), cx, cy + int(210 * scale)), fill=subtle, width=2)


def _review_ribbon(draw, pack, footer_y, brand, colors, warnings):
    label = "DEMO — NOT FOR PUBLICATION" if pack.get("demo") else pack.get("review_label", "")
    if not label:
        return
    y = footer_y - 52
    draw.rectangle((0, y, 1080, footer_y), fill=colors["coral"])
    _block(draw, label, (60, y + 12, 960, 30), colors["white"], brand, warnings,
           20, 15, "headline", spacing=2, align="center")


def _render_news(pack, path, height, brand, colors, warnings):
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (1080, height), colors["ivory"])
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 1080, 16), fill=colors["forest"])
    draw.rectangle((0, 16, 1080, 24), fill=colors["gold"])
    body_top = _header(image, draw, brand, colors, warnings, dark=False)
    footer_y = _contact_footer(image, draw, brand, colors, warnings, dark=False)

    eyebrow = pack.get("eyebrow") or ("INDUSTRY NEWS" if pack.get("subtitle", "").lower().startswith("coaching")
                                      else "RESEARCH INSIGHT")
    _block(draw, eyebrow, (70, body_top, 440, 38), colors["coral"], brand, warnings,
           24, 17, "headline", spacing=3)
    draw.rounded_rectangle((754, body_top - 2, 1004, body_top + 47), radius=22,
                           fill=colors["forest"])
    source = str(pack.get("source_credit", "")).split("|")[0].strip() or "TRUSTED SOURCE"
    _block(draw, source.upper(), (775, body_top + 10, 208, 25), colors["white"],
           brand, warnings, 16, 12, "headline", spacing=2, align="center")

    title_y = body_top + 72
    title_h = 330 if height > 1500 else 250
    title_w = 760 if height > 1500 else 740
    _block(draw, pack.get("title", ""), (70, title_y, title_w, title_h), colors["forest"],
           brand, warnings, 78 if height > 1500 else 68, 32, "serif", spacing=12)
    orbit_x = 900
    orbit_y = title_y + (170 if height > 1500 else 130)
    _decorative_orbits(draw, (orbit_x, orbit_y), colors, 0.58 if height < 1500 else 0.68)
    _paste_logo(image, brand, (orbit_x - 68, orbit_y - 68, 136, 136), warnings, opacity=235)

    content_top = title_y + title_h + 30
    content_bottom = footer_y - 150
    summary = str(pack.get("summary") or pack.get("subtitle", ""))
    question = str(pack.get("question") or pack.get("cta", ""))
    summary_h = max(190, int((content_bottom - content_top) * 0.55))
    draw.rounded_rectangle((70, content_top, 1010, content_top + summary_h), radius=28,
                           fill=colors["paper"], outline=colors["sage"], width=2)
    draw.rectangle((70, content_top, 81, content_top + summary_h), fill=colors["gold"])
    _block(draw, str(pack.get("summary_label") or "WHAT CHANGED"), (108, content_top + 30, 260, 34), colors["coral"],
           brand, warnings, 20, 15, "headline", spacing=3)
    _block(draw, summary, (108, content_top + 82, 852, summary_h - 108), colors["ink"],
           brand, warnings, 36 if height > 1500 else 31, 21, "body", spacing=12)

    question_top = content_top + summary_h + 28
    question_h = max(92, footer_y - 28 - question_top)
    draw.rounded_rectangle((70, question_top, 1010, question_top + question_h), radius=28,
                           fill=colors["forest"])
    _block(draw, "A QUESTION FOR COACHES", (108, question_top + 24, 390, 30),
           colors["gold"], brand, warnings, 19, 14, "headline", spacing=2)
    _block(draw, question, (108, question_top + 65, 850, question_h - 145), colors["white"],
           brand, warnings, 31, 19, "serif", spacing=9)
    _block(draw, pack.get("cta", "READ THE ORIGINAL • SHARE YOUR PERSPECTIVE").upper(),
           (108, question_top + question_h - 58, 850, 30), colors["sage"],
           brand, warnings, 17, 13, "headline", spacing=2)
    _review_ribbon(draw, pack, footer_y, brand, colors, warnings)
    image.save(path, format="PNG")


# ---------------------------------------------------------------------------
# Rich insight templates
#
# A single generic layout made the feed look repetitive. These ten templates
# all sit inside the same Adhigam system (ivory/teal, gold accents, the logo
# header and contact footer) but give each insight its own composition, so a
# scroll through the feed reads as a varied, considered publication rather than
# one repeated card. The pack's "template" value selects one; campaign.py
# rotates them so the same layout is not used twice in a row.
# ---------------------------------------------------------------------------

INSIGHT_TEMPLATES = (
    "editorial", "spotlight", "toolkit", "framework", "model",
    "checklist", "competency", "bookshelf", "statcard", "mythfact",
)
DARK_TEMPLATES = {"spotlight", "statcard", "competency"}


def _insight_points(pack, limit=5):
    """Explicit talking points, or short sentences derived from the body copy."""
    points = pack.get("points")
    if isinstance(points, list):
        cleaned = [str(p).strip() for p in points if str(p).strip()]
        if cleaned:
            return cleaned[:limit]
    text = " ".join(str(pack.get(k, "")) for k in ("summary", "why_it_matters"))
    parts = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    return (parts or [str(pack.get("summary", ""))])[:limit]


def _tpl_editorial(img, draw, pack, brand, colors, warnings, top, footer_y, height, dark):
    span = footer_y - top
    _block(draw, (pack.get("eyebrow") or "COACHING INSIGHT").upper(), (70, top, 560, 38),
           colors["coral"], brand, warnings, 24, 17, "headline", spacing=3)
    source = str(pack.get("source_credit") or "ADHIGAM AVENUE").split("|")[0].strip().upper()
    draw.rounded_rectangle((744, top - 2, 1010, top + 46), radius=22, fill=colors["forest"])
    _block(draw, source, (764, top + 10, 226, 25), colors["white"], brand, warnings,
           15, 12, "headline", spacing=2, align="center")
    title_y = top + 70
    title_h = int(span * 0.26)
    _block(draw, pack.get("title", ""), (70, title_y, 840, title_h), colors["forest"],
           brand, warnings, 66 if height > 1500 else 54, 30, "serif", spacing=10)
    _decorative_orbits(draw, (912, title_y + title_h // 2), colors, 0.5 if height < 1500 else 0.6)
    _paste_logo(img, brand, (858, title_y + title_h // 2 - 54, 108, 108), warnings, opacity=230)
    content_top = title_y + title_h + 28
    content_bottom = footer_y - 28
    summary_h = int((content_bottom - content_top) * 0.56)
    draw.rounded_rectangle((70, content_top, 1010, content_top + summary_h), radius=28,
                           fill=colors["paper"], outline=colors["sage"], width=2)
    draw.rectangle((70, content_top, 81, content_top + summary_h), fill=colors["gold"])
    _block(draw, str(pack.get("summary_label") or "THE INSIGHT"), (108, content_top + 28, 320, 34),
           colors["coral"], brand, warnings, 20, 15, "headline", spacing=3)
    _block(draw, pack.get("summary", ""), (108, content_top + 80, 852, summary_h - 104),
           colors["ink"], brand, warnings, 34 if height > 1500 else 29, 20, "body", spacing=11)
    q_top = content_top + summary_h + 24
    draw.rounded_rectangle((70, q_top, 1010, content_bottom), radius=28, fill=colors["forest"])
    _block(draw, "A QUESTION FOR COACHES", (108, q_top + 24, 440, 30), colors["gold"],
           brand, warnings, 19, 14, "headline", spacing=2)
    _block(draw, pack.get("question", ""), (108, q_top + 64, 852, content_bottom - q_top - 120),
           colors["white"], brand, warnings, 30, 18, "serif", spacing=9)
    _block(draw, str(pack.get("cta") or "").upper(), (108, content_bottom - 52, 852, 30),
           colors["sage"], brand, warnings, 17, 13, "headline", spacing=2)


def _tpl_spotlight(img, draw, pack, brand, colors, warnings, top, footer_y, height, dark):
    span = footer_y - top
    _block(draw, (pack.get("eyebrow") or "BEYOND ADVICE").upper(), (120, top + 26, 840, 42),
           colors["gold"], brand, warnings, 26, 18, "headline", spacing=4, align="center")
    title_y = top + int(span * 0.17)
    title_h = int(span * 0.40)
    _block(draw, pack.get("title", ""), (80, title_y, 920, title_h), colors["white"],
           brand, warnings, 76 if height > 1500 else 58, 30, "serif", spacing=12, align="center")
    rule_y = title_y + title_h + 18
    draw.line((330, rule_y, 750, rule_y), fill=colors["gold"], width=4)
    _block(draw, pack.get("summary", ""), (120, rule_y + 32, 840, int(span * 0.19)),
           colors["sage"], brand, warnings, 32 if height > 1500 else 27, 19, "body",
           spacing=10, align="center")
    if height > 1500:
        emblem_y = top + int(span * 0.80)
        _decorative_orbits(draw, (540, emblem_y), colors, 0.5, dark=True)
        _paste_logo(img, brand, (486, emblem_y - 54, 108, 108), warnings, opacity=120)
    q_top = footer_y - 150
    _block(draw, pack.get("question", ""), (120, q_top, 840, 130), colors["gold"],
           brand, warnings, 30, 18, "serif", spacing=8, align="center")


def _tpl_toolkit(img, draw, pack, brand, colors, warnings, top, footer_y, height, dark):
    span = footer_y - top
    _block(draw, (pack.get("eyebrow") or "A COACHING TOOL").upper(), (70, top, 760, 38),
           colors["coral"], brand, warnings, 24, 17, "headline", spacing=3)
    title_y = top + 56
    title_h = int(span * 0.18)
    _block(draw, pack.get("title", ""), (70, title_y, 940, title_h), colors["forest"],
           brand, warnings, 60 if height > 1500 else 48, 28, "serif", spacing=8)
    rows = [("WHAT IT IS", pack.get("summary", "")),
            ("WHEN TO USE IT", pack.get("why_it_matters", "")),
            ("TRY THIS", pack.get("question", ""))]
    cards_top = title_y + title_h + 24
    gap = 20
    card_h = (footer_y - 28 - cards_top - gap * 2) // 3
    for index, (label, text) in enumerate(rows):
        y = cards_top + index * (card_h + gap)
        draw.rounded_rectangle((70, y, 1010, y + card_h), radius=22,
                               fill=colors["paper"], outline=colors["sage"], width=2)
        draw.rectangle((70, y, 81, y + card_h), fill=colors["gold"])
        mid = y + card_h // 2
        draw.ellipse((104, mid - 26, 156, mid + 26), fill=colors["forest"])
        _block(draw, str(index + 1), (104, mid - 15, 52, 30), colors["gold"], brand, warnings,
               24, 16, "headline", align="center")
        _block(draw, label, (186, y + 24, 780, 28), colors["coral"], brand, warnings,
               18, 14, "headline", spacing=2)
        _block(draw, text, (186, y + 58, 800, card_h - 78), colors["ink"], brand, warnings,
               26, 15, "body", spacing=7)


def _tpl_framework(img, draw, pack, brand, colors, warnings, top, footer_y, height, dark):
    span = footer_y - top
    _block(draw, (pack.get("eyebrow") or "A COACHING FRAMEWORK").upper(), (70, top, 820, 38),
           colors["coral"], brand, warnings, 24, 17, "headline", spacing=3)
    title_y = top + 56
    title_h = int(span * 0.15)
    _block(draw, pack.get("title", ""), (70, title_y, 940, title_h), colors["forest"],
           brand, warnings, 58 if height > 1500 else 48, 28, "serif", spacing=8)
    points = _insight_points(pack, 5)
    note_h = int(span * 0.16)
    list_top = title_y + title_h + 20
    list_bottom = footer_y - 28 - note_h - 20
    count = max(len(points), 1)
    row_h = (list_bottom - list_top) // count
    line_x = 104
    draw.line((line_x, list_top + row_h // 2, line_x, list_top + row_h * (count - 1) + row_h // 2),
              fill=colors["sage"], width=3)
    for index, point in enumerate(points):
        cy = list_top + index * row_h + row_h // 2
        draw.ellipse((line_x - 28, cy - 28, line_x + 28, cy + 28), fill=colors["forest"],
                     outline=colors["gold"], width=3)
        _block(draw, str(index + 1), (line_x - 28, cy - 15, 56, 30), colors["gold"],
               brand, warnings, 24, 16, "headline", align="center")
        _block(draw, point, (line_x + 58, cy - row_h // 2 + 16, 848, row_h - 32),
               colors["ink"], brand, warnings, 28, 15, "body", spacing=6)
    nb_top = list_bottom + 20
    draw.rounded_rectangle((70, nb_top, 1010, footer_y - 28), radius=22, fill=colors["forest"])
    _block(draw, "WHY IT HELPS", (100, nb_top + 22, 320, 26), colors["gold"], brand, warnings,
           19, 14, "headline", spacing=2)
    _block(draw, pack.get("why_it_matters", "") or pack.get("question", ""),
           (100, nb_top + 54, 850, footer_y - 28 - nb_top - 70), colors["white"], brand, warnings,
           24, 15, "body", spacing=6)


def _tpl_model(img, draw, pack, brand, colors, warnings, top, footer_y, height, dark):
    span = footer_y - top
    _block(draw, (pack.get("eyebrow") or "A COACHING MODEL").upper(), (70, top, 760, 38),
           colors["coral"], brand, warnings, 24, 17, "headline", spacing=3)
    title_y = top + 56
    title_h = int(span * 0.15)
    _block(draw, pack.get("title", ""), (70, title_y, 940, title_h), colors["forest"],
           brand, warnings, 58 if height > 1500 else 48, 28, "serif", spacing=8)
    points = _insight_points(pack, 4)
    while len(points) < 4:
        points.append("")
    grid_top = title_y + title_h + 22
    cap_h = int(span * 0.14)
    grid_bottom = footer_y - 28 - cap_h - 20
    gap = 20
    gw = (940 - gap) // 2
    gh = (grid_bottom - grid_top - gap) // 2
    for index in range(4):
        r, c = index // 2, index % 2
        x = 70 + c * (gw + gap)
        y = grid_top + r * (gh + gap)
        draw.rounded_rectangle((x, y, x + gw, y + gh), radius=20,
                               fill=colors["paper"], outline=colors["sage"], width=2)
        draw.rectangle((x, y, x + gw, y + 7), fill=colors["gold"])
        draw.ellipse((x + 24, y + 26, x + 70, y + 72), fill=colors["forest"])
        _block(draw, str(index + 1), (x + 24, y + 38, 46, 26), colors["gold"], brand, warnings,
               20, 14, "headline", align="center")
        _block(draw, points[index], (x + 86, y + 30, gw - 110, gh - 56), colors["ink"],
               brand, warnings, 25, 14, "body", spacing=6)
    cap_top = grid_bottom + 20
    draw.rounded_rectangle((70, cap_top, 1010, footer_y - 28), radius=22, fill=colors["forest"])
    _block(draw, pack.get("question", "") or pack.get("why_it_matters", ""),
           (100, cap_top + 24, 850, footer_y - 28 - cap_top - 44), colors["white"], brand, warnings,
           26, 15, "serif", spacing=7)


def _tpl_checklist(img, draw, pack, brand, colors, warnings, top, footer_y, height, dark):
    span = footer_y - top
    _block(draw, (pack.get("eyebrow") or "FOR YOUR NEXT SESSION").upper(), (70, top, 820, 38),
           colors["coral"], brand, warnings, 24, 17, "headline", spacing=3)
    title_y = top + 56
    title_h = int(span * 0.16)
    _block(draw, pack.get("title", ""), (70, title_y, 940, title_h), colors["forest"],
           brand, warnings, 60 if height > 1500 else 48, 28, "serif", spacing=8)
    points = _insight_points(pack, 5)
    q_h = int(span * 0.16)
    list_top = title_y + title_h + 20
    list_bottom = footer_y - 28 - q_h - 20
    count = max(len(points), 1)
    row_h = (list_bottom - list_top) // count
    for index, point in enumerate(points):
        y = list_top + index * row_h
        box = y + (row_h - 56) // 2
        draw.rounded_rectangle((74, box, 130, box + 56), radius=14, fill=colors["gold"])
        draw.line((88, box + 30, 100, box + 42), fill=colors["forest"], width=6)
        draw.line((100, box + 42, 118, box + 16), fill=colors["forest"], width=6)
        _block(draw, point, (156, y + 10, 844, row_h - 20), colors["ink"], brand, warnings,
               28, 15, "body", spacing=6)
        if index < count - 1:
            draw.line((156, y + row_h - 2, 1006, y + row_h - 2), fill=colors["sage"], width=1)
    q_top = list_bottom + 20
    draw.rounded_rectangle((70, q_top, 1010, footer_y - 28), radius=22, fill=colors["forest"])
    _block(draw, "TAKE IT INTO PRACTICE", (100, q_top + 22, 420, 26), colors["gold"],
           brand, warnings, 19, 14, "headline", spacing=2)
    _block(draw, pack.get("question", ""), (100, q_top + 54, 850, footer_y - 28 - q_top - 70),
           colors["white"], brand, warnings, 26, 15, "serif", spacing=7)


def _tpl_competency(img, draw, pack, brand, colors, warnings, top, footer_y, height, dark):
    span = footer_y - top
    _block(draw, (pack.get("eyebrow") or "ICF CORE COMPETENCY").upper(), (70, top + 6, 940, 40),
           colors["gold"], brand, warnings, 26, 18, "headline", spacing=4, align="center")
    med_cy = top + int(span * 0.26)
    radius = 118 if height > 1500 else 100
    draw.ellipse((540 - radius, med_cy - radius, 540 + radius, med_cy + radius),
                 outline=colors["gold"], width=6)
    inner = radius - 18
    draw.ellipse((540 - inner, med_cy - inner, 540 + inner, med_cy + inner), fill=(13, 52, 52))
    number = str(pack.get("number") or "").strip()
    if number:
        _block(draw, number, (440, med_cy - 56, 200, 112), colors["gold"], brand, warnings,
               96 if height > 1500 else 78, 40, "headline", align="center")
    else:
        _paste_logo(img, brand, (540 - inner + 20, med_cy - inner + 20,
                                 (inner - 20) * 2, (inner - 20) * 2), warnings, opacity=230)
    title_y = med_cy + radius + 26
    _block(draw, pack.get("title", ""), (90, title_y, 900, int(span * 0.16)), colors["white"],
           brand, warnings, 58 if height > 1500 else 46, 28, "serif", spacing=8, align="center")
    panel_top = title_y + int(span * 0.18)
    panel_bottom = footer_y - 28 - int(span * 0.16) - 20
    draw.rounded_rectangle((70, panel_top, 1010, panel_bottom), radius=24, fill=(13, 52, 52),
                           outline=colors["sage"], width=2)
    draw.rectangle((70, panel_top, 81, panel_bottom), fill=colors["gold"])
    _block(draw, str(pack.get("summary_label") or "IN PRACTICE"), (108, panel_top + 26, 400, 30),
           colors["gold"], brand, warnings, 19, 14, "headline", spacing=2)
    _block(draw, pack.get("summary", ""), (108, panel_top + 68, 852, panel_bottom - panel_top - 92),
           colors["white"], brand, warnings, 30 if height > 1500 else 26, 17, "body", spacing=9)
    q_top = panel_bottom + 20
    _block(draw, pack.get("question", ""), (108, q_top, 864, footer_y - 28 - q_top),
           colors["gold"], brand, warnings, 27, 16, "serif", spacing=7, align="center")


def _tpl_bookshelf(img, draw, pack, brand, colors, warnings, top, footer_y, height, dark):
    span = footer_y - top
    _block(draw, (pack.get("eyebrow") or "FROM THE COACHING LIBRARY").upper(), (70, top, 820, 38),
           colors["coral"], brand, warnings, 24, 17, "headline", spacing=3)
    spine_x, spine_y = 828, top + 64
    spine_w, spine_h = 142, int(span * 0.40)
    draw.rectangle((spine_x, spine_y, spine_x + spine_w, spine_y + spine_h), fill=colors["forest"])
    draw.rectangle((spine_x, spine_y, spine_x + 10, spine_y + spine_h), fill=colors["gold"])
    draw.line((spine_x + spine_w - 6, spine_y, spine_x + spine_w - 6, spine_y + spine_h),
              fill=colors["gold"], width=3)
    for ratio in (0.12, 0.88):
        ly = spine_y + int(spine_h * ratio)
        draw.line((spine_x + 26, ly, spine_x + spine_w - 22, ly), fill=colors["gold"], width=2)
    _paste_logo(img, brand, (spine_x + 30, spine_y + spine_h // 2 - 48, spine_w - 56, 96),
                warnings, opacity=235)
    title_y = top + 64
    _block(draw, pack.get("title", ""), (70, title_y, 720, int(span * 0.22)), colors["forest"],
           brand, warnings, 56 if height > 1500 else 46, 28, "serif", spacing=8)
    author = str(pack.get("author") or "").strip()
    if author:
        _block(draw, author.upper(), (70, title_y + int(span * 0.22) + 6, 720, 32), colors["coral"],
               brand, warnings, 20, 15, "headline", spacing=2)
    content_top = max(spine_y + spine_h, title_y + int(span * 0.22) + 44) + 20
    idea_h = int((footer_y - 28 - content_top) * 0.5)
    draw.rounded_rectangle((70, content_top, 1010, content_top + idea_h), radius=24,
                           fill=colors["paper"], outline=colors["sage"], width=2)
    draw.rectangle((70, content_top, 81, content_top + idea_h), fill=colors["gold"])
    _block(draw, str(pack.get("summary_label") or "THE BIG IDEA"), (108, content_top + 24, 400, 30),
           colors["coral"], brand, warnings, 19, 14, "headline", spacing=2)
    _block(draw, pack.get("summary", ""), (108, content_top + 64, 852, idea_h - 88), colors["ink"],
           brand, warnings, 30 if height > 1500 else 26, 16, "body", spacing=8)
    take_top = content_top + idea_h + 20
    draw.rounded_rectangle((70, take_top, 1010, footer_y - 28), radius=24, fill=colors["forest"])
    _block(draw, "ONE TAKEAWAY FOR COACHES", (108, take_top + 22, 460, 28), colors["gold"],
           brand, warnings, 19, 14, "headline", spacing=2)
    _block(draw, pack.get("why_it_matters", "") or pack.get("question", ""),
           (108, take_top + 60, 852, footer_y - 28 - take_top - 78), colors["white"], brand, warnings,
           27, 15, "body", spacing=7)


def _tpl_statcard(img, draw, pack, brand, colors, warnings, top, footer_y, height, dark):
    span = footer_y - top
    _block(draw, (pack.get("eyebrow") or "WORTH PAUSING ON").upper(), (120, top + 20, 840, 40),
           colors["gold"], brand, warnings, 26, 18, "headline", spacing=4, align="center")
    stat = str(pack.get("stat") or "").strip()
    stat_y = top + int(span * 0.14)
    stat_h = int(span * 0.30)
    if stat:
        _block(draw, stat, (60, stat_y, 960, stat_h), colors["gold"], brand, warnings,
               150 if height > 1500 else 120, 48, "headline", spacing=6, align="center")
        _block(draw, pack.get("title", ""), (120, stat_y + stat_h + 10, 840, int(span * 0.16)),
               colors["white"], brand, warnings, 44 if height > 1500 else 36, 24, "serif",
               spacing=9, align="center")
    else:
        _block(draw, "“", (470, top + int(span * 0.08), 140, 120), colors["gold"],
               brand, warnings, 150 if height > 1500 else 120, 60, "serif", align="center")
        _block(draw, pack.get("title", ""), (80, stat_y + 20, 920, stat_h + int(span * 0.12)),
               colors["white"], brand, warnings, 72 if height > 1500 else 54, 30, "serif",
               spacing=12, align="center")
    draw.line((330, top + int(span * 0.64), 750, top + int(span * 0.64)),
              fill=colors["gold"], width=4)
    _block(draw, pack.get("summary", ""), (120, top + int(span * 0.67), 840, int(span * 0.18)),
           colors["sage"], brand, warnings, 30 if height > 1500 else 25, 18, "body",
           spacing=9, align="center")
    q_top = footer_y - (150 if height < 1500 else 210)
    _block(draw, pack.get("question", ""), (120, q_top, 840, 120), colors["gold"], brand, warnings,
           28, 17, "serif", spacing=7, align="center")


def _tpl_mythfact(img, draw, pack, brand, colors, warnings, top, footer_y, height, dark):
    span = footer_y - top
    gap = 24
    half = (footer_y - 28 - top - gap) // 2
    myth = pack.get("myth") or pack.get("title", "")
    fact = pack.get("fact") or pack.get("summary", "")
    draw.rounded_rectangle((70, top, 1010, top + half), radius=26, fill=colors["coral"])
    _block(draw, "MYTH", (108, top + 30, 300, 44), colors["white"], brand, warnings,
           38, 26, "headline", spacing=3)
    draw.line((112, top + 86, 220, top + 86), fill=colors["white"], width=3)
    _block(draw, re.sub(r"^\s*myth[:\-\s]*", "", str(myth), flags=re.I),
           (108, top + int(half * 0.34), 852, int(half * 0.56)), colors["white"], brand, warnings,
           40 if height > 1500 else 32, 20, "serif", spacing=9)
    fact_top = top + half + gap
    draw.rounded_rectangle((70, fact_top, 1010, fact_top + half), radius=26, fill=colors["forest"])
    _block(draw, "FACT", (108, fact_top + 30, 300, 44), colors["gold"], brand, warnings,
           38, 26, "headline", spacing=3)
    draw.line((112, fact_top + 86, 220, fact_top + 86), fill=colors["gold"], width=3)
    _block(draw, fact, (108, fact_top + int(half * 0.30), 852, int(half * 0.46)),
           colors["white"], brand, warnings, 34 if height > 1500 else 28, 19, "body", spacing=9)
    _block(draw, pack.get("question", ""), (108, fact_top + half - 58, 852, 44), colors["sage"],
           brand, warnings, 24, 15, "serif", spacing=5)


_INSIGHT_TEMPLATES = {
    "editorial": _tpl_editorial, "spotlight": _tpl_spotlight, "toolkit": _tpl_toolkit,
    "framework": _tpl_framework, "model": _tpl_model, "checklist": _tpl_checklist,
    "competency": _tpl_competency, "bookshelf": _tpl_bookshelf, "statcard": _tpl_statcard,
    "mythfact": _tpl_mythfact,
}


def _render_insight(pack, path, height, brand, colors, warnings):
    """Render a content-bank insight using one of the rotating templates."""
    from PIL import Image, ImageDraw
    template = pack.get("template") if pack.get("template") in _INSIGHT_TEMPLATES else "editorial"
    dark = template in DARK_TEMPLATES
    image = Image.new("RGB", (1080, height), colors["deep"] if dark else colors["ivory"])
    draw = ImageDraw.Draw(image)
    if dark:
        _dark_texture(draw, 1080, height, colors)
        draw.rectangle((0, 0, 20, height), fill=colors["gold"])
        draw.rectangle((20, 0, 28, height), fill=colors["sage"])
    else:
        draw.rectangle((0, 0, 1080, 16), fill=colors["forest"])
        draw.rectangle((0, 16, 1080, 24), fill=colors["gold"])
    top = _header(image, draw, brand, colors, warnings, dark=dark)
    if pack.get("icf_level1_badge"):
        _paste_icf_badge(image, brand, (870, 35, 115, 115), warnings)
    footer_y = _contact_footer(image, draw, brand, colors, warnings, dark=dark)
    _INSIGHT_TEMPLATES[template](image, draw, pack, brand, colors, warnings,
                                 top, footer_y, height, dark)
    _review_ribbon(draw, pack, footer_y, brand, colors, warnings)
    image.save(path, format="PNG")


def _dark_texture(draw, width, height, colors):
    for offset in range(-height, width, 86):
        draw.line((offset, 0, offset + height, height), fill=(12, 43, 46), width=2)
    for y in range(190, height - 100, 160):
        draw.arc((width - 470, y - 250, width + 100, y + 320), 80, 270,
                 fill=colors["forest"], width=2)


def _render_batch_feature(pack, path, height, brand, colors, warnings):
    """Premium ivory cohort poster with individually dated start-zone cards."""
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (1080, height), colors["ivory"])
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 1080, 16), fill=colors["forest"])
    draw.rectangle((0, 16, 1080, 23), fill=colors["gold"])
    top = _header(image, draw, brand, colors, warnings, dark=False)
    if pack.get("icf_level1_badge"):
        _paste_icf_badge(image, brand, (870, 35, 115, 115), warnings)
    footer_y = _contact_footer(image, draw, brand, colors, warnings)

    _block(draw, str(pack.get("eyebrow") or "UPCOMING COHORT").upper(),
           (70, top, 800, 36), colors["coral"], brand, warnings, 24, 17, "headline", spacing=3)
    _block(draw, pack.get("headline") or "Build the craft.\nGrow as a coach.",
           (70, top + 64, 930, 185), colors["forest"], brand, warnings,
           70, 38, "serif", spacing=9)
    _block(draw, pack.get("creative_subtitle") or pack.get("subtitle", ""),
           (74, top + 270, 920, 90), colors["ink"], brand, warnings, 31, 22, "body", spacing=8)

    cohort_y = top + 390
    draw.line((70, cohort_y - 18, 1010, cohort_y - 18), fill=colors["sage"], width=2)
    _block(draw, "COHORT", (74, cohort_y, 180, 25), colors["coral"], brand, warnings,
           18, 14, "headline", spacing=2)
    _block(draw, pack.get("cohort_name") or pack.get("title", ""),
           (74, cohort_y + 36, 920, 75), colors["forest"], brand, warnings,
           36, 22, "headline", spacing=5, required=bool(pack.get("cohort_name")))

    zones = pack.get("time_zones") or []
    if len(zones) != 5 or any(not all(item.get(k) for k in ("label", "date", "time", "zone"))
                               for item in zones):
        raise MediaFactError("Required five time-zone start values are missing.")
    zones_y = cohort_y + 142
    _block(draw, "FIRST SESSION • LOCAL START TIMES", (74, zones_y, 850, 30),
           colors["forest"], brand, warnings, 21, 15, "headline", spacing=2)
    cards_y = zones_y + 48
    gap = 12
    card_w = (940 - gap * 4) // 5
    for index, zone in enumerate(zones):
        x = 70 + index * (card_w + gap)
        draw.rounded_rectangle((x, cards_y, x + card_w, cards_y + 158), radius=12,
                               fill=colors["paper"], outline=colors["sage"], width=2)
        draw.rectangle((x, cards_y, x + card_w, cards_y + 6), fill=colors["gold"])
        _block(draw, zone["label"], (x + 10, cards_y + 18, card_w - 20, 24),
               colors["coral"], brand, warnings, 16, 13, "headline", spacing=2, align="center", required=True)
        _block(draw, zone["time"], (x + 9, cards_y + 55, card_w - 18, 35),
               colors["forest"], brand, warnings, 27, 19, "headline", spacing=2, align="center", required=True)
        _block(draw, zone["date"] + "  " + zone["zone"],
               (x + 8, cards_y + 105, card_w - 16, 40), colors["ink"], brand, warnings,
               16, 12, "body", spacing=3, align="center", required=True)

    note_y = cards_y + 176
    _block(draw, "First session shown; later local times may change with daylight saving.",
           (74, note_y, 930, 40), colors["ink"], brand, warnings, 19, 15, "body", spacing=3)
    offer = pack.get("fee_offer") or {}
    fee = str(offer.get("current") or "")
    if fee:
        label = "EARLY BIRD" if offer.get("is_early_bird") else "PROGRAMME FEE"
        _block(draw, label, (74, note_y + 47, 235, 32),
               colors["coral"], brand, warnings, 21, 16, "headline", spacing=3, required=True)
        _block(draw, fee, (310, note_y + 45, 690, 40),
               colors["forest"], brand, warnings, 27, 18, "headline", spacing=3, required=True)
        original = str(offer.get("original") or "")
        if original:
            _block(draw, "FULL FEE", (74, note_y + 87, 160, 30),
                   colors["ink"], brand, warnings, 19, 15, "headline", spacing=3, required=True)
            _block(draw, original, (235, note_y + 86, 760, 32),
                   colors["ink"], brand, warnings, 21, 16, "body", spacing=3, required=True)
            font = _font(21, brand, "body")
            width = draw.textlength(original, font=font)
            if width <= 760:
                bounds = draw.textbbox((0, 0), original, font=font)
                strike_y = note_y + 86 + (bounds[3] - bounds[1]) / 2
                draw.line((235, strike_y, 235 + width, strike_y), fill=colors["coral"], width=2)
    cta_y = footer_y - 112
    learning = pack.get("learning_experience") or {}
    points = learning.get("learning_points") or []
    if height > 1500 and points and cta_y - (note_y + 140) > 260:
        panel_top = note_y + 140
        panel_bottom = cta_y - 42
        draw.rounded_rectangle((70, panel_top, 1010, panel_bottom), radius=24,
                               fill=colors["paper"], outline=colors["sage"], width=2)
        _block(draw, "THE LEARNING EXPERIENCE", (105, panel_top + 35, 760, 32),
               colors["coral"], brand, warnings, 21, 16, "headline", spacing=3)
        _block(draw, "\n\n".join("• " + str(point) for point in points[:2]),
               (105, panel_top + 100, 860, panel_bottom - panel_top - 130), colors["ink"],
               brand, warnings, 30, 20, "body", spacing=9, required=True)
    draw.rounded_rectangle((70, cta_y, 620, cta_y + 78), radius=8, fill=colors["forest"])
    _block(draw, str(pack.get("cta_button") or "EXPLORE THE PROGRAMME"), (95, cta_y + 23, 500, 35), colors["white"],
           brand, warnings, 24, 17, "headline", spacing=3, align="center")
    _block(draw, (brand.get("website") or "adhigamavenue.com").upper(),
           (660, cta_y + 27, 350, 30), colors["forest"], brand, warnings,
           21, 15, "headline", spacing=2, align="right")
    _review_ribbon(draw, pack, footer_y, brand, colors, warnings)
    image.save(path, format="PNG")


def _render_batch(pack, path, height, brand, colors, warnings):
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (1080, height), colors["deep"])
    draw = ImageDraw.Draw(image)
    _dark_texture(draw, 1080, height, colors)
    hero_h = int(height * 0.48)
    has_hero = _paste_hero(image, brand, (560, 165, 520, hero_h), (3, 24, 29, 128), warnings)
    if not has_hero:
        draw.ellipse((650, 175, 1150, 675), fill=(10, 47, 48), outline=colors["gold"], width=3)
        _decorative_orbits(draw, (900, 425), colors, 0.82, dark=True)
        _paste_logo(image, brand, (745, 270, 310, 310), warnings, opacity=210)
    draw.rectangle((0, 0, 20, height), fill=colors["gold"])
    draw.rectangle((20, 0, 28, height), fill=colors["sage"])
    body_top = _header(image, draw, brand, colors, warnings, dark=True)
    if pack.get("icf_level1_badge"):
        _paste_icf_badge(image, brand, (870, 35, 115, 115), warnings)
    footer_y = _contact_footer(image, draw, brand, colors, warnings, dark=True)

    _block(draw, str(pack.get("eyebrow") or "UPCOMING COHORT").upper(), (68, body_top, 610, 38),
           colors["gold"], brand, warnings, 24, 17, "headline", spacing=3)
    title_h = 330 if height > 1500 else 250
    _block(draw, pack.get("title", ""), (68, body_top + 62, 650, title_h), colors["white"],
           brand, warnings, 84 if height > 1500 else 72, 34, "headline", spacing=9,
           stroke_width=1, stroke_fill=colors["white"], required=bool(pack.get("cohort_name")))
    _block(draw, pack.get("subtitle", ""), (70, body_top + title_h + 78, 670, 100),
           colors["sage"], brand, warnings, 35, 22, "serif", spacing=8)

    # Each card carries its own label, so a value can never sit under the wrong heading.
    cards = [card for card in pack.get("fact_cards") or []
             if isinstance(card, dict) and card.get("value")][:3]
    cards_top = max(body_top + title_h + 205, int(height * 0.57))
    card_gap = 18
    card_w = (940 - card_gap * (max(len(cards), 1) - 1)) // max(len(cards), 1)
    card_h = 164 if height > 1500 else 142
    for index, card in enumerate(cards):
        x = 70 + index * (card_w + card_gap)
        draw.rounded_rectangle((x, cards_top, x + card_w, cards_top + card_h), radius=20,
                               fill=(13, 52, 52), outline=colors["sage"], width=2)
        draw.rectangle((x, cards_top, x + card_w, cards_top + 7), fill=colors["gold"])
        _block(draw, str(card.get("label", "")).upper(), (x + 18, cards_top + 24, card_w - 36, 28),
               colors["gold"], brand, warnings, 17, 13, "headline", spacing=2, align="center")
        _block(draw, str(card["value"]), (x + 18, cards_top + 64, card_w - 36, card_h - 79),
               colors["white"], brand, warnings, 25, 16, "body", spacing=6, align="center",
               required=True)

    cta_bottom = footer_y - 34
    desired_cta_h = 138 if height > 1500 else 126
    cta_top = max(cards_top + card_h + 34, cta_bottom - desired_cta_h)
    if cta_bottom > cta_top + 70:
        draw.rounded_rectangle((70, cta_top, 1010, cta_bottom), radius=28, fill=colors["gold"])
        _block(draw, pack.get("cta", "EXPLORE THE PROGRAMME"),
               (110, cta_top + 24, 860, cta_bottom - cta_top - 45), colors["deep"],
               brand, warnings, 32, 19, "headline", spacing=7, align="center")
    _review_ribbon(draw, pack, footer_y, brand, colors, warnings)
    image.save(path, format="PNG")


def _render_learning(pack, path, brand, colors, warnings):
    """Render website-sourced programme learning facts as a separate feed asset."""
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (1080, 1350), colors["ivory"])
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 1080, 16), fill=colors["forest"])
    draw.rectangle((0, 16, 1080, 24), fill=colors["gold"])
    top = _header(image, draw, brand, colors, warnings, dark=False)
    if pack.get("icf_level1_badge"):
        _paste_icf_badge(image, brand, (870, 35, 115, 115), warnings)
    footer_y = _contact_footer(image, draw, brand, colors, warnings)
    _block(draw, "THE LEARNING EXPERIENCE", (70, top, 620, 38), colors["coral"],
           brand, warnings, 23, 17, "headline", spacing=3)
    _block(draw, "What will you learn?", (70, top + 62, 920, 98), colors["forest"],
           brand, warnings, 64, 35, "serif", spacing=8)
    _block(draw, pack.get("cohort_name") or "", (70, top + 178, 920, 66),
           colors["ink"], brand, warnings, 30, 20, "headline", spacing=4,
           required=bool(pack.get("cohort_name")))
    learning = pack.get("learning_experience") or {}
    points = learning.get("learning_points") or []
    y = top + 270
    for index, point in enumerate(points[:4]):
        draw.rounded_rectangle((70, y, 1010, y + 120), radius=20,
                               fill=colors["paper"], outline=colors["sage"], width=2)
        draw.ellipse((96, y + 28, 150, y + 82), fill=colors["forest"])
        _block(draw, f"{index + 1:02d}", (102, y + 43, 42, 24), colors["white"],
               brand, warnings, 16, 13, "headline", spacing=1, align="center")
        _block(draw, str(point), (175, y + 25, 785, 70), colors["ink"],
               brand, warnings, 28, 18, "body", spacing=6, required=True)
        y += 138
    _block(draw, "HOW IT'S DELIVERED", (74, y + 4, 400, 28), colors["coral"],
           brand, warnings, 19, 15, "headline", spacing=2)
    _block(draw, str(learning.get("delivery", "")), (74, y + 42, 920, 85), colors["forest"],
           brand, warnings, 25, 18, "body", spacing=6, required=True)
    _block(draw, "Source: adhigamavenue.com • Review current programme details", (74, footer_y - 44, 930, 25),
           colors["forest"], brand, warnings, 16, 13, "body", spacing=2)
    _review_ribbon(draw, pack, footer_y, brand, colors, warnings)
    image.save(path, format="PNG")


def _render_video_scene(pack, scene, path, index, total, brand, colors, warnings):
    from PIL import Image, ImageDraw
    dark = index % 2 == 0 or index == total - 1
    image = Image.new("RGB", (1080, 1920), colors["deep"] if dark else colors["ivory"])
    draw = ImageDraw.Draw(image)
    if dark:
        _dark_texture(draw, 1080, 1920, colors)
        draw.ellipse((450, 80, 1200, 830), fill=(10, 47, 48), outline=colors["gold"], width=3)
    else:
        draw.rectangle((0, 0, 1080, 22), fill=colors["gold"])
        _decorative_orbits(draw, (890, 430), colors, 1.0)
    top = _header(image, draw, brand, colors, warnings, dark=dark)
    if pack.get("kind") == "batch" and pack.get("icf_level1_badge"):
        _paste_icf_badge(image, brand, (870, 50, 115, 115), warnings)
    ink = colors["white"] if dark else colors["forest"]
    label_fill = colors["ivory"] if dark else colors["forest"]
    label_ink = colors["deep"] if dark else colors["white"]
    draw.rounded_rectangle((74, top + 34, 540, top + 105), radius=32, fill=label_fill)
    _block(draw, "BEYOND ADVICE", (104, top + 52, 405, 34), label_ink, brand, warnings,
           27, 20, "headline", spacing=3, align="center")
    _block(draw, f"{index + 1:02d}  /  {total:02d}", (830, top + 51, 175, 35),
           colors["gold"], brand, warnings, 20, 15, "headline", spacing=3, align="right")
    text_top = top + 205
    scene_zones = scene.get("time_zones") or []
    if scene_zones:
        if len(scene_zones) != 5 or any(not all(item.get(k) for k in ("label", "date", "time", "zone"))
                                        for item in scene_zones):
            raise MediaFactError("Required five time-zone start values are missing.")
        _block(draw, "FIRST SESSION • LOCAL START TIMES", (85, text_top, 910, 50),
               colors["gold"], brand, warnings, 28, 19, "headline", align="center", required=True)
        for index, zone in enumerate(scene_zones):
            row_y = text_top + 100 + index * 112
            draw.line((115, row_y + 85, 965, row_y + 85), fill=colors["sage"], width=2)
            _block(draw, zone["label"], (120, row_y + 10, 255, 55), ink, brand, warnings,
                   30, 20, "headline", spacing=4, required=True)
            value = zone["date"] + "  " + zone["time"] + "  " + zone["zone"]
            _block(draw, value, (390, row_y + 10, 555, 55), ink, brand, warnings,
                   29, 19, "body", spacing=4, align="right", required=True)
    else:
        _block(draw, scene.get("text", ""), (78, text_top, 924, 720), ink, brand, warnings,
               74, 28, "serif" if pack.get("kind") == "news" else "headline", spacing=14,
               align="center", required=bool(scene.get("fact")))
    draw.line((170, 1240, 910, 1240), fill=colors["gold"], width=4)
    note = ("READ • REFLECT • RESPOND" if pack.get("kind") == "news"
            else "LEARN • PRACTISE • GROW")
    _block(draw, note, (160, 1275, 760, 40), colors["gold"], brand, warnings,
           23, 17, "headline", spacing=3, align="center")
    if index == total - 1:
        cta = pack.get("cta", "Continue the conversation")
        draw.rounded_rectangle((116, 1400, 964, 1535), radius=42, fill=colors["gold"])
        _block(draw, cta, (154, 1433, 770, 70), colors["deep"], brand, warnings,
               32, 20, "headline", spacing=7, align="center")
    else:
        _paste_logo(image, brand, (390, 1370, 300, 300), warnings, opacity=225)
    footer_y = _contact_footer(image, draw, brand, colors, warnings, dark=dark)
    _review_ribbon(draw, pack, footer_y, brand, colors, warnings)
    image.save(path, format="PNG")


def _render(pack, path, height, brand, warnings):
    colors = _palette(brand, warnings)
    if pack.get("kind") == "batch" and pack.get("time_zones") and not pack.get("_carousel_slide"):
        _render_batch_feature(pack, path, height, brand, colors, warnings)
    elif pack.get("kind") == "batch":
        _render_batch(pack, path, height, brand, colors, warnings)
    elif pack.get("kind") == "insight" or pack.get("template"):
        _render_insight(pack, path, height, brand, colors, warnings)
    else:
        _render_news(pack, path, height, brand, colors, warnings)


def render_media(pack: dict, out_dir: Path, config: dict, make_video: bool = False) -> dict:
    """Return branded images, video status and warnings; video failures are nonfatal."""
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    result = {"images": [], "video": {"status": "not_requested"}, "warnings": []}
    try:
        import PIL  # noqa: F401; Pillow imports stay lazy for text-only installations.
    except ImportError:
        result["warnings"].append("Pillow is unavailable; install Pillow to render images.")
        result["video"]["status"] = "pending" if make_video else "not_requested"
        return result
    brand = config.get("brand") or {}
    for filename, height in (("feed.png", 1350), ("story.png", 1920)):
        path = out_dir / filename
        _render(pack, path, height, brand, result["warnings"])
        result["images"].append(str(path))
    if pack.get("kind") == "batch" and pack.get("learning_experience", {}).get("learning_points"):
        path = out_dir / "learning-experience.png"
        _render_learning(pack, path, brand, _palette(brand, result["warnings"]), result["warnings"])
        result["images"].append(str(path))
    for index, content in enumerate((pack.get("carousel_slides") or [])[:6]):
        slide = dict(pack, **content, _carousel_slide=True)
        path = out_dir / f"carousel-{index + 1:02d}.png"
        _render(slide, path, 1350, brand, result["warnings"])
        result["images"].append(str(path))
    if not make_video:
        result["warnings"] = list(dict.fromkeys(result["warnings"]))
        return result
    result["video"] = {
        "status": "pending", "kind": "adhigam_branded_silent_reel", "audio": False,
        "trainer_footage": False, "voice": False,
    }
    executable = shutil.which("ffmpeg")
    scenes = pack.get("video_scenes") or []
    if not executable or not scenes:
        result["warnings"].append("Video pending: ffmpeg unavailable or no video scenes supplied.")
        result["warnings"] = list(dict.fromkeys(result["warnings"]))
        return result
    target = out_dir / "slideshow.mp4"
    colors = _palette(brand, result["warnings"])
    try:
        if len(scenes) > 8:
            result["warnings"].append("Video limited to eight scenes; review the selected scenes.")
        with tempfile.TemporaryDirectory(prefix="slides_", dir=out_dir) as staging:
            manifest, total = ["ffconcat version 1.0"], 0
            selected = scenes[:8]
            for index, scene in enumerate(selected):
                duration = max(3, min(10, int(scene.get("duration", 7))))
                frame = f"slide_{index:03d}.png"
                _render_video_scene(pack, scene, Path(staging) / frame, index, len(selected),
                                    brand, colors, result["warnings"])
                manifest.extend([f"file '{frame}'", f"duration {duration}"])
                total += duration
            manifest.append(f"file '{frame}'")
            (Path(staging) / "frames.ffconcat").write_text("\n".join(manifest), encoding="utf-8")
            opening = _asset_path(brand.get("animated_logo_path"), DEFAULT_OPENING)
            include_opening = bool(opening and opening.is_file() and not pack.get("demo"))
            silent_target = Path(staging) / "content.mp4" if include_opening else target
            args = [
                executable, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat",
                "-safe", "1", "-i", "frames.ffconcat", "-vf",
                f"fps=24,fade=t=in:st=0:d=0.45,fade=t=out:st={max(0, total - 0.55)}:d=0.55,format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-an",
                "-t", str(total), "-movflags", "+faststart", str(silent_target),
            ]
            subprocess.run(args, cwd=staging, check=True, capture_output=True, timeout=180,
                           creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            if include_opening:
                # The supplied 16:9 opening stays uncropped in a teal 9:16 canvas.
                # Its original audio plays for the first ten seconds; the rest is silent.
                graph = ("[0:v]trim=duration=10,setpts=PTS-STARTPTS,"
                         "scale=1080:1920:force_original_aspect_ratio=decrease,"
                         "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0x071a20,"
                         "setsar=1,fps=24,format=yuv420p[intro];"
                         "[1:v]setpts=PTS-STARTPTS,setsar=1,fps=24,format=yuv420p[body];"
                         "[intro][body]concat=n=2:v=1:a=0[v]")
                combine = [executable, "-hide_banner", "-loglevel", "error", "-y",
                           "-i", str(opening), "-i", str(silent_target),
                           "-filter_complex", graph, "-map", "[v]", "-map", "0:a:0?",
                           "-af", "apad", "-t", str(total + 10), "-c:v", "libx264",
                           "-preset", "veryfast", "-crf", "23", "-c:a", "aac",
                           "-movflags", "+faststart", str(target)]
                subprocess.run(combine, cwd=staging, check=True, capture_output=True, timeout=240,
                               creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        if not target.is_file() or target.stat().st_size == 0:
            raise OSError("No video file was produced.")
        result["video"].update(status="ready", path=str(target), duration_seconds=total,
                               width=1080, height=1920, fps=24,
                               style="Beyond Advice-inspired warm-gold and deep-teal editorial")
        if include_opening:
            result["video"].update(kind="adhigam_branded_reel", audio=True,
                                   duration_seconds=total + 10, logo_opening_seconds=10,
                                   audio_note="Original logo-opening audio; remaining scenes are silent.")
    except MediaFactError as exc:
        target.unlink(missing_ok=True)
        result["warnings"].append("Video pending: " + str(exc))
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        target.unlink(missing_ok=True)
        result["warnings"].append(
            "Video pending: rendering failed; inspect ffmpeg and scene inputs, then retry."
        )
    result["warnings"] = list(dict.fromkeys(result["warnings"]))
    return result
