---
name: instagram-trial-share-review
description: Estimate how much an Instagram Reel’s displayed view counter changed after Share to everyone, using dated readings from the same post. Use when a Trial Reel appears to have stalled, automatic sharing happened between screenshots, or a creator wants to separate observed growth from an uncertain interval. Reads local CSV or a Trial Checkpoints log.
---

# Review a Trial Reel after sharing

Ask for the same Reel's recorded distribution stage, exact cumulative Instagram views and observation times. Confirm the account, post identity and metric remained the same. A fresh upload needs a separate record. Never infer the stage from likes by followers or a change in views. Keep the files private. Do not publish, change sharing settings or request account credentials.

## Choose the input

Use [snapshots.csv](assets/snapshots.csv) with one row per reading. Use an account alias, short anonymous Reel ID such as R1 and timestamps including UTC offsets. Set scope to instagram. Keep zeroes. Verify any rounded, missing or combined-platform figures before proceeding.

- **trial** — the post was still in trial distribution when the count was observed.
- **everyone** — broader sharing was confirmed at the observation. Record the first such reading and another later one.
- **handoff** — optional. Use only for a verified counter reading at the actual transition. If the tap time or switch count is uncertain, keep separate trial and everyone rows. Never manufacture a switch count from the midpoint or a scheduled time.

Run with Python 3.10+ from this directory. Choose a new destination.

```sh
python3 scripts/review.py snapshots.csv --reel R1 --out review
```

An existing Trial Checkpoints log works directly after confirming it covers one account. Select one trial ID. The script uses actual capture times and skips wholly empty future or missed observation slots. It never treats the reminder time as a reading.

```sh
python3 scripts/review.py log.csv --reel R1 --confirm-single-account --out follow-up
```

## Interpret the report

Read review.html alongside review.json. Check the timeline, skipped slots and scope. The calculation assumes one consistent, nondecreasing counter and one transition. If the counter falls or distribution goes backwards, inspect the original readings before comparing.

- Subtract the first confirmed everyone reading from the last everyone reading for the increase observed entirely after sharing.
- Subtract the last trial reading from the last everyone reading for the upper bound. The difference between the two bounds occurred somewhere across the switch. Keep it unassigned.
- With a verified handoff, use its counter as both baselines. With only everyone observations, report just the change since the first such observation. With only one everyone reading and no handoff, the zero lower bound gives no evidence of a stall.
- Include the time interval. If useful, divide the confirmed change by its own positive observation duration to describe a pace. Do not extrapolate across the unknown interval.

Use language such as “The displayed counter increased by at least 150 after broader sharing. Another 300 appeared between our last trial check and first everyone check.” Note that reporting may lag. The difference cannot identify follower views, unique viewers or extra views caused by the switch. Avoid conclusions about distribution penalties or the best moment to share.

End with one action based on the gap. Collect the next actual reading, find a closer prior snapshot or check whether a different post was measured.
