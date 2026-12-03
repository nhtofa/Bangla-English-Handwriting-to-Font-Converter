"""Pin missing glyphs to the user's actual words; build a private photo comparison."""
import argparse, hashlib, json
from contextlib import ExitStack
from pathlib import Path
from typing import Any
from fontTools.ttLib import TTFont
from PIL import Image,ImageDraw,ImageFont
from audit_v2 import geometry,hbfont,shape,render_delta

WORDS='করেছে হয়েছে করেছেন প্রাকৃতিক নদীমাতৃক প্রভৃতি পৃথিবীর পৃথক লীলাভূমি সমভূমি ভারতভূমিতে জনগোষ্ঠী জাতিগোষ্ঠী সামাজিক ইঙ্গিত পূর্ণ মূল সমন্বয়ই সমন্বয়ের সমুদ্র বিস্তীর্ণ অপরূপ অঞ্চল বিশ্বের স্রোত স্মিথ'.split()
PHOTO_SHA='340cf00ef77099164cd139cb3e08577f1cffa4719ed99c8ba333e7043fa96594'
# Half-open pixel boxes measured on the unmodified, upright original. No cleaning or recoloring for this proof.
CROPS=(('হয়েছে',(333,329,385,347)),('পৃথক',(209,396,251,417)),('অপরূপ',(341,259,396,280)),('স্রোত',(188,504,228,523)),('অঞ্চল',(248,362,296,380)),('সমুদ্র',(326,189,370,210)))

def bn(path,size):return ImageFont.truetype(str(path),size,layout_engine=ImageFont.Layout.RAQM)
def check_words(base,old,new,statuses) -> dict[str, Any]:
    rows=[]; originally=set(); still=set(); evidence={'v1-photo','new-photo','photo-derived'}
    with ExitStack() as stack:
        ref,first,last=[stack.enter_context(TTFont(p)) for p in (base,old,new)]; sh1,sh2=hbfont(old),hbfont(new); raster=[bn(p,64) for p in (old,new)]
        for word in WORDS:
            a,b=shape(sh1,word),shape(sh2,word);ns=[last.getGlyphName(row[0]) for row in b];missing=sorted(n for n in set(ns) if geometry(first,n)==geometry(ref,n));originally.update(missing);unaltered=[n for n in missing if geometry(last,n)==geometry(ref,n)];still.update(unaltered)
            rows.append(dict(word=word,selected=ns,formerly_printed=missing,now={n:statuses.get(n,'unclassified') for n in missing},still_print=unaltered,layout_equal=a==b and not any(x[0]==0 for x in b),changed_pixels_64px=render_delta(raster,word)['changed_pixels']))
    return dict(passed=all(r['layout_equal'] and r['formerly_printed'] and r['changed_pixels_64px'] and not r['still_print'] and all(s in evidence for s in r['now'].values()) for r in rows),original_print_forms=sorted(originally),still_print=sorted(still),words=rows)

def proof(photo,old,new,out):
    if hashlib.sha256(photo.read_bytes()).hexdigest()!=PHOTO_SHA:raise ValueError('Not the reviewed source image')
    face='/usr/share/fonts/truetype/dejavu/DejaVuSans';ui=lambda size,bold=False: ImageFont.truetype(face+('-Bold' if bold else '')+'.ttf',size)
    im=Image.new('RGB',(940,1000),'#faf9f4');d=ImageDraw.Draw(im);ink='#172e43';muted='#456175';accent='#1b6c60';line='#cbd7d2';bg='#e6eeea';original=Image.open(photo).convert('RGB'); oldf,newf=bn(old,53),bn(new,53)
    def txt(pos,text,font,fill=ink):d.text(pos,text,font=font,fill=fill,anchor='lt')
    txt((38,28),'BENGALI  /  HANDWRITING STUDY 02',ui(17,True),accent);txt((36,66),'From the notebook to the font',ui(47,True));txt((39,135),'The same six words, enlarged from the page and typed in each version.',ui(21),muted)
    d.rectangle((24,185,915,236),fill=bg)
    for x,label in ((48,'Notebook photo'),(343,'First font'),(633,'Revised font')):txt((x,201),label,ui(20,True),accent)
    def textrow(word,y,fonts=(oldf,newf)):
        tops=[f.getbbox(word,anchor='ls',language='bn')[1] for f in fonts];bottoms=[f.getbbox(word,anchor='ls',language='bn')[3] for f in fonts];base_y=y+(82-min(tops)-max(bottoms))//2
        for x,f in zip((345,635),fonts):
            l,t,r,b=f.getbbox(word,anchor='ls',language='bn');assert r-l<=260 and t+base_y>=y+2 and b+base_y<=y+81,(word,l,t,r,b);d.text((x-l,base_y),word,font=f,fill=ink,anchor='ls',language='bn')
    for j,(word,box) in enumerate(CROPS):
        y=238+82*j; pic=original.crop(box);sc=min(4.0,57/pic.height,260/pic.width);pic=pic.resize((round(pic.width*sc),round(pic.height*sc)),Image.Resampling.LANCZOS);im.paste(pic,(49,y+(82-pic.height)//2));textrow(word,y);d.line((40,y+81,901,y+81),fill=line,width=1)
    d.rectangle((24,752,915,796),fill=bg);txt((46,766),'Where the page has no complete model',ui(18,True),accent)
    txt((48,827),'Bengali digits',ui(19),muted);textrow('০১২৩৪৫৬৭৮৯',797,(bn(old,40),bn(new,40)));txt((48,908),'Common conjuncts',ui(19),muted);textrow('ক্ষ  জ্ঞ  ক্ত',878,(bn(old,47),bn(new,47)))
    d.line((39,958,902,958),fill=line);txt((40,973),'Bottom rows are pen-style reconstructions, not handwriting samples from the photograph.',ui(16),muted)
    im.save(out)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    for k in ('donor','v1','font','coverage','photo','out','proof'):a.add_argument('--'+k,required=True,type=Path)
    v=a.parse_args();statuses={r['glyph']:r['status'] for r in json.loads(v.coverage.read_text(encoding='utf-8'))['glyphs']};report=check_words(v.donor,v.v1,v.font,statuses);v.out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print('notebook:',sum(r['changed_pixels_64px']>0 for r in report['words']),'/',len(report['words']),'words visibly revised;',len(report['original_print_forms']),'distinct previously printed shapes; remaining:',report['still_print']);assert report['passed'];proof(v.photo,v.v1,v.font,v.proof)
if __name__=='__main__':main()
