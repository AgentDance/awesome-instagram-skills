"""Measure timed text in a local font without changing its timing."""
import argparse
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

TIME = r'(\d{2,}):([0-5]\d):([0-5]\d),(\d{3})'
TIMING = re.compile(TIME + r'[ \t]+-->[ \t]+' + TIME)
FRAME = (1080, 1920)


def ms(fields):
    h, m, s, f = map(int,fields)
    return ((h * 60 + m) * 60 + s) * 1000 + f


def parse(text):
    cues, ids = [], set()
    text = text.replace('\r\n','\n').replace('\r','\n').strip('\n')
    for chunk in re.split(r'\n(?:[ \t]*\n)+', text):
        lines = chunk.splitlines()
        if len(lines) < 3 or not re.fullmatch('[0-9]+', lines[0]):
            raise ValueError('Expected numbered cues separated by blank lines.')
        key = int(lines[0])
        if key in ids:
            raise ValueError(f'Duplicate cue number {key}.')
        ids.add(key)
        match = TIMING.fullmatch(lines[1])
        if not match or any('-->' in line for line in lines[2:]):
            raise ValueError(f'Check timestamps and blank lines near cue {key}.')
        start, end = ms(match.groups()[:4]), ms(match.groups()[4:])
        if end <= start or (cues and start < cues[-1]['start_ms']):
            raise ValueError(f'Check cue order and duration near {key}.')
        body = '\n'.join(lines[2:])
        if not body.strip() or re.search(r'<[!/?a-zA-Z]|\{\\', body):
            raise ValueError(f'Use plain text without style tags in cue {key}.')
        if len(body)>2000 or len(lines)>34:
            raise ValueError(f'Check unusually long cue {key}.')
        cues.append(dict(id=lines[0], timing=lines[1], start_ms=start, end_ms=end, text=body))
    return cues


def assess(cues, measure, bounds, cps, rewrap):
    max_w, max_h = bounds
    def fits(dim):
        return dim[0] <= max_w and dim[1] <= max_h

    longest = None
    for cue in cues:
        text = cue['text']
        flags = cue['issues'] = []
        if longest and cue['start_ms'] < longest['end_ms']:
            flags.append('overlap')
            if 'overlap' not in longest['issues']:
                longest['issues'].append('overlap')
            cue['overlaps_with'] = longest['id']
            cue['overlap_ms'] = min(longest['end_ms'],cue['end_ms']) - cue['start_ms']
        if not longest or cue['end_ms'] > longest['end_ms']:
            longest = cue
        duration = cue['end_ms'] - cue['start_ms']
        rate = len(' '.join(text.split())) * 1000 / duration
        cue['cps'] = round(rate,2)
        if rate > cps:
            flags.append('fast')
        before = cue['original_px'] = measure(text)
        candidate = text
        if not fits(before) and rewrap and '\n' not in text and len(text) <= 256:
            best = None
            for point in re.finditer(r'(?<=\S) (?=\S)',text):
                left,right = text[:point.start()], text[point.end():]
                split = left+'\n'+right
                if fits(measure(split)):
                    score = abs(measure(left)[0]-measure(right)[0])
                    if best is None or score < best:
                        best,candidate = score,split
        cue['candidate'] = candidate
        cue['output_px'] = before if candidate==text else measure(candidate)
        if not fits(cue['output_px']):
            flags.append('overflow')
        if candidate.count('\n') >= 2:
            flags.append('more than two lines')
    return cues


