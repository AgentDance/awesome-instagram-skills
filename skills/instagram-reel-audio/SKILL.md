---
name: instagram-reel-audio
description: Inspect an Instagram Reel, Story or microphone recording that plays in one ear, loses sound on a mono speaker or seems to go quiet partway through. Make a local listening report, preview a mono mix and optionally center one confirmed microphone channel in a separate WAV.
---

# Check Reel audio before posting

Use Python 3.10+, FFmpeg and ffprobe. Ask for a local file the creator can use. Work offline. Keep the reports private because the folder includes playable copies. Accept MP4, MOV, M4A or WAV with a single mono or stereo track up to five minutes long. If several language tracks or takes exist, ask for the intended mix first.

## Listen to the same passage

From this folder choose a new output directory.

```sh
python3 scripts/listen.py reel.mp4 --out listen
```

Open listen/report.html with its WAV files alongside it. Listen on headphones at a comfortable level. Tap a flagged section and switch between Original and Mono mix. The chart always shows the original. For mono input there is only one preview. Times start at the first decoded audio sample, which can differ from the video timeline if a track has an offset. If playback is unavailable, use the WAV files in an editor.

Read report.json for 250 ms readings, including the shorter final window. Levels are RMS dBFS from 48 kHz, 16-bit decoded samples. Null means no measurable power or an undefined ratio for silence. Grouped flags are review prompts, with quiet taking precedence.

- **Very quiet** means both sides are below −55 dBFS. Check intentional pauses and missing words.
- **Mono loss** means averaging left and right drops at least 12 dB relative to mean channel power. Listen for cancellation. Check polarity and alignment of duplicated microphones in the source edit.
- **Left or right dominant** means at least 18 dB difference. Check whether the other side contains a second person, ambience or a safety recording. A true mono track is already centered in a normal mono player.

The thresholds are local heuristics. This check cannot identify a muted platform track, licensing outcome, exact phone behavior, loudness target or intelligibility. If the local mix sounds fine, compare the exported file with the in-app draft and check the original audio control before changing the master.

## Optional single-mic repair

Only when the owner has listened through both sides, confirmed which microphone to keep and agreed to discard the other channel in a new copy, run the following with left or right as appropriate.

```sh
python3 scripts/listen.py reel.mp4 --out centered --center left --confirm-discard-other
```

The new center.wav duplicates the selected channel at its decoded level. It loses anything unique to the opposite side. For separate speakers or intentional stereo, return to the source tracks and mix them individually instead. Review the full result, align the WAV in the edit, export and recheck. Never replace the original or post automatically.

Report specific time ranges, what the measurements show, what still requires listening and one recommended action. Do not claim to have heard the audio unless you actually reviewed it.
