---
name: trial-reel-repurpose-planner
description: Move a proof or body clip to the opening and review the resulting order and duration. Use when the creator needs this worksheet for their own material.
---

# Plan fresh edits from one Reel

## Inputs

Clip IDs, roles, time ranges and an edit goal. Two or more non-overlapping clips with distinct IDs. Roles are hook, proof, body and cta. Duration is in seconds, up to 600. Confirm ownership or permission to reuse the material.

## Procedure

List the source clips in timestamp order. Choose the first proof, hook and body clip in turn. Move that clip to the beginning while keeping every other clip in order. Skip any order identical to the original. If none remains, request a later clip with a different opening role. Sum only the selected clip durations, excluding gaps. Review each cut for continuity.

## Worked input

```json
{
  "owned": true,
  "duration": 20,
  "goal": "Show how a creator plans a new edit",
  "clips": [
    {
      "id": "a",
      "start": 0,
      "end": 3,
      "role": "hook"
    },
    {
      "id": "b",
      "start": 3,
      "end": 8,
      "role": "proof"
    },
    {
      "id": "c",
      "start": 8,
      "end": 17,
      "role": "body"
    },
    {
      "id": "d",
      "start": 17,
      "end": 20,
      "role": "cta"
    }
  ]
}
```

If a required input is missing, request the missing value. Complete the worksheet locally. Publishing requires a separate creator decision.
