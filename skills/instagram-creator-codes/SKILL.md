---
name: instagram-creator-codes
description: Compare Instagram keyword requests with distinct Shopify orders using creator discount codes. Use for campaign reviews, repeated order lines, refund checks or unexplained differences between comment activity and code use. Works locally with CSV files.
---

# Creator Codes

Ask for one store, one offer, an order creation window with timezone, and the export date. Use authorized files on the owner's device. Keep inputs and outputs outside repositories. Never request login details, resolve an Instagram author to a buyer or upload the export.

## Prepare UTF-8 files

Use the header templates under assets. Retain source order for review. Use anonymous IDs with 1–64 ASCII letters, digits, hyphens and underscores, starting with a letter or digit.

- [campaign.csv](assets/campaign.csv) maps each unique post and keyword pair to one creator alias and checkout code. A creator can have multiple posts. A code can belong to only one creator. Codes ignore case and follow the ID format. For unsupported codes, substitute a consistent unique alias in both files after verifying the original value. Leave combined codes for manual review.
- [orders.csv](assets/orders.csv) lists the required English [Shopify order export fields](https://help.shopify.com/en/manual/fulfillment/managing-orders/exporting-orders). Prefer a reduced local copy. Keep Id if available to cross-check Name. Keep all line items with the same Name, verifying any missing Name at source. Extra fields are ignored. Use an offset for Created at, such as 2026-06-02 14:30:00 +0800.
- Optional [comments.csv](assets/comments.csv) accepts the Comment DM Audit format. Preselect audience comments for the agreed period, excluding staff and tests. There is no timestamp filter on comments. Use stable post and author aliases and a unique comment id per post. The replies column can be blank. Matching compares the full phrase after Unicode normalization, case folding and whitespace cleanup. Punctuation matters. Omit the file if unavailable so requests remain unknown.

## Run

From the skill folder with Python 3.10 or later, replace the sample paths and times. Choose a new output directory under an existing private folder. The start is inclusive and the end exclusive.

```sh
python3 scripts/codes.py ~/private/campaign.csv ~/private/orders.csv \
  --comments ~/private/comments.csv \
  --start 2026-06-01T00:00:00Z --end 2026-07-01T00:00:00Z \
  --out ~/private/review
```

## Review

1. Open review.html locally. Report matching comments and distinct author IDs per creator separately from orders. Multiple posts sharing a code cannot establish which post drove a sale.
2. Count distinct orders grouped by Name. Cancellations take precedence. Highlight paid orders with explicit zero refunded amount. Report full and partial refunds, other payment states and uncertain records separately. Status reflects the export date. Review conflicts and missing times before interpreting the window.
3. Use ledger.json for the full record references. Record 1 is the CSV header. References count CSV records, including those spanning several lines as one. Check unmatched, combined and absent codes manually. Automatic discounts can be absent from the code column.
4. State both observation windows and any data gaps. A code can be shared outside a campaign or displaced by another offer. Avoid inferring a conversion rate, incremental sales, customer identities or commissions from these totals.