def render(cues, folder, font, box, style):
    left, top, right, bottom = box
    for index, cue in enumerate(cues):
        if index%3==0:
            rows = min(3,len(cues)-index)
            page = Image.new('RGB',(864,rows*790),'#101822')
            pen = ImageDraw.Draw(page)
        y = (index%3)*790
        label = f"#{cue['id']}    {cue['timing']}    {cue['cps']} cps"
        pen.text((18,y+10),label,fill='white',font_size=18)
        labels = [f"OVERLAP {cue['overlap_ms']} ms" if issue=='overlap' and 'overlap_ms' in cue
                  else issue.upper() for issue in cue['issues']]
        status = ' / '.join(labels) or 'OK'
        pen.text((844,y+10),status,anchor='ra',fill='#ffb07c' if cue['issues'] else '#82dec7',font_size=14)
        for n,key in enumerate(('text','candidate')):
            original = key=='text'
            wide,high = cue['original_px' if original else 'output_px']
            overflow = wide>right-left or high>bottom-top
            color = '#ffab72' if overflow else '#63c9ff'
            x = 18+n*428
            pen.text((x,y+40),('INPUT' if original else 'OUTPUT')+f'    {wide} x {high} px',
                     fill=color,font_size=15)
            canvas = Image.new('RGB',FRAME,'#233143')
            d = ImageDraw.Draw(canvas)
            d.rectangle((left,top,right-1,bottom-1),outline=color,width=4)
            t = cue[key]
            x0,y0,x1,y1 = d.multiline_textbbox((0,0),t,font=font,**style)
            xy = ((left+right-x0-x1)//2,(top+bottom-y0-y1)//2)
            d.multiline_text(xy,t,font=font,fill='white',stroke_fill='black',**style)
            page.paste(canvas.resize((396,704),Image.Resampling.LANCZOS),(x,y+68))
        if index%3==2 or index==len(cues)-1:
            page.save(folder/f'proof-{index//3+1:03}.png')


def check(src, font_path, out, box, size=68, stroke=3, spacing=12, cps=18, rewrap=False):
    if len(box)!=4 or not (0<=box[0]<box[2]<=FRAME[0] and 0<=box[1]<box[3]<=FRAME[1]):
        raise ValueError('Choose a rectangle inside a 1080 x 1920 frame.')
    if not (1<=size<=300 and 0<=stroke<=50 and 0<=spacing<=200 and 0<cps<=1000):
        raise ValueError('Check size, stroke, spacing and reading speed.')
    if out.exists() or out.is_symlink():
        raise FileExistsError('Use a new review folder.')
    cues = parse(src.read_text(encoding='utf-8-sig'))
    font = ImageFont.truetype(str(font_path),size)
    pen = ImageDraw.Draw(Image.new('L',(1,1)))
    style = dict(align='center',stroke_width=stroke,spacing=spacing)
    def measure(text):
        a,b,c,d = pen.multiline_textbbox((0,0),text,font=font,**style)
        return math.ceil(c-a),math.ceil(d-b)
    assess(cues,measure,(box[2]-box[0],box[3]-box[1]),cps,rewrap)
    report = dict(canvas=FRAME,box=box,font=font_path.name,size=size,stroke=stroke,
                  spacing=spacing,cps_limit=cps,rewrap=rewrap,cues=cues)
    out.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        work=Path(tmp)/'report'
        work.mkdir()
        (work/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        if rewrap:
            content = '\n\n'.join(c['id']+'\n'+c['timing']+'\n'+c['candidate'] for c in cues)
            (work/'candidate.srt').write_text(content+'\n',encoding='utf-8')
        render(cues,work,font,box,style)
        if out.exists() or out.is_symlink():
            raise FileExistsError('Destination appeared while rendering.')
        work.rename(out)
    return dict(cues=len(cues),rewrapped=sum(c['candidate']!=c['text'] for c in cues),
                flagged=sum(bool(c['issues']) for c in cues))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('srt',type=Path)
    p.add_argument('--font',type=Path,required=True)
    p.add_argument('--size',type=int,default=68)
    p.add_argument('--stroke',type=int,default=3)
    p.add_argument('--spacing',type=int,default=12)
    p.add_argument('--box',required=True)
    p.add_argument('--cps',type=float,default=18)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--rewrap',action='store_true')
    args=p.parse_args()
    try:
        print(json.dumps(check(args.srt,args.font,args.out,tuple(map(int,args.box.split(','))),
                               args.size,args.stroke,args.spacing,args.cps,args.rewrap)))
    except (ValueError,OSError,OverflowError) as error:
        p.error(str(error))
