---
name: instagram-reel-subtitle-check
description: Preflight plain SRT subtitles for a vertical Instagram Reel. Measure text against a chosen pixel box with the actual local font, find overlapping or rushed cues and optionally rewrap long lines without changing words or timecodes. Use before burning in subtitles.
---

# Check a Reel subtitle track

Use Python 3.10+ and Pillow 10.1+ locally. Start with UTF-8 plain-text SRT and the font file used by the editor. If the user supplied only a clip, ask for the timed text export. A screenshot alone cannot establish cue timing.

1. Measure the available rectangle on a 1080 × 1920 canvas (scale the input measurements and font proportionally for other 9:16 resolutions), allowing for the face, buttons and post text visible in the user's intended preview. Pass left, top, right and bottom as pixel edges. Specify the **pixel** font size, line spacing and outline. An editor's size control may use a different scale. If the box or font is approximate, label the result as a draft.
2. From this folder run the example below with actual project values. The rectangle and reading-speed threshold are adjustable editing choices. Treat them as review settings for this project.

```sh
python3 scripts/check.py cut.srt --font /path/to/font.ttf --size 68 --stroke 3 --spacing 12 --box 80,920,910,1360 --cps 18 --out review --rewrap
```

3. Read `report.json`. Show the cue ID, timestamp, issue and next edit for each problem. A cue ending exactly when the next starts is allowed. Each overlapping cue names the prior active cue with the latest end time. Overlapping cues can be intentional dialogue. For timing flags, compare the audio and the exported frame sequence before shifting any subtitle. Characters per second uses Unicode code points with normalized spaces. Adjust it for the language.
4. Inspect `proof-*.png`. The previews compare the current and proposed layouts within the chosen rectangle. Blue shows the box and orange marks an overflow. Check for missing glyphs and actual screen obstructions in the editor. The helper measures each cue separately and cannot diagnose an app rendering glitch or recognize a face.
5. With `--rewrap`, deliver `candidate.srt` as an editable copy. Only overflowing single lines with ordinary spaces are eligible for a two-line split. Existing multi-line dialogue, markup and unbreakable words are never silently rewritten. For unresolved cases suggest a shorter phrase, a wider box or another cue, subject to the creator's approval. Check the new line break for meaning before exporting.

The tool expects numbered cues in chronological order. Styled captions and positioning tags need a plain-text export. No source video, upload, login or publishing access is required.
