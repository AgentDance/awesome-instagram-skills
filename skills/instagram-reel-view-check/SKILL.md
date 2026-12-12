---
name: instagram-reel-view-check
description: Reconcile Instagram-only, Facebook-only and combined Reel views from screenshots or CSV. Use when cross-post totals disagree, views might be counted twice, or a creator needs an Instagram-only comparison. Works offline with Python 3.10+.
---

# Check Reel view counts

Use only the supplied observations. Keep account names and images local. No sign-in, scraping or account changes are needed.

1. Identify the Reel, reporting window, metric, capture time and the platform label beside each count. Keep a private mapping from filenames to short IDs. Treat a bare “Views” counter as unlabelled unless its scope is explicit. Reach, accounts reached, impressions, likes and watch time go outside this calculation.
2. Copy [the CSV template](assets/views.csv) into a temporary working directory. Use a separate row per Reel, window and snapshot. Keep different screens separate unless they explicitly describe the same reporting snapshot. Never infer a missing time or classify a count by its magnitude. Give an undated screenshot a distinct snapshot ID. Put explicit Instagram, Facebook and joint totals in the corresponding columns. Leave missing cells empty. Preserve zero. Use exact whole counts without grouping punctuation after checking locale. Put rounded or unclear labels into unlabelled or the appropriate column verbatim.
3. Set `additive` to `yes` only when the source explicitly defines the combined count as the sum of these two components for the same period and snapshot. Otherwise use `no`. Keep a combined count separate from either component.
4. From this skill folder, run `python3 scripts/check_views.py /path/to/views.csv`. The helper prints JSON and never writes into the input. Blank or abbreviated values remain unresolved. Only explicitly additive rows can produce a residual. A residual is a calculation, never a directly reported count.
5. Return a compact table with each observation, any computed difference, and what to inspect next. For a mismatch, check capture time, reporting window, source label and refresh time. For unknown scope request one expanded breakdown screenshot with the labels visible. Avoid explanations about hidden settings, reach suppression or bugs without further evidence.

For comparisons, use directly reported Instagram views at matching elapsed ages and comparable distribution stages. Exclude derived and combined values from that ranking. If the user wants change over time, subtract comparable snapshots rather than adding cumulative counts.
