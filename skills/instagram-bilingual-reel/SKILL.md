---
name: instagram-bilingual-reel
description: Merge two plain SRT subtitle tracks for an Instagram Reel when the languages have different cue counts, an untranslated passage, or a fixed delay. Preview both languages over a local video and flag brief or single-language intervals before burning captions.
---

# Assemble bilingual Reel captions

Use two UTF-8 plain SRT exports from the same cut. The first file goes on top. Confirm the intended order. This workflow combines existing timed text. It cannot transcribe speech, judge a translation or generate missing lines. Keep the files and preview on the creator's device.

## Merge by time

From this directory use Python 3.10+ and a new output path.

```sh
python3 scripts/merge.py original.srt translation.srt --out first-pass
```

Use numbered cues in chronological order with comma milliseconds. Resolve overlaps within each individual track and remove styling in a separate plain export first. Different IDs, line counts and phrase boundaries between tracks are fine.

Open preview.html. Select any card to see the original cue IDs and both languages. Optionally choose a local video of the same cut and play it on the page. The preview shows approximate styling. Check actual font coverage, line breaks, face placement and interface overlays in the final editor.

- The helper splits the timeline at each start and end. It keeps both texts where they overlap, preserves solo text and emits no subtitle in silent gaps. Adjacent identical pairs are combined with their source IDs retained in report.json.
- Use the flagged-only filter to review one-language spans and short transitions. The default 300 ms is an editing prompt, adjustable with `--short-ms`. A translated sentence can legitimately span several original cues. Check each brief flash before publishing.
- Read characters per second separately for each original cue. The number in parentheses counts Unicode code points with normalized whitespace across that cue’s full duration. A line held across several segments is counted once in its own track. Reading speeds are not comparable across languages without context.
- A timing match cannot establish equivalent meaning. Check names, numbers, language changes and the final words against the audio. If text is missing, mark the passage for translation rather than shifting later lines into the gap.

## Correct a known delay

Compare corresponding phrases near the beginning, middle and end. Only if the delay is constant, use a verified pair of matching start times. These numbers are original cue IDs.

```sh
python3 scripts/merge.py original.srt translation.srt --anchor 2 7 --out adjusted
```

This moves the entire bottom track by the start time of top cue 2 minus the start time of bottom cue 7. Alternatively use `--shift-ms -200` to move it 200 ms earlier. The helper refuses negative timestamps. If the delay changes, retime the affected passages against the exact cut in the editor.

Return bilingual.srt and the local preview location. Give the applied shift, one-language time and remaining review points by original cue ID. Import the merged file as a single track into a compatible editor. Confirm the rendered result before posting. SRT itself does not preserve colors or fixed screen positions.
