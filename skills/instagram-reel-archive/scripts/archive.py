"""Index Reel manifests in local Instagram export ZIPs, then optionally copy selected files."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import datetime, timezone
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

MANIFEST = re.compile(r'(?:(?:your_instagram_activity/)?(?:media|content)/)?reels(?:_[0-9]+)?\.json')
VIDEO = re.compile(r'media/(?:reels|posts|videos)/.+\.(?i:mp4|mov|m4v)')
MAX_INDEX = 32 * 1024**2
MAX_CLIP = 2 * 1024**3


def safe(name):
    return (isinstance(name, str) and all(p not in ('', '.', '..') for p in name.split('/'))
            and not re.search(r'[\x00-\x1f\x7f\\:]', name))


def relative(name, pattern):
    if not safe(name):
        return None
    if pattern.fullmatch(name):
        return name
    # Some exports have a single enclosing directory.
    prefix, _, rest = name.partition('/')
    if '/' in rest and prefix not in ('messages', 'media', 'content', '__MACOSX') and pattern.fullmatch(rest):
        return rest
    return None


def repairs(text):
    try:
        fixed = text.encode('latin1').decode('utf-8')
    except UnicodeError:
        return None
    return fixed if fixed != text else None


def timestamp(value):
    if type(value) is int and 0 < value < 253402300800:
        try:
            return datetime.fromtimestamp(value, timezone.utc).isoformat().replace('+00:00', 'Z')
        except (OverflowError, ValueError, OSError):
            pass
    return None


def parse(data, issues):
    entries = data.get('ig_reels_media') if isinstance(data, dict) else data
    if not isinstance(entries, list):
        raise ValueError('Unsupported Reel manifest. Expected ig_reels_media or a list.')
    for entry in entries:
        if not isinstance(entry, dict):
            issues['invalid entries'] += 1
            continue
        parts = entry.get('media', [entry])
        if not isinstance(parts, list) or not parts:
            issues['empty or unsupported media lists'] += 1
            continue
        for item in parts:
            if not isinstance(item, dict):
                issues['invalid media items'] += 1
                continue
            uri = item.get('uri')
            if not safe(uri) or not VIDEO.fullmatch(uri):
                issues['unrecognized or unsafe media paths'] += 1
                continue
            caption = item.get('title') or entry.get('title') or ''
            if not isinstance(caption, str):
                caption = ''
                issues['non-text titles'] += 1
            stamp = timestamp(item.get('creation_timestamp')) or timestamp(entry.get('creation_timestamp'))
            yield uri, stamp, caption


def scan(archives):
    files, records, issues = defaultdict(list), defaultdict(set), Counter()
    manifests = 0
    for archive in archives:
        for member in archive.infolist():
            name = member.filename
            if member.is_dir() or member.orig_filename != name or stat.S_ISLNK(member.external_attr >> 16):
                continue
            if relative(name, MANIFEST):
                manifests += 1
                if member.file_size > MAX_INDEX:
                    raise ValueError('A Reel manifest exceeds the 32 MiB review limit.')
                source = json.loads(archive.read(member).decode('utf-8-sig'))
                for uri, stamp, caption in parse(source, issues):
                    key = (stamp, caption)
                    if key in records[uri]:
                        issues['repeated metadata entries'] += 1
                    records[uri].add(key)
            else:
                path = relative(name, VIDEO)
                if path:
                    files[path].append((archive, member))
    if not manifests:
        raise ValueError('No supported reels.json found. Include the JSON part of the export.')
    rows, refs, ids = [], {}, set()
    for uri, versions in records.items():
        rid = 'R'+sha256(uri.encode()).hexdigest()[:14]
        if rid in ids:
            raise ValueError('Reel identifier collision.')
        ids.add(rid)
        sources = files.get(uri, [])
        if len(versions) > 1:
            state = 'metadata conflict'
        elif not sources:
            state = 'missing'
        elif len(sources) > 1:
            state = 'multiple files'
        elif not 0 < sources[0][1].file_size <= MAX_CLIP or sources[0][1].flag_bits & 1:
            state = 'check file'
        else:
            state = 'matched'
            refs[rid] = sources[0]
        for stamp, caption in sorted(versions, key=lambda x:(x[0] or '', x[1])):
            rows.append(dict(id=rid, path=uri, created_utc=stamp, caption=caption,
                             possible_repair=repairs(caption), status=state))
    rows.sort(key=lambda row: (row['created_utc'] or '', row['id']), reverse=True)
    return dict(manifests=manifests, unique_paths=len(records), matched=len(refs),
                issues=dict(issues), records=rows), refs


def copy_clips(ids, refs, dest):
    if len(ids) != len(set(ids)) or any(r not in refs for r in ids):
        raise ValueError('Select distinct matched IDs from this export only.')
    copied = {}
    for rid in ids:
        archive, item = refs[rid]
        name = rid + Path(item.filename).suffix.lower()
        digest = sha256()
        count = 0
        with archive.open(item) as src, (dest/name).open('xb') as target:
            while block := src.read(1024**2):
                count += len(block)
                if count > MAX_CLIP:
                    raise ValueError('Selected media too large.')
                target.write(block)
                digest.update(block)
        if count != item.file_size:
            raise ValueError('Incomplete media copy.')
        copied[rid] = dict(file=name, sha256=digest.hexdigest(), bytes=count)
    return copied


FILTER = """
const q = document.querySelector('input'), state = document.querySelector('select');
const count = document.querySelector('output');
const rows = [...document.querySelectorAll('article')];
function filter() {
  let n = 0;
  const phrase = q.value.normalize('NFKC').trim().toLowerCase();
  for (const item of rows) {
    item.hidden = (state.value && item.dataset.state !== state.value)
      || !item.textContent.normalize('NFKC').toLowerCase().includes(phrase);
    if (!item.hidden) n++;
  }
  count.value = n + ' of ' + rows.length + ' records';
}
q.addEventListener('input',filter);
state.addEventListener('change',filter);
filter();
"""


def render(report):
    from base64 import b64encode
    policy = b64encode(sha256(FILTER.encode()).digest()).decode()
    cards = []
    for r in report['records']:
        stamp = r['created_utc'] or 'Unknown date'
        text = escape(r['caption']) or '<em>No caption in this entry</em>'
        repair = ''
        if r['possible_repair']:
            repair = ('<details><summary>Possible text encoding repair</summary><p dir="auto">'
                      + escape(r['possible_repair']) + '</p></details>')
        copied = ' · Copied' if r['id'] in report['copied'] else ''
        cards.append(f"""<article data-state="{r['status']}"><header>
