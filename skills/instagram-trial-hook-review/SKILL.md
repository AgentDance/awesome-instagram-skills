---
name: instagram-trial-hook-review
description: Compare the opening of two matched Instagram Trial Reels using skip rate and average watch time at the same post age. Use when skips and watch time disagree, average watch exceeds the video length, or a creator wants to decide which hook to retest. Works offline with a CSV or an existing Trial Checkpoints log.
---

# Trial Hook Review

Use Python 3.10+ from this folder. Work on local copies. Keep the results private and leave publishing and automatic sharing settings alone.

## Define the comparison

Choose the observation age, tolerance and minimum views per version **before** reviewing the metrics. The settings below are examples. They carry no platform recommendation or statistical guarantee.

Use one account and one organic experiment per file. Assign A and B to the same two opening strategies throughout. Within each topic, change only the opening. Verify equal running time, body, sound outside the opening, caption and distribution settings. Exclude paid promotion and collaborations from the design. Keep every planned pair in the file, including missing observations.

Confirm identical metric labels, units, reporting source, time window and audience scope across versions. Add `--confirm-paired` only after the creator or their records establish all of these conditions. Omit it to see the checks without recommendations.

## Prepare observations

Copy [review.csv](assets/review.csv) to a work folder. Enter two rows per topic, one per arm. Preserve column order.

- Use the same `pair` ID for both rows, `arm` A or B and a distinct `trial` ID for each Reel. Use 1–30 ASCII letters, digits, hyphens or underscores, starting with a letter or digit. Avoid handles and links.
- Enter `length_s` and the displayed `average_watch_s` in seconds. Enter the displayed `skip_pct` as a percentage, e.g. `37.2` for 37.2%. Keep the original decimal precision up to three places. Do not pad zeros or infer skips from reach or plays. Leave unavailable measurements blank.
- Use ISO timestamps with offsets for publication and actual capture, e.g. `2026-04-18T09:15:00-04:00`. Use `trial` for stage and `instagram` for scope only when confirmed at capture. Flag other values as `everyone`, `combined` or `unknown` as applicable. Use exact whole views. Never substitute current totals for a missed observation.

```sh
python3 scripts/review.py review.csv --hours 24 --min-views 500 --tolerance-minutes 30 --confirm-paired --out review
```

If using a Trial Checkpoints log, fill only [hooks.csv](assets/hooks.csv) with readings from that same snapshot. The script matches trial ID and target hour to the original log. Include every planned trial for this comparison in hooks.csv. Unlisted log rows do not enter the report.

```sh
python3 scripts/review.py hooks.csv --log ../experiment/log.csv --hours 24 --min-views 500 --confirm-paired --out paired
```

Choose an unused output directory. The default 30-minute tolerance applies to each deviation from target and to the age gap within each pair.

## Interpret the report

Deliver `review.html` with `brief.txt` and retain `report.json` for further local analysis. Explain blocked pairs first. For eligible pairs, report B minus A in seconds and percentage points.

- Check the sensitivity ranges. Each value can move half a unit in its last displayed place under rounding to nearest, bounded by zero and by 100% for skips. If either difference could touch zero, seek more precise source readings or repeat the test.
- Higher average watch and lower skip together suggest an opening to retest. When they disagree, inspect the handoff into the body. If topics disagree, report each separately. Rotate posting order on the repeat.
- A watch-to-runtime ratio above 100% warrants checking units and possible replays. It cannot establish completion, replay counts or audience size. The ranges describe display precision only. Audience differences and sampling uncertainty remain. Never claim causation, statistical significance or a guaranteed winner.
