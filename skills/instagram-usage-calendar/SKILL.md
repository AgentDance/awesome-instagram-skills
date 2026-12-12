---
name: instagram-usage-calendar
description: Turn confirmed Instagram creator usage dates into a private review calendar. Use for sponsored Reels with different organic repost, brand ad and partnership ad windows, missing start events, conflicting end dates or renewal reminders. Produces a local HTML checklist and optional ICS file.
---

# Instagram usage calendar

Ask for a single campaign, its agreed calendar timezone, today's date there and how many days ahead to review each window. Work from confirmed dates supplied by the owner. Avoid contract uploads, contact information, account IDs, access codes and client names. This tool performs date arithmetic only.

## Map each use

Copy [uses.csv](assets/uses.csv) to a private folder outside the repository. Use one row per asset, region and placement with the exact header. Resolve overlaps before combining terms. Keep different brands, timezones and agreements in separate files.

- **asset, region** — Use short aliases such as ReelA and US. Up to 20 ASCII letters, digits, underscores or hyphens, starting with a letter or digit.
- **placement** — Use repost for organic reuse, brand_ad for ads from the brand or partner_ad for partnership ads. Enter each separately.
- **trigger** — Use delivery, post for first post, ad for first ad or fixed for an agreed date. Use unknown if unclear. Ask which event starts the window. Never substitute delivery for first use.
- **start** — YYYY-MM-DD of the confirmed event. Only fixed dates can be scheduled ahead. Leave missing event dates blank.
- **days, through** — Enter either the positive number of calendar days including day one or the last included date in YYYY-MM-DD. If both are supplied they must agree. For example, a 30-day window starting on December 1 includes December 30. Use this calculation only if the parties confirmed that convention. For exact times, business days, automatic extensions or conditional terms, request confirmed dates before scheduling.

## Generate and review

Run locally from this skill folder with Python 3.10+. Replace the example date, lead time and private paths. Use a new output directory.

```sh
python3 scripts/calendar_review.py ~/private/uses.csv --as-of 2026-12-13 --lead 7 --out ~/private/dates
```

1. Start with review.html. List open questions and past dates first. Neither group produces events. Review evidence of extensions and actual placements with the owner.
2. Each resolved current or future window creates two private all-day entries in review.ics. Review falls the requested number of days before the last included date, or today if that review was missed. Recheck falls the following day after the window ends. No eligible rows means no calendar file. The file contains no attendees or notification settings.
3. Have the owner inspect the dates before any import. Use a private calendar and replace outdated entries manually after changes. The tool does not monitor ads, determine permissions, notify brands or modify campaigns.
