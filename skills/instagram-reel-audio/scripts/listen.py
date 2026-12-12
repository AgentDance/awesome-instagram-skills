"""Check a local Reel soundtrack for channel imbalance and loss on mono playback."""
import argparse
from array import array
import json
import math
from operator import mul
from pathlib import Path
import subprocess
import sys
import wave

RATE = 48000
WINDOW = RATE // 4
LIMIT = 300
LABEL = {'left': 'Left dominant', 'right': 'Right dominant',
         'loss': 'Mono loss', 'quiet': 'Very quiet', 'clear': 'No flag'}


def decode(path):
    path = path.resolve(strict=True)
    fmt = {'.wav': 'wav', '.mp4': 'mov', '.mov': 'mov', '.m4a': 'mov'}.get(path.suffix.lower())
    if not fmt or not path.is_file():
        raise ValueError('Choose a local MP4, MOV, M4A or WAV file.')
    common = ['-v', 'error', '-protocol_whitelist', 'file', '-f', fmt]
    probe = subprocess.run(['ffprobe', *common, '-select_streams', 'a', '-show_entries',
                            'stream=channels', '-of', 'json', str(path)],
                           capture_output=True, check=True, timeout=20)
    tracks = json.loads(probe.stdout)['streams']
    if len(tracks) != 1 or tracks[0].get('channels') not in (1, 2):
        raise ValueError('Export exactly one mono or stereo audio track first.')
    channels = tracks[0]['channels']
    audio = subprocess.run(['ffmpeg', '-nostdin', '-xerror', *common, '-i', str(path),
                            '-map', '0:a:0', '-vn', '-ac', str(channels), '-ar', str(RATE),
                            '-t', str(LIMIT + 1), '-f', 's16le', 'pipe:1'],
                           capture_output=True, check=True, timeout=90).stdout
    if not audio or len(audio) > 2 * channels * RATE * LIMIT:
        raise ValueError('Choose a nonempty soundtrack up to five minutes long.')
    return channels, audio


def level(power):
    return 10 * math.log10(power) if power > 0 else -math.inf


def finite(value):
    return round(value, 2) if math.isfinite(value) else None


def measure(left, right):
    scale = len(left) * 32768**2
    a = sum(map(mul, left, left))
    b = sum(map(mul, right, right))
    total = a + b
    # Compute mean-square power of (L + R) / 2 before rounding to PCM.
    mixed = total + 2 * sum(map(mul, left, right))
    l, r = level(a / scale), level(b / scale)
    change = level(mixed / (2 * total)) if total else -math.inf
    flag = 'clear'
    if max(l, r) < -55:
        flag = 'quiet'
    elif change <= -12:
        flag = 'loss'
    elif abs(l - r) >= 18:
        flag = 'left' if l > r else 'right'
    return dict(flag=flag, left_dbfs=finite(l), right_dbfs=finite(r),
                mono_dbfs=finite(level(mixed / (4 * scale))), mono_change_db=finite(change))


def analyze(raw, channels):
    step = WINDOW * channels * 2
    windows, spans = [], []
    for start in range(0, len(raw), step):
        pcm = array('h')
        pcm.frombytes(raw[start:start + step])
        if sys.byteorder != 'little':
            pcm.byteswap()
        left = pcm[::channels]
        right = pcm[1::2] if channels == 2 else left
        row = measure(left, right)
        row['start'] = start / (2 * RATE * channels)
        row['end'] = min(start + step, len(raw)) / (2 * RATE * channels)
        windows.append(row)
        if spans and spans[-1]['flag'] == row['flag']:
            spans[-1]['end'] = row['end']
        else:
            spans.append({key: row[key] for key in ('start', 'end', 'flag')})
    return dict(channels=channels, seconds=windows[-1]['end'], windows=windows, spans=spans)


def write_audio(folder, raw, channels, center):
    with wave.open(str(folder / 'reference.wav'), 'wb') as f:
        f.setparams((channels, 2, RATE, 0, 'NONE', 'NONE'))
        f.writeframes(raw)
    if channels == 1:
        return
    outputs = [('mono', 'mono|c0=0.5*c0+0.5*c1')]
    if center:
        ch = 'c0' if center == 'left' else 'c1'
        outputs.append(('center', f'stereo|c0={ch}|c1={ch}'))
    for name, routing in outputs:
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-n', '-i', str(folder/'reference.wav'),
                        '-af', 'pan=' + routing, '-c:a', 'pcm_s16le', str(folder/(name+'.wav'))],
                       capture_output=True, check=True, timeout=60)


def report(data):
    template = (Path(__file__).resolve().parents[1]/'assets/report.html').read_text()
    modes = [('reference', 'Original')]
    if data['channels'] == 2:
        modes.append(('mono', 'Mono mix'))
    if data['center']:
        modes.append(('center', data['center'].title() + ' centered'))
    buttons = ''.join(f'<button data-mode="{value}" aria-pressed="{str(i == 0).lower()}">{name}</button>'
                      for i, (value, name) in enumerate(modes))
    bars = []
    for w in data['windows']:
        x = 600 * w['start'] / data['seconds']
        width = 600 * (w['end'] - w['start']) / data['seconds']
        for side, color in [('left', '#b6f7cf'), ('right', '#a9b6ff')]:
            db = w[side + '_dbfs']
            h = 0 if db is None else 40 * max(0, 1 + db / 60)
            y = 41 - h if side == 'left' else 45
            if w['flag'] == 'loss':
                color = '#ff91a6'
            bars.append(f'<rect x="{x:.3f}" y="{y:.2f}" width="{width*.92:.3f}" height="{h:.2f}" fill="{color}"/>')
    template = template.replace('@levels', ''.join(bars))
    items = []
    count = 0
    for span in data['spans']:
        flag = span['flag']
        count += flag != 'clear'
        a, b = span['start'], span['end']
        items.append(f'<button data-seek="{a}" class="{flag}"><b>{LABEL[flag]}</b>'
                     f'<span>{a:.2f} – {b:.2f} s</span></button>')
    legend = ('Mono signal · shown on both sides' if data['channels'] == 1
              else 'Source · left above / right below')
    template = template.replace('@legend', legend)
    title = 'One channel' if data['channels'] == 1 else 'Stereo'
    return (template.replace('@modes', buttons).replace('@items', ''.join(items))
            .replace('@title', title).replace('@duration', f"{data['seconds']:.2f}")
            .replace('@count', str(count)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--center', choices=['left', 'right'])
    p.add_argument('--confirm-discard-other', action='store_true')
    args = p.parse_args()
    if bool(args.center) != args.confirm_discard_other:
        p.error('Center a known isolated source only with --center and --confirm-discard-other.')
    try:
        channels, samples = decode(args.source)
        if args.center and channels == 1:
            p.error('The input already has one channel.')
        data = analyze(samples, channels)
        if args.center:
            key = args.center + '_dbfs'
            if all(w[key] is None for w in data['windows']):
                p.error('The selected channel is silent.')
        data['center'] = args.center
        folder = args.out.resolve()
        folder.mkdir(mode=0o700)
        write_audio(folder, samples, channels, args.center)
        (folder/'report.json').write_text(json.dumps(data, indent=2, allow_nan=False)+'\n')
        (folder/'report.html').write_text(report(data), encoding='utf-8')
        print(f"Checked {data['seconds']:.2f} s. Open report.html in the output folder.")
    except subprocess.CalledProcessError as e:
        p.error(f'{e.cmd[0]} could not process this file. Check format and audio track integrity.')
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        p.error(str(e))


if __name__ == '__main__':
    main()
