"""Create a local contact sheet and a geometric crop report."""
import argparse
import json
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps


def rect(size, ratio, anchor):
    w, h = size
    if not re.fullmatch(r'[1-9][0-9]{0,3}:[1-9][0-9]{0,3}', ratio):
        raise ValueError('Use a positive integer ratio such as 3:4.')
    a, b = map(int, ratio.split(':'))
    width, height = min(w, round(h * a / b)), min(h, round(w * b / a))
    if min(width, height) < 1:
        raise ValueError('Ratio too narrow for this file.')
    x, y = round((w - width) * anchor[0]), round((h - height) * anchor[1])
    return x, y, x + width, y + height


def placement(crop, box):
    x, y, r, b = box
    l, t, right, bottom = crop
    if r - x > right - l or b - y > bottom - t:
        return {'status': 'resize'}
    dx, dy = max(l - x, min(0, right - r)), max(t - y, min(0, bottom - b))
    return {'status': 'move' if dx or dy else 'fits', 'shift_xy': [dx, dy]}


def build(source, out, ratios, anchor, box):
    if len(anchor) != 2 or not all(0 <= n <= 1 for n in anchor):
        raise ValueError('Anchor needs two fractions in the range 0 to 1.')
    if not 1 <= len(ratios) <= 8 or len(set(ratios)) != len(ratios):
        raise ValueError('Choose one to eight distinct ratios.')
    with Image.open(source) as raw:
        if getattr(raw, 'is_animated', False):
            raise ValueError('Choose a still frame first.')
        im = ImageOps.exif_transpose(raw).convert('RGBA')
    w, h = im.size
    if box is not None and not (len(box) == 4 and 0 <= box[0] < box[2] <= w and 0 <= box[1] < box[3] <= h):
        raise ValueError(f'Box must fit the oriented {w} x {h} image.')
    crops = {r: rect(im.size, r, anchor) for r in ratios}
    left, top, right, bottom = zip(*crops.values())
    common = max(left), max(top), min(right), min(bottom)
    report = dict(size=im.size, anchor=anchor, box=box, common=common, crops={})
    if box:
        report['common_result'] = placement(common, box)
    cols = min(len(ratios), 4)
    sheet = Image.new('RGB', (cols * 384, math.ceil(len(ratios) / cols) * 648), '#141716')
    pen = ImageDraw.Draw(sheet)
    for idx, (name, crop) in enumerate(crops.items()):
        entry = {'rect': crop}
        report['crops'][name] = entry
        if box:
            entry.update(placement(crop, box))
        tile = im.crop(crop)
        scale = min(348 / tile.width, 554 / tile.height)
        dims = (max(1, round(tile.width * scale)), max(1, round(tile.height * scale)))
        shown = tile.resize(dims, Image.Resampling.LANCZOS)
        x, y = (idx % cols) * 384, (idx // cols) * 648
        sheet.paste(shown, (x + (384 - shown.width)//2, y + 53 + (554 - shown.height)//2), shown)
        pen.text((x+18, y+15), name, fill='white', font_size=24)
        status = entry.get('status', 'preview')
        color = {'move':'#ffb680', 'resize':'#ffb680', 'fits':'#98edb2'}.get(status, 'white')
        pen.text((x+18, y+615), status.upper(), fill=color, font_size=16)
    out.mkdir(parents=True, exist_ok=False)
    sheet.save(out/'preview.png')
    (out/'report.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--ratios', nargs='+', default=['9:16','3:4','4:5','1:1'])
    p.add_argument('--anchor', default='0.5,0.5')
    p.add_argument('--box')
    args = p.parse_args()
    try:
        anchor = tuple(map(float, args.anchor.split(',')))
        box = tuple(map(int, args.box.split(','))) if args.box is not None else None
        result = build(args.source, args.out, args.ratios, anchor, box)
        print(json.dumps(result))
    except (ValueError, OSError) as exc:
        p.error(str(exc))
