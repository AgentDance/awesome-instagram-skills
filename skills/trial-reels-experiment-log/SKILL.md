---
name: trial-reels-experiment-log
description: Lay out matched observation times for a baseline and up to five variants. Use when the creator needs this worksheet for their own material.
---

# Build a Trial Reels observation sheet

## Inputs

Baseline and variant IDs, variable, metric and hours. Choose one variable from hook, edit, caption or cta. Use unique IDs and increasing integer hours from 1 to 720. Confirm ownership or permission to reuse the material.

## Procedure

Make a row for each combination of edit ID and observation age. Keep the value and source blank until someone measures that exact age. Record the platform source and verify trial status before comparing posts.

## Worked input

```json
{
  "owned": true,
  "baseline_id": "edit-a",
  "variant_ids": [
    "edit-b",
    "edit-c"
  ],
  "variable": "hook",
  "metric": "views",
  "observe_hours": [
    24,
    72,
    168
  ]
}
```

If a required input is missing, request the missing value. Complete the worksheet locally. Publishing requires a separate creator decision.
