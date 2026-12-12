"""Fit local photos and videos inside a common portrait or square canvas."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageOps

SIZES = {'4:5': (1080, 1350), '1:1': (1080, 1080), '3:4': (1080, 1440)}
PHOTOS = {'.jpeg', '.jpg', '.png', '.webp'}
VIDEOS = {'.mp4', '.mov'}


def run(args):
    p = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=1800)
    if p.returncode:
        raise ValueError(p.stderr.decode(errors='replace')[-600:] or 'Video conversion failed.')
    return p.stdout


def probe(path):
    data = run(['ffprobe','-v','error','-protocol_whitelist','file','-f','mov',
                '-show_streams','-of','json',str(path)])
    streams = json.loads(data)['streams']
    videos = [s for s in streams if s['codec_type'] == 'video'
              and not s.get('disposition',{}).get('attached_pic')]
    if len(videos) != 1:
        raise ValueError('Provide a file with one primary video stream.')
    video = videos[0]
    if (video.get('color_transfer') in ('arib-std-b67','smpte2084')
            or video.get('color_primaries') == 'bt2020'):
        raise ValueError('Convert HDR or wide-gamut video to SDR first.')
    if video.get('sample_aspect_ratio', '1:1') not in ('1:1', 'N/A'):
        raise ValueError('Convert anamorphic footage to square pixels first.')
    return video, sum(s['codec_type']=='audio' for s in streams)


def still(source, target, size, inner, matte):
    with Image.open(source, formats=['JPEG','PNG','WEBP']) as im:
        if getattr(im, 'is_animated', False):
            raise ValueError('Use a still image or supply an MP4 for motion.')
        image = ImageOps.exif_transpose(im).convert('RGBA')
    scale = min(inner[0]/image.width, inner[1]/image.height)
    fitted = tuple(max(1,round(n*scale)) for n in image.size)
    layer = image.resize(fitted, Image.Resampling.LANCZOS)
    slide = Image.new('RGB',size,'#'+matte)
    offset = tuple((a-b)//2 for a,b in zip(size,fitted))
    slide.paste(layer,offset,layer)
    slide.save(target,quality=95,subsampling=0)
    return slide, dict(kind='photo',source_size=image.size,content_size=fitted,upscaled=scale>1)


def clip(source, target, size, inner, matte):
    original, tracks = probe(source)
    width, height = size
    filters = (f'scale={inner[0]}:{inner[1]}:force_original_aspect_ratio=decrease:'
               f'force_divisible_by=2:flags=lanczos,setsar=1,format=yuv444p,'
               f'pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:0x{matte},format=yuv420p')
    run(['ffmpeg','-v','error','-nostdin','-n','-protocol_whitelist','file','-f','mov',
         '-i',str(source),'-map',f"0:{original['index']}",'-map','0:a:0?',
         '-map_metadata','-1','-map_chapters','-1','-vf',filters,'-c:v','libx264',
         '-crf','18','-preset','medium','-c:a','aac','-b:a','192k','-movflags','+faststart',
         str(target)])
    encoded, audio = probe(target)
    if (encoded['width'],encoded['height']) != size or audio != min(1,tracks):
        raise ValueError('Rendered video failed its geometry or audio check.')
    preview = target.with_suffix('.png')
    run(['ffmpeg','-v','error','-nostdin','-n','-i',str(target),'-frames:v','1',str(preview)])
    with Image.open(preview) as frame:
        thumb = frame.convert('RGB')
    preview.unlink()
    dims = (original['width'], original['height'])
    rotation = next((d['rotation'] for d in original.get('side_data_list',[]) if 'rotation' in d),0)
    if rotation % 180 == 90:
        dims = dims[::-1]
    return thumb, dict(kind='video',source_size=dims,source_audio_tracks=tracks,
                       output_audio_tracks=audio,upscaled=all(x<y for x,y in zip(dims,inner)))


def build(files, out, ratio='4:5', matte='F6F3ED', inset=0):
    if not 2 <= len(files) <= 50:
        raise ValueError('Choose 2 to 50 inputs per local batch.')
    if not re.fullmatch('[0-9a-fA-F]{6}',matte):
        raise ValueError('Use a six-digit hex color.')
    size = SIZES[ratio]
    if not 0 <= inset <= 400:
        raise ValueError('Inset must be between 0 and 400 pixels.')
    inner = tuple(n-2*inset for n in size)
    if out.exists() or out.is_symlink():
        raise FileExistsError('Choose a new destination.')
    for file in files:
        if not file.is_file() or file.suffix.lower() not in PHOTOS | VIDEOS:
            raise ValueError('Check local input files and extensions.')
    if any(f.suffix.lower() in VIDEOS for f in files):
        if not all(shutil.which(name) for name in ('ffmpeg','ffprobe')):
            raise ValueError('Video slides require ffmpeg and ffprobe.')
    out.parent.mkdir(parents=True, exist_ok=True)
    cols = min(4, len(files))
    cell_h = size[1]//4 + 62
    sheet = Image.new('RGB',(cols*302,cell_h*((len(files)+cols-1)//cols)), '#172023')
    pen = ImageDraw.Draw(sheet)
    report = dict(size=size,matte=matte,inset=inset,slides=[])
    with TemporaryDirectory(dir=out.parent) as temp:
        work = Path(temp)/'batch'
        slides = work/'slides'
        slides.mkdir(parents=True)
        for i, file in enumerate(files):
            video = file.suffix.lower() in VIDEOS
            target = slides/(f'{i+1:02d}'+('.mp4' if video else '.jpg'))
            frame, info = (clip if video else still)(file.resolve(),target,size,inner,matte)
            frame.thumbnail((270,cell_h-62), Image.Resampling.LANCZOS)
            x,y = (i%cols)*302+16,(i//cols)*cell_h+16
            sheet.paste(frame,(x,y))
            pen.text((x,y+cell_h-53),f"{i+1:02d}   {info['kind'].upper()}",
                     fill='#edf9f1',font_size=17)
            report['slides'].append(dict(file=target.name,bytes=target.stat().st_size,**info))
        sheet.save(work/'proof.jpg',quality=92)
        (work/'manifest.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        if out.exists() or out.is_symlink():
            raise FileExistsError('Destination appeared during conversion.')
        work.rename(out)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files',type=Path,nargs='+')
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--ratio',choices=SIZES,default='4:5')
    parser.add_argument('--matte',default='F6F3ED')
    parser.add_argument('--inset',type=int,default=0)
    args = parser.parse_args()
    try:
        print(json.dumps(build(args.files,args.out,args.ratio,args.matte,args.inset),indent=2))
    except (ValueError,OSError,subprocess.TimeoutExpired) as error:
        parser.error(str(error))
