"""Plan and render consecutive Story clips without deleting pauses."""
import argparse
from heapq import heappush, heappop
import json
import math
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

FPS = 30
SAMPLES = 48000 // FPS
TIME = r'([0-9]{2}):([0-5][0-9]):([0-5][0-9]),([0-9]{3})'
LOCAL = ['-protocol_whitelist', 'file', '-f', 'mov']


def millis(f):
    return (1000*f + FPS//2)//FPS


def timestamp(ms):
    hours, ms = divmod(ms,3600000)
    minutes, ms = divmod(ms,60000)
    seconds, ms = divmod(ms,1000)
    return f'{hours:02}:{minutes:02}:{seconds:02},{ms:03}'


def subtitles(raw, end):
    def value(parts):
        h,m,s,ms = map(int,parts)
        return ((h*60+m)*60+s)*1000+ms
    cues = []
    for block in re.split(r'\n(?:[ \t]*\n)+',raw.replace('\r\n','\n').strip()):
        lines = block.splitlines()
        if len(lines)<3 or not re.fullmatch(r'[0-9]+',lines[0]):
            raise ValueError('Use blank-separated numbered SRT cues.')
        times = re.fullmatch(TIME+r'\s+-->\s+'+TIME,lines[1].strip())
        body = '\n'.join(lines[2:])
        if not times or not body.strip() or '-->' in body or re.search(r'<[!/?a-zA-Z]|[\x00-\x08]',body):
            raise ValueError('Supply plain text SRT with standard timestamps.')
        a,b = value(times.groups()[:4]),value(times.groups()[4:])
        if a>=b or b>end or (cues and a<cues[-1][1]):
            raise ValueError('Check for overlapping, empty or out-of-range subtitles.')
        cues.append((a,b,body))
    return cues


def local_srt(cues,start,end,duration=None):
    lines = []
    for a,b,body in cues:
        left,right = max(a,start)-start,min(b,end)-start
        if left<right:
            if duration is not None:
                # Absolute and relative frame timestamps can differ by one rounded millisecond.
                right=min(right,duration)
                if left>=right:
                    raise ValueError('A caption is too short at the cut. Adjust the subtitle timing.')
            lines.append(f'{len(lines)+1}\n{timestamp(left)} --> {timestamp(right)}\n{body}\n')
    return '\n'.join(lines)


def run(command):
    return subprocess.run(command, capture_output=True, check=True, timeout=1800)


def probe(path):
    return json.loads(run(['ffprobe','-v','error',*LOCAL,'-show_streams','-show_format',
                           '-of','json',str(path)]).stdout)


def inspect(data):
    tracks = data['streams']
    video = [t for t in tracks if t['codec_type']=='video' and not t.get('disposition',{}).get('attached_pic')]
    audio = [t for t in tracks if t['codec_type']=='audio']
    if len(video)!=1 or len(audio)>1 or (audio and audio[0]['channels'] not in (1,2)):
        raise ValueError('Use one video track and at most one mono or stereo track.')
    v = video[0]
    duration = float(v.get('duration',0))
    if not 0 < duration <= 600 or abs(float(v.get('start_time',0))) > 0.033:
        raise ValueError('Choose a video up to ten minutes starting at zero.')
    if v.get('color_transfer') in ('smpte2084','arib-std-b67') or v['width']*v['height']>4096*2160:
        raise ValueError('Export SDR at 4K or smaller first.')
    if audio:
        a = audio[0]
        begin = float(a.get('start_time',0))
        delta = begin + float(a.get('duration',0)) - duration
        if abs(begin) > 0.05 or abs(delta) > 0.1:
            raise ValueError('Align the audio and video starts and ends before splitting.')
    return v['index'], bool(audio), math.ceil(duration*FPS-0.0001)


def pauses(path, db):
    cmd = ['ffmpeg','-nostdin','-hide_banner','-nostats','-xerror',*LOCAL,'-i',str(path),
           '-map','0:a:0','-vn','-af',f'aresample=48000:async=1:first_pts=0,silencedetect=n={db}dB:d=0.22',
           '-f','null','-']
    log = run(cmd).stderr.decode(errors='replace')
    start = None
    windows = []
    for line in log.splitlines():
        event = re.search(r'^\[(?:Parsed_)?silencedetect(?:_[0-9]+)? @ [^\]]+\] silence_(start|end): ([-.0-9eE+]+)',line)
        if event:
            when = round(float(event[2])*1000)
            if event[1]=='start':
                start = when
            elif start is not None:
                windows.append((start,when))
                start = None
    return windows


def boundaries(total, seconds, quiet, cues, allow=False):
    """Shortest path over exact 30 fps cut positions with a sliding predecessor heap."""
    limit = seconds*FPS
    if not 5<=seconds<=120 or not 1<=total<=600*FPS:
        raise ValueError('Choose a cap of 5–120 whole seconds and up to 10 minutes of video.')
    minimum = min(limit//3,8*FPS)
    if total<=limit:
        return [(0,'start'),(total,'end')]
    # Keep a small guard on both sides of detected quiet intervals.
    def gaps(spans, guard):
        candidates = {}
        for a,b in spans:
            lo = max(1, math.ceil((a+guard)*FPS/1000))
            hi = min(total-1, (b-guard)*FPS//1000)
            for f in range(lo,hi+1):
                candidates[f]=min(8,f-lo,hi-f)
        return candidates
    silence = gaps(quiet,70)
    spaces = gaps([(cues[i-1][1],cues[i][0]) for i in range(1,len(cues))],40)
    # Evaluate caption membership on the same rounded millisecond grid as the sidecars.
    inside = set()
    for a,b,_ in cues:
        inside.update(f for f in range(a*FPS//1000,min(total, b*FPS//1000+2)) if a<millis(f)<b)
    ideal_count = math.ceil(total/limit)
    scores = {0:(0,0,0,0,0)}
    heap = []
    previous = {}
    for f in range(minimum,total+1):
        before = f-minimum
        if before in scores:
            heappush(heap,(scores[before],before))
        while heap and heap[0][1]<f-limit:
            heappop(heap)
        if not heap or (f in inside and not allow):
            continue
        score,prior = heap[0]
        if f==total:
            previous[f] = (prior,'end')
            break
        cue = f in inside
        why = ('split cue' if cue else 'quiet' if f in silence else
               'subtitle gap' if f in spaces else 'manual review')
        # Prefer intact subtitles, evidenced cuts, fewer parts, then quiet audio.
        # Favor larger guards, then proximity to equally spaced cut points.
        r = (f*ideal_count)%total
        guard = silence.get(f, spaces.get(f,8))
        cost = (int(cue),int(why=='manual review'),1,int(f not in silence),
                (8-guard)*total + min(r,total-r))
        scores[f] = tuple(x+y for x,y in zip(score,cost))
        previous[f] = (prior,why)
    if total not in previous:
        raise ValueError('No complete layout protects every cue. Retime the SRT, raise the cap or explicitly allow cue splits.')
    cuts = []
    f = total
    while f:
        prior,why = previous[f]
        cuts.append((f,why))
        f = prior
    return [(0,'start')]+cuts[::-1]


def plan(cuts):
    return [dict(part=i, start_frame=a, end_frame=b, start_ms=millis(a), end_ms=millis(b),
                 duration_ms=millis(b-a), end_reason=reason)
            for i,((a,_),(b,reason)) in enumerate(zip(cuts,cuts[1:]),1)]


def render(path, folder, video, audio, rows):
    n=len(rows)
    if n>24:
        raise ValueError('More than 24 outputs. Increase the per-part cap or use a shorter master.')
    graph=[f'[0:{video}]fps=30:start_time=0,tpad=stop_mode=clone:stop_duration=0.15,'
           f'pad=ceil(iw/2)*2:ceil(ih/2)*2,split={n}'+''.join(f'[v{i}]' for i in range(n))]
    if audio:
        graph.append('[0:a:0]aresample=48000:async=1:first_pts=0,apad=pad_dur=0.2,'
                     f'asplit={n}'+''.join(f'[a{i}]' for i in range(n)))
    outputs=[]
    for i,row in enumerate(rows):
        a,b=row['start_frame'],row['end_frame']
        graph.append(f'[v{i}]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[out{i}]')
        outputs+=['-map',f'[out{i}]']
        if audio:
            graph.append(f'[a{i}]atrim=start_sample={a*SAMPLES}:end_sample={b*SAMPLES},asetpts=PTS-STARTPTS[snd{i}]')
            outputs+=['-map',f'[snd{i}]','-c:a','aac','-b:a','160k']
        name=f"{i+1:02d}.mp4"
        outputs+=['-map_metadata','-1','-map_chapters','-1','-c:v','libx264','-threads','2','-preset','fast',
                  '-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(folder/name)]
        row['file']=name
    run(['ffmpeg','-nostdin','-n','-xerror','-v','error',*LOCAL,'-i',str(path),
         '-filter_complex',';'.join(graph),*outputs])
    for row in rows:
        data=probe(folder/row['file'])
        v=next(s for s in data['streams'] if s['codec_type']=='video')
        tracks=[s for s in data['streams'] if s['codec_type']=='audio']
        frames=row['end_frame']-row['start_frame']
        if (int(v['nb_frames'])!=frames or len(tracks)!=int(audio)
                or any(abs(float(s['duration'])-frames/FPS)>0.025 for s in tracks)):
            raise ValueError('An output failed the video frame or audio duration check.')
        row['file_duration_ms']=round(float(data['format']['duration'])*1000)


def create(args):
    path=args.video.resolve(strict=True)
    if not path.is_file() or path.suffix.lower() not in ('.mp4','.mov'):
        raise ValueError('Use a local MP4 or MOV master.')
    if args.out.exists() or args.out.is_symlink():
        raise ValueError('Choose a new output folder.')
    if not -80<=args.db<=-12:
        raise ValueError('Use a silence threshold between -80 and -12 dB.')
    video,audio,total=inspect(probe(path))
    cues=subtitles(args.srt.read_text(encoding='utf-8-sig'),millis(total)) if args.srt else []
    quiet=pauses(path,args.db) if audio else []
    rows=plan(boundaries(total,args.cap,quiet,cues,args.allow_cue_split))
    result=dict(fps=FPS,frames=total,limit_seconds=args.cap,has_audio=audio,quiet_ms=quiet,
                threshold_db=args.db if audio else None,subtitle_cues=len(cues),parts=rows)
    with TemporaryDirectory(dir=args.out.parent) as temp:
        folder=Path(temp)/'review'
        folder.mkdir(mode=0o700)
        if args.export:
            render(path,folder,video,audio,rows)
            if any(row['file_duration_ms']>args.cap*1000 for row in rows):
                raise ValueError('Muxed duration exceeded the cap. Lower the cap by a second and review.')
        for row in rows:
            text=local_srt(cues,row['start_ms'],row['end_ms'],row['duration_ms'])
            if text:
                name=f"{row['part']:02d}.srt"
                row['srt']=name
                (folder/name).write_text(text,encoding='utf-8')
        raw=json.dumps(result,indent=2)
        (folder/'plan.json').write_text(raw+'\n',encoding='utf-8')
        template=(Path(__file__).resolve().parents[1]/'assets/review.html').read_text(encoding='utf-8')
        (folder/'review.html').write_text(template.replace('@@PLAN@@',raw),encoding='utf-8')
        if args.out.exists() or args.out.is_symlink():
            raise ValueError('Choose a new output folder.')
        folder.rename(args.out)
    print(f"{len(rows)} parts. {'Rendered' if args.export else 'Plan only'}. Check review.html.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('--cap',type=int,required=True,choices=range(5,121),metavar='SECONDS')
    parser.add_argument('--db',type=int,default=-35)
    parser.add_argument('--srt',type=Path)
    parser.add_argument('--allow-cue-split',action='store_true')
    parser.add_argument('--export',action='store_true')
    parser.add_argument('--out',type=Path,required=True)
    try:
        create(parser.parse_args())
    except subprocess.CalledProcessError as error:
        parser.error(f'{error.cmd[0]} failed. Check the master, codecs and FFmpeg installation.')
    except subprocess.TimeoutExpired:
        parser.error('Media processing timed out. Try a shorter master.')
    except (ValueError,OSError,KeyError,OverflowError) as error:
        parser.error(str(error))


if __name__=='__main__':
    main()
