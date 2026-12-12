---
name: instagram-story-split
description: Split an owned long video into consecutive Instagram Story clips under a chosen duration. Use when Stories trim the ending, a hard cut lands inside a spoken line, or captions need to stay in sync across parts. Plan at quiet intervals, protect SRT cues and preview joins locally before posting.
---

# Split a video for Stories

Start with a finished local SDR MP4 or MOV that the creator can edit. Use Python 3.10+, FFmpeg with libx264 and AAC, and ffprobe. No account, network request or speech recognition is required. Do not post anything.

## Check the cut points

Confirm the per-part time limit in the intended posting interface. Choose a whole number of seconds from 5 to 120, allowing a little headroom if needed. The example cap is a creative choice. Run from this folder with a new output directory.

```sh
python3 scripts/split.py master.mp4 --cap 59 --srt master.srt --out plan
```

Omit --srt when no timed captions exist. Supply plain UTF-8 SRT with numbered, nonoverlapping cues inside the video timeline. Review the whole track for sync first.

Open plan/review.html and choose the same master locally. Select **Hear join** for a short preview across each cut. The browser checks duration only. Keep plan.json for exact frame boundaries and detected quiet intervals.

- **Quiet** means FFmpeg detected at least 220 ms below the threshold. Adjust --db from -80 to -12 (default -35). Raising the threshold can classify soft speech as quiet. Music may mask a real pause.
- **Subtitle gap** means the boundary falls between cues. Listen to the audio even when the text fits.
- **Manual review** means there was no supporting pause or gap at that point. Check for a clipped syllable. A silent video can still be split by timing.
- **Split cue** appears only with --allow-cue-split. Normally the planner stops if it cannot fit every caption intact. Prefer correcting the SRT or adjusting the cap. With explicit permission, this flag allows the same cue text to appear on both sides, timed to each overlap. Review both pieces.

The planner covers the full 30 fps timeline without deleting pauses. It favors intact captions, then fewer unsupported cuts, then fewer parts. This can produce an extra part to avoid a mid-sentence cut. To avoid leftover slivers, each part of a multi-part plan must be at least one third of the cap or eight seconds, whichever is shorter. It cannot identify sentence meaning.

## Export in order

Repeat with the same settings and a fresh directory.

```sh
python3 scripts/split.py master.mp4 --cap 59 --srt master.srt --export --out finished
```

Use the numbered MP4s in ascending order. Any SRT sidecars are retimed for the individual files. They are separate editing assets and are not burned into the picture. Compare plan.json across runs if the master or settings changed. In finished/review.html, **Hear join** plays the tail and head of adjacent exports. Player loading may introduce a gap. Selecting the master switches to continuous source review. Listen at every flagged cut, verify the last spoken word and inspect the posting preview.

The script handles one video track up to ten minutes and 4K, with optional aligned mono or stereo audio. Export supports up to 24 parts per run. It converts to H.264 at 30 fps and AAC at 48 kHz when audio exists. Visually check rotated or variable-rate footage. The last frame may be held to finish a frame interval. Framing stays as supplied apart from rotation metadata and padding odd dimensions to even numbers. Use a separate edit if vertical reframing is needed.

Report the part count, longest file, manual checks and any split cues. Keep the outputs private. For full filter behavior see [FFmpeg silence detection](https://ffmpeg.org/ffmpeg-filters.html#silencedetect) and [trim](https://ffmpeg.org/ffmpeg-filters.html#trim).
