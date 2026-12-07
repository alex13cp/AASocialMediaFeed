"""Campaign strategy for Adhigam Avenue review packs.

Cohort countdown stages, one lead call-to-action, link tracking and the
human-approved evergreen content bank. Every claim here is either a fixed,
reviewable sentence or a fact computed from approved batch data.
"""
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import hashlib
import re

PLATFORM_CODES = {"linkedin": "LI", "instagram": "IG", "facebook": "FB", "whatsapp": "WA"}

# Stages run from the earliest (min_days highest) to the start date.
# Hooks rotate by date so the same sentence is not repeated week after week.
STAGES = (
    {"name": "launch", "min_days": 35,
     "headline": "Build the craft.\nGrow as a coach.",
     "button": "EXPLORE THE PROGRAMME",
     "hooks": ("A new {program} cohort is open for registration.",
               "Planning your coach education for the months ahead? The {cohort} is open.",
               "Could coach education be your next professional learning step?"),
     "angle": "Professionals from different fields join each cohort to build coaching skills through live practice."},
    {"name": "proof", "min_days": 15,
     "headline": "Learn by doing.\nCoach with feedback.",
     "button": "SEE HOW YOU WILL LEARN",
     "hooks": ("What does Level 1 coach education actually involve?",
               "Coaching is learned by practising, with feedback, not by reading about it.",
               "Explore the learning experience before choosing your coach education programme."),
     "angle": "Here is how the learning works in practice."},
    {"name": "consider", "min_days": 11,
     "headline": "Beyond advice.\nReal coaching skills.",
     "button": "ASK US YOUR QUESTIONS",
     "hooks": ("Do you need to become a full-time coach to benefit from coach education?",
               "Still deciding whether coach education fits your role?",
               "Coaching is not advice-giving. That difference is what you practise."),
     "angle": "Coaching skills can be applied in many professional roles. Ask how the programme fits yours."},
    {"name": "countdown", "min_days": 4,
     "headline": "Starts in {days} days.",
     "button": "STARTS IN {days} DAYS · ENQUIRE NOW",
     "hooks": ("The {cohort} starts in {days} days.",
               "{days} days until the {cohort} begins.",
               "Deciding on the {cohort}? It starts on {start_date}."),
     "angle": "If you are deciding, now is the time to review the schedule and ask your questions."},
    {"name": "final", "min_days": 0,
     "headline": "Starts {when}.",
     "button": "STARTS {when_upper} · ENQUIRE NOW",
     "hooks": ("The {cohort} starts {when}, on {start_date}.",
               "Final days before the {cohort} begins on {start_date}."),
     "angle": "Registration is open for this cohort. Check the programme page or message us before the start."},
)


def cohort_stage(days_left, day):
    """Return the stage dict with its rotating hook and text filled for this cohort."""
    days_left = max(0, int(days_left))
    stage = next(s for s in STAGES if days_left >= s["min_days"])
    return dict(stage, hook=stage["hooks"][day.toordinal() % len(stage["hooks"])], days_left=days_left)


def fill(text, **values):
    """Fill {placeholders}; a missing value leaves no stray braces in public copy."""
    return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m.group(1), "")), text).replace("  ", " ").strip()


def when_text(days_left):
    return "today" if days_left == 0 else "tomorrow" if days_left == 1 else f"in {days_left} days"


def lead_capture(config):
    """The single next step every post points to; None keeps the programme page as the CTA."""
    lead = (config or {}).get("lead_capture") or {}
    text, url = str(lead.get("text") or "").strip(), str(lead.get("url") or "").strip()
    parts = urlsplit(url) if url else None
    if not text or not parts or parts.scheme != "https" or not parts.hostname:
        return None
    return {"text": text, "url": url, "button": str(lead.get("button") or "").strip().upper()}


def tracked_url(url, platform, content_id, campaign, tracked_hosts):
    """Add UTM tags to own-site links and a source code to WhatsApp chat links.

    Third-party links (news sources) are never changed. Existing UTM values win.
    """
    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    host = (parts.hostname or "").lower()
    query = parse_qsl(parts.query, keep_blank_values=True)
    if host in ("wa.me", "api.whatsapp.com"):
        code = f"{PLATFORM_CODES.get(platform, platform[:2].upper())}-{content_id.split('_')[0][5:].replace('-', '')}"
        query = [(k, f"{v} ({code})" if k == "text" and code not in v else v) for k, v in query]
        return urlunsplit(parts._replace(query=urlencode(query)))
    if not any(host == h or host.endswith("." + h) for h in tracked_hosts):
        return url
    tags = {"utm_source": platform, "utm_medium": "organic_social",
            "utm_campaign": campaign, "utm_content": content_id}
    present = {k for k, _ in query}
    query += [(k, v) for k, v in tags.items() if k not in present]
    return urlunsplit(parts._replace(query=urlencode(query)))


