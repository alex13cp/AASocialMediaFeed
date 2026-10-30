# Adhigam Avenue marketing automation — handoff to another LLM

**Snapshot date:** 30 October 2026, India time. Treat all batch schedules, prices, source stories, API availability and operational status as time-sensitive. Recheck them before relying on them.

## 1. Purpose of this document

This handoff gives another AI assistant enough context to continue work on Adhigam Avenue's marketing automation. The user is building a system that produces useful, attractive content for **manual review and posting** to LinkedIn, WhatsApp, Instagram and Facebook.

This Markdown file is a handoff, not the software itself. For a transfer, provide it together with the portable kit archive `adhigam-windows-setup-kit-branded.zip`, available under the workspace `outputs` directory listed below. An LLM in another environment will not automatically have access to the Windows paths or Canva account. If it needs the code or assets, attach the archive or provide authorized access. The Canva links may also require the user's account and permissions.

The user has not authorized automatic publishing, writing to the production database, or contacting prospective customers. Avoid inferring those actions from a request to generate drafts.

## 2. Business and campaign

- Organization: **Adhigam Avenue** — https://adhigamavenue.com/.
- Language: English.
- Audience: professionals from different domains interested in coach education and pursuing the ICF ACC pathway, particularly Level 1 participants. Communicate accurately: completing Level 1 education does not itself grant the individual ACC credential. Verify the specific programme's accreditation and current credential rules before making claims.
- Primary geography/time convention for the publishing calendar: India, `Asia/Kolkata`. Batch events are entered as US Eastern local time with daylight saving; see section 6.
- Requested cadence: **four news/industry insights and three upcoming-batch promotions per week**. Current implementation uses news on Monday, Wednesday, Friday and Sunday, and batch promotions on Tuesday, Thursday and Saturday.
- Topics: life and executive coaching, emotional intelligence, organizational development, NLP (neurolinguistic programming), TA (transactional analysis), and professional organizations such as ICF and EMCC. Use sound primary sources, real dates and accurate descriptions; distinguish research and older explainers from current news.
- Output should be adapted to each platform, with the user reviewing and posting manually. WhatsApp outreach should be appropriate to the recipient's consent and context.

## 3. Current environment and files

Windows paths observed on the user's machine:

| Item | Path or location |
|---|---|
| Installed kit | `E:\adhigam-windows-setup-kit\windows-setup-kit` |
| Workspace | `C:\Users\Alexander\Documents\Codex\2026-10-26\want-to-create-a-marketing-campaign` |
| Editable workspace kit source | `<workspace>\outputs\windows-setup-kit` |
| Portable branded kit | `<workspace>\outputs\adhigam-windows-setup-kit-branded.zip` |
| Campaign plan and other supporting files | `<workspace>\outputs\adhigam-campaign-plan.md`, `automation-setup.md`, `database-mapping-and-findings.md`, `review-batch-inputs.sql` |
| SQL export originally supplied | `E:\AdhigamAvenueDB.sql` — a historical snapshot, not live state; may contain sensitive data |
| Original company logo | `D:\AdhigamAvenue\Marketing\images\500px\Adhigam avenue_500px.png` |
| Original animated opening | `D:\AdhigamAvenue\Marketing\Animated_Logo_V2.mp4` |
| Most recent completed example as of this snapshot | `E:\adhigam-windows-setup-kit\windows-setup-kit\packs\live\2026-10-30\news-v05\preview.html` |

The `outputs` kit is a development/distribution copy; the E: kit contains the user's runtime configuration, secrets, approvals, logs and packs. Inspect current files before modifying either. Preserve user edits and do not overwrite operational files wholesale. The branded ZIP contains the program and bundled media, but it is **not a complete backup** of the installed runtime configuration, live history, approvals or credentials. Inspect any archive before sharing; the SQL dump and working folders may include sensitive records.

## 4. Main software components

All paths below are relative to the kit root:

