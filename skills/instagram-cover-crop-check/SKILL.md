---
name: instagram-cover-crop-check
description: Check a Reel cover for clipped titles, faces and logos across selected aspect ratios. Generate a local crop contact sheet and calculate the smallest move that keeps a marked area in all previews.
---

# Preview a Reel cover

Use a still cover the user supplies. For a video, ask which frame they plan to use if the choice affects the result. Work in the original, correctly oriented pixel coordinates. This skill models rectangular crops. Device overlays, interface changes and custom Instagram positioning can differ.

From this folder, run the helper with Python 3.10+ and Pillow 10.1+ in an existing environment. The destination must be a new directory.

```sh
python3 scripts/preview.py cover.png --out proof --ratios 9:16 3:4 4:5 1:1
```

1. Select ratios for the surfaces the user cares about. The defaults are comparison scenarios. Use the actual preview ratio if provided. The default crop is centered. For a shared alignment use `--anchor 0.5,0` to put all excess vertical space below the crop.
2. To test a title or subject, add `--box 100,80,980,260` with left, top, right and bottom edges measured from the oriented image’s top left. Include outlines and shadows. Use one enclosing box if several elements must move together. Label approximate measurements and avoid invented pixel precision. Without a reliable box, offer a visual review using the sheet alone.
3. Show `preview.png` alongside the common visible rectangle in `report.json`. The sheet displays one preview per ratio, with each crop scaled down to fit its panel. Each panel reports whether the selected box fits that crop. The report gives a minimal shift in original pixels. Positive x moves right and positive y moves down. An oversized box needs resizing or reflow.
4. Indicate which crop caused the problem and suggest one edit. Keep the original untouched. Recheck the revised cover before the user confirms the preview inside Instagram. This helper does not evaluate contrast, read text automatically or publish anything.
