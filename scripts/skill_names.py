"""Compare Instagram skills by declared name or identify a local SKILL.md without executing it."""
import argparse
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 2 * 1024 * 1024
NAME = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}')


@dataclass(frozen=True)
class Entry:
    key: str
    label: str
    url: str
    digest: str
    task: str
    needs: str


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def declared(raw):
    """Read only simple literal top-level names. Do not interpret YAML tags or instructions."""
    text = raw.decode('utf-8-sig').replace('\r\n', '\n')
    if not text.startswith('---\n'):
        raise ValueError('Missing front matter.')
    end = re.search(r'(?m)^---[ \t]*$', text[4:])
    if not end:
        raise ValueError('Unclosed front matter.')
    header = text[4:4 + end.start()]
    if len(re.findall(r'(?m)^name[ \t]*:', header)) != 1:
        raise ValueError('Expected one top-level name.')
    match = re.search(r'''(?m)^name[ \t]*:[ \t]+(['"]?)([\w-]+)\1(?:[ \t]+#.*)?[ \t]*$''', header)
    if not match or not NAME.fullmatch(match[2]):
        raise ValueError('Use --name for complex YAML or an unsupported name.')
    return match[2]


def catalog():
    for r in json.loads((ROOT/'data/directory.json').read_text(encoding='utf-8'))['records']:
        if r['kind'] == 'agent-skill':
            yield Entry(r['declared_name'], r['name'], r['source_url'], r['evidence']['blob_sha'],
                        r['summary'], r['requirements'])
    for r in json.loads((ROOT/'data/clawhub.json').read_text(encoding='utf-8')):
        if r['registry_scan']['status'] == 'clean':
            url = f"https://clawhub.ai/api/v1/skills/{r['slug']}/file?path=SKILL.md&version={r['version']}"
            note = ' Registry warnings recorded.' if r['registry_scan']['warnings'] else ''
            yield Entry(r['declared_name'], r['name'] + ' (ClawHub)', url, r['blob_sha'],
                        r['summary'], r['requirements'] + note)
    for path in sorted((ROOT/'skills').glob('*/SKILL.md')):
        raw = path.read_bytes()
        key = declared(raw)
        if key != path.parent.name:
            raise ValueError('Check skill folder and declared name for ' + key)
        yield Entry(key, key + ' (local)', '../' + path.relative_to(ROOT).as_posix(), blob(raw),
                    'See the local instructions.', 'Copy the complete folder.')


def group(entries):
    groups = defaultdict(list)
    seen = set()
    for entry in entries:
        if not NAME.fullmatch(entry.key) or entry.digest in seen:
            raise ValueError('Check name or duplicate file for ' + entry.label)
        seen.add(entry.digest)
        groups[entry.key].append(entry)
    return groups


def render(groups):
    shared = sorted((key for key, rows in groups.items() if len(rows) > 1),
                    key=lambda k: (-len(groups[k]), k))
    total = sum(len(groups[key]) for key in shared)
    parts = [
        '# Which Instagram skill did you mean?',
        f'{total} listings share {len(shared)} names. Compare what each version produces and what it needs before choosing one. The links open the reviewed instruction files.',
        ' · '.join(f'[{k} ({len(groups[k])})](#{k})' for k in shared),
        '## Check a local copy',
        'Run one of these from the repository root with Python 3.10+. The lookup reads one local file or the catalog. It does not install a skill, run its instructions or contact a service.',
        '~~~sh\npython3 scripts/skill_names.py --name trial-reels\npython3 scripts/skill_names.py --file /path/to/SKILL.md\n~~~',
        'An exact match covers the bytes of SKILL.md alone. Compare companion files, release and license separately. A changed line ending can prevent a match. If only the name matches, check the source manually.',
        'A package slug, folder and declared name can differ. The groups below use the top-level name in SKILL.md. How an agent resolves a shared name depends on its installer and scope. Check the destination first. Keep alternatives in separate projects if they would write to the same folder. Preserve your edits.',
        'The comparison covers listed GitHub skills, unflagged [registry releases](clawhub.md) and [local skills](../skills). Review permissions before connecting an account or posting.'
    ]
    for key in shared:
        parts.append('## ' + key)
        lines = ['| Source | Choose it to | Requirements and cautions |', '| --- | --- | --- |']
        for entry in sorted(groups[key], key=lambda e: e.label.casefold()):
            cells = [f'[{entry.label}]({entry.url})', entry.task, entry.needs]
            lines.append('| ' + ' | '.join(v.replace('|', r'\|').replace('\n', ' ') for v in cells) + ' |')
        parts.append('\n'.join(lines))
    return '\n\n'.join(parts) + '\n'


def identify(groups, path):
    if not path.is_file():
        raise ValueError('Choose one regular SKILL.md file.')
    with path.open('rb') as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError('Choose a file no larger than 2 MiB.')
    digest = blob(raw)
    for entries in groups.values():
        for entry in entries:
            if entry.digest == digest:
                return entry.key, 'Exact SKILL.md match only · ' + entry.label
    return declared(raw), 'No exact file match. Name matches alone cannot establish the source.'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    option = parser.add_mutually_exclusive_group()
    option.add_argument('--file', type=Path)
    option.add_argument('--name')
    option.add_argument('--write', action='store_true')
    args = parser.parse_args()
    groups = group(catalog())
    if args.file or args.name is not None:
        try:
            if args.file:
                key, status = identify(groups, args.file)
                print(status)
            else:
                key = args.name
                if not NAME.fullmatch(key):
                    raise ValueError('Use the exact declared skill name.')
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        entries = groups.get(key, [])
        print(f'{key} · {len(entries)} catalog matches')
        for e in entries:
            link = e.url.removeprefix('../')
            print(f'\n{e.label}\n{e.task}\n{e.needs}\n{link}')
        if not entries:
            raise SystemExit(1)
        return
    target = ROOT/'examples/shared-names.md'
    doc = render(groups)
    if args.write:
        target.write_text(doc, encoding='utf-8')
    elif doc != target.read_text(encoding='utf-8'):
        raise SystemExit('Refresh examples/shared-names.md with scripts/skill_names.py --write')
    print('Checked', sum(map(len, groups.values())), 'skills across', len(groups), 'declared names')


if __name__ == '__main__':
    main()
