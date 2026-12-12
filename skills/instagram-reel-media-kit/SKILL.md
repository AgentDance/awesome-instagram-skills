---
name: instagram-reel-media-kit
description: Build a printable Instagram Reel performance card for brand deals from comparable creator-provided observations. Use when a viral Reel skews average views, a sponsor asks for typical results, or a creator wants to include their own itemized quote. Works offline without account access.
---

# Build a Reel media kit

Use Python 3.10+ locally. Agree on the question, sampling window and observation age before looking for winners. Use all Reels meeting that rule, including zero-view observations. Never select only high performers or remove a viral Reel simply because it is unusually large.

## Prepare the data

Use [the CSV header](assets/reels.csv). Keep one row per Reel for a single account. Replace client names and links with private IDs. Do not paste API credentials or private conversations.

| Column | Value |
| --- | --- |
| account, reel | Stable account alias and unique Reel ID. Keep leading zeroes. |
| published_at, measured_at | Actual timestamps including offsets, such as 2026-05-08T10:30:00-04:00. A current lifetime count is unsuitable for a past checkpoint. |
| release | regular, trial, graduated or unknown. Use graduated for a former trial shared to everyone. |
| partnership | independent, sponsored or unknown. Sponsorship describes the creative, separately from paid distribution. |
| boosted | yes, no or unknown. Keep amplified posts separate. |
| scope | instagram, combined or unknown |
| views | Exact whole number. Preserve zero and leave missing or rounded values unresolved. |

If the creator wants a quote, copy [the optional quote header](assets/quote.csv). Use one line per named deliverable with a positive integer quantity and the creator's approved unit fee in major units. Use a single currency with two decimal places. Spell out any usage duration, revisions or exclusivity in the line item if agreed. A blank fee means unresolved. Never infer fees, rights or guarantees from performance.

## Generate and review

Run from this folder. Use the actual publishing window with inclusive UTC dates and choose one release type and partnership per card. These example settings select observations within an hour of seven days after publication.

```sh
python3 scripts/card.py reels.csv --from-date 2026-05-01 --to-date 2026-05-31 --hours 168 --tolerance-minutes 60 --release regular --partnership independent --out review
```

Optionally add `--quote quote.csv --currency USD` and `--display-name "Public creator name"`. Use only approved, public-facing labels. The tool writes into a new directory.

- Review **private-audit.json** locally. It lists Reel IDs, observation ages and reasons for exclusions. Keep it and the input files private. An empty eligible group produces only an audit. Ask for the missing observations instead of estimating.
- Inspect **card.html** before offering it for sharing or printing to PDF. This self-contained file includes summary statistics, dates, sample counts, the optional public name and any supplied fees. Small samples can reveal individual results, especially a single post. Get the creator's approval before sharing. Do not email a sponsor or post anything.
- Explain the difference between the median and mean with the share contributed by the largest Reel. The middle half uses linear interpolation at the 25th and 75th percentiles. All values describe the supplied history. They cannot predict sponsorship performance or establish a market rate.
