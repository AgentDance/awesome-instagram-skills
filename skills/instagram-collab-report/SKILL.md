---
name: instagram-collab-report
description: Reconcile Instagram Collab post and Reel results from brand and creator reports. Use to catch duplicated post totals, review conflicting screenshots, bound combined reach and distinguish follows credited to a specific account from its net follower change. Works offline from a CSV.
---

# Instagram Collab report

Start with a list of the campaign's confirmed co-authored posts and one target account. Agree on the count of distinct posts, reporting cutoff, snapshot window and delivery basis before looking at results. Ask which metrics explicitly refer to the shared post and which refer to one profile. A tag, paid partnership label or similar caption alone cannot establish a Collab.

## Collect the evidence

Copy [collabs.csv](assets/collabs.csv) to a private work folder. Use one row per submitted snapshot. Include missing posts as rows with their shortcode, a source alias and blank observations. Avoid collecting credentials, private messages or follower names.

| Column | How to enter it |
| --- | --- |
| post | Direct Instagram permalink or its exact case-sensitive shortcode. Use the same published object across sources. Keep separate uploads separate. Replace short share redirects with the actual post link. |
| source | Anonymous label like Brand1 or Partner2. Use up to 30 letters, digits, underscores or hyphens, starting with a letter or digit. |
| captured_at | Time the numbers represent, with UTC offset, such as 2026-05-08T10:00:00-04:00. Leave unknown times blank. |
| scope | Use ig-post only for verified Instagram-only lifetime totals for this shared post. Other values such as account, combined or unknown exclude the row. |
| delivery | Choose total for all distribution or organic for an explicit organic breakdown. Use unknown when unclear. Never infer organic from a lack of ad data. |
| views, reach, saves | Exact counts for the post. Preserve zeros. Leave ambiguous, rounded or unavailable fields blank. Keep account totals separate. |
| follow_scope, follows | Use target-post only if the source credits these follows to this particular post **and** to the selected target account. Use unknown for unclear destination or attribution. Never substitute profile visits or account growth. |

## Run locally

Use Python 3.10+ from this folder. This example expects two distinct posts with snapshots captured during the 30 minutes ending at the given cutoff. Choose a new output folder.

```sh
python3 scripts/report.py collabs.csv --cutoff 2026-05-08T10:00:00-04:00 --minutes 30 --delivery total --posts 2 --out review
```

Optionally add all three flags together, e.g. `--since 2026-05-01T10:00:00-04:00 --before 1400 --after 1412`, for follower counts on the same target account at that baseline and the exact cutoff. The baseline must precede the capture window. Omit this comparison if the timestamps are unavailable.

## Resolve discrepancies

1. Inspect **private-audit.json** locally. Check every shortcode against the agreed list. The count check cannot spot one wrong post replacing another. Use source labels, row numbers and excluded observations to trace each reading back to its screenshot or export.
2. Each metric counts once per post when all eligible nonblank readings agree. A single eligible reading can supply a metric. Conflicting readings hold that metric back. Check capture times, delivery, platform filters and metric labels. Seek aligned snapshots. Never average conflicting totals or select the largest reading. Keep the original files.
3. Review **summary.html**. Each pending total needs at least one post resolved. Different posts may reach the same accounts. The largest single reach and the sum bound their union if the supplied reach figures are comparable. These are arithmetic bounds on the reported counts, subject to platform estimation. Views can include repeats.
4. Report target-post follow events separately from net account change, which also reflects unfollows and unrelated activity. Neither measure can isolate the partner's incremental contribution. Explain missing attribution directly.
5. Offer the reviewed report for local printing. Even without handles, small samples and account changes can reveal sensitive information. Do not send or publish the report. Keep the audit and CSV private.
