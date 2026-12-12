---
name: instagram-reel-variant-check
description: Compare two local Instagram Reel exports when testing a new hook. Flag changes outside the intended opening, check the soundtrack independently and show time ranges with visual differences for an editor. Use before reviewing Trial Reels variants or when a re-export may have changed the rest of the cut.
---

# Review a Reel variant

Ask for the original export, the new export, the exact end of the intended opening in seconds and whether changing the opening sound was intentional. Work only on approved local files. Keep the review private because it includes frames. Do not upload the exports, change the originals or schedule a post.

## Prepare comparable files

Use Python 3.10+, Pillow 10.1+, FFmpeg 6+ and ffprobe. Provide two upright 9:16 SDR MP4 or MOV exports with square pixels, one video stream and zero or one mono or stereo track. Export any rotation into the pixels. Use identical dimensions, track layout, frame timing and timeline duration starting at zero. Remove extra data tracks from separate review exports if needed.

The helper handles up to 180 seconds and 10,800 frames per export. Allow about 125 KB of temporary space per paired frame plus audio, roughly 1.4 GB at the upper limit. Work from this folder with a new output directory.

```sh
python3 scripts/compare.py original.mp4 variant.mp4 --cut 3 --out review
```

The example allows picture changes before 3 seconds. Use a frame boundary. A changed frame crossing the boundary is flagged for review. Add --allow-intro-audio only if the sound may change before the same boundary. Otherwise the entire soundtrack is checked. When timing differs, review the edit points with the creator before normalizing or re-exporting anything.

## Review the differences

1. Open review/review.html. Read the status and separate opening changes from unexpected changes. Up to eight picture intervals include the first flagged frame from each export and a difference image amplified four times. Use review/intervals.json for the full list of detected intervals in seconds, with exclusive end times and no embedded frames.
2. Inspect each unexpected interval on both full-resolution timelines. Look for changed digits, a shifted subtitle, a missing cut or an audio change. Listen across the transition with a short lead-in. Check the final frame and track endings separately. If the opening appears identical, confirm that the correct files were selected.
3. Return a short edit note with the intended boundary, the first unexpected range per track, what you actually observed and where to inspect next. If there are extra changes, either restore the shared material or document that several elements changed together. After correction, run the comparison again in a fresh folder.

## Limits

Each decoded picture is scaled to 108 × 192 RGB. The helper checks the largest channel difference at each pixel. It flags frames when at least 0.15% of pixels differ by 32 levels or more, or the average maximum difference reaches 4 levels. Presentation timestamps and duration must agree within one millisecond.

Audio is compared at 16 kHz in blocks of up to 100 ms, split at the opening boundary. A block is flagged when the RMS difference reaches 180 signed 16-bit units and at least 10% of the louder block's RMS. Different decoded lengths are flagged separately. Tiny timing shifts and compression can create alerts. Fine text, small color changes, high frequencies and quiet edits can be missed.

These are review heuristics. A clean result cannot establish frame identity, lip sync, a causal effect on viewers, or how a platform will process either export.
