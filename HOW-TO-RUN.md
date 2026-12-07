# How to run the Adhigam Avenue marketing kit

*Updated 15 November 2026. For the installed kit at `E:\adhigam-windows-setup-kit\windows-setup-kit`.*

The kit makes a ready-to-review pack of social posts every day: captions for LinkedIn, Instagram, Facebook and WhatsApp, plus graphics and a short reel. **It never posts anything.** You review each pack and post it yourself.

---

## Contents

1. [The 2-minute daily routine](#1-the-2-minute-daily-routine)
2. [What the kit makes each day](#2-what-the-kit-makes-each-day)
3. [Running it: every command you need](#3-running-it-every-command-you-need)
4. [Reviewing a pack before you post](#4-reviewing-a-pack-before-you-post)
5. [Posting and recording results](#5-posting-and-recording-results)
6. [Keeping batch promotions running (approvals)](#6-keeping-batch-promotions-running-approvals)
7. [News and the content bank](#7-news-and-the-content-bank)
8. [How the campaign decides what to say](#8-how-the-campaign-decides-what-to-say)
9. [Weekly and monthly tasks](#9-weekly-and-monthly-tasks)
10. [Settings you can change](#10-settings-you-can-change)
11. [Optional: run it automatically every morning](#11-optional-run-it-automatically-every-morning)
12. [Troubleshooting: messages and what to do](#12-troubleshooting-messages-and-what-to-do)
13. [Files: what each one is for](#13-files-what-each-one-is-for)
14. [Updating the kit safely](#14-updating-the-kit-safely)
15. [Rules that keep the campaign accurate](#15-rules-that-keep-the-campaign-accurate)

---

## 1. The 2-minute daily routine

1. **Open PowerShell** and go to the kit folder:
   ```powershell
   cd E:\adhigam-windows-setup-kit\windows-setup-kit
   ```
2. **Run the kit:**
   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run-daily.ps1
   ```
3. **Read the last lines it prints.**
   - `OK: Review pack created: ...\packs\live\2026-11-15\news-v01` means a new pack is ready. Note its folder.
   - `OK: Existing review pack: ...` means today's pack was already made. That folder is still the one to use.
   - `WARN:` or `ERROR:` means no new pack was made. See [section 12](#12-troubleshooting-messages-and-what-to-do).
4. **Open the preview.** Use the folder it printed:
   ```powershell
   start .\packs\live\2026-11-15\news-v01\preview.html
   ```
5. **Review, then post by hand.** [Section 4](#4-reviewing-a-pack-before-you-post) has the checklist and [section 5](#5-posting-and-recording-results) covers posting.
6. **Record each post's link** in that pack's `posted-links.txt`.

That's the whole routine. Everything else in this guide covers the occasional jobs.

---

## 2. What the kit makes each day

The day of the week (India time) decides the post type:

| Day | Post type | Extras |
|---|---|---|
| Monday | Industry news | |
| Tuesday | Upcoming cohort, **nearest** approved cohort | |
| Wednesday | Industry news | Carousel (4 slides) |
| Thursday | Upcoming cohort, **nearest** approved cohort | Reel (video) |
| Friday | Industry news | Reel (video) |
| Saturday | Upcoming cohort, **second-nearest** approved cohort | Carousel (4 slides) |
| Sunday | Industry news | |

- **News days** use a fresh article from a trusted coaching body (ICF, EMCC, AC, CCL and others). If none qualifies, the kit uses one of your approved content-bank posts instead ([section 7](#7-news-and-the-content-bank)).
- **Cohort days** promote a cohort only if you've approved it ([section 6](#6-keeping-batch-promotions-running-approvals)).
- **Saturday needs two approved upcoming cohorts.** With only one, Saturday makes no pack.

### Inside each pack folder

`packs\live\<date>\<type>-v<number>\`, for example `packs\live\2026-11-13\batch-v01\`:

| File | What it is |
|---|---|
| `preview.html` | **Start here.** All graphics, the reel and all four captions on one page |
| `linkedin.txt`, `instagram.txt`, `facebook.txt`, `whatsapp.txt` | Captions to copy and paste, with tracked links already in them |
| `media\feed.png` | Square-ish feed image (1080×1350) for LinkedIn, Instagram and Facebook |
| `media\story.png` | Tall image (1080×1920) for Stories, WhatsApp Status and reel covers |
| `media\carousel-01.png` … | Carousel slides (Wednesday and Saturday) |
| `media\learning-experience.png` | "What you will learn" image (cohort posts) |
| `media\slideshow.mp4` | The reel (Thursday and Friday, or whenever you ask for one) |
| `posted-links.txt` | **You fill this in** after posting, then again 7 days later |
| `REVIEW.md` | The checklist for this pack |
| `video-script.txt` | Script for recording a trainer video, if you want one |
| `manifest.json` | Status. Post only packs that say `draft_created`, never `stale_do_not_post` or `blocked_do_not_post` |
| `verified-inputs.json`, `creative-brief.json`, `media-status.json` | The evidence and settings the pack was built from |

If you run the kit again on the same day after something changed, it makes a **new version** (`-v02`, `-v03` …) and never overwrites one you may have edited. Always post the **newest valid** version.

---

## 3. Running it: every command you need

Run all of these from the kit folder (`cd E:\adhigam-windows-setup-kit\windows-setup-kit`).

| What you want | Command |
|---|---|
| Today's normal pack | `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run-daily.ps1` |
| A cohort pack today, whatever the day | `... -File .\run-daily.ps1 -Kind batch` |
| A news pack today, whatever the day | `... -File .\run-daily.ps1 -Kind news` |
| Check cohorts and approvals only (no pack) | `... -File .\run-daily.ps1 -CheckOnly` |
| News without the AI research call (uses `news-inbox.json` or the content bank) | `... -File .\run-daily.ps1 -NoAi` |
| Add a reel on a day that doesn't normally have one | `... -File .\run-daily.ps1 -Video` |
| Rebuild today's pack after changing a setting (new version, same story) | `... -File .\run-daily.ps1 -Refresh` |

You can combine switches, for example `-Kind news -NoAi -Refresh`.

**Exit codes** (shown by PowerShell as `$LASTEXITCODE`):

| Code | Meaning |
|---|---|
| `0` | Done. A pack was made, or today's pack already exists |
| `2` | Waiting on you: an approval or a news item is needed |
| `1` | Something failed. Read the `ERROR`/`WARN` line and [section 12](#12-troubleshooting-messages-and-what-to-do) |

Every run is also logged in `logs\YYYY-MM-DD.log`.

**Practice run with sample data** (never post this; every image is stamped "DEMO"):

```powershell
.\.venv\Scripts\python.exe .\daily_pack.py --mode demo --date 2026-11-15 --kind batch
```

---

## 4. Reviewing a pack before you post

Open `preview.html` and check:

**Every pack**
- [ ] Nothing is cut off with "…" in any graphic.
- [ ] The contact footer is complete: website, email, US and India phone numbers.
- [ ] All four captions read well. Edit the `.txt` files if you want different wording; the kit never overwrites them.
- [ ] The **Next step** WhatsApp link opens a chat with your number, with LEVEL1 pre-filled.
- [ ] `manifest.json` says `draft_created`.
- [ ] `media-status.json` has no warnings you haven't checked.

**Cohort packs**
- [ ] The cohort name, start date and local times match the website.
- [ ] The fee matches the website. An early-bird price shows only while the database says the offer is active.
- [ ] The schedule line (days, times, last session) is still right.
- [ ] Registration really is open.
- [ ] The wording keeps the difference clear: completing Level 1 does **not** by itself award the ICF ACC credential.

**News packs**
- [ ] Open the source link and read the original. Check the date and that the summary is fair.
- [ ] It's genuinely relevant to people considering coach education.

**Content-bank packs** (labelled COACHING FAQ, MYTH VS FACT and so on)
- [ ] Facts such as hours and the ACC pathway still match the programme page and ICF.

If anything is wrong, **don't post it**. Fix the source (website, database, approval or bank item) and run again with `-Refresh`.

---

## 5. Posting and recording results

### Where to post what

| Platform | Image | Caption file | Tip |
|---|---|---|---|
| LinkedIn | `feed.png`, or the carousel slides as a document | `linkedin.txt` | |
| Instagram | `feed.png` or carousel; `story.png` as a Story | `instagram.txt` | Links aren't clickable in captions. Put the link in a Story link sticker or your bio |
| Facebook | `feed.png` or carousel | `facebook.txt` | |
| WhatsApp | `story.png` as Status, or a Channel post | `whatsapp.txt` | Send only to people who have opted in |
| Reels (Instagram / Facebook) | `slideshow.mp4` | the Instagram or Facebook caption | |

**Keep the links exactly as they are.** The extra `?utm_...` part and the `(LI-1113)`-style code are what let you see which post worked.

### Recording results in `posted-links.txt`

Right after posting, paste each post's link. Seven days later, add the numbers from each platform's insights:

```
# platform | post link | reach or views | link clicks | enquiries
LinkedIn | https://www.linkedin.com/posts/... | 1840 | 37 | 2
Instagram | https://www.instagram.com/p/... | 960 | 12 | 1
Facebook |  |  |  |
WhatsApp | Status | 210 |  | 3
```

Leave a cell blank if you don't know it.

### Where the numbers come from

- **Reach and clicks:** each platform's post insights.
- **Website visits per post:** your website analytics. Filter by *campaign* `level1-acc` and *content* (the pack's tracking code, such as `2026-11-13_batch-v01`). Source shows the platform.
- **Enquiries:** WhatsApp messages arrive as `LEVEL1 (IG-1113)`. **IG** means Instagram, **LI** LinkedIn, **FB** Facebook and **WA** WhatsApp. **1113** means the pack of 13 November.

---

## 6. Keeping batch promotions running (approvals)

A cohort is promoted only if an approval for it exists in `batch-approvals.json` **and** its facts haven't changed since you approved it. This stops posts going out with old dates or prices.

> **Action needed soon:** only the 22 Nov (event 9) and 29 Nov (event 34) cohorts are approved. Once they start, cohort days produce nothing until you approve the next cohorts: events 35 (10 Jan), 43 (24 Jan), 46 (7 Feb) and 47 (21 Feb). Saturdays already need two approved upcoming cohorts.
>
> **Check event 47 before approving it.** Its website start date is 21 Feb 2027, but its LMS batch is named "ICF-Level1 Mar 14 2027 Cohort". One of the two is probably wrong.

### To approve a cohort, or re-approve one whose facts changed

1. **Run the check:**
   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run-daily.ps1 -CheckOnly
   ```
2. **Open `state\latest-batch-review.json`.** Find the event by `event_id`. Its `blocking_reasons` list says exactly what's missing. `source` shows the database facts, and `source_fingerprint` is the code for those facts.
3. **Check those facts against the website programme page:** start date and time, end date, fee, and that registration is open.
4. **Open `batch-approvals.json`** in Notepad. Add or update the event's entry, keyed by the event ID in quotes. Copy the shape from `state\batch-approvals.pending.json`, or from an existing entry:

   ```json
   "35": {
     "mapping_verified": true,
     "registration_open": true,
     "registration_url": "https://adhigamavenue.com/Home/ICFLevel1ACCProgram",
     "schedule_text": "Live online Sundays, 9:00-11:30 a.m. US Eastern / 7:30-10:00 p.m. IST, 10 January 2027 to <last session date>.",
     "approved_credential_text": "ICF Level 1 coach education supports your ACC pathway. Programme completion does not itself award ACC; ICF awards the credential separately after its requirements are met.",
     "eyebrow_text": "ICF LEVEL 1 • UPCOMING COHORT",
     "social_proof_text": "",
     "source_fingerprint": "<paste source_fingerprint from latest-batch-review.json>"
   }
   ```

   | Field | What to put |
   |---|---|
   | `mapping_verified` | `true` once you've confirmed the cohort name in the review is the right cohort |
   | `registration_open` | `true` only if registration really is open |
   | `registration_url` | The exact page people should land on (https) |
   | `schedule_text` | Days, times in US Eastern **and** India, and the first and last session. Check daylight saving: US clocks change on 14 March 2027 |
   | `approved_credential_text` | Your approved wording about Level 1 and ACC |
   | `eyebrow_text` | Optional label on the graphic, such as `ICF LEVEL 1 • UPCOMING COHORT` |
   | `subtitle_text` | Optional subtitle on older-style graphics |
   | `social_proof_text` | Optional, such as `Our 15 Nov 2026 cohort is full.` Only use a sentence the check suggested, or one you know is true |
   | `source_fingerprint` | Copy it **after** checking the facts. Never copy it without checking |

   Keep the commas between entries correct. If you can, paste the file into a JSON checker after editing.
5. **Run `-CheckOnly` again.** The event should have no `blocking_reasons` left.

**When facts change** (a new price, a moved date, a changed status), the event blocks again with `source_fingerprint is missing or changed`. Repeat steps 1–5 and update `schedule_text` if dates changed. Any draft already made for that event is marked `stale_do_not_post`.

**Full cohorts.** When the database marks a future cohort as full, `-CheckOnly` prints a line like `INFO: Approvable proof: "Our 15 Nov 2026 cohort is full."`. Put it into another cohort's `social_proof_text` if you want to use it.

---

## 7. News and the content bank

### How news is found

On news days the kit asks the AI research service for recent articles from the trusted sites listed in `config.json`. It accepts an article only if:
- it comes from one of those sites,
- its publication date is verified and recent (7 days, extended to 30 if needed),
- it hasn't been used before,
- it isn't a job advert.

If the AI service is unavailable or out of credit, use `-NoAi`; see [section 12](#12-troubleshooting-messages-and-what-to-do).

### Adding a news item yourself (`news-inbox.json`)

Use this with `-NoAi`. Add an item **only after reading the original article**:

```json
[
  {
    "title": "Short headline in your own words",
    "publisher": "International Coaching Federation (ICF)",
    "url": "https://coachingfederation.org/...",
    "published_at": "2026-11-14",
    "publication_date_verified": true,
    "kind": "news",
    "summary": "Two sentences on what it says, in your own words.",
    "why_it_matters": "Why this matters to someone considering coach education.",
    "question": "A reflection question for readers."
  }
]
```

`kind` is `news` for current news, or `research insight` for studies and explainers.

### The content bank (`content-bank.json`)

The bank holds evergreen posts — not only news. Alongside FAQs, myth versus fact, trainer views and learner stories, it now carries **coaching tools, frameworks, models, ideas from well-known coaching books, live-coaching tips and ICF core competencies**, so the feed teaches as well as informs.
- They're used on a news day when no article qualifies, so the day isn't wasted.
- They can also run on fixed weekdays; see [section 10](#10-settings-you-can-change). The example config uses the bank on Monday and Sunday (`days: [0, 6]`).
- Posts rotate: each approved post is used once before any repeats.

**Ten templates, used at random.** Each bank post is drawn with one of ten on-brand layouts (editorial, spotlight, toolkit, framework flow, 2×2 model, checklist, ICF-competency medallion, bookshelf, stat/pull-quote and myth-vs-fact split). The kit picks a layout that suits the post's `type`, avoids repeating the last few layouts used, and stays stable for a given post and day — so a scroll through the feed looks varied and considered, never like one repeated card. You don't set the template; it's chosen for you. The chosen layout is recorded in each pack's `creative-brief.json` (`template`) and `verified-inputs.json`.

Currently approved: the two myths, the GROW framework, the Wheel of Life tool, the Johari Window model, Co-Active Coaching and Time to Think (from the library), two live-coaching tips (holding silence; one clean question), three ICF core competencies (listens actively, evokes awareness, maintains presence) and a contracting insight. The FAQ posts stay unapproved until you recheck them against the current programme page.

**To add a post,** add an entry like this and set `"approved": true` once the text is final:

```json
{
  "id": "trainer-anita-listening",
  "type": "trainer",
  "approved": true,
  "title": "Why listening is the first skill we teach",
  "summary": "The trainer's own words, used with permission.",
  "why_it_matters": "Why this matters to someone considering coach education.",
  "question": "A reflection question for readers."
}
```

| `type` | Label on the graphic |
|---|---|
| `faq` | COACHING FAQ, with THE ANSWER |
| `myth` | MYTH VS FACT, with THE FACT |
| `trainer` | TRAINER PERSPECTIVE, with IN THEIR WORDS |
| `story` | LEARNER STORY, with THEIR STORY |
| `insight` | COACHING INSIGHT, with THE INSIGHT |
| `tool` | COACHING TOOL, with WHAT IT IS |
| `framework` | COACHING FRAMEWORK, with HOW IT WORKS |
| `model` | COACHING MODEL, with THE MODEL |
| `book` | FROM THE COACHING LIBRARY, with THE BIG IDEA |
| `tip` | LIVE-COACHING TIP, with TRY THIS |
| `competency` | ICF CORE COMPETENCY, with IN PRACTICE |

**Optional richer fields.** The four core fields (`title`, `summary`, `why_it_matters`, `question`) are always used. These extra fields feed specific layouts and are ignored by layouts that don't need them:

- `points`: a list of 3–5 short strings — the steps of a framework, the quadrants of a model, or a checklist of tips.
- `author` and `book`: shown by the bookshelf layout for `book` posts.
- `number`: the competency number shown in the medallion for `competency` posts (for example `"6"`).
- `stat`: a short headline figure or phrase (for example `"30 sec"`) shown large by the stat layout.
- `myth` and `fact`: the two halves of the myth-vs-fact split (a `myth` post falls back to `title` and `summary` if these are absent).

- `id` must be unique.
- Items containing the word **TEMPLATE** are never used.
- **Learner stories need the learner's written consent and a genuine quotation. Trainer quotes need the trainer's permission.**
- To stop using a post, set `"approved": false`.

---

## 8. How the campaign decides what to say

Cohort posts follow a countdown to each cohort's start date. The stage is shown at the top of `preview.html`:

| Days before start | Stage | Message | Graphic headline / button |
|---|---|---|---|
| 35+ | launch | A new cohort is open | "Build the craft. Grow as a coach." / WHATSAPP LEVEL1 |
| 15–34 | proof | How the learning works in practice | "Learn by doing. Coach with feedback." / WHATSAPP LEVEL1 |
| 11–14 | consider | Answers doubts: "Do you need to be a full-time coach?" | "Beyond advice. Real coaching skills." / WHATSAPP LEVEL1 |
| 4–10 | countdown | "The Nov 22 cohort starts in 9 days." | "Starts in 9 days." / STARTS IN 9 DAYS · ENQUIRE NOW |
| 0–3 | final | "Starts tomorrow, on 22 November." | "Starts tomorrow." / STARTS TOMORROW · ENQUIRE NOW |

- Opening lines (hooks) rotate by date, so followers don't see the same sentence every week.
- Every post ends with **one next step**: *WhatsApp LEVEL1 to +91 90227 25030*.
- News posts end with a softer version: "Exploring coach education? …".
- The kit never says how many seats are left. It never promises results or income, and never claims that Level 1 alone awards ACC.

---

## 9. Weekly and monthly tasks

**Every week (about 10 minutes)**
- Fill in the 7-day results in last week's `posted-links.txt` files.
- Run `-CheckOnly` once and fix anything blocking upcoming cohorts.
- Check you have at least **two** approved cohorts that haven't started yet.

**Every month (about 30 minutes)**
- Look across the results: which platform, day, stage and content type produced clicks and enquiries? Do more of what works.
- Add 2–4 new content-bank posts. Real trainer views and consented learner stories work best.
- Recheck `program-learning.json` (hours, mentor coaching, delivery) against the programme page.
- Delete or archive old pack folders you no longer need. **Keep anything you posted.**

---

## 10. Settings you can change

Open `config.json` in Notepad. **Keep a copy before editing.** Commas and quotes must stay valid.

| Setting | What it does | Current value |
|---|---|---|
| `lead_capture.text` / `url` / `button` | The one next step every post asks for | WhatsApp LEVEL1 to +91 90227 25030 |
| `content_bank.days` | Weekdays that always use a bank post (tool, framework, tip, competency, etc.) instead of news (Monday=0 … Sunday=6), with no AI cost | `[0, 6]` (Monday and Sunday) |
| `media.video_days` | Weekdays that get a reel | `[3, 4]` (Thursday, Friday) |
| `media.video` | `true` adds a reel every day | `false` |
| `news.allowed_domains` | Sites news may come from | ICF, EMCC, AC, Yale, OD Network, CCL, ITAA, EATA, ANLP |
| `news.exclude_keywords` | Words that mark an item as not-news (job adverts) | vacancy, hiring, recruits … |
| `news.lookback_days` / `fallback_days` | How recent news must be | 7 / 30 |
| `ai.enabled` | `false` means always use `news-inbox.json` and the bank | `true` |
| `batch.lms_course_id` | The LMS course that holds the ICF Level 1 cohorts | `9` |
| `batch.public_course_ids` | Website course IDs for the programme | `[1004, 1022]` |
| `batch.expected_start_eastern` | Blocks an event if the database shows a different start time | event 34 → 9:00 a.m. |
| `brand.*` | Phone numbers, email, colours, logo | Your contact details |
| `campaign` | Campaign name used in link tracking | `level1-acc` |

**Examples**
- To use a bank post every Sunday: `"content_bank": { "path": "content-bank.json", "days": [6] }`.
- To switch the call to action to a brochure page: set `lead_capture.url` to that https page, `text` to "Download the programme brochure", and `button` to "GET THE BROCHURE".

After changing a setting, run with `-Refresh` to rebuild today's pack.

**Secrets** (the SQL password and API key) are **not** in `config.json`. To change them, run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\configure-secrets.ps1
```

Run it as the same Windows user who runs the kit. Never paste a password into chat or into a file.

---

## 11. Optional: run it automatically every morning

The automatic task is **not set up** on this computer at the moment, so the kit runs only when you start it.

To create a daily 6:30 a.m. (India time) run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\register-task.ps1 -At "06:30"
```

- The computer must be on, and you must be signed in. A locked screen is fine; sleep or sign-out is not.
- You still review and post by hand. Check the log or the newest pack folder each morning.

To manage the task:

```powershell
Start-ScheduledTask -TaskName "Adhigam Daily Review Pack"
Get-ScheduledTaskInfo -TaskName "Adhigam Daily Review Pack"
Disable-ScheduledTask -TaskName "Adhigam Daily Review Pack"
```

These run it now, show its last result, and pause it.

---

## 12. Troubleshooting: messages and what to do

| Message | What it means | What to do |
|---|---|---|
| `WARN: No eligible approved upcoming batch.` | No approved cohort passes all checks | Run `-CheckOnly` and read `blocking_reasons` in `state\latest-batch-review.json` (see the next rows) |
| …`source_fingerprint is missing or changed` | A fact changed since you approved it (price, dates, status) | Check the website, then re-approve ([section 6](#6-keeping-batch-promotions-running-approvals)) |
| …`Exactly one valid event-to-LMS batch mapping is required` on **every** event | The LMS cohorts were moved to a different LMS course (this happened on 10 Nov) | Find the new LMS course number for the ICF Level 1 batches and set `batch.lms_course_id` in `config.json` |
| …`Event start must be in the future` | The cohort has started | Normal. Approve later cohorts |
| …`Event status indicates full, closed or cancelled` | The database marks it full or closed | Normal. Use it as social proof, and promote the next cohort |
| …`source is stale: the approved start is …` | The database start time differs from the expected one in `config.json` | Correct the database, or remove the entry from `batch.expected_start_eastern` if it's out of date |
| `WARN: A second eligible approved upcoming batch is not available.` | Saturday needs a second approved cohort | Approve another upcoming cohort |
| `WARN: No qualifying unused news source and no approved content-bank item.` | No usable news and no approved bank post | Add an item to `news-inbox.json` and run `-NoAi`, or approve more bank posts |
| `API … credit / quota / spend limit` | The AI research account is out of credit or limits | Don't keep retrying. Run with `-NoAi` (it uses the inbox or bank) and check API billing |
| `Temporary API rate limit … Wait at least N seconds` | Brief rate limit | Wait, then run again |
| `ERROR: Required fact did not fit the artwork` | A price, date, credential line or contact detail is too long for its box. The pack is marked `blocked_do_not_post` | Shorten the approved text (such as `schedule_text` or the credential line) and run again |
| `WARN: Text was shortened to fit` | A headline or summary was trimmed | Check the graphic. If it reads badly, shorten the source text and use `-Refresh` |
| `Another review-pack run is active` | Two runs at once | Wait for the first to finish |
| `Secrets were encrypted by a different Windows account` | You're signed in as a different Windows user | Run as the original user, or run `configure-secrets.ps1` again |
| `Unable to retrieve SQL batch inputs` | Database connection failed | Check the internet connection and the hosting provider's access rules, then retry. If the password changed, run `configure-secrets.ps1` |
| `A required kit file is missing` | Setup is incomplete | Run `setup.ps1`, then `configure-secrets.ps1` |
| Video says `pending` | FFmpeg missing, or rendering failed | Images are still fine. Check that FFmpeg is installed, then rerun with `-Video -Refresh` |

The log file `logs\YYYY-MM-DD.log` keeps every message from the day.

---

## 13. Files: what each one is for

**You edit these**

| File | Purpose |
|---|---|
| `batch-approvals.json` | Your approved cohorts and wording ([section 6](#6-keeping-batch-promotions-running-approvals)) |
| `content-bank.json` | Evergreen posts ([section 7](#7-news-and-the-content-bank)) |
| `news-inbox.json` | News items you've checked yourself (for `-NoAi`) |
| `config.json` | Settings ([section 10](#10-settings-you-can-change)) |
| `program-learning.json` | Programme facts for cohort posts (hours, mentor coaching, delivery) |
| `packs\...\posted-links.txt` | Your post links and results |

**The kit writes these, so don't edit them**

| File / folder | Purpose |
|---|---|
| `packs\live\` | Every pack made |
| `state\latest-batch-review.json` | Latest cohort check, with each event's blocking reasons and fingerprint |
| `state\batch-approvals.pending.json` | Starter entries for approvals, plus suggested social-proof sentences |
| `state\history.json` | Used news links, promoted cohorts and used bank posts (prevents repeats) |
| `logs\` | Daily run logs |

**Never share these**

- `secrets.local.json` (encrypted passwords)
- `config.json` (it names the database)
- `logs\`

**Program files** (change only when updating the kit): `run-daily.ps1`, `daily_pack.py`, `campaign.py`, `batch_data.py`, `news.py`, `media.py`, `assets\`, `tests\`.

---

## 14. Updating the kit safely

The development copy, under git version control, is at `E:\Claude-adhigam-windows-setup-kit-branded\windows-setup-kit`. When updating the installed kit from it:

1. **Back up** the installed files you're replacing into a dated folder next to the kit, such as `E:\adhigam-windows-setup-kit\backup-YYYY-MM-DD\`.
2. **Copy only program files and docs:** `*.py`, `*.ps1`, `tests\`, `assets\`, `sample\`, and the `.md` guides.
3. **Never overwrite** `config.json`, `batch-approvals.json`, `content-bank.json`, `news-inbox.json`, `program-learning.json`, `secrets.local.json`, `state\`, `packs\` or `logs\`. They hold your settings, approvals and history.
4. **Run the tests:**
   ```powershell
   .\.venv\Scripts\python.exe -m unittest discover -s tests
   ```
   The last line should read `OK`.
5. **Run `-CheckOnly`,** then a normal run.

---

## 15. Rules that keep the campaign accurate

- **Nothing is posted automatically.** You review every pack.
- **Facts come from the database plus your approval.** If facts change, the kit stops until you re-approve.
- **No invented news.** If nothing verified exists, the kit uses an approved bank post or waits.
- **No seat counts, guaranteed outcomes or income claims.** Level 1 is described as part of the ACC pathway, never as the credential itself.
- **Real people only with permission.** Trainer quotes and learner stories need consent. Never use the ICF badge or logos on material that isn't about ICF-accredited programmes.
- **WhatsApp messages go only to people who have opted in.**