| File | Purpose |
|---|---|
| `setup.ps1` | Creates `.venv`, installs requirements and creates `config.json` from `config.example.json` if absent. |
| `configure-secrets.ps1` | Prompts locally and stores encrypted SQL/API secrets in `secrets.local.json` using Windows DPAPI. |
| `run-daily.ps1` | Windows wrapper, status logging, DPAPI decryption and safe process invocation. Switches: `-CheckOnly`, `-NoAi`, `-Video`, `-Refresh`. |
| `daily_pack.py` | Calendar, versioning, captions, creative briefs, previews, history and local review-pack generation. |
| `batch_data.py` | SQL Server extraction and eligibility/approval checks. |
| `news.py` | Research, allowed-domain/date filtering, source-metadata checks and safe API error classification. |
| `media.py` | Pillow graphics, optional FFmpeg video and the animated logo opening. |
| `register-task.ps1` | Optional Windows Task Scheduler registration. |
| `config.example.json` | Example nonsecret configuration; `config.json` holds the user's actual settings. |
| `batch-approvals.json` | Human-approved event mapping, registration facts and fingerprints. |
| `news-inbox.json` | Human-maintained news inputs when using `-NoAi`. |
| `assets/adhigam-avenue-logo.png` | Bundled user-supplied logo with transparent edges. |
| `assets/animated-logo-opening.mp4` | Bundled user-supplied 10-second 16:9 animated logo with audio. |
| `START-HERE.md`, `BRAND-MEDIA-GUIDE.md`, `API-LIMIT-HELP.md` | Setup, brand workflow and API troubleshooting. Some older statements in documentation describe historical testing and should not be taken as current system state. |
| `tests/` | Unit tests covering extraction, validation, media, wrapper and news/API error handling. |

Requirements listed in `requirements.txt`: `mssql-python`, `openai`, `tzdata`, and `Pillow`; FFmpeg on PATH is needed for video. The dependencies are not pinned. Verify versions and compatibility before deployment on another machine.

## 5. Daily operation and scheduling

Run from the installed kit folder, under the Windows account that configured the secrets:

```powershell
cd E:\adhigam-windows-setup-kit\windows-setup-kit
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run-daily.ps1
```

Other supported operations:

```powershell
# Use verified manually entered news instead of an AI research call.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run-daily.ps1 -NoAi

# Read and validate batch data and create pending review records.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run-daily.ps1 -CheckOnly

# Create a new version and request video.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run-daily.ps1 -NoAi -Video -Refresh

# Run a local, clearly marked demo; do not publish demo material.
.\.venv\Scripts\python.exe .\daily_pack.py --mode demo --date 2026-10-29 --video
```

Without `-Refresh`, same-day news reruns ordinarily return the existing pack. A same-day news refresh reuses the previous verified input without another API call, and creates a new version without overwriting the previous one. It still requires review before publication. Batch refresh behavior additionally checks current data and approvals; consult the source and tests before changing it.

The setup guide describes registering a task at 06:30 India time with `register-task.ps1 -At "06:30"`, including Windows timezone and same-user requirements. **Current task registration and execution status were not confirmed** at handoff. Inspect Task Scheduler and test before asserting that it is running. Avoid replacing an existing task without understanding the user's setup.

Exit code 0 indicates completion or an existing draft; 2 means awaiting suitable input or approval; 1 indicates an error. Inspect `logs/YYYY-MM-DD.log`, `state/latest-batch-review.json`, `state/batch-approvals.pending.json`, `media-status.json` and the review pack for relevant safe diagnostics. The wrapper deliberately withholds raw stderr. Do not reveal SQL passwords, API keys, decrypted DPAPI material, or sensitive logs.

## 6. SQL Server and batch rules

