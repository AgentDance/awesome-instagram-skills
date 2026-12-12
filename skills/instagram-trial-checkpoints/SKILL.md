---
name: instagram-trial-checkpoints
description: Schedule local Trial Reels check-ins from actual post timestamps and audit whether snapshots can be compared. Use for staggered tests, late screenshots, auto-shared trials and deciding when to collect Instagram metrics. Produces an importable calendar and CSV without posting or connecting an account.
---

# Trial Reels checkpoints

Ask for each trial’s short ID, actual publication time with UTC offset and the metric the creator wants to review. Use one file per account and experiment. Include only confirmed publication times. Keep drafts and regular Reels separate.

## Plan observations

Copy [the template](assets/trials.csv) to a working folder. Enter one row per trial, for example `A,2026-04-10T17:30:00-04:00`. Use simple IDs like A or B without names or contact details. From this skill folder run with Python 3.10+.

```sh
python3 scripts/checkpoints.py plan trials.csv --out review --hours 24 72
```

Deliver the measurement log and, if any checkpoints remain, the calendar. The calendar uses UTC, with 10-minute events for future checkpoints only. Do not import it on the user’s behalf. If the post time changes, remove the old calendar events before importing a replacement. A missed checkpoint stays in the log. Never backdate a current screenshot.

The default checkpoints are planning choices. [Meta’s Trial Reels announcement](https://about.fb.com/news/2024/12/trial-reels-try-content-non-followers-first-see-what-perfoms-best/) describes roughly a day for initial insights and a separate automatic sharing option based on views during the first 72 hours. Neither checkpoint guarantees an outcome or a deadline to release a trial.

## Check observations

Enter the actual `captured_at` timestamp with offset. Record `stage` at capture as `trial`, `everyone` or `unknown`. Record `scope` as `instagram`, `combined` or `unknown`. Only use an Instagram-only label when confirmed. Use exact integer views, shares and follows from the same observation. Leave unavailable counts blank. Preserve zeroes.

```sh
python3 scripts/checkpoints.py review review/log.csv --tolerance-minutes 30
```

Explain every excluded observation. Compare only trials from the same experiment grouped at one target age. Check the age spread as well as individual lateness. The default 30-minute tolerance is adjustable. Discuss only metrics available for all compared trials. Ratios are actions per 1,000 views, with repeated plays possible. A small difference or an unbalanced audience cannot establish a winning creative.

End with a concrete next action such as collecting the next matched observation, inspecting a retention curve or reviewing a candidate for manual sharing. Never publish, change automatic sharing or infer an account restriction from this report.
