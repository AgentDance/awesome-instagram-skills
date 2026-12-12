---
name: instagram-follower-balance
description: Reconcile Instagram follower totals against follows and unfollows when a Reel has new follows but the profile count stays flat, a client questions a monthly follower report, or daily counts disagree. Optionally compare Reel Retest history snapshots without mixing content credits into net account growth.
---

# Check the follower balance

Work offline with Python 3.10+ and one authorized Instagram account. Use aliases and aggregate counts only. Never request a password, follower list, notifications or names. Keep inputs and reports private.

## Define the account window

Make a working copy of [periods.csv](assets/periods.csv). One interval is enough. Use adjacent days or weeks when you want to locate discrepancies.

| Field | Meaning |
| --- | --- |
| account | One alias for the whole report. Use 1–30 ASCII letters, digits, hyphens or underscores, starting with a letter or digit. |
| start_at, end_at | Exact start and end cutoffs with offsets, for example 2026-05-01T00:00:00+02:00 through 2026-06-01T00:00:00+02:00 for May. |
| opening, closing | Exact numbers of followers at the two cutoffs. Use a consistent account source. |
| follows, unfollows | Separate counts of follow and unfollow events over that same interval. Enter both as positive whole counts or zero. |

Preserve a measured zero. Leave a missing or abbreviated number such as 19.2K blank. Check whether a field called “new followers” is already net of losses. Never subtract losses twice or substitute views, profile visits, new-follower notifications or post credits. If you have only a net growth figure, report it as supplied and request the separate counts before attempting reconciliation.

Sort out the reporting time zone and whether a selected end date includes the entire day. Use the actual boundary timestamps. Avoid overlapping rolling windows. Do not use the first day’s closing total as the opening count for that day.

## Run the review

From this skill folder, use paths to a private workspace and an unused output folder. Start without confirmation if the measures are uncertain.

```sh
python3 scripts/balance.py periods.csv --out first-look
```

Add `--confirmed` only after verifying the account, cutoffs, units, metric definitions and source coverage. Without this flag the two changes are displayed separately and their difference is withheld.

```sh
python3 scripts/balance.py periods.csv --confirmed --out checked
```

## Optional Reel evidence

Use [history.csv](assets/history.csv) or the same header from Reel Retest. Confirm that each follows value is the cumulative number credited to that particular Reel on that account at capture. Do not mix it with account events. Omit the history if the definition is uncertain.

- Keep the same account alias. Give each Reel a stable alias following the account ID rules. Preserve leading zeros. Use exact timestamps with offsets for `posted_at` and `captured_at`.
- Include snapshots at the outer account cutoffs. A Reel published strictly after the opening cutoff and by the close can start at zero. A Reel already live requires an actual opening snapshot. Extra observations are checked inside the window. Keep the views column for compatibility. It may be blank.
- Use stage `regular`, `trial` or `everyone` (a trial shared more widely), scope `instagram` and boosted `yes` or `no` only when verified. Leave uncertain fields blank. A scope mismatch, a change in stage or promotion, or a falling counter triggers review.

```sh
python3 scripts/balance.py periods.csv --history history.csv --confirmed --out with-reels
```

## Explain the numbers

Open `review.html`, inspect `report.json` for details and adapt `summary.txt` for the client. Show the reporting boundaries in UTC.

1. **Observed change** equals the closing follower count minus the opening count.
2. **Net events** equals account follows minus account unfollows. A flat total can coexist with many new follows.
3. **Difference** equals observed change minus net events. A positive difference means the count grew more or declined less than those events imply. Check individual intervals even if the differences cancel out.
4. **Reel credits** show changes in the attribution counters. Keep them separate. Never add them to account follows, divide them by net growth or claim to know which viewers stayed.

Resolve gaps, disputed boundaries and missing counts before presenting a full reconciliation. Recheck the source filters and refresh times. If the numbers still disagree, report the size and direction of the unresolved difference. Avoid diagnosing bots, removals or a platform fault from arithmetic alone.