- SQL host: `sql1003.site4now.net`; database: `db_acdd48_adhigamavenue`; authentication: SQL Server authentication. Obtain the login name locally; never ask the user to paste a password or API key into chat.
- The extractor uses SQL SELECT access only. A restricted database login is recommended. It connects to `CourseEvents`, `Courses`, `LmsBatches` and `LmsCourses`; inspect `batch_data.py` for exact SQL and parameters before modifying it.
- `CourseEvents.CourseId` relates to `Courses.Id`, while `LmsBatches.CourseId` relates to `LmsCourses.Id`: **these are separate ID spaces**. Do not join them directly by ID.
- The observed bridge `CourseEvents.PaymentCode = STRIPE:<LmsCourseId>:<BatchId>` is a candidate application convention, not a database foreign key. The extractor validates its expected shape and relationship, but human mapping approval is still required.
- `CourseEvents.StartDate` is **US Eastern local wall time following daylight saving**, as confirmed by the user. Convert with `America/New_York`, and compute India time using `Asia/Kolkata`. DST ambiguous/nonexistent times require explicit handling. The LMS `EST` label alone is not a reliable year-round offset.
- User-confirmed price meaning: `PriceUSD` and `PriceINR` are the current prices in **whole currency amounts**; `UpdatedPriceUSD` and `UpdatedPriceINR` hold original/reference prices. For example, `1350` is USD 1,350; `135499` is INR 135,499. Do not divide by 100. Generic price fields are not substitutes.
- Public event data, LMS access dates and a recurring class timetable are distinct. The recurring schedule and exceptions must be explicitly verified. `IsActive` and `EnrollmentLimit` do not prove that registration is open or establish remaining seats.
- Approvals are keyed by **CourseEvents.Id** and include `mapping_verified`, `registration_open`, `registration_url`, `schedule_text`, `approved_credential_text`, and a source fingerprint. A changed public input invalidates its previous fingerprint and requires a fresh human review. Do not automatically set approval flags or copy a new hash without verifying the facts.
- Historical discrepancy: event 34's provided export showed 29 November 2026 at 8:00 a.m. Eastern; the user said the current website's **9:00 a.m. Eastern** is correct. The implementation blocks the stale 8:00 a.m. value; it does not update the database. Recheck current live values and availability before promoting any event.
- The export also showed event 9 for 22 November 2026 at 4:00 a.m. Eastern and whole-currency prices USD 1,350 / INR 135,499. These are historical examples, **not current availability or price guarantees**. Some approvals were reviewed during setup, but their current validity must be rechecked rather than assumed.
- Existing `SocialPosts`, `SocialPostPlatforms` and `SocialPublishLogs` tables may be connected to publisher workers. Their behavior was not established. Do not insert drafts into them or create database writes without a separate request and inspection.

## 7. News research and API limitations

The configured domains include ICF, EMCC, Association for Coaching, Yale, OD Network, CCL, ITAA, EATA and ANLP. `news.py` filters stories by date, HTTPS allowed domain, verified date flag and previously used URL. The AI path also requires a generated URL to appear in tool-source metadata. That does not independently prove every claim: the user must still read the original source and review the summary.

The user encountered an API 429/rate-or-credit error. The kit's error handler now safely distinguishes known quota, spending and temporary-rate codes where available. **Account billing and model availability were not resolved or verified by that fix.** ChatGPT access and API billing may be separate. Do not repeatedly retry a quota/billing failure. On a news day the user can provide a verified item in `news-inbox.json` and run `-NoAi`.

`config.example.json` contains the example model name `gpt-6-astra`. Treat it as a configuration value, not proof the target account or deployment supports it. Verify current model access, web-search and structured-output compatibility before enabling automatic research. API calls can cost money; describe any new paid calls before running them if outside the user's requested workflow.

## 8. Branding and media

Correct company contact details, confirmed by the user:

- Website: https://adhigamavenue.com/
- USA: **+1-(571) 578-7791**
- India: **+91-9022725030**
- Email: **info@adhigamavenue.com**

The brand uses the exact supplied tree logo, deep teal/forest green, warm ivory, gold, sage and restrained coral. User wants the media to follow the four previously supplied Canva designs, plus the visual direction of https://www.youtube.com/@AdhigamAvenue. Those designs use premium ivory editorial layouts and dark navy/teal coach-led layouts; the YouTube channel includes a `Beyond Advice` series. The current generator is a first iteration, not a full advertising-agency production pipeline.

Original Canva references:

1. https://www.canva.com/design/DAHPSDspOdo/EI3Ml5S3UnQwRnfvBvXWcA/edit — warm masterclass.
2. https://www.canva.com/design/DAHXWOMMIvI/3YMl4Rjf1BxtpqzXf0FZyQ/edit — dark navy Level 1 cohort.
3. https://www.canva.com/design/DAHPFJeagKo/nWB85w5mS4_MmrQr0IM7zQ/edit — dark teal new cohort.
4. https://www.canva.com/design/DAHXab2Fiyc/OA-rQQ19w64ucCgY6iEiqw/edit — premium ivory cohort.

Six editable working variants were created as independent Canva designs:

| Purpose | Editable Canva link |
|---|---|
| Trainer perspective | https://www.canva.com/d/ZJEgPCCfSt37hW4 |
| Cohort announcement | https://www.canva.com/d/MnnDokNeQ5VLCNM |
| Programme benefits | https://www.canva.com/d/E6tzCKbTbFUUH4G |
| Cohort schedule | https://www.canva.com/d/MOpv_OGy4FOuFEI |
| ICF research insight | https://www.canva.com/d/sQfGMhVcvYBe7Sr |
| Learner story | https://www.canva.com/d/LBS5PCqcZgTCxzz |

