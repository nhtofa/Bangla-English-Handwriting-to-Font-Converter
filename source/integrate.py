"""Build a side-by-side revision without editing the original font or the donor."""
from __future__ import annotations
import argparse, collections,hashlib,json,sys,time
from pathlib import Path
from fontTools.ttLib import TTFont

FAMILY='Boichitro Notebook Hand 2';PS='BoichitroNotebookHand2-Regular';FILENAME=PS+'.ttf'
SKILL=Path('/root/.hermes/skills/creative/draw-your-font')
OLD=Path('/root/Hermes Agent/Boichitro Notebook Hand');BASE=SKILL/'assets/bengali/NotoSansBengali-Regular.ttf'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def original_names(coverage):return {r['glyph'] for r in json.loads(coverage.read_text(encoding='utf-8'))['changed']}
def scope_names(f):
    cmap=f.getBestCmap(); chars={v for cp,v in cmap.items() if 0x0980<=cp<=0x09fe or cp in (0x0964,0x0965)};g=f['glyf'];return {n for n in f.getGlyphOrder() if (n in chars or (n.endswith('beng') and not n.endswith('.beng'))) and g[n].numberOfContours!=0}

def effective(f,n):
    coords,ends,flags=f['glyf'][n].getCoordinates(f['glyf']);return (tuple((round(x*64),round(y*64)) for x,y in coords),tuple(ends),tuple(v&129 for v in flags))

def box(g):return tuple(getattr(g,k) for k in ('xMin','yMin','xMax','yMax'))

def rename(f,uid):
    tab=f['name']; ids={1:FAMILY,2:'Regular',3:PS+';2.000;'+uid,4:FAMILY+' Regular',5:'Version 2.000',6:PS,10:'Bengali notebook-hand adaptation. Original pen outlines and handwritten components are preserved; unsampled Bengali forms are reconstructions. Based on Noto Sans Bengali Regular 2.002. See the coverage note for provenance.',16:FAMILY,17:'Regular'}
    tab.names=[r for r in tab.names if r.nameID not in ids and r.nameID not in (18,20,21,22,25)]
    for k,v in ids.items():tab.setName(v,k,3,1,0x409)
    f['head'].fontRevision=2.0

def unpack_photo(photo):
    directory=photo.parent;content=json.loads(photo.read_text(encoding='utf-8'));assert content['photo_sha256']=='340cf00ef77099164cd139cb3e08577f1cffa4719ed99c8ba333e7043fa96594'; rows=content['glyphs'];assert len({r['glyph'] for r in rows})==len(rows)
    for r in rows:
        p=(directory/r['image']).resolve();assert p.is_relative_to(directory.resolve()) and sha(p)==r['sha256'];assert r['status'] in ('new-photo','photo-derived');yield r,p

