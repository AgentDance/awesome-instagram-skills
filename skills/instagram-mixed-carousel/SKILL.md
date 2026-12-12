---
name: instagram-mixed-carousel
description: Fit a mix of landscape photos, portrait stills and video clips into equal-size Instagram carousel slides without cutting off edges. Use when mixed aspect ratios are unavailable, a second slide gets cropped, or a creator wants consistent borders and a local proof sheet.
---

# Prepare a mixed carousel

Use local media the user has permission to use. Preserve their exact sequence. When order is unspecified and matters, agree on the cover first. Avoid alphabetic sorting of numbered files such as 1, 2 and 10.

## Choose the canvas

Use the requested aspect ratio. Otherwise offer a 4:5 canvas with a neutral matte and show the preview before suggesting a final order. The helper supports 4:5, 1:1 and 3:4 as export options. Check the intended posting interface for supported formats, item counts, file sizes and clip lengths. This workflow makes all slides the same size without relying on a mixed-format toggle.

Run from the skill folder with Python 3.10+ and Pillow 10.1+. For video also provide FFmpeg with libx264 and AAC plus ffprobe. Pass individual paths as arguments. Use a new output directory each time.

```sh
python3 scripts/fit.py wide.jpg clip.mov portrait.png --out carousel --ratio 4:5 --matte F6F3ED --inset 32
```

The inset is the minimum margin in pixels on every side. A larger margin will appear beside narrower or shorter media. Choose a six-digit matte color without a hash. Black can suit a dark clip, while white or cream can visually connect photography prints. Avoid promising a full-bleed result when shapes differ.

## Review and hand off

- Present `proof.jpg` and the ordered files inside `slides/`. The proof uses the first decoded video frame. Inspect playback and audio separately. Keep the proof and `manifest.json` outside the upload selection.
- Confirm that all original edges are visible. Explain any bars, upscaling or transparent regions filled by the matte. Source files stay unchanged. Output JPEG and MP4 files are re-encoded.
- Use sRGB stills (JPEG, PNG or static WebP) and standard SDR, square-pixel MOV or MP4 clips. The helper keeps the first video and first audio track if present. It omits subtitle and additional audio tracks. Resolve HDR, unusual color profiles, animated images and ambiguous tracks before conversion.
- Check the upload preview on the target account before posting. Never publish or send the assets as part of this task.