<time>{stamp}</time><strong>{r['status']}{copied}</strong></header>
<p dir="auto">{text}</p>{repair}<code>{r['id']}</code><div>{escape(r['path'])}</div></article>""")
    options = ''.join(f'<option>{s}</option>' for s in sorted({r['status'] for r in report['records']}))
    issues = ' · '.join(f'{n} {s}' for s,n in sorted(report['issues'].items()))
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{policy}'">
<title>Reel archive · Local index</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f2f4f8;font:16px/1.45 system-ui;color:#1f2b43}}
main{{max-width:870px;margin:auto;padding:clamp(16px,5vw,42px)}}small{{font-weight:700;letter-spacing:.11em;color:#5140ad}}
h1{{font:normal clamp(34px,6vw,52px)/1.1 Georgia,serif;margin:10px 0;letter-spacing:-.04em}}
section{{display:flex;gap:10px;flex-wrap:wrap;margin:24px 0 8px}}input,select{{padding:12px;border:1px solid #adbad4;
border-radius:10px;color:inherit;background:white;max-width:100%;font:inherit}}input{{flex:1 1 235px;min-width:0}}
output,div,time{{font-size:14px;color:#52627a}}article{{background:white;padding:20px;border-radius:14px;
margin:12px 0;overflow-wrap:anywhere;break-inside:avoid}}header{{display:flex;flex-wrap:wrap;gap:8px;justify-content:space-between}}
strong{{color:#9c380c;font-size:14px}}article[data-state="matched"] strong{{color:#14664b}}
p{{white-space:pre-wrap}}code{{display:inline-block;user-select:all;color:#47399b;background:#f2f0ff;
padding:5px 8px;border-radius:5px;margin-bottom:7px}}summary{{cursor:pointer}}details{{margin-bottom:12px}}
</style><main><small>REELTRIALS / LOCAL INDEX</small><h1>Reel archive</h1>
{report['matched']} matched · {report['unique_paths']} unique paths · {report['manifests']} manifests
<div>Dates from the export in UTC. Confirm publication dates in Insights.</div>
<div>{issues}</div><section><input type="search" aria-label="Find a Reel" placeholder="Caption, date, file or ID">
<select aria-label="File status"><option value="">All statuses</option>{options}</select></section>
<output aria-live="polite"></output>{''.join(cards)}</main><script>{FILTER}</script></html>"""


def build(paths, out, picks=()):
    if out.exists() or out.is_symlink():
        raise FileExistsError('Choose a new output directory.')
    if not paths or any(not p.is_file() for p in paths) or len(set(p.resolve() for p in paths)) != len(paths):
        raise ValueError('Use a distinct file for each ZIP part.')
    with ExitStack() as stack:
        report, refs = scan([stack.enter_context(ZipFile(p)) for p in paths])
        out.parent.mkdir(exist_ok=True, parents=True)
        with TemporaryDirectory(dir=out.parent) as temp:
            dest = Path(temp)/'archive'
            dest.mkdir(mode=0o700)
            report['copied'] = copy_clips(picks, refs, dest)
            (dest/'index.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
            (dest/'index.html').write_text(render(report), encoding='utf-8')
            if out.exists() or out.is_symlink():
                raise FileExistsError('Choose a new output directory.')
            dest.rename(out)
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('parts', type=Path, nargs='+')
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--pick', action='append', default=[], help='One matched ID. Repeat for more clips.')
    args = p.parse_args()
    try:
        report = build(args.parts, args.out, args.pick)
        print(json.dumps(dict(unique_paths=report['unique_paths'], matched=report['matched'],
                              copied=len(report['copied']), issues=report['issues'])))
    except (OSError, ValueError, RuntimeError, BadZipFile) as error:
        p.error(str(error))