def assemble(photo,out,base=BASE,prev=OLD/'BoichitroNotebookHand-Regular.ttf',prior=OLD/'Working materials/coverage.json'):
    from penstyle import learn,make_glyph
    from reuse import borrow
    sys.path.insert(0,str(SKILL/'scripts'));from bn_build import trace
    assert sha(base)=='dd9756e276a7c74dcdd24835473105288ee68bec60f2a06376b01a7cbf209fe1';assert sha(prev)=='6c7a5cb843c701423b1ee040c45526e934c1d179917e93a77c94849b36071acd'
    assert not out.exists() or not any(out.iterdir()),'use a fresh directory';out.mkdir(exist_ok=True,parents=True);started=time.perf_counter()
    with TTFont(base,recalcTimestamp=False) as donor, TTFont(prev,recalcTimestamp=False) as old,TTFont(prev,recalcTimestamp=False) as cur:
        orig=old['glyf'];dg=donor['glyf'];g=cur['glyf'];oldnames=original_names(prior);assert len(oldnames)==55
        names=old.getGlyphOrder();scope=scope_names(donor);cmap=donor.getBestCmap();codes=collections.defaultdict(list)
        for cp,name in cmap.items():codes[name].append(f'U+{cp:04X}')
        record={};photos=set(oldnames)
        for n in oldnames:record[n]=dict(glyph=n,status='v1-photo',basis='unchanged original photographic outline')
        for r,p in unpack_photo(photo):
            n=r['glyph'];assert n in scope and n not in record
            outline=trace(p,dg[n],smooth=1.15,weight=-1);assert outline.numberOfContours>0 and box(outline)==box(dg[n]);g[n]=outline;photos.add(n)
            record[n]=dict(glyph=n,status=r['status'],basis=r['method'],source_word=r['word'],reading=r['label'])
        print(f'Loaded {len(photos)} retained or newly reviewed photographic sources.',flush=True)
        p=learn(donor,old,oldnames);(out/'pen-profile.json').write_text(json.dumps(p,ensure_ascii=False,indent=2,allow_nan=False)+'\n');
        for n in names:
            if n in record:continue
            if n not in scope:
                record[n]=dict(glyph=n,status='unchanged',basis='outside Bengali lettering scope or non-drawing control');continue
            if g[n].isComposite():
                record[n]=dict(glyph=n,status='component-built',basis='original component placement uses revised pen outlines',sources=[c.glyphName for c in g[n].components]);continue
            borrowed=borrow(donor,cur,n,photos)
            if borrowed is not None:
                outline,refs,detail=borrowed;assert refs and set(refs)<=photos,(n,refs);st='photo-derived';desc=detail
            else:
                outline=make_glyph(donor,n,p);refs=[];st='style-matched';desc='reconstructed from a conventional Bengali skeleton with the pen profile calibrated on photographed forms'
            assert outline.numberOfContours>0 and box(outline)==box(dg[n]),(n,box(outline),box(dg[n]));g[n]=outline
            record[n]=dict(glyph=n,status=st,basis=desc,**({'sources':refs} if refs else {}))
        # Read genuine decomposed geometry, not just changed tables or advances.
        errors=[n for n in sorted(scope) if effective(donor,n)==effective(cur,n)];assert not errors,('unchanged Bengali effective outlines',errors)
        changes_from_v1=[n for n in names if effective(cur,n)!=effective(old,n)];assert set(changes_from_v1)<=scope
        for n in oldnames:assert g[n].compile(g,recalcBBoxes=False)==orig[n].compile(orig,recalcBBoxes=False),n
        assert all(cur['hmtx'][n]==old['hmtx'][n] for n in names)
        digest=hashlib.sha256();direct_record_delta=[]
        for n in names:
            if g[n].compile(g,recalcBBoxes=False)!=orig[n].compile(orig,recalcBBoxes=False):direct_record_delta.append(n)
            if n in scope:digest.update(n.encode()+b'\x00'+g[n].compile(g,recalcBBoxes=False))
            rr=record[n];rr['bengali_scope']=n in scope;rr['codepoints']=codes[n];rr['render_geometry_changed_from_v1']=n in changes_from_v1
        rename(cur,digest.hexdigest()[:16]);cur.save(out/FILENAME)
        counts=collections.Counter(a['status'] for a in record.values());scope_counts=collections.Counter(record[n]['status'] for n in scope);report=dict(format='boichitro-coverage-2',family=FAMILY,font_sha256=sha(out/FILENAME),previous_sha256=sha(prev),donor_sha256=sha(base),glyph_count=len(names),scope_count=len(scope),scope_counts=scope_counts,all_counts=counts,effective_differences_from_v1=len(changes_from_v1),changed_simple_or_native_records=len(direct_record_delta),glyphs=[record[n] for n in names]);(out/'coverage.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print('Coverage',dict(counts),'Bengali',dict(scope_counts),'new effective geometries',len(changes_from_v1),'in',round(time.perf_counter()-started,1),'seconds',flush=True)
    return out/FILENAME
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--photo',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);ar=ap.parse_args();print(assemble(ar.photo,ar.out))
