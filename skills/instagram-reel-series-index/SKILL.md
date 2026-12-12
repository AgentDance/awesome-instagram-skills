---
name: instagram-reel-series-index
description: Turn a creator’s approved public Instagram Reel links into an ordered, mobile-friendly episode guide for a link in bio. Use when viewers cannot find the next part, linked Reels are unavailable or a series needs direct links to specific episodes. Import an optional series plan as private drafts.
---

# Build a Reel series index

Choose one series and one creator. Keep the source files and review folders in a private workspace outside any web root. Run the commands from this skill folder with Python 3.10+ and fresh output paths. The tool works offline. It cannot check live Instagram access or change a profile.

## Collect the links

Copy [the CSV header](assets/episodes.csv) into a private UTF-8 file. Alternatively, import one exact series name from a plan with the header `series,episode,slot,topic,spoken_hook,formula,score,change`.

```sh
python3 scripts/series.py prepare plan.csv --series 'Kitchen basics' --out episodes.csv
```

Only episode numbers and topics carry over. Each row starts as an unapproved draft. Review each topic as a potential public title.

- Give every part a unique number from 1 to 9999 and a single-line title of up to 100 characters.
- Set status to `public`, `draft`, `trial`, `scheduled`, `archived` or `unknown`. Leave uncertain rows unapproved.
- Obtain a direct HTTPS Instagram Reel link from the creator. Open it as an intended viewer and check the creator, episode and public availability. Resolve share redirects manually. Each Reel can occur once across all rows.
- Set `approved` to `yes` only with permission to list that title and link. Only rows marked both `public` and `yes` appear. Otherwise use `no`. Never infer approval from a scheduled date or a trial view count.

## Build and review

Use approved public display text for both the series title (80 characters maximum) and creator (60 characters maximum).

```sh
python3 scripts/series.py build episodes.csv --title 'Kitchen basics' --creator 'Test kitchen' --out review
```

Read `review/private-audit.json`. Report the included parts, exclusions and gaps to the creator. Missing numbers from 1 through the last approved episode block the page. Resolve mistakes before rebuilding into a fresh folder. For intentionally missing parts, use `--allow-gaps` with permission to reveal the numbering. Previous and next links stop at gaps. An empty approved list always blocks the page.

Open `review/public/index.html` on a narrow screen. Try the first part, a middle part and the end. Verify the normalized Instagram links again after the tool removes handles and tracking parameters. Without JavaScript the full list still links to each Reel.

## Hand off

Return only the standalone HTML for public use. Keep the audit, CSV files and drafts private. Do not upload or edit an account as part of this task. After the creator hosts the file on HTTPS, check a direct link such as `#part-12`. The copy button requires browser clipboard support. If unavailable, copy the public address with its episode fragment manually. When an episode changes visibility, recheck approvals and replace the hosted page with a fresh reviewed version.
