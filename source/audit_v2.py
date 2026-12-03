"""Local, read-only font comparison. The manifest never defines what is tested."""
import argparse
from collections import Counter
from contextlib import ExitStack
from io import BytesIO
import json
from pathlib import Path
import unicodedata

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable
from PIL import Image, ImageChops, ImageDraw, ImageFont
import uharfbuzz as hb

STATUSES = {'v1-photo','new-photo','photo-derived','style-matched','component-built','unchanged'}
FAMILY = 'Boichitro Notebook Hand 2'
FOCUS = 'ঘ ঝ ঢ ফ ঋ ঔ ক্ষ জ্ঞ ক্ত'.split()
WORDS = ['কিরণ','কীর্তি','ঝিলিক','ফিরি','ক্রীড়া','বিজ্ঞান','শিক্ষার্থী','সূর্য','ব্যক্তি','ক্রম','ক্লান্ত','স্বপ্ন','কর্ম','ধর্ম','ক্‌ত','ক্‍ত','।','॥',',','-']
SCHOOL = 'বুধবার শ্রেণিকক্ষে ঋতু আর ঝর্ণা একটি বিজ্ঞান প্রকল্প আঁকল। শিক্ষক বললেন, খাতায় ০১২৩৪৫৬৭৮৯ লিখে অঙ্কটি শেষ করো।'


def canonical_contour(points):
    """Ignore arbitrary contour start; keep winding and on/off-curve topology."""
    pts = tuple(points)
    if not pts:
        return pts
    smallest = min(pts)
    return min(pts[i:] + pts[:i] for i,p in enumerate(pts) if p == smallest)


def geometry(font, name):
    g = font['glyf']
    coords, ends, flags = g[name].getCoordinates(g)
    contours, start = [], 0
    for end in ends:
        contours.append(canonical_contour([(*coords[i], int(flags[i]) & 0x81) for i in range(start,end+1)]))
        start = end+1
    return tuple(sorted(contours))


def scoped(cp):
    return 0x980 <= cp <= 0x9fe or cp in (0x964,0x965)


def hbfont(path):
    return hb.Font(hb.Face(Path(path).read_bytes()))


def shape(font, text):
    buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties(); buf.language = 'bn'
    hb.shape(font,buf)
    return [(i.codepoint,i.cluster,p.x_advance,p.y_advance,p.x_offset,p.y_offset)
            for i,p in zip(buf.glyph_infos,buf.glyph_positions)]


def load_raster(path, direct=False):
    if not direct:
        return ImageFont.truetype(str(path),96,layout_engine=ImageFont.Layout.RAQM)
    # Give every glyph an address in a disposable in-memory copy, so unused
    # GSUB alternates and marks can also be measured with FreeType, by GID.
    with TTFont(path) as f:
        sub = CmapSubtable.newSubtable(4)
        sub.platformID, sub.platEncID, sub.language = 3,1,0
        sub.cmap = {0xe000+i:n for i,n in enumerate(f.getGlyphOrder())}
        f['cmap'].tables = [sub]; out = BytesIO(); f.save(out); out.seek(0)
    return ImageFont.truetype(out,96,layout_engine=ImageFont.Layout.BASIC)


def render_delta(fonts,text,basic=False):
    kw = {} if basic else {'language':'bn'}
    boxes = [f.getbbox(text,anchor='ls',**kw) for f in fonts]
    l,t = min(b[0] for b in boxes),min(b[1] for b in boxes)
    r,b = max(b[2] for b in boxes),max(b[3] for b in boxes)
    masks = []
    for f in fonts:
        im = Image.new('L',(r-l+4,b-t+4)); ImageDraw.Draw(im).text((2-l,2-t),text,255,font=f,anchor='ls',**kw); masks.append(im)
    h = ImageChops.difference(*masks).histogram()
    return {'changed_pixels':sum(h[1:]),'ink_delta_255':sum(i*v for i,v in enumerate(h)),'ink_pixels':[sum(m.histogram()[1:]) for m in masks]}


