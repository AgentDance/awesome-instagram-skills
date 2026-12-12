---
name: instagram-link-audit
description: Prepare separate Instagram Story sticker and bio campaign links, check UTM labels after redirects, and compare Instagram link taps with GA4 sessions without double-counting shared links. Use before a launch or when a creator needs to explain mismatched reporting.
---

# Audit Instagram campaign links

Use the Python 3.10+ standard library locally. Work with public, editable HTTPS destinations and anonymized aggregate counts only. No logins or network calls. Keep files private. Never collect signed or personalized URLs, checkout sessions, access tokens, private identifiers or raw visitor logs.

## Plan the next campaign

Copy [placements.csv](assets/placements.csv) outside this folder. Use one row per link position, including each Story frame and each bio button. Set a unique lowercase placement slug and the intended **final destination** before tracking. Leave the other fields blank for planning. Run from this skill folder with a new output directory.

```sh
python3 scripts/links.py placements.csv --campaign launch --out plan
```

Use names with lowercase letters, digits, hyphens and underscores. The proposal uses instagram as source, social as medium (change with --medium), the campaign slug and placement as utm_content. Match your team's existing taxonomy. Include a creator alias in the placement if multiple people share the campaign. Destination query fields are limited to lang, locale, page, variant, color, size, sku and v with simple values. Ordinary section anchors survive. Ask for an editable public destination if a URL is signed or unsupported. Never strip parameters from a partner link to make it pass.

Review proposals.csv or use the copy buttons in report.html. Check the link destination, button text, permissions and analytics setup with the owner. Do not publish, edit the profile or initiate a live test on their behalf.

## Audit an existing post

Fill in published with the actual URL used at that position. For landing, use the final address observed after opening that specific link in the in-app browser, when available. Omit private query fields unrelated to the four campaign labels before providing data. A short URL may have no tags until the redirect. A site may remove parameters after reading them. Inspect where measurement occurs before blaming a redirect.

Use taps for link taps on that precise placement only. Leave unknown counts blank. Keep a true zero as 0. A profile-wide tap total cannot be assigned to an individual button.

Optionally prepare [sessions.csv](assets/sessions.csv) with the exact header shown. Use one GA4 property and a single aggregate row per distinct combination of the four session-scoped manual dimensions. Exclude totals, comments and daily breakdowns. Keep case and use unformatted integer counts. Replace all illustrative data. Align the reporting dates, time zone, site and traffic scope first. If they differ, run separate reports. Supply dates and an installed IANA time zone for any metrics.

```sh
python3 scripts/links.py placements.csv --campaign launch --sessions sessions.csv --dates 2026-06-01 2026-06-07 --zone UTC --out review
```

## Explain the results

- Inspect the groups in report.html. Only complete four-field labels from published and landing URLs are compared. Proposed links never receive past sessions. Repeated, empty, wrongly cased keys or unsupported values require review. Matching is case-sensitive after URL decoding.
- Each supplied session row appears once. When placements share labels, report the group together. If the landing labels changed, inspect both groups separately. A matching label can also be used elsewhere. A missing row is unknown. Unmatched rows can reflect other links or incomplete inputs.
- Read brief.txt as a private draft. Give the creator a short note with the window, recorded taps, labeled session groups, ambiguity and one next check. Avoid a lost-click percentage, inferred people, revenue or causal claims. If tags collide, test a different utm_content per placement on the next launch. If tags survive, check consent, tag firing, filters and the session dimensions with the analytics owner.
- report.json includes labels and proposals. Treat it as private. The local audit never checks destination availability, tracking execution or in-app rendering.

See Google's [URL tagging guide](https://support.google.com/analytics/answer/10917952?hl=en), [manual dimensions](https://support.google.com/analytics/answer/14264492?hl=en) and [session attribution](https://support.google.com/analytics/answer/9191807?hl=en).