These variants contain placeholders and inherited graphic elements. Replace placeholders with verified facts. Replace the learner-story portrait with an approved participant image and use a genuine, authorized testimonial. The research template retains ICF visual elements; use it for ICF material or appropriately revise the branding. The single-page trainer link above is the clean working version; another intermediate copy retains old masterclass pages and must not be mistaken for an approved current advertisement. Confirm layout, asset rights and current accreditation wording before publication.

**Important limitation:** the six Canva designs are manually edited; the SQL/Python generator does not automatically populate or export them. It creates separate deterministic PNG templates. The user may want integration later, but no integration has been built yet.

For generated media, `feed.png` is 1080×1350 and `story.png` is 1080×1920. Carousel files are generated for specific days. FFmpeg creates a vertical H.264 reel when requested/configured. In live runs, the bundled 10-second landscape logo animation is displayed uncropped within a dark teal vertical canvas, with its original audio; subsequent text scenes are silent. A typical 30-second content sequence becomes a 40-second reel. Demo videos omit the opening so the demo ribbon remains visible. The reel contains no real trainer voice or footage. Verify `media-status.json`, actual media streams and the final preview; don't assume an MP4 was created if FFmpeg is unavailable or encoding fails.

`hero_image_path` in `config.json` can point to an approved photo. Use real people and testimonials only with appropriate consent and accurate context. Date, price, contact and credential information should come from verified data and remain editable.

## 9. Most recent verified state and earlier problems

- The original runner initially failed because of a PowerShell `-Refresh` switch issue; the corrected wrapper has been installed.
- A later run reported no eligible approved batch. Review records and approvals were subsequently prepared, but eligibility is dynamic and must be reassessed.
- The API rate/credit problem was worked around by entering a verified ICF story into `news-inbox.json` and generating with `-NoAi`. That was a workaround, not evidence of repaired API access.
- The 30 October `news-v05` pack was created successfully from the existing story with the animated opening. `media-status.json` reported a 40-second 1080×1920/24 fps reel, opening audio, and no media warnings. It was checked as a draft; no publication was performed.
- Previous versions `news-v01` to `news-v04` remain in the same date folder; some earlier versions contain obsolete contact details or older media. Use the intended current version and inspect its facts, contacts and approval state.
- During the visual redesign, 40 workspace automated tests passed. After the animated-opening integration, six installed `test_media.py` tests passed; an actual 40-second example was rendered and its video/audio streams inspected. These are point-in-time results, not a guarantee about future runs. The new FFmpeg assembly has real-world verification but should receive focused regression testing if modified.
- `START-HERE.md` contains some original setup-era assertions, such as earlier descriptions of untested live steps and approvals. Prefer current installed state and this dated handoff, then verify directly.

## 10. Safe transfer and next steps for a receiving assistant

1. Ask for or inspect the **portable branded ZIP** if the receiving environment cannot access the local workspace. Extract to a new, explicit directory. Do not assume the archive includes the user's current configuration, approval decisions, run history, API access, or encrypted secrets.
2. Read the included scripts and guides, inspect versions and current environment, and preserve any edits. Do not overwrite the installed E: kit, current config, approved data or existing Canva designs without understanding the user's requested change.
3. If moving the kit to another Windows machine or identity, recreate `.venv` and re-enter secrets locally with `configure-secrets.ps1`; DPAPI ciphertext is tied to the original user/machine. Do not request or transmit passwords or API keys in chat. Check database access, TLS and FFmpeg separately.
4. Recheck `batch-approvals.json`, pending review, current SQL data, source freshness, time zones, prices and actual registration state. Never treat the historical dates in this handoff as a current advertisement.
5. Confirm with the user what they want done next: improve Canva designs, integrate them with the generator, enhance motion, investigate API billing, or set up scheduling. Provide a concrete plan or implementation matching their request and preserve manual review.
6. If automating Canva later, determine whether its available design/brand-template fields support reliable autofill, retain per-platform review, handle missing assets and long copy, and verify images and outputs. This integration is **not currently implemented**.

## 11. Security and sharing

Do not place plaintext credentials, `secrets.local.json`, a full SQL dump, unredacted logs, customer records or private personal media into a shared handoff. A username, hostname and database name are operational identifiers included here because they are needed for context; share only with trusted recipients. Review the archive and all attachments before sharing. Do not log decrypted secrets or pass them to a third-party LLM.
