---
name: instagram-story-reach
description: Review Instagram Stories when a later frame reaches more accounts than the opener, a sponsor asks for total reach across frames, or a final-to-first ratio looks like an impossible completion rate. Turn per-frame accounts reached into a private report with overlap bounds, including an optional exact sequence total.
---

# Review Story reach

Use aggregate figures from the owner's insights. Never ask for viewer names, credentials, screenshots with identities or a list of accounts. Work locally with Python 3.10+. Do not send a report to a sponsor.

## Prepare one sequence

Copy [frames.csv](assets/frames.csv). Fill every frame in posting order, starting at 1. Use simple aliases for account and sequence. Use short labels like “Poll” or “Link” that can appear in a client report. Match the elapsed age in whole hours for every reading. Check publishing order, audience settings, reporting scope and whether promotion or cross-posts changed between frames. Split different scopes into separate reports.

Use Instagram **accounts reached** for each frame. Do not substitute impressions, views, sticker actions, rounded abbreviations or follower totals. If numbers are estimates, label the results as scenarios. If a frame is missing, retrieve it first. A blank does not mean zero.

Run from this folder with a new output directory.

```sh
python3 scripts/reach.py frames.csv --out story-review
```

Usually leave the sequence total unknown. Only add `--unique 1200 --confirm-same-set` if 1,200 is an independently verified count of distinct accounts reached by **at least one of exactly these frames**, under the identical observation windows. Never use a profile-wide total, a daily rollup including other posts or a sum of reach values. A conflicting total requires checking the source figures.

## Read and act

Open report.html, then use report.json for exact counts and brief.txt for a draft. Check that the last frame really is the call to action before describing its audience as such.

- The last frame divided by the first compares audience sizes. It may exceed 100%. It cannot show which accounts followed the sequence or watched it to the end.
- Each upward step requires at least that many accounts on the later frame absent from the previous one, assuming exact counts. They could have seen an earlier frame. A drop cannot identify exits.
- Across all frames, distinct reach lies between the largest frame and the sum. Without more evidence, anywhere from zero to the smallest frame count could have been reached on every frame.
- For a known union U of n frames with sum S, each account reached on all frames uses n − 1 extra appearances beyond its first. This caps their count at floor((S − U)/(n − 1)) and at the smallest frame. At most (n − 1) × U appearances fit without reaching anyone on every frame, so any excess sets a lower bound. Even exact overlap does not establish order or viewing duration.

Identify the largest adjacent decline and describe the content on each side. If the last audience exceeds the opener, suggest repeating the offer or context on the last frame. Choose one change to test next time under comparable conditions. Avoid attributing causes to distribution, creative or viewer behavior from aggregate reach alone.
