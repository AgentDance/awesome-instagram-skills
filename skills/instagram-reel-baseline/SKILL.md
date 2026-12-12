---
name: instagram-reel-baseline
description: Compare typical Instagram Reel views before and after a breakout post or another chosen Reel. Use when later posts seem weak against one viral hit, multiple variants reuse the same footage, or a creator wants to pick representative originals for a creative review. Reads local history or a Trial Checkpoints log.
---

# Did typical Reel views change?

Agree in advance on one account, a reference Reel (the anchor), a stage, an observation age and an equal number of original videos on each side. The split uses the anchor’s publication time. If it took weeks to gain traction, this comparison cannot isolate the impact of that later event.

Use all consecutive publications in the chosen series. Keep topics, offers and distribution comparable. Review whether highly successful trials were shared to everyone before the checkpoint. Removing them selectively would distort the comparison. If the underlying series changed, explain that limitation and avoid attributing the difference to the anchor.

## Prepare local evidence

Use Python 3.10+ from this folder. Keep copies in a private working directory. Supply short anonymous IDs starting with a letter or digit, using up to 30 ASCII letters, digits, underscores or hyphens. Preserve leading zeros.

- [history.csv](assets/history.csv) uses the Reel Retest header. Include the anchor. Enter one row per Reel with publication and observation timestamps including UTC offsets. Use the actual stage at capture, scope `instagram` for Instagram-only data and boosted `no` for unpromoted distribution. Record exact views at the agreed age. Keep zeroes. Leave unknown values blank. The follows column can stay empty. Never backfill an old checkpoint with current lifetime views.
- [sources.csv](assets/sources.csv) assigns every Reel, including the anchor, a source ID. Give edits of the same footage the same source even when openings or titles changed. Keep independent recordings distinct. Use `--distinct` in place of `--sources sources.csv` only when every Reel has its own original footage.
- For an existing Trial Checkpoints log, use each trial ID as the Reel ID in the source map. Include every scheduled trial at the requested hour, even if some readings are missing. Use the confirmation flag only after verifying one organic account, since the log omits those fields.

Choose one command. Five originals per side and the default 30-minute tolerance are examples. Use a fresh output folder.

```sh
python3 scripts/baseline.py history.csv --anchor R15 --sources sources.csv --stage regular --hours 24 --size 5 --out review
python3 scripts/baseline.py log.csv --anchor T15 --sources sources.csv --stage trial --hours 24 --size 5 --confirm-one-organic-account --out trials
```

## Check which posts entered

1. The script sets aside the anchor and all related cuts. Each other source contributes only its earliest supplied publication. Check the source mapping for missing older versions.
2. The before group takes the nearest originals whose entire planned observation window ends strictly before the anchor. The after group takes the next originals published strictly after it. Use at least three per side. Ties that make selection ambiguous block comparison.
3. Selection precedes checking results. The script withholds a comparison if a selected row has unknown or incompatible distribution, imprecise views or missing or misaligned timestamps. The `--tolerance-minutes` setting governs each observation and the widest gap between observation ages. Keep flagged rows. If a snapshot is unrecoverable, plan a fresh series.

## Deliver the review

Open **review.html** and inspect the complete selections and exclusions in **report.json** locally. Report both medians, their difference and how many later originals exceeded the earlier median. For even samples the median averages the two middle values. A zero baseline has no percentage change.

Explain the range obtained by dropping any one original from each side. If the range touches or crosses zero, avoid a directional claim. The range measures sensitivity to these omissions only. The data cannot establish statistical significance, a permanent account change or a cause.

Use the marked originals closest to each median to inspect the opening, subject and payoff with the creator's permission. Preserve ties. Propose one specific difference to test on a new recording while keeping the rest fixed. Use attributed follows separately if the goal is follower growth. Do not upload, schedule or share anything.
