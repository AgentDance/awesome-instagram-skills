---
name: instagram-reel-retest
description: Select historical Instagram Reels worth testing again for follower growth. Use when views and follows point to different posts, a tiny Reel tops a ratio chart, or a creator wants to turn a Trial Checkpoints log into a single-variable retest brief. Works offline with creator-supplied data.
---

# Choose a Reel to retest

Ask which audience and offer the creator wants to grow. Before checking the results, agree on one account, a publishing period, a comparable set of organic Reels, a common observation age and a minimum number of views. Include every post matching that rule. Keep collaborations, sponsorships and substantially different offers in separate batches. Choose a minimum that fits the creator's question. The example floor below is illustrative.

## Choose one source

**Historical snapshots.** Use [history.csv](assets/history.csv), one row per Reel. Use a private account alias and short anonymous Reel IDs (letters, numbers, underscores or dashes, beginning with a letter or digit). Record actual publication and snapshot times with UTC offsets. Use stage regular for ordinary posts that never ran as trials, trial for active trials or everyone for trials already shared more broadly. Mark scope instagram or combined and boosted yes or no. Leave unresolved fields blank. Record exact Instagram views and follows attributed to that Reel from the same observation. Preserve zeroes. Account follower changes, reach, rounded figures and today's lifetime totals for an earlier checkpoint cannot substitute.

Run locally from this folder with Python 3.10+ and a fresh output directory.

```sh
python3 scripts/retest.py history.csv --stage regular --hours 72 --min-views 500 --out review
```

**Trial Checkpoints.** Use the original completed log.csv. This file lacks account and paid-distribution fields. Only pass the confirmation flag after verifying all entries are from one account with no boosts. Use just one experiment. Other target ages stay outside this run.

```sh
python3 scripts/retest.py log.csv --stage trial --hours 24 --min-views 500 --confirm-one-organic-account --out trials
```

## Explain the result

Read review.md and report.json privately. Inspect exclusions and observation ages. The default 30-minute tolerance applies to both distance from target and spread between eligible ages. Adjust with --tolerance-minutes before comparing. If the report withholds a shortlist, state why and identify the next observation to collect.

- Name the leaders in views, attributed follows and follows per 1,000 views separately. Replays can contribute to views. Avoid calling this a percentage of people who followed.
- A candidate stays on the list unless another post matches or beats both its follow count and its follows per 1,000 views and beats at least one. All exact ties remain. Rates are compared before rounding. Zero follows across the group provides no positive signal.
- For each candidate, the helper subtracts one follow from that candidate alone and checks if it would fall off the list or lose its only follow. Flag those sensitive cases. This check gives no confidence level and cannot rule out audience differences.
- If several remain, explain the tradeoff. Prefer total attributed follows when the goal is volume. For efficiency, inspect repeatability across similar material before choosing a high-ratio post.

## Deliver one concrete edit brief

Inspect the selected original or a timecoded transcript with permission. Quote its opening and identify the payoff. Write one new opening that preserves that payoff. Specify the exact edit range and what remains fixed. If the original is unavailable, request the relevant segment and leave the creative details open.

Compare the two new edits only against each other in the same trial stage and at the agreed age. Keep regular-feed history as a source of ideas. Avoid claims of random assignment, guaranteed reach or algorithm penalties. Return the plan for review. Never upload or schedule a post.
