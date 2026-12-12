---
name: instagram-reel-retention
description: Compare two Instagram Reel or Trial Reel retention graphs at the transition from the opening into the body and again later. Use when a hook looks stronger early but viewers may leave after the reveal, or an editor needs to inspect both local cuts at matching seconds. Works offline with sampled retention and optional dialogue notes.
---

# Does the opening hold up?

Choose two authorized cuts of the same Reel. Mark the handoff from the opening to the shared body. Pick a later moment in that body before examining the readings. Use a pair with matching duration and aligned edits. If one cut returns to the body at a different time, inspect it separately before designing a matched retest.

## Prepare a private working copy

Use Python 3.10+ from this folder. Copy [curve.csv](assets/curve.csv) into a private workspace. The columns also accept the two selected videos from a Statur retention-curve CSV. Remove example rows and all other video IDs.

- Give A and B distinct short aliases in `video_id`. Use 1–40 letters, digits, hyphens or underscores, starting with a letter or digit. Keep the private mapping to your source files.
- Enter elapsed `second` and the displayed `pct_remaining` from the same retention metric. Use seconds from the start, and percentages from 0 to 100 without the percent sign. Keep the original precision up to three decimal places. Include both checkpoints. You can add other times, up to 600 rows per cut.
- Keep unknown readings blank. Never infer a point from the skip rate, average watch time, views, or an unlabeled section of a line. If all you have is a screenshot, transcribe only legible labeled points and check them with the creator. If either graph is unavailable, return a capture checklist and hold the comparison.
- Add optional `spoken` and `on_screen` notes up to 300 characters each. Use short paraphrases of authorized material and remove private details. The notes appear in both output files.

## Compare

Confirm one account, the same reporting source and metric definition, equal post age, matching audience filters and distribution stage, and no differences in promotion, captions or body footage. Keep trial and widely shared results separate. Record the capture age and any audience differences in your own notes. Use `--confirm-pair` only when the comparison is supported. Omit it to review the points without calculating gaps.

```sh
python3 scripts/retention.py curve.csv --a cut01 --b cut02 --duration 12 \
  --handoff 3 --later 7 --confirm-pair --out review
```

Use the actual duration and times in seconds. The handoff must be after zero and before the later checkpoint. Choose a fresh output folder for every run.

## Inspect and deliver

Open `review/review.html`. Choose the corresponding browser-playable local video in each slot. Check the first frame and audio to confirm identity. The player checks duration within 0.1 seconds only. Selecting a row or stepping between samples pauses both clips near the chosen time. The browser can seek approximately. Verify frame-level edits in the source editor. Video files stay local and must be selected again after reopening the page.

Report B minus A in percentage points at the handoff and later. The change in gap is the later gap minus the earlier one. A narrower gap can coexist with a continuing lead. A switch only describes the two observed points. Avoid assigning a cause or an exact exit time.

Check `review/report.json` for the ranges. These assume rounding to the nearest displayed unit with half a unit of uncertainty on each reading, clipped to 0–100%. A range touching zero leaves the direction unclear. The ranges say nothing about statistical significance, sample bias or errors in the source chart.

Return a short edit note covering the two readings, the specific picture or line to inspect, one change to test and the next matched checkpoint. Keep all other variables fixed. If the pair is incomplete or the graph contradicts other measurements, flag what needs verification first. Keep the files private and leave publishing to the creator.
