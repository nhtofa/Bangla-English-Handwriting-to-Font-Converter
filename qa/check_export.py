"""Independently check the browser's downloaded Field Notes QA TrueType font."""
import argparse
from collections import deque
import json
from pathlib import Path
import sys

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
import uharfbuzz as hb

FAMILY = 'Field Notes QA'


def require(value, message):
    if not value:
        raise ValueError(message)


def outline(font, char):
    glyphs = font.getGlyphSet()
    pen = DecomposingRecordingPen(glyphs)
    glyphs[font.getBestCmap()[ord(char)]].draw(pen)
    return pen.value


def counter_areas(path, char):
    # A counter is enclosed *white space*, not just a second contour or a dot.
    font = ImageFont.truetype(str(path), 240)
    x0, y0, x1, y1 = font.getbbox(char)
    bitmap = Image.new('L', (x1-x0+8, y1-y0+8), 255)
    ImageDraw.Draw(bitmap).text((4-x0, 4-y0), char, font=font, fill=0)
    w, h = bitmap.size
    white = {(i % w, i // w) for i, v in enumerate(bitmap.tobytes()) if v >= 128}
    areas = []
    while white:
        todo = deque([white.pop()]); exterior = False; size = 0
        while todo:
            x, y = todo.popleft(); size += 1
            exterior |= x in (0, w-1) or y in (0, h-1)
            for p in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
                if p in white:
                    white.remove(p); todo.append(p)
        if not exterior and size >= 16:
            areas.append(size)
    return sorted(areas, reverse=True)


def shape(font, text):
    buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
    hb.shape(font, buf)
    ids = [i.codepoint for i in buf.glyph_infos]
    require(ids and 0 not in ids, f'missing glyph in {text!r}: {ids}')
    require(sum(p.x_advance for p in buf.glyph_positions) > 0, f'no advance: {text!r}')
    return {'ids': ids, 'clusters': [i.cluster for i in buf.glyph_infos]}


def check(starter, exported):
    a, b = TTFont(starter), TTFont(exported)
    for tag in ('glyf', 'loca', 'head', 'hhea', 'hmtx', 'maxp', 'OS/2', 'post', 'cmap', 'name', 'GSUB', 'GPOS'):
        require(tag in b, f'missing {tag} table'); _ = b[tag]
    require(b['name'].getBestFamilyName() == FAMILY, f'wrong family: {b["name"].getBestFamilyName()!r}')
    ps = b['name'].getDebugName(6)
    require(ps and ps != a['name'].getDebugName(6), 'missing or stale PostScript name')
    ac, bc = a.getBestCmap(), b.getBestCmap()
    require(ac.keys() <= bc.keys(), 'export dropped starter Unicode mappings')
    for char in 'কAB':
        require(ord(char) in ac and ord(char) in bc, f'missing cmap entry for {char}')
        new = outline(b, char)
        require(new, f'empty outline for {char}')
        require((new != outline(a, char)) == (char != 'B'), f'unexpected outline comparison for {char}')
    require(a['hmtx'][ac[ord('B')]] == b['hmtx'][bc[ord('B')]], 'B metrics changed')
    areas = counter_areas(exported, 'A'); require(areas, 'uploaded ring has no rendered counter in A')
    hba, hbb = (hb.Font(hb.Face(p.read_bytes())) for p in (starter, exported))
    runs = {}
    for text in ('ক্ষি', 'কীট', 'ক', 'A', 'ABack'):
        expected = shape(hba, text); actual = shape(hbb, text)
        require(expected['clusters'] == actual['clusters'], f'shaping clusters changed for {text}')
        if text in ('A', 'ক'):
            require(actual['ids'] == [b.getGlyphID(bc[ord(text)])], f'{text} does not shape to edited glyph')
        if text == 'ক্ষি':
            require(len(actual['ids']) < len(text), 'conjunct failed to form')
        runs[text] = actual
    return {'family': FAMILY, 'postScriptName': ps, 'changed': ['ক', 'A'], 'unchanged': ['B'],
            'cmapCount': len(bc), 'counterAreasPx': areas, 'shapedRuns': runs}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('starter', type=Path); parser.add_argument('export', type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps({'ok': True, **check(args.starter, args.export)}, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}, ensure_ascii=False)); sys.exit(1)
