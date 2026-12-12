"""Slice one still into a numbered, continuous carousel. All processing is local."""
import argparse
import json
from pathlib import Path
import re
import warnings
from zipfile import ZipFile

from PIL import Image, ImageOps

WIDTH = 1080
HEIGHT = {'3:4':1440, '4:5':1350, '1:1':1080}


def box(value):
    if not re.fullmatch(r'[0-9]+(,[0-9]+){3}', value):
        raise argparse.ArgumentTypeError('Choose left,top,right,bottom in pixels.')
    return tuple(map(int, value.split(',')))


def place(source, scaled, size, count, ranges, margin):
    """Intersect integer offset ranges keeping each subject inside some panel."""
    span = count*size
    lo, hi = sorted((0, span-scaled))
    # Every slide should receive at least one column or row of image.
    possible = [(max(lo, span-size+1-scaled), min(hi, size-1))]
    for a, b in ranges:
        left = a*scaled//source
        right = (b*scaled+source-1)//source
        allowed = [(i*size + margin - left, (i+1)*size - margin - right)
                   for i in range(count)]
        possible = [(max(x,l),min(y,r)) for x,y in possible for l,r in allowed
                    if max(x,l) <= min(y,r)]
    center = (span-scaled)//2
    return min((min(y,max(x,center)) for x,y in possible if x<=y),
               key=lambda offset:abs(offset-center), default=None)


def layout(size, ratio, fit, boxes, margin, slides=None):
    w,h = size
    for l,t,r,b in boxes:
        if not (0 <= l < r <= w and 0 <= t < b <= h):
            raise ValueError(f'Protection region is outside {w} × {h} oriented pixels.')
    if not 0 <= margin < WIDTH//2:
        raise ValueError('Choose a protection margin from 0 to 539 output pixels.')
    height = HEIGHT[ratio]
    choices = []
    for n in ([slides] if slides is not None else range(2,11)):
        if not 2 <= n <= 10:
            raise ValueError('This tool accepts 2 to 10 slides per strip.')
        width = WIDTH*n
        scale = (max if fit=='cover' else min)(width/w,height/h)
        rw,rh = max(1,round(w*scale)),max(1,round(h*scale))
        x = place(w,rw,WIDTH,n,[(l,r) for l,t,r,b in boxes],margin)
        y = place(h,rh,height,1,[(t,b) for l,t,r,b in boxes],margin)
        if x is None or y is None:
            continue
        visible = min(width,rw)*min(height,rh)
        choices.append(dict(slides=n, ratio=ratio, fit=fit, source_px=[w,h],
                            resized_px=[rw,rh], offset_px=[x,y], panel_px=[WIDTH,height],
                            protected_px=boxes, margin_px=margin, upscaled=scale>1,
                            retained=visible/(rw*rh), coverage=visible/(width*height)))
    if not choices:
        raise ValueError('No layout fits without a blank slide or a protected cut. '
                         'Try a different ratio, fewer slides, a smaller margin or another fit.')
    return max(choices, key=lambda p:p['retained']*p['coverage'])


def render(image, plan, matte):
    """Resample the visible rectangle only, once for the entire strip."""
    width,height = WIDTH*plan['slides'],plan['panel_px'][1]
    rw,rh = plan['resized_px']
    x,y = plan['offset_px']
    w,h = image.size
    window = (max(0,-x)*w/rw, max(0,-y)*h/rh,
              min(rw,width-x)*w/rw, min(rh,height-y)*h/rh)
    target = (min(rw,width),min(rh,height))
    canvas = Image.new('RGB',(width,height),matte)
    scaled = image.resize(target, Image.Resampling.LANCZOS, box=window)
    canvas.paste(scaled,(max(0,x),max(0,y)),scaled.getchannel('A'))
    return canvas


def read_image(path):
    with warnings.catch_warnings():
        warnings.simplefilter('error', Image.DecompressionBombWarning)
        with Image.open(path, formats=('PNG','JPEG','WEBP')) as im:
            if getattr(im,'is_animated',False):
                raise ValueError('Choose one still image.')
            if im.info.get('icc_profile'):
                from io import BytesIO
                try:
                    from PIL import ImageCms
                except ImportError as exc:
                    raise ValueError('Use Pillow with LittleCMS support for embedded profiles.') from exc
                try:
                    srgb = ImageCms.createProfile('sRGB')
                    profile = ImageCms.ImageCmsProfile(BytesIO(im.info['icc_profile']))
                    oriented = ImageOps.exif_transpose(im)
                    rgb = ImageCms.profileToProfile(oriented,profile,srgb,outputMode='RGB')
                    rgb.putalpha(oriented.convert('RGBA').getchannel('A'))
                    return rgb
                except (OSError, ValueError, ImageCms.PyCMSError) as exc:
                    raise ValueError('Export a standard sRGB version before splitting.') from exc
            if im.mode not in ('RGB','RGBA','P','L','LA','1'):
                raise ValueError('Export an 8-bit sRGB image before splitting.')
            return ImageOps.exif_transpose(im).convert('RGBA')


def write(canvas, plan, out):
    height = canvas.height
    out.mkdir(mode=0o700)
    folder = out/'slides'
    folder.mkdir()
    names = []
    with ZipFile(out/'slides.zip','x') as z:
        for i in range(plan['slides']):
            name = f'{i+1:02d}.png'
            panel = canvas.crop((WIDTH*i,0,WIDTH*(i+1),height))
            panel.save(folder/name)
            z.write(folder/name,name)
            names.append(name)
    plan['order'] = names
    (out/'manifest.json').write_text(json.dumps(plan,indent=2)+'\n',encoding='utf-8')
    html = (Path(__file__).resolve().parents[1]/'assets/swipe.html').read_text(encoding='utf-8')
    for key, value in dict(count=len(names),height=height,ratio=plan['ratio'],fit=plan['fit'],
                           retained=f"{100*plan['retained']:.1f}",coverage=f"{100*plan['coverage']:.1f}",
                           scale='Upscaled' if plan['upscaled'] else 'No enlargement').items():
        html = html.replace('@'+key,str(value))
    (out/'swipe.html').write_text(html,encoding='utf-8')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('image',type=Path)
    p.add_argument('--ratio',choices=HEIGHT,default='4:5')
    p.add_argument('--fit',choices=['contain','cover'], default='contain')
    p.add_argument('--slides',type=int)
    p.add_argument('--protect',type=box,action='append',default=[])
    p.add_argument('--margin',type=int,default=0)
    p.add_argument('--matte',default='F8F6EF')
    p.add_argument('--out',type=Path,required=True)
    args = p.parse_args()
    if not re.fullmatch('[0-9a-fA-F]{6}',args.matte):
        p.error('Use six hex digits for the matte.')
    if args.margin and not args.protect:
        p.error('A margin applies only to --protect boxes.')
    try:
        source = read_image(args.image)
        plan = layout(source.size,args.ratio,args.fit,args.protect,args.margin,args.slides)
        plan['matte'] = args.matte
        write(render(source,plan,'#'+args.matte),plan,args.out)
        print(f"{plan['slides']} slides. Source area retained {plan['retained']:.1%}. "
              f"Canvas covered {plan['coverage']:.1%}. Inspect swipe.html.")
    except (OSError,ValueError,Image.DecompressionBombWarning,Image.DecompressionBombError) as exc:
        p.error(str(exc))


if __name__=='__main__':
    main()
