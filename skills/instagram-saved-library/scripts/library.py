"""Build a local, searchable index from an Instagram Saved export."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import stat
from zipfile import BadZipFile, ZipFile

MAX_FILE = 32 * 1024 * 1024
MAX_ALL = 96 * 1024 * 1024
NAME = re.compile(r'saved_(posts|collections)(?:_[0-9]+)?\.json')
URL = re.compile(r'https://(?:(?:www|m)\.)?instagram\.com/(?:[a-zA-Z0-9._]{1,30}/)?'
                 r'(p|reel|reels|tv)/([a-zA-Z0-9_-]{1,40})/?(?:[?#][^\s]*)?')
CAPTION = {'caption','légende','descripción','legenda','bildunterschrift','说明文字','配文','キャプション'}
OWNER = {'owner','propriétaire','propietario','proprietário','inhaber','所有者','オーナー'}
HANDLE = {'username','nom d’utilisateur',"nom d'utilisateur",'nombre de usuario','nome de usuário',
          'benutzername','用户名','ユーザーネーム'}
NAMES = {'name','nom','nombre','nome','名称','名前'}
HASHTAGS = {'hashtags','hashtag','标签','话题标签','ハッシュタグ'}


def manifests(paths):
    size = 0
    found = 0
    for path in paths:
        if path.suffix.lower() == '.zip':
            with ZipFile(path) as z:
                for info in z.infolist():
                    parts = info.filename.split('/')
                    name = NAME.fullmatch(parts[-1])
                    parent = parts[:-1]
                    if not name or info.orig_filename != info.filename:
                        continue
                    if any(x in ('', '.', '..', '__MACOSX', 'messages') or '\\' in x for x in parent):
                        continue
                    if parent and parent not in (['saved'], ['your_instagram_activity','saved']):
                        if parent[1:] not in (['saved'], ['your_instagram_activity','saved']):
                            continue
                    if info.flag_bits & 1 or stat.S_ISLNK(info.external_attr >> 16):
                        raise ValueError('Use unencrypted, regular Saved manifests.')
                    size += info.file_size
                    if info.file_size > MAX_FILE or size > MAX_ALL:
                        raise ValueError('Saved manifests exceed the size limit.')
                    found += 1
                    yield name[1], json.loads(z.read(info).decode('utf-8-sig'))
        else:
            name = NAME.fullmatch(path.name)
            if not name or not path.is_file():
                raise ValueError('Supply a Saved JSON file with its original name or an export ZIP.')
            length = path.stat().st_size
            size += length
            if length > MAX_FILE or size > MAX_ALL:
                raise ValueError('Saved manifests exceed the size limit.')
            found += 1
            yield name[1], json.loads(path.read_text(encoding='utf-8-sig'))
    if not found:
        raise ValueError('No saved_posts or saved_collections JSON files found.')


def text(value):
    return value.strip() if isinstance(value, str) else ''


def objects(rows):
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def words(rows, names):
    return [text(r.get('value')) for r in rows if text(r.get('label')).casefold() in names
            and text(r.get('value')) and not r.get('href')]


def when(n):
    if type(n) is int and 0 < n < 253402300800:
        return datetime.fromtimestamp(n, timezone.utc).isoformat().replace('+00:00', 'Z')
    return None


def extract(data, kind, issues):
    if kind == 'posts' and isinstance(data, dict) and 'saved_saved_media' in data:
        data = data['saved_saved_media']
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise ValueError('Unrecognized Saved JSON structure.')
    for item in data:
        if not isinstance(item, dict):
            issues['invalid entries'] += 1
            continue
        rows = objects(item.get('label_values'))
        if kind == 'collections':
            names = words(rows, NAMES)
            folder = names[0] if len(set(names)) == 1 else ''
            if not folder:
                issues['unrecognized collection names'] += 1
            entries = [objects(r.get('dict')) for row in rows for r in objects(row.get('dict'))]
            if not entries:
                issues['empty or unsupported collections'] += 1
            for fields in entries:
                yield fields, '', None, folder
        elif rows:
            yield rows, '', when(item.get('timestamp')), None
        elif isinstance(item.get('string_map_data'), dict):
            fields = [r for r in item['string_map_data'].values() if isinstance(r, dict)]
            yield fields, text(item.get('title')), None, None
        else:
            issues['unrecognized post rows'] += 1


def index(paths):
    issues = Counter()
    records = {}
    for kind, data in manifests(paths):
        for rows, creator, stamp, folder in extract(data, kind, issues):
            links = []
            for row in rows:
                match = URL.fullmatch(text(row.get('href')))
                if match:
                    links.append((match[1].removesuffix('s'), match[2], row))
            if len({link[1] for link in links}) != 1:
                issues['ambiguous links' if links else 'missing or unsupported links'] += 1
                continue
            route, code, source = links[0]
            if code in records:
                issues['merged references'] += 1
            rec = records.setdefault(code, {field:set() for field in
                                     ('routes','creators','captions','tags','saved','collections','extra')})
            rec['routes'].update(link[0] for link in links)
            if folder:
                rec['collections'].add(folder)
            if folder is None:
                saved = stamp or when(source.get('timestamp'))
                if saved:
                    rec['saved'].add(saved)
            if creator:
                rec['creators'].add(creator)
            rec['captions'].update(words(rows, CAPTION))
            for row in rows:
                category = text(row.get('title')).casefold()
                if category in OWNER or category in HASHTAGS:
                    for sub in objects(row.get('dict')):
                        values = objects(sub.get('dict'))
                        if category in OWNER:
                            rec['creators'].update(words(values, HANDLE) or words(values, NAMES))
                        else:
                            rec['tags'].update(words(values,NAMES))
                elif (not row.get('href') and text(row.get('label')).casefold() not in CAPTION
                      and text(row.get('value')) and not text(row['value']).startswith(('http:', 'https:'))):
                    rec['extra'].add(text(row['value']))
            if not creator and re.fullmatch(r'[\w.]{1,30}', text(source.get('value')), re.ASCII):
                rec['creators'].add(text(source['value']))
    if not records:
        raise ValueError('No supported Instagram post links. Check the export format and date range.')
    out = []
    for code, fields in sorted(records.items()):
        row = {k:sorted(v) for k,v in fields.items()}
        row['code'] = code
        route = 'reel' if 'reel' in fields['routes'] else row['routes'][0]
        row['url'] = f'https://www.instagram.com/{route}/{code}/'
        if len(row['saved']) > 1:
            issues['conflicting save times'] += 1
        if not row['saved']:
            issues['no save time'] += 1
        if not row['collections']:
            issues['no folder observed'] += 1
        repairs = set()
        for key in ('captions','creators','extra','tags','collections'):
            for value in row[key]:
                try:
                    candidate = value.encode('latin1').decode('utf8')
                except UnicodeError:
                    continue
                if candidate != value:
                    repairs.add(candidate)
        row['possible_repairs'] = sorted(repairs)
        out.append(row)
    return dict(items=out,counts=dict(issues))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='+', type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    try:
        result = index(args.files)
        raw = json.dumps(result, ensure_ascii=True, separators=(',',':'))
        template = Path(__file__).resolve().parents[1]/'assets/library.html'
        page = template.read_text(encoding='utf-8').replace('@@DATA@@', raw.replace('<','\\u003c'))
        args.out.mkdir(mode=0o700)
        (args.out/'index.json').write_text(raw+'\n', encoding='utf-8')
        (args.out/'index.html').write_text(page, encoding='utf-8')
        print(f"{len(result['items'])} unique links. See index.html for coverage and review.")
    except (BadZipFile,ValueError,OSError,NotImplementedError,RecursionError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
