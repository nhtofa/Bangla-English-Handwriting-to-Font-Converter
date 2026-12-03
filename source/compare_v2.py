"""Build a Bengali comparison PNG and a self-contained, editable font tester."""
import argparse
import base64
from pathlib import Path

from fontTools.ttLib import TTFont, TTLibError
from PIL import Image, ImageDraw, ImageFont, features

ROWS = (
    ('Letters', ('ঘ ঙ ছ ঝ ট', 'ঠ ড ঢ ফ ঔ')),
    ('Digits', ('০১২৩৪ ৫৬৭৮৯',)),
    ('Conjuncts', ('ক্ষ জ্ঞ ক্ত স্ব ণ্ড',)),
    ('Words from the notebook', ('হয়েছে  পৃথক', 'অপরূপ  সমুদ্র')),
    ('Handwriting control', ('আজ সকালে',)),
)
WIDTH, MARGIN, CELL, STEP = 800, 32, 368, 88
TOP, LABEL_HEIGHT = 165, 40
INK = 32
HEIGHT = TOP + sum(LABEL_HEIGHT + STEP*len(lines) + 16 for _, lines in ROWS) + 16
FAMILY = 'Boichitro Notebook Hand 2'


def bengali_font(path, size):
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)


def placements(old, new, column):
    """Position a pair on a shared baseline at the same optical scale."""
    y = TOP
    left = MARGIN + CELL*column
    for _, lines in ROWS:
        y += LABEL_HEIGHT
        for size in range(60, 31, -1):
            bounds = [[bengali_font(path, size).getbbox(s, anchor='ls', language='bn') for path in (old,new)] for s in lines]
            if all(max(r for l,t,r,b in pair)-min(l for l,t,r,b in pair) < CELL-24 and max(b for l,t,r,b in pair)-min(t for l,t,r,b in pair) < STEP-12 for pair in bounds):
                break
        else:
            raise ValueError('Sample does not fit at a legible size')
        for text, pair in zip(lines, bounds):
            top = min(t for l,t,r,b in pair)
            bottom = max(b for l,t,r,b in pair)
            x = left + 8 - min(l for l,t,r,b in pair)
            baseline = y + (STEP-top-bottom)//2
            yield text, size, x, baseline, (left,y,left+CELL,y+STEP)
            y += STEP
        y += 16


def comparison(old, new):
    image = Image.new('RGB', (WIDTH, HEIGHT), 'white')
    draw = ImageDraw.Draw(image)
    def label(x, y, text, size, color):
        draw.text((x,y),text,font=ImageFont.load_default(size=size),fill=color,anchor='lt')
    accent = '#126055'
    label(MARGIN, 21, 'BENGALI   /   TYPE SPECIMEN', 19, accent)
    label(MARGIN, 53, 'Boichitro Notebook Hand', 42, '#202020')
    for col, name in enumerate(('First font', 'Revised')):
        label(MARGIN+CELL*col+8, 120, name, 29, accent)
    y = TOP
    for n,(title,lines) in enumerate(ROWS,1):
        draw.line((MARGIN, y, WIDTH-MARGIN, y), fill='#baccc7', width=2)
        label(MARGIN+8, y+10, f'0{n}   /   {title}', 21, '#374b46')
        y += LABEL_HEIGHT+STEP*len(lines)+16
    for col,path in enumerate((old,new)):
        for text,size,x,y,_ in placements(old,new,col):
            draw.text((x,y),text,font=bengali_font(path,size),anchor='ls',language='bn',fill=(INK,)*3)
    return image


def tester(data):
    binary = base64.b64encode(data).decode('ascii')
    return f"""<!doctype html>
<html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>
<meta http-equiv='Content-Security-Policy' content="default-src 'none'; style-src 'unsafe-inline'; font-src data:; base-uri 'none'; form-action 'none'">
<title>{FAMILY} · Try the font</title><style>
@font-face {{font-family:'{FAMILY}';src:url('data:font/ttf;base64,{binary}') format('truetype');font-weight:400}}
* {{box-sizing:border-box}} body {{margin:0; background:#f6f7f2;color:#1c302b;font:1rem/1.55 system-ui,sans-serif}}
main {{max-width:50rem;margin:clamp(1rem,6vw,5rem) auto;padding:0 clamp(1rem,4vw,3rem)}}
header {{color:#126055;font-weight:650;letter-spacing:.08em;font-size:.85rem}} h1 {{font-size:clamp(1.8rem,5vw,3rem);line-height:1.1;margin:.55em 0}}
#sample {{font:400 clamp(2rem,6vw,3.4rem)/1.7 '{FAMILY}',sans-serif;background:white;color:#202020;border:1px solid #94aaa2;border-radius:.35rem;min-height:10rem;padding:.4em .55em;white-space:pre-wrap;overflow-wrap:anywhere}}
#sample:focus {{outline:3px solid #126055;outline-offset:2px}}
</style></head><body><main><header>BENGALI / OFFLINE FONT TESTER</header>
<h1>{FAMILY}</h1><p id='help'>Select the text below and type with a Bengali keyboard, or paste your own words. No installation or internet connection needed.</p>
<div id='sample' contenteditable='plaintext-only' lang='bn' role='textbox' aria-label='Bengali writing sample' aria-describedby='help' aria-multiline='true' spellcheck='false'>পৃথিবীর প্রাকৃতিক বৈচিত্র্য অপরূপ।\nজোয়ারে নদীর স্রোত প্রবল হয়েছে।\nঋতু খাতায় ০১২৩৪৫৬৭৮৯ লিখল।</div>
</main></body></html>\n"""


def generate(old, new, out, html):
    if len({p.resolve() for p in (old,new,out,html)}) != 4 or old.read_bytes() == new.read_bytes():
        raise ValueError('Use different fonts and distinct input and output paths')
    if not features.check_feature('raqm'):
        raise ValueError('Pillow with RAQM is required for Bengali shaping')
    required = {ord(c) for _, lines in ROWS for s in lines for c in s if not c.isspace()}
    for path in (old,new):
        with TTFont(path) as face:
            if not {'glyf','GSUB','GPOS'}.issubset(face.keys()) or not required.issubset(face.getBestCmap() or {}):
                raise ValueError(f'Not a Bengali TrueType font with the required shaping and coverage: {path}')
    image = comparison(old,new)
    page = tester(new.read_bytes())
    image.save(out, 'PNG')
    html.write_text(page, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('old','new','out','html'):
        parser.add_argument('--'+name, type=Path, required=True)
    try:
        generate(**vars(parser.parse_args()))
    except (OSError, ValueError, TTLibError) as exc:
        parser.exit(1, f'Font comparison failed: {exc}\n')
