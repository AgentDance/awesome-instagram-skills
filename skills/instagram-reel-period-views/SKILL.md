---
name: instagram-reel-period-views
description: Calculate changes in lifetime Instagram Reel views between two exports, separating older Reels from new releases and flagging coverage gaps. Use for monthly performance reporting when a CSV says Lifetime, old posts keep collecting views, or a client asks how much the back catalog contributed.
---

# Calculate view changes between snapshots

Use Python 3.10+ locally. Never request a password or upload a client export.

## Establish what the data measures

Check what the date filter selects and what each row measures. Inspect the report’s own labels. A publication month can select a set of posts whose metrics still cover their entire lifetimes.

- If the source already provides views earned during the period, report those directly. Do not subtract two period totals.
- For lifetime counts, use two snapshots from the same account, platform, source and filter settings. Prefer exports covering the whole back catalog. Record the actual measurement boundaries, including time zones. If either is uncertain, say so before calculating. A file’s modification time may differ from its reporting cutoff.
- With only one snapshot, explain what can be measured and save it as the next baseline. Avoid calling the total on posts published this month “views earned this month.”
- Keep Instagram-only views separate from cross-platform totals. Unique reach cannot be calculated by adding post reach. This helper handles cumulative views only.

## Prepare the input

Create a working copy of [snapshot.csv](assets/snapshot.csv) for each export. Preserve IDs as strings. Use one stable account alias and consistent post IDs across both files. Retain only Reels. Keep private captions, handles and links out of the files. Use a private ID mapping when necessary.

| Field | Input |
| --- | --- |
| account | A consistent alias such as studio1 |
| reel | A stable content ID, including any leading zeroes |
| published_at | ISO timestamp with offset, or blank if unknown |
| scope | instagram, combined or unknown |
| basis | lifetime, period or unknown |
| views | Exact whole number with no separators. Leave uncertain or rounded counts blank. |

Use the original export to confirm any ambiguous field. Report omitted rows. A rounded date alone cannot prove a Reel was published after the opening snapshot. From the skill folder run the helper with the two **actual** cutoffs.

```sh
python3 scripts/period.py start.csv end.csv --start 2026-06-01T00:00:00+02:00 --end 2026-07-01T00:00:00+02:00 --out june-review
```

## Deliver the report

Open the local HTML summary and inspect the JSON ledger. Include the two timestamps, observed view gains on matched Reels, views on verified new Reels, and counts and reasons for exclusions. Only a Reel published strictly after the start and by the end can use a zero baseline without an opening row. Declining counters need investigation. Missing rows may reflect deletion, changed filters or incomplete exports.

Use “observed gains on included Reels” for the subtotal. It can differ from account totals, and is neither an estimate for missing Reels nor a measure of unique viewers. An empty eligible set means unknown. When a prior Reel leads, suggest revisiting its topic or opening as a hypothesis. Avoid assigning a cause based on two observations.