def track_caption(text, platform, content_id, campaign, tracked_hosts):
    return re.sub(r"https://[^\s)>\]]+",
                  lambda m: tracked_url(m.group(0), platform, content_id, campaign, tracked_hosts), text)


def tracked_hosts(config):
    site = str(((config or {}).get("brand") or {}).get("website") or "adhigamavenue.com")
    host = (urlsplit(site if "://" in site else "https://" + site).hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    extra = ((config or {}).get("tracking") or {}).get("extra_hosts") or []
    return tuple(h.lower() for h in [host, *extra] if h)


def results_log(content_id):
    rows = "".join(f"{name} |  |  |  |\n" for name in ("LinkedIn", "Instagram", "Facebook", "WhatsApp"))
    return ("# After posting, paste each post link. Add results after 7 days; leave a cell blank if unknown.\n"
            f"# Tracking code for this pack (utm_content): {content_id}\n"
            "# platform | post link | reach or views | link clicks | enquiries\n" + rows)


def social_proof_suggestions(rows, is_full, start_of, today):
    """Approvable sentences for future cohorts that the source data marks as full."""
    suggestions = []
    for row in rows:
        start = start_of(row)
        if is_full(row) and start is not None and start.date() >= today:
            suggestions.append(f"Our {start.strftime('%d %b %Y').lstrip('0')} cohort is full.")
    return suggestions


def pick_bank_item(bank, used_ids):
    """Least recently used approved evergreen item, or None."""
    approved = [item for item in bank if isinstance(item, dict) and item.get("approved") is True
                and all(isinstance(item.get(k), str) and item[k].strip()
                        and "TEMPLATE" not in item[k]
                        for k in ("id", "type", "title", "summary", "why_it_matters", "question"))]
    if not approved:
        return None
    # Never-used items come first, in file order; otherwise the one used longest ago.
    last_use = {item_id: index for index, item_id in enumerate(used_ids)}
    return min(approved, key=lambda item: last_use.get(item["id"], -1))


SUMMARY_LABELS = {"faq": "THE ANSWER", "myth": "THE FACT", "trainer": "IN THEIR WORDS",
                  "story": "THEIR STORY", "insight": "THE INSIGHT",
                  "tool": "WHAT IT IS", "framework": "HOW IT WORKS", "model": "THE MODEL",
                  "book": "THE BIG IDEA", "tip": "TRY THIS", "competency": "IN PRACTICE"}
BANK_LABELS = {"faq": "Coaching FAQ", "myth": "Myth vs fact", "trainer": "Trainer perspective",
               "story": "Learner story", "insight": "Coaching insight",
               "tool": "Coaching tool", "framework": "Coaching framework",
               "model": "Coaching model", "book": "From the coaching library",
               "tip": "Live-coaching tip", "competency": "ICF core competency"}

# Each content type has a shortlist of layouts that suit it; the first is the
# most natural fit and the rest add variety. choose_template rotates within the
# shortlist and avoids the templates used most recently, so a scroll through the
# feed never shows the same composition twice in a row.
TEMPLATE_BY_TYPE = {
    "tool": ("toolkit", "checklist", "spotlight"),
    "framework": ("framework", "model", "editorial"),
    "model": ("model", "framework", "spotlight"),
    "book": ("bookshelf", "spotlight", "editorial"),
    "tip": ("checklist", "toolkit", "statcard"),
    "competency": ("competency", "editorial", "spotlight"),
    "faq": ("editorial", "statcard", "spotlight"),
    "myth": ("mythfact", "statcard", "spotlight"),
    "insight": ("spotlight", "editorial", "statcard"),
    "trainer": ("spotlight", "editorial", "bookshelf"),
    "story": ("editorial", "spotlight", "statcard"),
}
ALL_TEMPLATES = ("editorial", "spotlight", "toolkit", "framework", "model",
                 "checklist", "competency", "bookshelf", "statcard", "mythfact")


def choose_template(item, used_templates=(), day=None):
    """Pick a layout for this insight: suited to its type, varied, stable per day."""
    candidates = list(TEMPLATE_BY_TYPE.get(item.get("type"), ALL_TEMPLATES))
    recent = set(list(used_templates)[-3:])
    fresh = [name for name in candidates if name not in recent] or candidates
    seed = (str(item.get("id") or "") + (day.isoformat() if day else "")).encode()
    index = int(hashlib.sha256(seed).hexdigest(), 16) % len(fresh)
    return fresh[index]
