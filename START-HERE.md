# Set up Adhigam Avenue on Windows

> Setting up for the first time? Follow this guide. For day-to-day running, approvals, results tracking and troubleshooting, see **HOW-TO-RUN.md**.

Updated 29 October 2026. This kit generates review files; it does not publish posts or change SQL Server.

Your server is prefilled as **sql1003.site4now.net**, database **db_acdd48_adhigamavenue**, using SQL Server authentication. You still need to enter the SQL login name and password locally. The Python installer, hosted SQL connection, paid AI calls and scheduled task have not been run here. The offline generator and media exports have been tested.

## 1. Open the kit and install its dependencies

Extract the ZIP into a permanent folder, for example your Documents\AdhigamCampaign folder. Open PowerShell in that folder (the folder containing setup.ps1). Do not run from inside the ZIP.

Windows Python 3.11+ is required. Python 3.12 is already present on the computer used in this chat at C:\Python312\python.exe. Start with:

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1 -PythonExecutable "C:\Python312\python.exe"
~~~

On another machine, use its Python executable or omit -PythonExecutable to autodetect Python. This creates a local .venv and installs mssql-python, openai, tzdata and Pillow. It copies config.example.json to config.json only if config.json is absent. It does not replace existing settings. The execution-policy option applies only to this process.

An internet connection is needed for installation. FFmpeg is optional for MP4 output; it is already present on the computer used in this chat. On another machine, install FFmpeg and add its executable directory to PATH before requesting video.

Run the sample without SQL or an API key:

~~~powershell
.\.venv\Scripts\python.exe .\daily_pack.py --mode demo --date 2026-10-29 --video
~~~

Open the printed pack folder and its preview.html. The demo is prominently labelled and must not be posted. A repeat run reuses the existing pack; add --refresh to generate another version after changing design settings.

## 2. Enter your nonsecret settings and encrypted secrets

Open config.json:

~~~powershell
notepad .\config.json
~~~

The SQL section should retain the following server/database and contain your actual login:

~~~json
"sql": {
  "server": "sql1003.site4now.net",
  "database": "db_acdd48_adhigamavenue",
  "username": "YOUR_SQL_LOGIN"
}
~~~

Do not put the password in config.json. Use a SELECT-only login for CourseEvents, Courses, LmsBatches and LmsCourses, or have your DBA provide an equivalent restricted view and adapt the extractor. Application code performs only a parameterized SELECT; database permissions enforce the access boundary. The hosting provider must permit access from this Windows machine. If connectivity fails, verify the hostname/port and hosting access settings rather than disabling TLS certificate validation.

Enter the password locally:

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\configure-secrets.ps1
~~~

It securely prompts for your SQL password and an optional OpenAI API key. It stores Windows DPAPI ciphertext in secrets.local.json, bound to the same Windows user and machine. Blank input preserves an existing value. The runtime passes decrypted values only to its child Python process; it does not log them.

Use the same Windows account for setup, manual runs and scheduling. On a new machine or account, rerun configure-secrets.ps1. Never include secrets.local.json when sharing the kit.

## 3. Test the real connection and approve your batch facts

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run-daily.ps1 -CheckOnly
~~~

This reads the public batch fields and creates:

- state/latest-batch-review.json: actual facts, source fingerprint and blocking reasons.
- state/batch-approvals.pending.json: a safe starter record for each event, with approval flags set to false.

Read the review file. Then edit batch-approvals.json, taking only the events you intend to promote from the pending template. Do not replace an existing approvals file blindly when adding a batch.

Each entry is keyed by the **CourseEvents.Id**, not the LMS batch ID. For event 9, the shape is:

~~~json
{
  "9": {
    "mapping_verified": true,
    "registration_open": true,
    "registration_url": "https://YOUR_APPROVED_PROGRAMME_OR_REGISTRATION_PAGE",
    "schedule_text": "YOUR_REVIEWED_WEEKDAY_TIMES_TIMEZONE_AND_EXCEPTIONS",
    "approved_credential_text": "YOUR_APPROVED_PROGRAMME_AND_ACC_PATHWAY_WORDING",
    "eyebrow_text": "OPTIONAL_APPROVED_LABEL_SUCH_AS_ICF_LEVEL_1_UPCOMING_COHORT",
    "subtitle_text": "OPTIONAL_APPROVED_GRAPHIC_SUBTITLE",
    "source_fingerprint": "COPY_THE_CURRENT_FINGERPRINT_FROM_THE_REVIEW"
  }
}
~~~

