"""Adhigam Avenue branded draft graphics and optional silent reels.

The layouts intentionally echo the supplied Canva work: warm editorial ivory,
deep cinematic teal, gold accents, strong typography and the tree emblem. This
module only creates local review assets; it never publishes anything.
"""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parent
DEFAULT_LOGO = ROOT / "assets" / "adhigam-avenue-logo.png"
DEFAULT_OPENING = ROOT / "assets" / "animated-logo-opening.mp4"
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

    eyebrow = "INDUSTRY NEWS" if pack.get("subtitle", "").lower().startswith("coaching") else "RESEARCH INSIGHT"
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
    _block(draw, "WHAT CHANGED", (108, content_top + 30, 260, 34), colors["coral"],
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


def _dark_texture(draw, width, height, colors):
    for offset in range(-height, width, 86):
        draw.line((offset, 0, offset + height, height), fill=(12, 43, 46), width=2)
    for y in range(190, height - 100, 160):
        draw.arc((width - 470, y - 250, width + 100, y + 320), 80, 270,
                 fill=colors["forest"], width=2)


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
    footer_y = _contact_footer(image, draw, brand, colors, warnings, dark=True)

    _block(draw, str(pack.get("eyebrow") or "UPCOMING COHORT").upper(), (68, body_top, 610, 38),
           colors["gold"], brand, warnings, 24, 17, "headline", spacing=3)
    title_h = 330 if height > 1500 else 250
    _block(draw, pack.get("title", ""), (68, body_top + 62, 650, title_h), colors["white"],
           brand, warnings, 84 if height > 1500 else 72, 34, "headline", spacing=9,
           stroke_width=1, stroke_fill=colors["white"])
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
    ink = colors["white"] if dark else colors["forest"]
    label_fill = colors["ivory"] if dark else colors["forest"]
    label_ink = colors["deep"] if dark else colors["white"]
    draw.rounded_rectangle((74, top + 34, 540, top + 105), radius=32, fill=label_fill)
    _block(draw, "BEYOND ADVICE", (104, top + 52, 405, 34), label_ink, brand, warnings,
           27, 20, "headline", spacing=3, align="center")
    _block(draw, f"{index + 1:02d}  /  {total:02d}", (830, top + 51, 175, 35),
           colors["gold"], brand, warnings, 20, 15, "headline", spacing=3, align="right")
    text_top = top + 205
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
    if pack.get("kind") == "batch":
        _render_batch(pack, path, height, brand, colors, warnings)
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
    for index, content in enumerate((pack.get("carousel_slides") or [])[:6]):
        slide = dict(pack, **content)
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
