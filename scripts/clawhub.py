"""Validate registry releases offline, with an optional read-only manifest and file check."""
import argparse
import datetime
import hashlib
import json
import re
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def verify_release(row, manifest_url, file_url):
    with urlopen(manifest_url, timeout=25) as response:
        release = json.load(response)['version']
    with urlopen(file_url, timeout=25) as response:
        raw = response.read()
    scan = release.get('security') or {}
    recorded = row['registry_scan']
    if scan.get('status') != recorded['status'] or scan.get('hasWarnings') != recorded['warnings']:
        raise ValueError('Review changed scan: ' + row['slug'])
    checksum = hashlib.sha256(raw).hexdigest()
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    listed = [f['sha256'] for f in release['files'] if f['path'] == 'SKILL.md']
    if (release['version'] != row['version'] or release['license'] != row['license']
            or listed != [checksum] or checksum != row['sha256'] or blob != row['blob_sha']):
        raise ValueError('Review release again: ' + row['slug'])


def render(rows, github, live=False):
    blobs = {r['evidence']['blob_sha'] for r in github}
    slugs = set()
    parts = [
        '# Instagram skills on ClawHub',
        'These releases have their own version history. They are listed separately from the [GitHub directory](../README.md). Use the pinned instructions to review a release before opening the publisher’s current page.',
        'The checksum covers the exact bytes of `SKILL.md` only. The license comes from the release manifest. The registry version takes precedence here when a file declares an older version. Review did not include installation, service charges or live account actions.',
    ]
    held = []
    parts.append('Registry scans are snapshots. A clean status can still carry warnings. Check the manifest before use. [Flagged releases](#flagged-releases) are kept separately for reference.')
    if not rows:
        raise ValueError('No ClawHub releases')
    for row in rows:
        slug, owner, version = row['slug'], row['owner'], row['version']
        datetime.date.fromisoformat(row['reviewed_at'])
        if (not all(re.fullmatch('[a-z0-9-]+', x) for x in (slug, owner))
                or not re.fullmatch(r'\d+\.\d+\.\d+', version)
                or not re.fullmatch('[0-9a-f]{64}', row['sha256'])
                or not re.fullmatch('[0-9a-f]{40}', row['blob_sha'])
                or row['runtime_status'] != 'not_tested' or row['distribution'] != 'link_only'
                or not all(row[k] for k in ('name', 'summary', 'requirements', 'license'))
                or slug in slugs or row['blob_sha'] in blobs):
            raise ValueError('Duplicate or incomplete registry entry: ' + slug)
        slugs.add(slug)
        blobs.add(row['blob_sha'])
        base = 'https://clawhub.ai/api/v1/skills/' + slug
        manifest = f'{base}/versions/{version}'
        source = f'{base}/file?path=SKILL.md&version={version}'
        if live:
            verify_release(row, manifest, source)
        scan = row['registry_scan']
        datetime.date.fromisoformat(scan['checked'])
        if type(scan['warnings']) is not bool or scan['status'] not in ('clean', 'suspicious'):
            raise ValueError('Check scan metadata: ' + slug)
        if scan['status'] != 'clean':
            if not row.get('caution'):
                raise ValueError('Add a caution for ' + slug)
            held.extend(['### ' + row['name'],
                         f"**The registry marked v{version} as suspicious. Checked {scan['checked']}.** {row['caution']}",
                         f"[Release manifest and scan]({manifest}) · SHA-256 `{row['sha256']}`"])
            continue
        status = 'clean with warnings' if scan['warnings'] else 'clean'
        parts.extend([
            '## ' + row['name'],
            f"Scan status checked {scan['checked']} · {status}.",
            row['summary'] + ' ' + row['requirements'],
            f"[SKILL.md v{version}]({source}) · [Release manifest and {row['license']} license]({manifest}) · [@{owner} on ClawHub](https://clawhub.ai/{owner}/skills/{slug})",
            f"Reviewed {row['reviewed_at']} · SHA-256 `{row['sha256']}`",
        ])
    parts.extend(['## Flagged releases',
                  'These versions are excluded from the active list pending review. A scanner flag alone does not establish malicious intent.', *held])
    parts.extend([
        '## Publisher guides',
        'These guides explain setup for skills already listed in the GitHub directory. The guides can change independently of the reviewed revisions.',
        '- [Orshot carousel design](https://orshot.com/agents/skills/carousel) and [scheduling](https://orshot.com/agents/skills/social-media-scheduler)\n'
        '- [PostOnce Instagram MCP](https://postonce.to/mcp/instagram)\n'
        '- [Upload-Post for Claude Code](https://www.upload-post.com/skills/claude-code/)',
    ])
    return '\n\n'.join(parts) + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    rows = json.loads((ROOT / 'data/clawhub.json').read_text())
    github = json.loads((ROOT / 'data/directory.json').read_text())['records']
    output = render(rows, github, args.live)
    page = ROOT / 'examples/clawhub.md'
    if args.write:
        page.write_text(output)
    elif page.read_text() != output:
        raise SystemExit('ClawHub page differs from reviewed releases')
    print('Validated', len(rows), 'ClawHub releases', 'against upstream' if args.live else 'offline')
