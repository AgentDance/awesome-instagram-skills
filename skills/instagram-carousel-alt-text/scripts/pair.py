"""Keep human-reviewed descriptions paired with final Instagram carousel stills."""
import argparse
from base64 import b64encode
from collections import Counter
from hashlib import sha256
from html import escape
from io import BytesIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unicodedata

from PIL import Image, ImageOps


def scan(paths):
    if len(paths) < 2:
        raise ValueError('Choose at least two stills in posting order.')
    slides = {}
    for i, path in enumerate(paths, 1):
        data = path.read_bytes()
        key = sha256(data).hexdigest()
        if key in slides:
            raise ValueError(f'Slide {i} repeats identical bytes. Review the selection.')
        with Image.open(BytesIO(data), formats=['PNG', 'JPEG', 'WEBP']) as src:
            if getattr(src, 'is_animated', False):
                raise ValueError(f'Slide {i} must be a still image.')
            src.thumbnail((540, 540))
            thumb = ImageOps.exif_transpose(src).convert('RGBA')
            clean = Image.new('RGB', thumb.size, 'white')
            clean.paste(thumb, mask=thumb.getchannel('A'))
            out = BytesIO()
            clean.save(out, 'JPEG', quality=86)
        slides[key] = dict(file=path.name, image=b64encode(out.getvalue()).decode('ascii'))
    return slides


def normalize(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def read_copy(path, slides):
    rows = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(rows, list):
        raise ValueError('Use the generated list of descriptions.')
    descriptions = {}
    for row in rows:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str)
                                               for k in ('sha256', 'alt', 'detail')):
            raise ValueError('Each entry needs text fields sha256, alt and detail.')
        key = row['sha256']
        if key in descriptions:
            raise ValueError('Duplicate image key in the descriptions.')
        descriptions[key] = (row['alt'].strip(), row['detail'].strip())
    if set(descriptions) != set(slides):
        changed = [str(i) for i, key in enumerate(slides, 1) if key not in descriptions]
        reason = 'New or changed slides: ' + ', '.join(changed) + '.' if changed else 'A slide is missing.'
        raise ValueError(reason + ' Rebuild the draft and review the new selection.')
    return [descriptions[key] for key in slides]


def review(texts):
    counts = Counter(normalize(alt) for alt, _ in texts)
    issues = []
    for i, (alt, detail) in enumerate(texts, 1):
        value = normalize(alt)
        flags = []
        if not any(c.isprintable() and not c.isspace() for c in value) or value in {
                'tbd', 'n/a', 'todo', 'placeholder', 'alt text', 'image', 'photo', '待填'}:
            flags.append('Provide a description.')
        elif counts[value] > 1:
            flags.append('Repeated description. Identify the relevant difference.')
        if re.search(r'(?i)^(?:slide|card|page)\s*#?\s*[0-9]+\b|^第\s*\d+\s*[张页]', value):
            flags.append('Remove manual slide numbering before reordering.')
        if detail and normalize(detail) == value:
            flags.append('Remove the repeated detail or add new information.')
        issues.append(flags)
    return issues


def transcript(texts, label):
    return '\n\n'.join(f'{label} {i}\n{alt}' + (f'\n{detail}' if detail else '')
                       for i, (alt, detail) in enumerate(texts, 1)) + '\n'


def render(slides, texts, issues, lang):
    ready = not any(issues)
    status = 'Ready for review' if ready else 'Draft · check flagged slides'
    cards = []
    for i, (slide, (alt, detail), flags) in enumerate(zip(slides.values(), texts, issues), 1):
        note = ' '.join(flags)
        text = f'<p lang="{lang}" dir="auto">{escape(alt)}</p>' if alt else ''
        more = f'<h3>Extended description</h3><p lang="{lang}" dir="auto">{escape(detail)}</p>' if detail else ''
        warning = f'<p class="warning">{escape(note)}</p>' if note else ''
        cards.append(f"""<article><img alt="" src="data:image/jpeg;base64,{slide['image']}">
<div><h2>Slide {i} of {len(slides)}</h2>{warning}<h3>Alt text</h3>{text}{more}</div></article>""")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>Carousel descriptions · {status}</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f2f1eb;color:#212538;font:17px/1.5 system-ui}}
main{{max-width:900px;padding:24px;margin:auto}}header{{margin:16px 0 30px}}
h1{{font:normal clamp(32px,6vw,50px)/1.12 Georgia,serif;letter-spacing:-.04em;margin:.35em 0}}
small,h3{{color:#504995;font-weight:700}}small{{letter-spacing:.09em}}
article{{background:white;border-radius:18px;padding:22px;display:grid;grid-template-columns:32% 1fr;
gap:24px;margin:16px 0;break-inside:avoid;overflow-wrap:anywhere}}
img{{width:100%;border-radius:8px;align-self:start}}h2{{margin:0;font-size:20px}}
h3{{margin:14px 0 2px;font-size:14px}}p{{white-space:pre-wrap;margin:0;user-select:all}}
.warning{{color:#893311;background:#fff2dd;padding:10px;margin:8px 0}}
@media(max-width:580px){{main{{padding:16px}}article{{grid-template-columns:1fr;gap:14px}}img{{width:65%}}}}
</style><main><header><small>INSTAGRAM / CAROUSEL</small><h1>Image descriptions</h1>
{status} · {len(slides)} slides</header>{''.join(cards)}</main></html>"""


def build(paths, out, copy=None, lang='en', label='Slide'):
    if out.exists() or out.is_symlink():
        raise FileExistsError('Choose a new folder.')
    if not re.fullmatch(r'[a-zA-Z]{2,8}(?:-[a-zA-Z0-9]{1,8})*', lang):
        raise ValueError('Specify a language tag such as en or zh-Hans.')
    if not label.strip() or not label.isprintable():
        raise ValueError('Choose a plain text slide label.')
    slides = scan(paths)
    texts = read_copy(copy, slides) if copy else [('', '')] * len(slides)
    issues = review(texts)
    rows = [dict(file=slides[key]['file'], sha256=key, alt=alt, detail=detail)
            for key, (alt, detail) in zip(slides, texts)]
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        folder = Path(tmp)/'bundle'
        folder.mkdir(mode=0o700)
        (folder/'descriptions.json').write_text(
            json.dumps(rows, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
        (folder/'review.html').write_text(render(slides, texts, issues, lang), encoding='utf-8')
        if not any(issues):
            (folder/'transcript.txt').write_text(transcript(texts, label.strip()), encoding='utf-8')
            for i, (alt, _) in enumerate(texts, 1):
                (folder/f'{i:02d}-alt.txt').write_text(alt, encoding='utf-8')
        if out.exists() or out.is_symlink():
            raise FileExistsError('Choose a new folder.')
        folder.rename(out)
    return {str(i): flags for i, flags in enumerate(issues, 1) if flags}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('files', nargs='+', type=Path)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--copy', type=Path, help='Filled descriptions.json from the draft.')
    p.add_argument('--lang', default='en')
    p.add_argument('--label', default='Slide')
    args = p.parse_args()
    try:
        flags = build(args.files, args.out, args.copy, args.lang, args.label)
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        p.error(str(error))
    print(json.dumps(dict(flagged=flags, exports_created=not flags), ensure_ascii=False))
    if args.copy and flags:
        raise SystemExit(1)