def audit(v1,donor,font,coverage):
    errors, structural = [], []
    with ExitStack() as stack:
        old,ref,new = [stack.enter_context(TTFont(p)) for p in (v1,donor,font)]
        names = old.getGlyphOrder(); cmap = old.getBestCmap()
        if any(f.getGlyphOrder()!=names for f in (ref,new)):
            return {'passed':False,'errors':['glyph order differs; GID comparison aborted']}
        for tag in ('GSUB','GPOS','GDEF','cmap'):
            if old.reader[tag] != new.reader[tag]: structural.append(tag)
        if old['head'].unitsPerEm != new['head'].unitsPerEm: structural.append('unitsPerEm')
        if any(old['hmtx'][n][0] != new['hmtx'][n][0] for n in names): structural.append('advances')
        family = new['name'].getBestFamilyName()
        if family != FAMILY: errors.append('wrong display family')
        oldg,refg,newg = [{n:geometry(f,n) for n in names} for f in (old,ref,new)]
        direct = {n for n in names if oldg[n]!=refg[n] and not old['glyf'][n].isComposite()}
        inherited = {n for n in names if oldg[n]!=refg[n]} - direct
        if len(direct)!=55 or not {'comma.beng','hyphen.beng'} <= direct: errors.append('baseline not the expected 55 direct traces')
        scope = ({n for c,n in cmap.items() if scoped(c)} | {n for n in names if n.endswith('beng') and not n.endswith('.beng')})
        scope = {n for n in scope if refg[n] or oldg[n]}
        non_bengali = sorted(n for n in set(names)-scope if oldg[n]!=newg[n])
        lost = sorted(n for n in direct if oldg[n]!=newg[n])
        donor_same = sorted(n for n in scope if refg[n]==newg[n])
        empty = sorted(n for n in scope if not newg[n])
        rows = coverage.get('glyphs',[]); counts = Counter(r.get('glyph') for r in rows)
        manifest = {r.get('glyph'):r.get('status') for r in rows}
        if counts!=Counter(names): errors.append('coverage missing, extra or duplicate glyph rows')
        bad_status = sorted(n for n in names if manifest.get(n) not in STATUSES or
                            ((n in direct) != (manifest.get(n)=='v1-photo')) or
                            (manifest.get(n)=='unchanged' and oldg[n]!=newg[n]) or
                            (n in scope-direct-inherited and manifest.get(n)=='unchanged'))
        if bad_status: errors.append('inconsistent coverage declarations')
    if structural or non_bengali or lost or donor_same or empty: errors.append('font invariant failure (see named lists)')
    h1,h2 = hbfont(v1),hbfont(font)
    all_encoded = [chr(c) for c in sorted(cmap) if scoped(c)]
    letters = [c for c in all_encoded if unicodedata.category(c)=='Lo']
    consonants = [c for c in letters if 0x995<=ord(c)<=0x9b9 or ord(c) in (0x9dc,0x9dd,0x9df,0x9f0,0x9f1)]
    pairs = [a+'্'+b for a in consonants for b in consonants]
    digits = list('০১২৩৪৫৬৭৮৯')
    corpus = dict.fromkeys(all_encoded+pairs+WORDS+FOCUS+[SCHOOL,''.join(letters),''.join(digits)]+[a+s for a in consonants for s in 'িী'])
    reached,shape_fail,examples = set(),[],{}
    for text in corpus:
        a,b = shape(h1,text),shape(h2,text); gids = [row[0] for row in b]; reached.update(gids)
        if not gids or 0 in gids or a!=b: shape_fail.append(text)
        if text in WORDS+FOCUS+[SCHOOL]: examples[text] = [names[i] for i in gids]
    if shape_fail: errors.append('HarfBuzz missing glyph or changed GIDs/cluster/position')
    raster = [load_raster(p) for p in (v1,font)]
    renders = []; same_runs = []; visual_fail = []
    for group,seq in [('digits',digits),('letters',letters),('ligatures',['ক্ষ','জ্ঞ','ক্ত','ত্ত','ন্দ','শ্র']),('words',WORDS+[SCHOOL])]:
        for text in seq:
            m = render_delta(raster,text); glyphs = [names[r[0]] for r in shape(h2,text)]
            renders.append(dict(text=text,group=group,glyphs=glyphs,**m))
            if not m['changed_pixels']:
                same_runs.append(text)
                if any(n in scope-direct-inherited for n in glyphs): visual_fail.append(text)
    direct_rasters = [load_raster(p,True) for p in (donor,font)]
    invisible = []; blank_rasters = []; glyph_pixels = {}
    for i,n in enumerate(names):
        if n not in scope: continue
        m = render_delta(direct_rasters,chr(0xe000+i),True); glyph_pixels[n] = m['changed_pixels']
        if not m['changed_pixels']: invisible.append(n)
        if not m['ink_pixels'][1]: blank_rasters.append(n)
    if visual_fail or invisible or blank_rasters: errors.append('missing visible raster change or empty revised raster')
    return dict(passed=not errors,errors=errors,family=family,structural_failures=structural,
                scope_count=len(scope),v1_direct=sorted(direct),v1_inherited=sorted(inherited),lost_traces=lost,
                unchanged_donor=donor_same,empty_targets=empty,changed_non_bengali=non_bengali,invalid_status=bad_status,
                shape_failures=shape_fail,shaping=dict(cases=len(corpus),two_consonant_cases=len(pairs),
                    distinct_gids=len(reached),examples=examples),renders=renders,unchanged_render_exceptions=same_runs,
                unexpected_identical_runs=visual_fail,identical_donor_rasters=invisible,blank_revised_rasters=blank_rasters,
                glyph_pixels_changed_vs_donor_96px=glyph_pixels,
                interpretation='Exact outline and 96px raster differences test non-identity, not authorship or subjective handwriting similarity.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('v1','donor','font','coverage','out'): p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args(); result=audit(a.v1,a.donor,a.font,json.loads(a.coverage.read_text(encoding='utf-8')))
    a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'passed':result['passed'],'errors':result['errors'],'report':str(a.out)},ensure_ascii=False))
    return 0 if result['passed'] else 1

if __name__=='__main__': raise SystemExit(main())