These example strings must be replaced. Verify the event-to-batch relationship, actual registration availability, timetable, exact working URL and credential wording before setting the flags true. No approval has been supplied for a real batch in this kit.

The fingerprint is a hash of the current public source fields. Changes to those fields invalidate the prior approval. Recheck the facts and replace the hash with the newly reviewed value; do not blindly automate that replacement.

Your operational updates stay in the existing website/LMS administration:

| Input | Update location |
|---|---|
| Public start/end time, currency-specific price and event visibility | Existing CourseEvents administration |
| LMS batch identity and access-related data | Existing LMS administration |
| Verified timetable, registration URL and approval | batch-approvals.json in this first version |
| Logo, colours, contact footer, optional approved photo and media preferences | config.json |
| Manually researched article | news-inbox.json, if AI research is disabled |

The extractor retains the observed PaymentCode-to-batch convention and requires your explicit mapping verification. It does not join LMS CourseId directly to public Courses.Id.

`eyebrow_text` and `subtitle_text` are optional. They are the only place the graphics get programme or accreditation wording such as "ICF Level 1". When they are blank, the graphics use the neutral "UPCOMING COHORT" and "Coach education for professionals". The credential slide, the last reel scene and every caption use `approved_credential_text`.

**Known date rule:** event 34 must have the confirmed 29 November 2026, 9:00 a.m. Eastern start. If the live source still returns the export's 8:00 a.m., the kit blocks that event instead of silently correcting the database. This rule and the course IDs that the extractor reads are in the `batch` section of config.json:

~~~json
"batch": {
  "lms_course_id": 2,
  "public_course_ids": [1004, 1022],
  "expected_start_eastern": { "34": "2026-11-29T09:00:00" }
}
~~~

If a config.json has no `batch` section, the kit uses these same values, so older installs keep the event 34 guard. Add an entry to `expected_start_eastern` when the live source is known to be wrong. Remove it once the database is corrected.

**Facts that do not fit are blocked:** if a date, time, price, credential line or contact detail is too long for its artwork box, the run stops with exit code 1. The pack folder is marked `blocked_do_not_post` instead of showing a cut-off fact. Headlines and other copy that is too long are still shortened, with a warning.

Prices use PriceUSD/PriceINR as whole-currency current amounts. UpdatedPriceUSD/UpdatedPriceINR are reference amounts. Generic Price/UpdatedPrice are not used. Session recurrence must be supplied explicitly; the LMS access window is not a timetable. No remaining-seat claim is generated.

When an event's status identifies an active early-bird offer, batch drafts highlight the current fees as early-bird fees and show greater available reference prices as full fees. Other events show the current fees without assuming a discount. The status wording is interpreted by the generator, so verify the offer, both currencies and reference prices before posting. Price changes still require a fresh approval fingerprint.

## 4. Choose how news is collected

The weekly switch is already implemented:

| Days | Input |
|---|---|
| Monday, Wednesday, Friday, Sunday | Industry news |
| Tuesday, Thursday, Saturday | Approved upcoming batch |

Batch selection is recalculated from the eligible, approved upcoming cohorts each day. Tuesday and Thursday select the nearest start; Saturday selects the second-nearest start. If a second eligible approved cohort is unavailable on Saturday, the run returns a pending status instead of repeating the first. An explicit `-Kind batch` run on another day keeps an eligible same-day selection if one already exists; otherwise it selects the nearest. All posts still require manual review and publication.

**Automatic research:** retain ai.enabled = true, configure an accessible model supporting Responses web search and structured outputs, and enter its API key through configure-secrets.ps1. The example model is gpt-6-astra, as shown in current official API documentation; availability depends on your API account. API usage may incur charges. No paid API call was made during testing.

On news days, the script requests primary-source stories from the configured domain list, keeps dated source links, checks allowed domains and freshness, and excludes previously used URLs. A URL must appear in the API's tool-source metadata, not just generated prose. Save and review the original sources; this check does not independently prove every factual claim.

