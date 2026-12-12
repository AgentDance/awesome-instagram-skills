"""Compare redacted Instagram video draft settings against the owner's instructions."""
import argparse
from collections import Counter
from html import escape
import json
from pathlib import Path
import re

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
SERVICES = {'postfast': 'PostFast', 'adaptlypost': 'AdaptlyPost',
            'postbridge': 'Post Bridge', 'bulkpublish': 'BulkPublish'}
MODES = {'manual': 'Manual trial', 'auto': 'Performance trial', 'collab': 'Collab invitation',
         'regular': 'Regular Reel'}
ENUM = {'MANUAL': 'manual', 'SS_PERFORMANCE': 'auto'}
RESULTS = ['Conflict', 'Check', 'Aligned']


def unique(pairs):
    out = {}
    for key, val in pairs:
        if key in out:
            raise ValueError('Duplicate JSON field. Resolve the original value.')
        out[key] = val
    return out


def fields(obj, required, optional=()):
    if type(obj) is not dict or not set(required) <= obj.keys() <= set(required) | set(optional):
        raise ValueError('Check required keys and remove unrelated fields using the template.')


def names(seq):
    if type(seq) is not list or any(type(x) is not str or not re.fullmatch(
            r'[a-zA-Z0-9][a-zA-Z0-9_]{0,29}', x) for x in seq):
        raise ValueError('Use a list of short anonymous partner aliases.')
    folded = {x.lower() for x in seq}
    if len(folded) != len(seq):
        raise ValueError('Check repeated aliases before reviewing.')
    return folded


def inspect(item):
    fields(item, ['id', 'service', 'goal', 'partners', 'options'])
    key, service, goal, opts = (item[k] for k in ('id', 'service', 'goal', 'options'))
    if type(key) is not str or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,29}', key):
        raise ValueError('Use a short anonymous draft ID.')
    if type(service) is not str or service not in SERVICES or type(goal) is not str or goal not in MODES:
        raise ValueError('Check service and goal.')
    expected = names(item['partners'])
    if bool(expected) != (goal == 'collab'):
        raise ValueError('Specify partners only for a Collab goal and include at least one.')
    conflicts, checks = [], []
    enum = ENUM
    people = 'collaborators'
    toggle = None
    if service == 'postfast':
        fields(opts, ['controls'])
        config = opts['controls']
        strategy, people = 'instagramTrialReelStrategy', 'instagramCollaborators'
        fields(config, [], ['instagramPublishType', strategy, people])
        if config.get('instagramPublishType') != 'REEL':
            conflicts.append('Set instagramPublishType to REEL for this Reel brief.')
    elif service == 'adaptlypost':
        fields(opts, ['contentType', 'instagramConfigs'])
        if type(opts['instagramConfigs']) is not list or len(opts['instagramConfigs']) != 1:
            raise ValueError('Extract exactly one Instagram config per draft.')
        config = opts['instagramConfigs'][0]
        strategy = 'trialGraduation'
        fields(config, [], ['postType', strategy, people])
        if opts['contentType'] != 'VIDEO' or config.get('postType', 'FEED') not in ('FEED', 'REEL'):
            conflicts.append('Review contentType and postType. This check expects an Instagram video Reel.')
        elif config.get('postType') != 'REEL':
            checks.append('Confirm that the video will publish as a Reel with this post type.')
    elif service == 'postbridge':
        fields(opts, ['platform_configurations'])
        fields(opts['platform_configurations'], ['instagram'])
        config = opts['platform_configurations']['instagram']
        strategy, toggle = 'trial_graduation', 'is_trial_reel'
        fields(config, [], ['placement', strategy, toggle, people])
        if 'placement' in config:
            conflicts.append('Review placement. Omit the Story override for a video Reel.')
    else:
        fields(opts, ['platformSpecific'], ['postTypeOverrides'])
        fields(opts.get('postTypeOverrides', {}), [], ['instagram'])
        fields(opts['platformSpecific'], ['instagram'])
        config = opts['platformSpecific']['instagram']
        strategy, toggle = 'graduationStrategy', 'trialReel'
        enum = {'manual': 'manual', 'auto': 'auto'}
        fields(config, [], [strategy, toggle, people])
        if opts.get('postTypeOverrides', {}).get('instagram') not in ('reel', 'feed_video'):
            conflicts.append('Check postTypeOverrides.instagram. Choose reel or feed_video for video.')
    partners = config.get(people, [])
    if service == 'bulkpublish' and type(partners) is str:
        partners = [a.strip() for a in partners.split(',')]
    actual = names(partners)
    if service in ('adaptlypost', 'postbridge') and len(actual) > 3:
        conflicts.append('This provider documents a maximum of three collaborators.')
    if toggle and type(config.get(toggle, False)) is not bool:
        raise ValueError('Use a JSON boolean for the trial switch.')
    trial = config.get(toggle, False) if toggle else strategy in config
    if strategy in config and (type(config[strategy]) is not str or config[strategy] not in enum):
        raise ValueError('Check the exact strategy spelling for this service.')
    if trial and actual:
        if service in ('postfast', 'adaptlypost'):
            conflicts.append('This provider excludes collaborator invitations on Trial Reels. Choose one route.')
        else:
            checks.append('Confirm combination support with the provider. Separate the two intents before publishing.')
    if strategy in config and not trial:
        conflicts.append(f'{strategy} appears without an enabled {toggle} switch.')
    if trial:
        mode = enum[config[strategy]] if strategy in config else 'manual'
        if strategy not in config:
            checks.append('Manual is the documented default. Set the graduation strategy explicitly for review.')
    else:
        mode = 'collab' if actual else 'regular'
    if mode != goal:
        conflicts.append(f'The settings suggest {MODES[mode]}. Confirm the requested publishing mode.')
    if expected - actual:
        conflicts.append(f'Planned invitations missing · {len(expected - actual)}')
    if actual - expected:
        conflicts.append(f'Unexpected recipients · {len(actual - expected)}')
    if expected != actual:
        conflicts.append('Review the list for unplanned changes before sending.')
    status = 'Conflict' if conflicts else 'Check' if checks else 'Aligned'
    if actual:
        checks.append('After publication, check each acceptance and the joint byline on the same permalink. A tag alone is insufficient.')
    if not conflicts and not checks:
        checks.append('Review media, account eligibility, timing and owner approval separately.')
    return dict(id=key, service=SERVICES[service], goal=MODES[goal], status=status,
                mode=MODES[mode], invited=len(actual), notes=conflicts + checks)


