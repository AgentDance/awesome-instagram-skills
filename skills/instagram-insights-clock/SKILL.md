---
name: instagram-insights-clock
description: Convert an Instagram Insights Most active times chart into dated posting test slots in a creator’s own time zone. Use when the chart clock is unclear, a team works across countries, or daylight saving changes might shift a planned Reel. Compare several possible source zones offline before exporting an optional calendar.
---

# Translate Instagram activity times

Start with one authorized account and one report. Ask for the graph’s displayed day and time, the date of the planned week, and the creator’s scheduling zone. Record the exact wording of any time-zone label privately. A calculation zone, the phone’s clock and the audience’s top location can all refer to different things.

## Prepare a few candidates

Use Python 3.10+ with a current IANA time zone database. On systems without one, install the Python `tzdata` package in the environment. Run commands from this skill folder in a private workspace.

Copy [the header](assets/slots.csv) into `slots.csv`. Add one row per candidate. Pick times the creator can actually test. Use a short unique ID (letters, numbers, underscores and hyphens, starting with a letter or number), Mon through Sun, and 24-hour chart time. If the chart shows three-hour buckets, agree on a representative time within each bucket and explain the choice.

```csv
slot,day,time
A,Mon,09:00
B,Sun,18:00
```

## Compare interpretations

The Monday belongs to the **chart** week. Specify one to four source zones and one destination. Use the report’s own labels and the creator’s plausible alternatives. Never select a universal Instagram time zone. Use IANA regions for seasonal clock changes. A fixed offset stays fixed year-round. Avoid ambiguous abbreviations such as IST or PST.

```sh
python3 scripts/clock.py slots.csv --monday 2027-03-08 --weeks 2 \
  --source America/Los_Angeles --source UTC-08:00 \
  --target Asia/Kolkata --out comparison
```

Open `comparison/review.html` and return each candidate’s local day, date, time and offset. Read `times.csv` for UTC instants and calendar-day changes. A skipped hour has no matching instant. A repeated chart hour gets two rows. Prefer a different, unambiguous slot. Two local times that look the same may have different offsets.

## Export only after verification

Confirm the chart’s display zone using an explicit report label, documentation for that report or a known timestamp in the same display. If uncertain, keep the alternatives and leave the calendar out. For a verified source, request up to 12 weeks in a fresh output folder. Include `--calendar` only if the creator wants a calendar file.

```sh
python3 scripts/clock.py slots.csv --monday 2027-03-08 --weeks 2 \
  --source America/Los_Angeles --target Asia/Kolkata \
  --confirmed --calendar --out verified
```

Review `verified/tests.ics` before import. Each tentative 15-minute event starts at the chosen instant in UTC. Calendar apps display it in their own selected zone. No upload, calendar import or post happens automatically.

Compare similar posts at equal ages and rotate time slots across comparable days. Follower activity can inform a follower-facing test. Assess Trial Reels separately using their own outcomes because they initially target non-followers. Never promise a reach increase from a converted time.