Sources include ICF, EMCC, Association for Coaching, Yale, OD Network, CCL, ITAA, EATA and ANLP. NLP means neurolinguistic programming. The initial search asks for seven-day news and may extend to 30 days with the actual publication date retained. Nothing suitable means a pending run, not fabricated news.

**Without an API key:** set ai.enabled = false or run with -NoAi. Add researched items to news-inbox.json using the schema in sample/news.json. Set publication_date_verified true only after reading the source. Do not merely copy the old sample as today's news. Every source still needs a real date, title, publisher, URL, summary, interpretation and reflection question.

## 5. Generate your first live pack

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run-daily.ps1
~~~

For manual news inputs:

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run-daily.ps1 -NoAi
~~~

Outputs appear under packs/live/YYYY-MM-DD. Each version contains:

- Four caption files, ready to copy after review.
- verified-inputs.json and a manifest recording the exact input version.
- A feed graphic (1080×1350) and Story/Status graphic (1080×1920).
- Four carousel PNGs on Wednesday/Saturday.
- A video script and image-generation prompt.
- A branded reel on Thursday/Friday when FFmpeg is available: the supplied 10-second animated logo with its original audio followed by approximately 30 seconds of silent text scenes.
- preview.html, REVIEW.md, media-status.json and posted-links.txt.

The generated MP4 contains no trainer voice or footage; the logo opening retains its original audio and the text scenes are silent. Demo videos omit the logo opening so the demo label stays visible throughout. Record a real trainer using video-script.txt and edit/caption it in your chosen editor when a presenter-led video is appropriate. Generated illustration prompts are supplied, but this kit does not call an image-generation service. The actual graphics are deterministic templates. The six editable Canva designs listed in BRAND-MEDIA-GUIDE.md are filled manually; they are not automatically populated by the generator.

The supplied Adhigam Avenue tree emblem is bundled at `assets/adhigam-avenue-logo.png` and is used on every feed, story, carousel and video frame. The default palette follows the earlier Canva posters: deep teal, warm ivory, gold, sage and a restrained coral accent. News uses the warm editorial treatment; upcoming batches use the cinematic dark-teal treatment; reels use the warm-gold/deep-teal “Beyond Advice” visual language from the YouTube series.

`config.json` can override the bundled logo with `logo_path` and can add an approved trainer or coaching photograph with `hero_image_path`. Use an absolute path with forward slashes, such as `C:/Brand/approved-photo.jpg`. Leave `hero_image_path` as null to use the branded geometric treatment. Changing brand or media settings requires `-Refresh` if a pack already exists for that day. Video preferences use weekday numbers Monday=0 through Sunday=6; the default `video_days` is `[3,4]`.

To make a specific pack type today instead of following the weekly calendar, add `-Kind batch` or `-Kind news`. A batch run never uses the API key. A batch pack made on a news day is kept separately from that day's news pack:

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run-daily.ps1 -Kind batch
~~~

To force an additional MP4 or create a new draft version:

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run-daily.ps1 -Video -Refresh
~~~

Normal reruns preserve edits. Source changes to an existing same-day batch draft mark that draft stale and require another approval. Older packs must also be rechecked against current facts immediately before posting. Review asset warnings: missing FFmpeg produces a clearly marked pending video; oversized text may be shortened to fit and needs editorial review.

## 6. Schedule 6:30 a.m. daily

Do this only after the live connection and manual generation work:

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\register-task.ps1 -At "06:30"
~~~

For manual news mode, add -NoAi. The task is named **Adhigam Daily Review Pack**. The command creates it but does not start it immediately. An existing task is preserved unless you explicitly add -Replace.

This registration script requires the host's Windows timezone to be **India Standard Time**, matching 6:30 a.m. IST. It does not change the system timezone. If your Windows server uses another timezone, configure the equivalent trigger through Task Scheduler; account for DST rather than assuming a constant local offset.

**Default laptop setup:** the registered task runs while the configuring Windows user is signed in. Locking the screen is fine; sleeping, powering off or signing out prevents normal execution. A missed start is handled when the machine becomes available, and overlapping runs are ignored.

**For an always-on server:** open Task Scheduler → Adhigam Daily Review Pack → Properties → General. Select “Run whether user is logged on or not,” keep the SAME Windows identity that encrypted the secrets, and supply that Windows account's password through the Windows dialog. Do not select a logon option that prevents network access. This is the Windows account password, not your hosted SQL password. Test the task while signed out.

