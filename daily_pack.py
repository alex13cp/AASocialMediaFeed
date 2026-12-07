"""Adhigam Avenue daily review packs. No social publishing or database writes."""
import argparse
from contextlib import contextmanager
from datetime import datetime, date, timezone
import hashlib
import html
import json
import re
from pathlib import Path
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from batch_data import fetch_batches, validate_batch, batch_fingerprint, batch_settings, BatchDataError
import campaign
from media import MediaFactError
from news import research, select_story, NewsError

ROOT = Path(__file__).resolve().parent
TOPICS = {
    0: "ICF, EMCC and Association for Coaching professional developments",
    2: "emotional intelligence and organizational development research",
    4: "executive coaching and life coaching professional research",
    6: "transactional analysis, neurolinguistic programming and coaching ethics",
}
PLATFORMS = ("linkedin", "instagram", "facebook", "whatsapp")
CAROUSEL_DAYS = (2, 5)

def read_json(path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8-sig"))

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    temp.replace(path)

def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()

@contextmanager
def run_lock():
    path = ROOT / "state" / "run.lock"
    path.parent.mkdir(exist_ok=True)
    stream = path.open("a+b")
    stream.seek(0, 2)
    if stream.tell() == 0:
        stream.write(b"0")
        stream.flush()
    stream.seek(0)
    try:
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        stream.close()
        raise RuntimeError("Another review-pack run is active.") from None
    try:
        yield
    finally:
        stream.close()  # OS releases the lock even if the process crashes.

def local_start(row):
    return datetime.fromisoformat(row["start_eastern"]).replace(tzinfo=ZoneInfo("America/New_York"))

def choose_weekly_batch(reviews, day, previous_event_id=None):
    """Pick a chronologically ranked approved batch for this calendar slot.

    Tuesday and Thursday use rank 1; Saturday uses rank 2. Explicit batch
    runs on other days keep an eligible same-day cohort if one exists, or use
    rank 1. Review blocking reasons are authoritative, including past dates.
    """
    eligible = [review["source"] for review in reviews if not review["blocking_reasons"]]
    eligible.sort(key=lambda row: (local_start(row).astimezone(timezone.utc), int(row["event_id"])))
    rank = 2 if day.weekday() == 5 else 1
    if day.weekday() not in (1, 3, 5) and previous_event_id is not None:
        selected = next((row for row in eligible if row["event_id"] == previous_event_id), None)
        if selected is not None:
            return selected, eligible.index(selected) + 1
    return (eligible[rank - 1] if len(eligible) >= rank else None), rank

def cohort_time_zones(start):
    """Show the actual local date, time and zone for the cohort's first session."""
    places = (("US EASTERN", "America/New_York"), ("US PACIFIC", "America/Los_Angeles"),
              ("LONDON", "Europe/London"), ("INDIA", "Asia/Kolkata"),
              ("JAPAN", "Asia/Tokyo"))
    cards = []
    for label, zone in places:
        local = start.astimezone(ZoneInfo(zone))
        cards.append({"label": label, "date": local.strftime("%d %b %Y"),
                      "time": local.strftime("%I:%M %p").lstrip("0"),
                      "zone": "IST" if label == "INDIA" else local.strftime("%Z")})
    return cards

def fee_presentation(row):
    """Use the early-bird label only when the event status identifies an active offer."""
    current = f"USD {row['price_usd']:,.0f} / INR {row['price_inr']:,.0f}"
    status = " ".join(str(row.get("event_status") or "").casefold().split())
    indicates_early = bool(re.search(r"\bearly[\s-]*(?:bird|price|rate|offer)\b", status))
    ended = bool(re.search(r"\b(?:expired|ended|closed)\b|\bno longer\b|\bnot available\b", status))
    early = indicates_early and not ended
    original_parts = []
    if early:
        for label, current_key, original_key in (("USD", "price_usd", "reference_price_usd"),
                                                 ("INR", "price_inr", "reference_price_inr")):
            value = row.get(original_key)
            if value is not None and value > row[current_key]:
                original_parts.append(f"{label} {value:,.0f}")
    return {"label": "EARLY BIRD FEE" if early else "CURRENT FEE",
            "current": current, "original": " / ".join(original_parts),
            "is_early_bird": early}

def next_step_line(lead, prefix="Next step"):
    return f"{prefix}: {lead['text']}: {lead['url']}\n" if lead else ""

def batch_copy(row, approval, day, demo, learning=None, config=None):
    start = local_start(row)
    india = start.astimezone(ZoneInfo("Asia/Kolkata"))
    et = start.strftime("%d %b %Y, %I:%M %p %Z")
    ist = india.strftime("%d %b %Y, %I:%M %p IST")
    offer = fee_presentation(row)
    price = offer["current"]
    schedule = approval.get("schedule_text") or "Sample only: current timetable needs confirmation."
    credential = approval.get("approved_credential_text") or (
        "Level 1 programme completion does not itself award the individual ICF ACC credential.")
    url = approval.get("registration_url") or "https://adhigamavenue.com/"
    # Accreditation wording is a reviewed claim: it comes from the approval, never a hard-coded default.
    eyebrow = approval.get("eyebrow_text") or "UPCOMING COHORT"
    subtitle = approval.get("subtitle_text") or "Coach education for professionals"
    cohort_name = str(row.get("batch_name") or "").strip()
    # The message follows the cohort's countdown: announce, prove, answer doubts, count down.
    stage = campaign.cohort_stage((india.date() - day).days, day)
    words = {"program": "Level 1", "cohort": cohort_name or "next Level 1 cohort",
             "days": stage["days_left"], "start_date": india.strftime("%d %B").lstrip("0"),
             "when": campaign.when_text(stage["days_left"]),
             "when_upper": campaign.when_text(stage["days_left"]).upper()}
    hook = campaign.fill(stage["hook"], **words)
    angle = campaign.fill(stage["angle"], **words)
    proof = str(approval.get("social_proof_text") or "").strip()
    proof_line = proof + " " if proof else ""
    lead = campaign.lead_capture(config)
    cohort_line = f"Cohort: {cohort_name}\n" if cohort_name else ""
    fee_text = ("Early-bird fee" if offer["is_early_bird"] else "Current fee") + ": " + price
    if offer["original"]:
        fee_text += "\nFull fee: " + offer["original"]
    facts = f"{row['program_name']}\n{cohort_line}Starts: {et}\nIndia: {ist}\n{schedule}\n{fee_text}"
    learning = learning if isinstance(learning, dict) else {}
    points = learning.get("learning_points") or []
    learning_copy = "\n".join("• " + str(point) for point in points)
    learning_section = ("\n\nWhat you'll learn and how:\n" + learning_copy +
                        "\n" + str(learning.get("delivery", ""))) if learning_copy else ""
    next_step = next_step_line(lead)
    instagram_step = next_step or "DM LEVEL1 for programme details. "
    captions = {
        "linkedin": f"{hook}\n\n{proof_line}{angle}{learning_section}\n\n{facts}\n\n{credential}\n\n{next_step}Programme details: {url}",
        "instagram": f"{hook}\n\n{proof_line}{angle}{learning_section}\n\n{facts}\n\n{credential}\n\n{instagram_step}Programme page: {url}",
        "facebook": f"{hook}\n\n{proof_line}{angle}{learning_section}\n\n{facts}\n\n{credential}\n\n{next_step}Details: {url}",
        "whatsapp": f"Adhigam Avenue | Level 1 programme\n{hook}\n\n{proof_line}{angle}{learning_section}\n\n{facts}\n\n{credential}\n\n{next_step}Details and enquiries: {url}",
    }
    if demo:
        captions = {k: "DEMO — DO NOT POST; SAMPLE DATA ONLY\n\n" + v for k, v in captions.items()}
    schedule_cards = [{"label": "EASTERN TIME", "value": et}, {"label": "INDIA TIME", "value": ist}]
    fee_card = {"label": offer["label"], "value": price}
    zones = cohort_time_zones(start)
    zone_scene = "FIRST SESSION\n" + "\n".join(
        f"{item['label']}: {item['date']} {item['time']} {item['zone']}" for item in zones)
    pack = {
        "kind": "batch", "demo": demo, "title": cohort_name or "Your next step in coaching",
        "headline": campaign.fill(stage["headline"], **words),
        "cta_button": (lead or {}).get("button") if stage["name"] in ("launch", "proof", "consider") and (lead or {}).get("button")
                      else campaign.fill(stage["button"], **words),
        "stage": stage["name"], "days_left": stage["days_left"],
        "creative_subtitle": ("Learn through practice, feedback and meaningful conversations."
                              if learning else "Explore a professional pathway in coach education."),
        "cohort_name": cohort_name,
        "time_zones": zones,
        "fee_offer": offer,
        "icf_level1_badge": bool(learning),
        "learning_experience": learning,
        "eyebrow": eyebrow, "subtitle": subtitle,
        "fact_cards": schedule_cards + [fee_card],
        "cta": lead["text"] if lead else "Explore the programme and ask about fit.",
        "source_credit": "Programme details at adhigamavenue.com",
        "review_label": "DEMO — NOT FOR POSTING" if demo else "",
        "video_scenes": [
            {"text": (cohort_name + "\n\n" if cohort_name else "") + hook, "duration": 7,
             "fact": bool(cohort_name)},
            {"text": "Live online learning, peer practice and mentor coaching." if learning else "Explore the curriculum and decide how it fits your goals.", "duration": 7},
            {"text": zone_scene, "duration": 8, "fact": True, "time_zones": zones},
            {"text": offer["label"] + "\n" + price +
                     ("\n\nFULL FEE\n" + offer["original"] if offer["original"] else ""),
             "duration": 7, "fact": True},
            {"text": f"View programme details.\n\n{credential}", "duration": 8, "fact": True},
        ],
    }
    if day.weekday() in CAROUSEL_DAYS:
        pack["carousel_slides"] = [
            {"title": pack["title"], "fact_cards": [
                {"label": "START HERE", "value": "Explore the curriculum and decide how it fits your goals."}]},
            {"title": "Check the schedule", "fact_cards": schedule_cards},
            {"title": "Review the fee", "fact_cards": [fee_card] +
                ([{"label": "FULL FEE", "value": offer["original"]}] if offer["original"] else []) +
                [{"label": "INCLUDES", "value": "Check inclusions on the programme page."}]},
            {"title": "Understand the pathway", "fact_cards": [
                {"label": "CREDENTIAL PATHWAY", "value": credential}]}]
    return pack, captions

def news_copy(story, day, demo, config=None):
    report = f"{story['summary']}\n\nSource: {story['publisher']}, {story['published_at']}\n{story['url']}"
    # News builds trust; one soft, trackable next step keeps interested readers in the funnel.
    lead = campaign.lead_capture(config)
    soft = f"\n\nExploring coach education? {lead['text']}: {lead['url']}" if lead else ""
    captions = {
        "linkedin": f"{story['title']}\n\n{report}\n\nAdhigam Avenue's reflection: {story['why_it_matters']}\n\n{story['question']}{soft}",
        "instagram": f"{story['title']}\n\n{story['summary']}\n\n{story['question']}\n\nSource: {story['publisher']}, {story['published_at']}. Add the original link to the accompanying Story: {story['url']}{soft}",
        "facebook": f"{story['title']}\n\n{report}\n\nA question from Adhigam Avenue: {story['question']}{soft}",
        "whatsapp": f"Coaching {story['kind']}\n\n{story['summary']}\n\n{story['question']}\n\n{story['publisher']} | {story['published_at']}\n{story['url']}{soft}",
    }
    if demo:
        captions = {k: "DEMO — DO NOT POST; SAMPLE STORY\n\n" + v for k, v in captions.items()}
    pack = {
        "kind": "news", "demo": demo, "title": story["title"],
        "subtitle": "Coaching industry update" if story["kind"] == "news" else "Research insight",
        "summary": story["summary"], "question": story["question"],
        "cta": "Read the original source and share your perspective.",
        "source_credit": f"{story['publisher']} | {story['published_at']}",
        "review_label": "DEMO — NOT FOR POSTING" if demo else "",
        "video_scenes": [
            {"text": story["title"], "duration": 6},
            {"text": story["summary"], "duration": 9},
            {"text": story["why_it_matters"], "duration": 9},
            {"text": story["question"], "duration": 6},
        ],
    }
    if day.weekday() in CAROUSEL_DAYS:
        # An empty question shows the call to action instead of repeating the main question.
        pack["carousel_slides"] = [
            {"title": story["title"], "summary": story["summary"], "question": ""},
            {"title": "Why this matters", "summary": story["why_it_matters"], "question": ""},
            {"title": "A question to consider", "summary": story["question"], "question": ""},
            {"title": "Read the original source", "question": "",
             "summary": f"{story['publisher']} | {story['published_at']}\nFull source link in the caption."}]
    return pack, captions

def evergreen_copy(item, day, demo, config=None, template=None):
    """An approved content-bank post rendered with one of the rotating templates.

    Supported types include faq, myth, trainer, story, insight and the richer
    tool, framework, model, book (coaching-library expert idea), tip (live
    coaching) and competency (ICF core competency) formats.
    """
    lead = campaign.lead_capture(config)
    site = str((config or {}).get("brand", {}).get("website") or "adhigamavenue.com")
    url = item.get("url") or ("https://" + site.removeprefix("https://").strip("/") + "/")
    label = campaign.BANK_LABELS.get(item["type"], "Coaching insight")
    body = f"{item['title']}\n\n{item['summary']}\n\n{item['why_it_matters']}\n\n{item['question']}"
    next_step = next_step_line(lead)
    captions = {
        "linkedin": f"{body}\n\n{next_step}Programme details: {url}",
        "instagram": f"{body}\n\n{next_step or 'DM LEVEL1 for programme details. '}Programme page: {url}",
        "facebook": f"{body}\n\n{next_step}Details: {url}",
        "whatsapp": f"Adhigam Avenue | {label}\n\n{body}\n\n{next_step}Details: {url}",
    }
    if demo:
        captions = {k: "DEMO — DO NOT POST; SAMPLE CONTENT\n\n" + v for k, v in captions.items()}
    template = template or campaign.choose_template(item, (), day)
    pack = {
        "kind": "insight", "template": template, "demo": demo, "title": item["title"],
        "eyebrow": label.upper(), "subtitle": label, "summary": item["summary"],
        "why_it_matters": item["why_it_matters"], "question": item["question"],
        "summary_label": campaign.SUMMARY_LABELS.get(item["type"], "THE INSIGHT"),
        "cta": lead["text"] if lead else "Explore the programme and ask about fit.",
        "source_credit": "Adhigam Avenue",
        "review_label": "DEMO — NOT FOR POSTING" if demo else "",
        "video_scenes": [
            {"text": item["title"], "duration": 6},
            {"text": item["summary"], "duration": 9},
            {"text": item["why_it_matters"], "duration": 9},
            {"text": item["question"], "duration": 6},
        ],
    }
    # Optional structured fields let specific templates show richer content; a
    # template that does not use a field simply ignores it.
    for key in ("points", "author", "book", "stat", "number", "myth", "fact"):
        if item.get(key) not in (None, "", []):
            pack[key] = item[key]
    if day.weekday() in CAROUSEL_DAYS:
        pack["carousel_slides"] = [
            {"title": item["title"], "summary": item["summary"], "question": ""},
            {"title": "Why this matters", "summary": item["why_it_matters"], "question": ""},
            {"title": "A question to consider", "summary": item["question"], "question": ""}]
    return pack, captions

def is_full(row):
    status = " ".join(str(row.get("event_status") or "").casefold().split())
    return bool(re.search(r"\b(?:full|sold out|waitlist)\b", status))

def batch_review(rows, approvals, now, demo=False, expected_starts=None):
    reviews, pending = [], {}
    expected_starts = expected_starts or {}
    for row in rows:
        key = str(row["event_id"])
        errors = validate_batch(row, approvals.get(key, {}), now, expected_starts.get(key))
        if not demo and not str(row.get("batch_name") or "").strip():
            errors.append("Cohort BatchName is missing; verify the LMS batch name before promotion.")
        reviews.append({"source": row, "source_fingerprint": batch_fingerprint(row), "blocking_reasons": errors})
        pending[key] = {
            "mapping_verified": False, "registration_open": False,
            "registration_url": "", "schedule_text": "", "approved_credential_text": "",
            "eyebrow_text": "", "subtitle_text": "",
            "source_fingerprint": batch_fingerprint(row),
        }
    # A full cohort is genuine proof of demand, but it is used only once a reviewer
    # copies the sentence into an approval's social_proof_text.
    today = now.astimezone(ZoneInfo("Asia/Kolkata")).date()
    def india_start(row):
        try:
            return local_start(row).astimezone(ZoneInfo("Asia/Kolkata"))
        except (TypeError, ValueError, KeyError):
            return None
    suggestions = campaign.social_proof_suggestions(rows, is_full, india_start, today)
    for entry in pending.values():
        entry["social_proof_text"] = ""
    if suggestions:
        pending["_suggested_social_proof_text"] = suggestions
    state_dir = ROOT / "state" / "demo" if demo else ROOT / "state"
    write_json(state_dir / "latest-batch-review.json", reviews)
    write_json(state_dir / "batch-approvals.pending.json", pending)
    return reviews

def save_pack(folder, pack, captions, inputs, config, args):
    folder.mkdir(parents=True, exist_ok=False)
    # Every own-site and WhatsApp link carries this pack's code, so visits and
    # enquiries can be traced to the platform and post that produced them.
    content_id = f"{folder.parent.name}_{folder.name}"
    hosts = campaign.tracked_hosts(config)
    captions = {platform: campaign.track_caption(text, platform, content_id,
                                                 str(config.get("campaign") or "level1-acc"), hosts)
                for platform, text in captions.items()}
    pack["tracking_code"] = content_id
    write_json(folder / "verified-inputs.json", inputs)
    write_json(folder / "creative-brief.json", pack)
    for platform, caption in captions.items():
        (folder / (platform + ".txt")).write_text(caption + "\n", encoding="utf-8")
    script = "\n\n".join(f"{i+1}. ({s['duration']} seconds) {s['text']}" for i, s in enumerate(pack["video_scenes"]))
    (folder / "video-script.txt").write_text(script + "\n\nThe generated reel uses the logo-opening audio followed by silent text scenes when the opening is installed. Record a trainer if desired and check captions against actual recorded audio.\n", encoding="utf-8")
    prompt = ("Create original background art for the Adhigam Avenue visual system about " +
              pack["title"] + ". Use deep teal, warm ivory, muted sage and restrained gold; "
              "use a premium editorial composition. No text, logos, certificates, fake trainers "
              "or testimonials. The local template adds the supplied logo and exact facts.")
    (folder / "image-prompt.txt").write_text(prompt + "\n", encoding="utf-8")
    media = {"images": [], "video": {"status": "not_requested"}, "warnings": []}
    if not args.no_media and config.get("media", {}).get("enabled", True):
        from media import render_media
        media = render_media(pack, folder / "media", config,
                             make_video=args.video or config.get("media", {}).get("video", False)
                             or pack.get("weekday") in config.get("media", {}).get("video_days", []))
    write_json(folder / "media-status.json", media)
    review = (
        "# Manual review before posting\n\n"
        "- This is a DEMO and must not be posted.\n" if pack["demo"] else "# Manual review before posting\n\n")
    review += (
        "- Read the original news source and verify dates, claims and interpretation.\n"
        "- For a batch, recheck current registration status, timetable, prices and destination URL.\n"
        "- Recheck cohort name and any program-learning.json website-sourced details against the current programme page and selected cohort.\n"
        "- Distinguish Level 1 programme completion from the individual ACC credential.\n"
        "- Read every platform caption and preview the full graphic/video.\n"
        "- Check media-status.json for the audio and opening details; the generated MP4 is not a trainer recording.\n"
        "- Open the next-step link once to check it works; keep the tracking tags in every link.\n"
        "- Post manually. Then record the post URLs in posted-links.txt, and add results after 7 days.\n"
        "- If facts changed, rerun; changed batch facts require updating the approval fingerprint.\n")
    (folder / "REVIEW.md").write_text(review, encoding="utf-8")
    (folder / "posted-links.txt").write_text(campaign.results_log(content_id), encoding="utf-8")
    if pack.get("stage"):
        stage_note = (f"<p><b>Campaign stage:</b> {html.escape(pack['stage'])} · "
                      f"{pack['days_left']} days to the cohort start · tracking code {html.escape(content_id)}</p>")
    else:
        stage_note = f"<p><b>Tracking code:</b> {html.escape(content_id)}</p>"
    sections = "".join("<h2>" + p.title() + "</h2><pre>" + html.escape(captions[p]) + "</pre>" for p in PLATFORMS)
    previews = []
    for filename, label in (("feed.png", "Feed post"), ("story.png", "Story / reel cover"),
                            ("learning-experience.png", "What you will learn")):
        if (folder / "media" / filename).exists():
            previews.append(f'<figure><img src="media/{filename}" alt="{label}"><figcaption>{label}</figcaption></figure>')
    video_block = ('<h2>Branded reel</h2><video controls preload="metadata" src="media/slideshow.mp4"></video>'
                   if (folder / "media" / "slideshow.mp4").exists() else "")
    image_block = '<div class="media">' + ''.join(previews) + '</div>' + video_block
    page = ('<!doctype html><meta charset="utf-8"><title>Adhigam review pack</title>'
            '<style>body{max-width:1100px;margin:40px auto;padding:24px;background:#f7f2e8;color:#123f3b;font:18px system-ui}'
            'pre{white-space:pre-wrap;background:#fffdf8;padding:24px;line-height:1.6;border-left:5px solid #d2a64a}'
            '.media{display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap}figure{margin:0}img{max-width:390px;max-height:690px}'
            'figcaption{margin:8px 0 20px;font-weight:700}video{width:390px;max-height:690px;background:#071a20}h1{font:700 44px Georgia,serif}'
            'h2{margin-top:38px}</style><h1>Daily review pack</h1><p>Manual review required. No posts have been sent.</p>'
            + stage_note + image_block + sections)
    (folder / "preview.html").write_text(page, encoding="utf-8")
    return media

def run(args):
    config_path = Path(args.config).resolve() if args.config else ROOT / "config.json"
    if not config_path.exists() and args.mode == "demo":
        config_path = ROOT / "config.example.json"
    config = read_json(config_path)
    if not isinstance(config, dict):
        raise RuntimeError("config.json is missing. Run setup.ps1 and edit its SQL username.")
    try:
        campaign_zone = ZoneInfo(config.get("timezone", "Asia/Kolkata"))
    except ZoneInfoNotFoundError:
        raise RuntimeError("Timezone database missing. Run setup.ps1 to install tzdata.") from None
    now = datetime.now(timezone.utc)
    today = now.astimezone(campaign_zone).date()
    if args.date:
        if args.mode != "demo":
            raise RuntimeError("--date is only available in demo mode.")
        today = date.fromisoformat(args.date)
        now = datetime.combine(today, datetime.min.time(), tzinfo=campaign_zone)
    kind = args.kind if args.kind != "auto" else ("news" if today.weekday() in TOPICS else "batch")
    demo = args.mode == "demo"
    state_path = ROOT / "state" / ("demo-history.json" if demo else "history.json")
    history = read_json(state_path, {"slots": {}, "used_urls": [], "batch_ids": []})
    slot = f"{today.isoformat()}:{kind}"
    previous = history["slots"].get(slot)
    if previous and not (Path(previous["folder"]) / "manifest.json").exists():
        previous = None
    # No extra search bill or a second story on an ordinary rerun.
    if kind == "news" and previous and not args.refresh and not args.check_only:
        print("OK: Existing review pack: " + previous["folder"])
        return 0
    approvals = read_json(ROOT / "batch-approvals.json", {})
    if kind == "batch" or args.check_only:
        _, _, expected_starts = batch_settings(config)
        rows = read_json(ROOT / "sample" / "batches.json", []) if demo else fetch_batches(config)
        reviews = batch_review(rows, approvals, now, demo, expected_starts)
        if previous and not demo and kind == "batch":
            current_review = next((r for r in reviews if r["source"]["event_id"] == previous.get("event_id")), None)
            old_inputs = read_json(Path(previous["folder"]) / "verified-inputs.json", {})
            changed = current_review is None or bool(current_review["blocking_reasons"])
            if current_review:
                changed = changed or batch_fingerprint(current_review["source"]) != batch_fingerprint(old_inputs.get("batch", {}))
                old_batch = old_inputs.get("batch", {})
                if "batch_name" in old_batch:
                    changed = changed or current_review["source"].get("batch_name") != old_batch.get("batch_name")
                changed = changed or approvals.get(str(current_review["source"]["event_id"]), {}) != old_inputs.get("marketing", {})
            if changed:
                old_manifest_path = Path(previous["folder"]) / "manifest.json"
                old_manifest = read_json(old_manifest_path, {})
                old_manifest.update(status="stale_do_not_post", publish_approved=False)
                write_json(old_manifest_path, old_manifest)
                previous = None
        if args.check_only:
            print(f"OK: Read {len(rows)} batch records. Review state/latest-batch-review.json.")
            print("INFO: Fill approved entries in batch-approvals.json using state/batch-approvals.pending.json.")
            state_dir = ROOT / "state" / "demo" if demo else ROOT / "state"
            for sentence in read_json(state_dir / "batch-approvals.pending.json", {}).get("_suggested_social_proof_text", []):
                print("INFO: Approvable proof: \"" + sentence + "\" Add it as social_proof_text in an approval to use it.")
            return 0
        if demo:
            row = next((r for r in rows if r["event_id"] == 9), rows[0])
            approval = {"registration_url": "https://adhigamavenue.com/"}
            selected_rank = None
        else:
            previous_id = previous.get("event_id") if previous else None
            row, selected_rank = choose_weekly_batch(reviews, today, previous_id)
            if row is None:
                if selected_rank == 2:
                    print("WARN: A second eligible approved upcoming batch is not available. Review state/latest-batch-review.json; no promotion was generated.")
                else:
                    print("WARN: No eligible approved upcoming batch. Review state/latest-batch-review.json; no promotion was generated.")
                return 2
            approval = approvals[str(row["event_id"])]
        program_name = str(row.get("program_name") or "").lower()
        is_level1 = "icf" in program_name and "level 1" in program_name
        learning = read_json(ROOT / "program-learning.json", {}) if is_level1 else {}
        inputs = {"batch": row, "marketing": approval, "learning_source": learning,
                  "batch_selection": {"approved_upcoming_rank": selected_rank,
                                      "calendar_day": today.isoformat(),
                                      "rule": "Tuesday/Thursday nearest; Saturday second nearest"},
                  "demo": demo, "retrieved_at": now.isoformat()}
        input_key = fingerprint({"batch": row, "marketing": approval, "learning": learning, "kind": kind})
        pack, captions = batch_copy(row, approval, today, demo, learning, config)
    else:
        bank_settings = config.get("content_bank") or {}
        bank = read_json(ROOT / str(bank_settings.get("path") or "content-bank.json"), [])
        bank = bank if isinstance(bank, list) else []
        bank_ids = history.setdefault("bank_ids", [])
        prior_inputs = read_json(Path(previous["folder"]) / "verified-inputs.json", {}) if previous else {}
        prior_inputs = prior_inputs if isinstance(prior_inputs, dict) else {}
        story = bank_item = None
        if demo:
            candidates = read_json(ROOT / "sample" / "news.json", [])
            evidence = {"demo": True, "human_verification_required": True}
            story = candidates[0]
        elif previous and args.refresh and isinstance(prior_inputs.get("evergreen"), dict):
            # Refresh keeps the same approved evergreen item, if it is still approved.
            prior_id = prior_inputs["evergreen"].get("id")
            bank_item = next((item for item in bank if isinstance(item, dict) and item.get("id") == prior_id
                              and item.get("approved") is True), None)
            if bank_item is None:
                print("WARN: The previous content-bank item is no longer approved. Approve it again or run without -Refresh.")
                return 2
        elif previous and args.refresh:
            prior_story = prior_inputs.get("story")
            candidates = [prior_story] if isinstance(prior_story, dict) else []
            evidence = {"method": "refreshed previously verified input",
                        "previous_pack": previous["folder"],
                        "human_verification_required": True}
            # A refresh is for layout/configuration changes. Reuse the verified source
            # without a second API call and without defeating cross-day deduplication.
            story = select_story(candidates, config, today, ())
            if story is None:
                print("WARN: Previous news input is no longer eligible. Add a verified item to news-inbox.json; no news invented.")
                return 2
        elif today.weekday() in (bank_settings.get("days") or []):
            # Chosen weekdays use an approved evergreen post instead of news (no research cost).
            bank_item = campaign.pick_bank_item(bank, bank_ids)
        if story is None and bank_item is None and not (previous and args.refresh):
            if args.no_ai or not config.get("ai", {}).get("enabled", False):
                candidates = read_json(ROOT / "news-inbox.json", [])
                evidence = {"method": "manually maintained inbox", "human_verification_required": True}
            else:
                candidates, evidence = research(config, today, TOPICS.get(today.weekday(), "professional coaching"), history["used_urls"])
            story = select_story(candidates, config, today, history["used_urls"])
            if story is None and not demo:
                # No qualifying news: fall back to the approved evergreen bank, never invented news.
                bank_item = campaign.pick_bank_item(bank, bank_ids)
        if bank_item is not None:
            template = campaign.choose_template(bank_item, history.get("template_ids", []), today)
            inputs = {"evergreen": bank_item, "template": template,
                      "demo": demo, "retrieved_at": now.isoformat()}
            input_key = fingerprint({"evergreen": bank_item, "template": template})
            pack, captions = evergreen_copy(bank_item, today, demo, config, template)
        elif story is None:
            print("WARN: No qualifying unused news source and no approved content-bank item. Add a verified item to news-inbox.json or approve items in content-bank.json; no news invented.")
            return 2
        else:
            inputs = {"story": story, "research": evidence, "demo": demo, "retrieved_at": now.isoformat()}
            input_key = fingerprint(story)
            pack, captions = news_copy(story, today, demo, config)
    pack["weekday"] = today.weekday()
    if previous and previous.get("input_key") == input_key and not args.refresh:
        print("OK: Existing review pack: " + previous["folder"])
        return 0
    day_folder = ROOT / "packs" / args.mode / today.isoformat()
    day_folder.mkdir(parents=True, exist_ok=True)
    version = 1
    while (day_folder / f"{kind}-v{version:02d}").exists():
        version += 1
    folder = day_folder / f"{kind}-v{version:02d}"
    manifest = {"status": "draft_created", "publish_approved": False, "mode": args.mode,
                "date": today.isoformat(), "kind": kind, "input_key": input_key,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "campaign": {"stage": pack.get("stage") or ("evergreen" if "evergreen" in inputs else "news"),
                             "tracking_code": f"{today.isoformat()}_{folder.name}"}}
    try:
        media = save_pack(folder, pack, captions, inputs, config, args)
    except MediaFactError as exc:
        # Not recorded in history, so the next run retries with a new version.
        write_json(folder / "manifest.json", dict(manifest, status="blocked_do_not_post", reason=str(exc)))
        print("ERROR: " + str(exc) + " Shorten the approved text or adjust the layout, then rerun.")
        return 1
    manifest["media"] = media
    write_json(folder / "manifest.json", manifest)
    history["slots"][slot] = {"folder": str(folder), "input_key": input_key,
                              "event_id": inputs.get("batch", {}).get("event_id")}
    if kind == "news" and not demo and "story" in inputs:
        history["used_urls"] = (history["used_urls"] + [inputs["story"]["url"]])[-120:]
    if "evergreen" in inputs:
        history["bank_ids"] = (history.get("bank_ids", []) + [inputs["evergreen"]["id"]])[-60:]
        if inputs.get("template"):
            history["template_ids"] = (history.get("template_ids", []) + [inputs["template"]])[-30:]
    if kind == "batch":
        history["batch_ids"] = (history["batch_ids"] + [row["event_id"]])[-30:]
    write_json(state_path, history)
    print("OK: Review pack created: " + str(folder))
    for warning in media.get("warnings", []):
        print("WARN: " + warning)
    return 0

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("demo", "live"), default="demo")
    parser.add_argument("--config")
    parser.add_argument("--date", help="Demo date YYYY-MM-DD")
    parser.add_argument("--kind", choices=("auto", "news", "batch"), default="auto")
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--no-ai", action="store_true")
    parser.add_argument("--no-media", action="store_true")
    parser.add_argument("--video", action="store_true")
    parser.add_argument("--refresh", action="store_true", help="Create a new version; never overwrite reviewer edits")
    args = parser.parse_args()
    try:
        with run_lock():
            return run(args)
    except (BatchDataError, NewsError, RuntimeError, ZoneInfoNotFoundError) as exc:
        print("ERROR: " + str(exc))
        return 1
    except Exception:
        print("ERROR: Could not finish the review pack. Check JSON configuration, dependencies and output permissions.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
