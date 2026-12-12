---
name: instagram-panorama-carousel
description: Split a single wide photo or continuous graphic into aligned Instagram carousel slides. Use for swipe panoramas, cross-slide type or artwork, protecting a face or title from a seam, and previewing the transition between adjacent panels before export.
---

# Split a wide image for Instagram

Use one local still the creator may edit. Use Python 3.10+ and Pillow 10.1+. No account, upload or API key is needed. Keep the output private. For multiple unrelated pictures, prepare them individually instead.

## Choose the crop

Run from this directory with an unused output folder. Input can be an 8-bit JPEG, PNG or static WebP. Check the intended posting interface for supported ratios and counts. Default output is 4:5. Also accepts 3:4 and 1:1.

```sh
python3 scripts/split.py wide.jpg --ratio 3:4 --out first-look
```

The default contain mode preserves the full image and adds a matte where needed. Set a six-digit color with `--matte FFFFFF`. Use `--fit cover` only when cropping is acceptable. The automatic slide count chooses between 2 and 10 panels to minimize lost area or padding. Override it with `--slides`. A 4320 × 1440 design fits four 1080 × 1440 slides exactly.

## Keep a subject in one panel

Measure an important area on the original **after** orientation correction. Supply the left, top, right and bottom edges in pixels, measured from the top left. The right and bottom edges are exclusive. Repeat the option for additional regions. Margin uses output pixels.

```sh
python3 scripts/split.py spread.png --slides 3 --ratio 4:5 --fit cover --protect 1030,200,1190,520 --margin 24 --out checked
```

The helper shifts the complete strip as little as possible so each marked area fits inside one slide. It does not detect faces or words. On a perfectly fitted canvas there may be no room to move. If no layout works, try another count, ratio or fit, or reposition the subject in the source design. Do not silently discard a protection request.

## Review

Open swipe.html beside its slides folder. Drag through the actual PNGs. Check each seam at the halfway position with the center guide on, then turn it off to inspect the join. Review the first and final edges too. The local simulation cannot reproduce Instagram's compression or every viewer layout.

Read manifest.json for the source dimensions, scaled size, offset, matte, protected boxes and export order. Negative offsets indicate cropping. The coverage figure measures the image rectangle, including any transparent pixels. Transparency is flattened on the matte. Upscaling cannot recover detail. The PNGs represent the rendered strip, which may differ from the original after resizing and color conversion.

Deliver slides.zip or the ordered PNG files in slides/. Keep the review page and manifest out of the upload selection. Report count, ratio, retained area, any enlargement and the layout assumptions. Avoid separately resizing or cropping individual slides after export.