def review(raw):
    data = json.loads(raw, object_pairs_hook=unique)
    if type(data) is not list or not data:
        raise ValueError('Provide a nonempty list of draft settings.')
    seen, rows = set(), []
    for n, item in enumerate(data, 1):
        try:
            row = inspect(item)
            if row['id'].lower() in seen:
                raise ValueError('Duplicate draft ID.')
        except ValueError as e:
            raise ValueError(f'Draft {n}. {e}') from e
        seen.add(row['id'].lower())
        rows.append(row)
    return sorted(rows, key=lambda r: RESULTS.index(r['status']))


def render(rows):
    counts = Counter(row['status'] for row in rows)
    cards = []
    for row in rows:
        notes = ''.join(f'<li>{escape(v)}</li>' for v in row['notes'])
        cards.append(f"""<article class="{row['status']}"><b>{row['status']}</b>
        <h2>{escape(row['id'])} · {row['service']}</h2>
        <p>Requested <strong>{row['goal']}</strong></p><p>Draft <strong>{row['mode']}</strong></p>
        <p>Listed collaborators <strong>{row['invited']}</strong></p><ul>{notes}</ul></article>""")
    values = {status: str(counts[status]) for status in RESULTS}
    values['cards'] = ''.join(cards)
    return re.sub(r'@@(\w+)@@', lambda m: values[m[1]], (ASSETS / 'report.html').read_text(encoding='utf-8'))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('file', type=Path)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    try:
        rows = review(args.file.read_text(encoding='utf-8-sig'))
        html = render(rows)
        args.out.mkdir(mode=0o700)
        (args.out / 'review.html').write_text(html, encoding='utf-8')
        (args.out / 'review.json').write_text(json.dumps(rows, indent=2) + '\n', encoding='utf-8')
        print('Review the local files. No posts or invitations were sent.')
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        p.error('Check the encoding, syntax and depth of the redacted JSON.')
    except (ValueError, OSError) as e:
        p.error(str(e))


if __name__ == '__main__':
    main()
