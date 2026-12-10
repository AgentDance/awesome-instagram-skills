---
name: reel-caption-timing
description: Convert approved transcript segments into a numbered subtitle file with millisecond timestamps. Use when the creator needs this worksheet for their own material.
---

# Export timed captions as SRT

## Inputs

Caption text with start and end in milliseconds. Use 1–25 non-overlapping caption segments in the first ten minutes. Each cue needs text and a positive duration. Confirm ownership or permission to reuse the material.

## Procedure

Work through the supplied segments in time order. Give each cue a number starting at one. Convert each time to hours, minutes, seconds and three-digit milliseconds. Join the endpoints with an arrow and separate cues with a blank line. Save the resulting srt field as a UTF-8 .srt file and preview it against the source.

## Worked input

```json
{
  "owned": true,
  "segments": [
    {
      "start_ms": 0,
      "end_ms": 1750,
      "text": "Mark the stitch."
    },
    {
      "start_ms": 2100,
      "end_ms": 4600,
      "text": "Pull the loop through."
    }
  ]
}
```

If a required input is missing, request the missing value. Complete the worksheet locally. Publishing requires a separate creator decision.
