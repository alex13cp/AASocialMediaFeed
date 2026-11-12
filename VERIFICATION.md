# Verification — 29 October 2026

- 25 offline unit/integration tests passed under bundled Python 3.12 with Pillow and tzdata.
- Four PowerShell scripts passed syntax parsing.
- Batch demo generated four captions, feed/story PNGs and a 30-second 1080x1920 H.264 silent MP4. ffprobe confirmed its dimensions, codec and duration.
- News demo generated four captions and four carousel images. Rendered images were visually checked.
- Database adapter was tested with a fake driver; no hosted SQL login was attempted.
- OpenAI code follows official Responses/web-search documentation but was not called with a live API key.
- Dependency installation, secret entry, actual task registration and signed-out execution remain local setup steps.
- Graphics use the user-supplied Adhigam Avenue tree emblem on every format, with the warm editorial and cinematic teal/gold system derived from the approved Canva references.

## Launcher correction — 29 October 2026

- Fixed a runtime failure: `run-daily.ps1` used `$Refresh` without declaring its switch under strict mode. The original syntax-only check did not detect this.
- Five new Windows PowerShell 5.1 integration tests passed using the actual wrapper, an offline Python stub and dummy DPAPI-encrypted secrets. They cover ordinary startup, all switches including `-Refresh`, child exit-code propagation, safe stage errors and secret redaction in output/logs.
- Added distinct safe messages for unreadable secrets, decryption, launch preparation, Python startup and process monitoring. Raw exception text and stderr remain withheld.
- To update an installed kit, replace only `run-daily.ps1`; keep your existing configuration, encrypted secrets and approvals. Live SQL/API operation was not rechecked by these offline tests.

## Pending batch inputs — 29 October 2026

- Exit code 2 now reports awaiting reviewed inputs, instead of calling that condition a generator failure. Five offline launcher tests passed after this change.
- The installed kit had an empty batch-approvals.json. Separate reviewed entries were prepared for events 9 and 34 using the saved live SQL review, the public Level 1 schedule and owner-confirmed time/price conventions. Both pass all batch eligibility checks against that snapshot.
- These entries authorize draft preparation only. The template ZIP retains an empty approvals file; current reviewed entries are supplied separately and must match the source fingerprint.

## API limit diagnostics — 30 October 2026

- Replaced the ambiguous HTTP 429 message with safe distinctions for known credit, spending, usage and temporary rate-limit errors. Unknown codes remain explicitly unidentified. No raw error message or credential is logged.
- Disabled automatic SDK retries; a billing rejection is not automatically repeated. Nine offline fake-SDK tests passed.
- Generated the 30 October news preview from a verified ICF research item using -NoAi logic. Four captions, feed/story PNGs and a silent 30-second MP4 were created without a SQL or OpenAI API call.
- The old generic error does not establish the actual account-level cause. No API account balance, billing setting or spending limit was inspected or changed. See API-LIMIT-HELP.md.

- End-to-end installed runner verification on 30 October: run-daily.ps1 -NoAi completed with exit code 0 in E:/adhigam-windows-setup-kit/windows-setup-kit. The live/news-v01 pack contains four captions, PNGs and a ready 30-second silent MP4; no media warnings, and publish_approved remains false. API-account access remains unresolved and was not retried.
- Media redesign verification on 30 October: the official 500px transparent tree emblem was bundled and rendered into news, batch, story and reel frames. Both 1080×1350 and 1080×1920 samples were visually inspected. A 30-second H.264 reel was checked at 1080×1920/24 fps, long-scene crowding was corrected, and all 40 automated tests passed.

## Review fixes — 30 October 2026

- Put the kit under git (local repository, nothing pushed). The first commit is the kit as extracted.
- Course IDs and the event 34 start-date correction moved from code to the `batch` section of config.json. If a config.json has no such section, the previous values apply, so the guard stays in place on installed kits.
- Programme and accreditation wording on batch graphics now comes from the optional approval fields `eyebrow_text` and `subtitle_text`, with neutral defaults. The credential slide and the last reel scene use `approved_credential_text`.
- Fact cards carry their own labels. This fixes a carousel bug: the fee slide labelled the price "EASTERN TIME", and the news source slide put the publication date in the question box.
- Dates, prices, credential lines and contact details that do not fit now block the pack (`blocked_do_not_post`, exit code 1) instead of being cut short. A video fact that does not fit leaves the video pending.
- 49 offline tests passed under Python 3.12 with pillow 13.0.0 and tzdata 2026.6. A Saturday batch demo carousel was rendered and checked by eye. The installed E: kit, live SQL and FFmpeg encoding were not exercised.

## Campaign system — 13 November 2026

- Synced the changes made directly in the installed kit into git first. Two tests no longer matched that code (early-bird labels, cohort name), so they were updated.
- Added campaign.py, with:
  - cohort countdown stages and rotating hooks
  - one configurable lead call-to-action
  - UTM tags on own-site links and source codes on WhatsApp links
  - a results log in posted-links.txt
  - suggestions for full cohorts as social proof
  - an approved evergreen content bank used when no news qualifies
- The news filter now skips job adverts and vacancies.
- 68 offline tests passed. A countdown-stage batch demo and a myth-vs-fact bank post were rendered and checked by eye with no warnings.
- Not verified: whether +91 90227 25030 receives WhatsApp messages, and whether the website analytics records UTM tags.
