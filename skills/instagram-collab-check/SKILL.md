---
name: instagram-collab-check
description: Check Instagram Collab invitations that are pending, tagged only, unavailable to the recipient or missing from an analytics export. Match author and partner permalinks, review current joint bylines and reconcile duplicate report rows across Metricool, Later, Sprout Social or other CSV exports. Prepare distinct posts for Collab Report offline.
---

# Instagram Collab check

Ask for a campaign, one observation cutoff and a reporting window. Use current observations from both sides at that cutoff. If observations disagree or were made at different times, request a fresh check. Never collect login details or private messages. No account connection is needed.

## Record the publication evidence

Copy [checks.csv](assets/checks.csv) to a private directory. Use UTF-8 with one row per original post and intended partner. Repeat a post for different partners. Keep different uploads separate even if the creative is identical.

| Field | Input |
| --- | --- |
| post | Direct Instagram post or Reel permalink, or exact case-sensitive shortcode. Avoid share redirects. |
| owner, partner | Stable anonymous account labels, up to 30 ASCII letters, numbers, underscores or hyphens, starting with a letter or number. Compared without case. |
| partner_post | Link the partner actually opened, or its shortcode. Leave blank if unavailable. Never copy in the sender’s link as a substitute. |
| invitation | Original author sees pending, accepted, tag or unknown. Use tag only for a regular tag without a visible invitation. |
| response | Recipient reports pending, accepted, declined, unavailable or unknown. No reply means unknown. |
| byline | Use joint if the current author line lists both accounts, absent if checked and the partner is missing, or unknown. A tag, paid partnership label, notification or profile grid alone is insufficient. |

Confirm a partner only when both post IDs match, the byline is joint, at least one side reports acceptance and neither reports contradictory evidence. This is a review rule. [Instagram describes acceptance](https://about.fb.com/news/2023/08/music-and-collabs-on-instagram/) as part of co-authoring. Never infer why a recipient cannot open a post.

## Compare optional exports

Use a single profile per report. Filter all files to the agreed window and retain only a direct post link or shortcode column where possible. Extra columns are ignored. Choose a new output folder and run with Python 3.10+ from the skill directory.

```sh
python3 scripts/check.py ~/private/checks.csv \
  --report sprout Owner1 ~/private/author.csv "Post URL" \
  --report metricool Partner1 ~/private/partner.csv Permalink \
  --out ~/private/coverage
```

Each optional report takes a provider (sprout, metricool, later or other), account alias, UTF-8 CSV path and exact link column header. Omit unavailable exports. File numbers follow argument order. Record 1 is the header. Use the same local copy for follow-up.

## Interpret results

- Read review.html and use review.json for all record references. Check unreadable links and out-of-scope rows before treating a post as missing. No matching link leaves metrics unknown.
- [Metricool](https://help.metricool.com/why-some-instagram-posts-dont-appear-in-your-analytics-euwz5) and [Later](https://help.later.com/en/articles/14718017) describe limits on invited accounts. Request the original author’s snapshot. In [Sprout Post Performance](https://support.sproutsocial.com/hc/en-us/articles/49306726774797-How-do-I-report-on-Instagram-collab-posts), check joined versus authored filters, source profile and refresh timing. Multiple connected profiles may produce duplicate rows. Historical report entries cannot establish the current byline.
- A post with one or more confirmed partners appears once in collabs.csv. Count only confirmed partners when describing individual contributions. If none qualify, no CSV is created. Keep the CSV private because it retains post identifiers. Verify the links against the originals before use.
- For Collab Report, replace source placeholders with anonymous source labels and fill in actual snapshot times, scope, delivery and available metrics. Add rows for additional observations of the same post. Use the number of distinct included posts for the post count. Never add repeated post totals. Do not send messages, retry invitations or change a live post.