To test or inspect the registered task:

~~~powershell
Start-ScheduledTask -TaskName "Adhigam Daily Review Pack"
Get-ScheduledTaskInfo -TaskName "Adhigam Daily Review Pack"
~~~

To pause future runs:

~~~powershell
Disable-ScheduledTask -TaskName "Adhigam Daily Review Pack"
~~~

Logs are in logs/YYYY-MM-DD.log. Exit 0 means a check/draft completed; 2 means input or approval is pending; 1 means configuration, connection, retrieval or file creation failed. Review the log and state files instead of assuming a missing pack means there was nothing to post.

## 7. Your daily routine

Open the latest pack, read the source/batch evidence, check all four captions and preview the full media. Recheck prices, times, availability and links before manual publication. Post news through a WhatsApp Channel/Status or an appropriate opted-in direct audience. Then record each post URL in posted-links.txt. After 7 days, add the reach, link clicks and enquiries on the same line.

## 8. How the campaign works

You run the same single command. The kit decides what to say each day.

**Cohort countdown.** A batch post changes its message based on how many days remain before the cohort starts. `preview.html` shows the current stage.

| Days before start | Stage | What the post does |
|---|---|---|
| 35 or more | launch | Announces the cohort |
| 15–34 | proof | Shows how the learning works |
| 11–14 | consider | Answers doubts, myth versus fact |
| 4–10 | countdown | "Starts in N days" |
| 0–3 | final | "Starts tomorrow", "starts today" |

Hooks rotate by date so posts don't repeat. Every sentence is a fixed, reviewable line or a fact taken from approved data.

**One next step.** Every post ends with the action set in `lead_capture` in config.json. By default that's a WhatsApp chat link with the word LEVEL1. Open the link once to check it reaches the right WhatsApp account. To change the action, edit `text`, `url` and `button`.

**Tracking.** Every link to your own website gets UTM tags: the platform, `organic_social`, the campaign name and the pack's tracking code, such as `2026-11-13_batch-v01`. Your website analytics then show which post brought each visitor. WhatsApp links get a short code instead. For example, an enquiry message reading "LEVEL1 (IG-1113)" came from the Instagram post of 13 November. Links to news sources are never changed.

**Full cohorts as proof.** When the database marks a future cohort as full, `-CheckOnly` prints an approvable sentence such as "Our 15 Nov 2026 cohort is full." To use it, add it as `social_proof_text` in an event's approval in batch-approvals.json. This changes the approval, so that event's next pack is a new version.

**Content bank.** content-bank.json holds evergreen posts — not just news, but coaching tools, frameworks, models, ideas from well-known coaching books, live-coaching tips, ICF core competencies, FAQs and myth-versus-fact. Each is drawn with one of ten on-brand templates, chosen at random (but suited to the post's type and never repeating the last few), so the feed looks varied rather than templated. An item is used only when its `"approved"` is `true`.
- On a news day with no qualifying news, the kit uses the least recently used approved item instead of stopping.
- To post bank items on fixed weekdays without calling the API, list those days in `content_bank.days` (Monday=0).
- Items that contain "TEMPLATE" are never used.
- Learner stories need the learner's written consent and a genuine quotation.

**News filter.** Job adverts and vacancies on the allowed sites are skipped. The words used are in `news.exclude_keywords`.

Do not automatically put generated drafts into SocialPosts or SocialPostPlatforms: the existing application's publishing behavior has not been inspected. This kit has no publishing action and no database write operation.

## Verification and limitations

Offline tests cover price/time conversions and validation, DST ambiguity, stale event 34, missing approvals, source changes, domain/date filtering, duplicate suppression, error sanitization and media failure handling. A demo run generated PNGs and a 1080×1920 H.264 MP4; exports were inspected.

Live SQL authentication, TLS trust with the hosted server, the installed mssql-python driver, live OpenAI model access and actual Task Scheduler execution still require the local setup steps. Python packages are specified without unverified version pins; record your successfully installed versions for a stable deployment.

Official references: [Microsoft SQL driver](https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/connection-strings), [OpenAI web search](https://developers.openai.com/api/docs/guides/tools-web-search), [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [Windows scheduled tasks](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/register-scheduledtask).
