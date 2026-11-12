# Adhigam Avenue media system

This kit uses the supplied Adhigam Avenue tree emblem on every generated feed post, story, carousel slide and video frame.

## Visual direction

- **Industry news and research:** warm ivory editorial background, dark forest serif headline, gold rules, restrained coral labels and spacious evidence cards.
- **Upcoming batches:** deep cinematic teal, white condensed headline, gold/sage accents, structured date/time/fee cards and a strong gold action bar.
- **Video/reels:** deep-teal and warm-ivory alternating frames, the “Beyond Advice” label, large reflective statements, gold geometry and the same contact footer.
- **Always present:** tree emblem, Adhigam Avenue wordmark, website, phone and email.

The system was derived from the four user-supplied Canva references and the existing [Adhigam Avenue YouTube channel](https://www.youtube.com/@AdhigamAvenue). It is a coherent extension of those references rather than a pixel-for-pixel copy of a single poster.

## Files and overrides

The default logo is `assets/adhigam-avenue-logo.png`. The renderer uses it automatically even when an older `config.json` has no `logo_path`.

You can override these fields under `brand` in `config.json`:

```json
{
  "logo_path": "assets/adhigam-avenue-logo.png",
  "hero_image_path": "D:/AdhigamAvenue/Marketing/images/approved-coach-photo.jpg",
  "website": "adhigamavenue.com",
  "phone_us": "+1-(571) 578-7791",
  "phone_india": "+91-9022725030",
  "email": "info@adhigamavenue.com"
}
```

`hero_image_path` is optional. Use only a photograph that Adhigam Avenue owns or has permission to use. If it is null, the batch layout uses the tree emblem and geometric rings instead of inventing a trainer image.

## Output formats

- `feed.png`: 1080 × 1350 for LinkedIn, Instagram and Facebook.
- `story.png`: 1080 × 1920 for Instagram/Facebook Stories, WhatsApp Status and reel covers.
- Batch feed and story designs show the first session in US Eastern, US Pacific, London, India and Japan. Each conversion uses the session's date and the named region's time-zone rules; later sessions can differ when daylight saving changes. The batch video also includes the five local start times.
- `carousel-*.png`: 1080 × 1350 when carousel content is supplied.
- `learning-experience.png`: a separate Level 1 batch graphic with learning and delivery information, plus the supplied ICF Level 1 mark. The cohort name comes from `LmsBatches.BatchName` in the live database.
- `slideshow.mp4`: 1080 × 1920, H.264 branded review reel when FFmpeg is available. Live videos begin with the supplied 10-second animated logo and its audio, displayed uncropped in the vertical frame. The following text scenes are silent. Demo videos omit the opening to retain the demo ribbon throughout.

All exports remain drafts for manual review. The generator never posts them automatically.

Learning details are maintained in `program-learning.json`, a snapshot reviewed against the programme website. The generator does not automatically refresh these facts from the website. Before posting, check the current source and confirm the details apply to the selected cohort. A missing live cohort name blocks the batch draft for review. Existing approval fingerprints retain their prior format; name changes are separately checked against drafts that contain a cohort name.

## Six editable Canva working templates

These independent Canva designs use the original poster designs as their starting point. Replace bracketed fields with verified content, and use an approved photo and genuine participant quotation where appropriate. The research version retains ICF visual elements and is intended for ICF-sourced material; use appropriate branding for other sources.

1. [Trainer perspective](https://www.canva.com/d/ZJEgPCCfSt37hW4) — warm masterclass variation.
2. [Cohort announcement](https://www.canva.com/d/MnnDokNeQ5VLCNM) — dark navy cohort variation.
3. [Programme benefits](https://www.canva.com/d/E6tzCKbTbFUUH4G) — dark teal cohort variation.
4. [Cohort schedule](https://www.canva.com/d/MOpv_OGy4FOuFEI) — premium ivory variation.
5. [ICF research insight](https://www.canva.com/d/sQfGMhVcvYBe7Sr) — premium ivory variation.
6. [Learner story](https://www.canva.com/d/LBS5PCqcZgTCxzz) — dark navy variation. Replace the existing portrait with an approved photo before using it as a participant story.

The daily generator currently produces its own PNG graphics and does not fill or export these Canva designs automatically. Open the appropriate Canva design and enter the verified facts from the daily review pack manually.
