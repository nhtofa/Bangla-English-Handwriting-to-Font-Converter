"""Additional attested notebook forms. No paths are invented or redrawn by hand.
Supply --atlas-dir containing the v1 acquisition helpers and strength.npy,
--photo the unchanged input, --out a new private project folder. Crops plus
manifest suffice for subsequent font builds, without the source photo.
"""
import sys,json,hashlib,argparse
from pathlib import Path
from functools import lru_cache
import cv2,numpy as np
from PIL import Image,ImageFont,ImageDraw
import uharfbuzz as hb
from fontTools.ttLib import TTFont

# Target, reading, citation word, physical row, threshold, strong components,
# classification. IDs refer to this photo and the v1 rectified row mask only.
PICKS=[
('chabeng','ছ','হয়েছে',9,61,[35],'new-photo'),
('rvocalicvowelsignbeng','◌ৃ','পৃথক',11,73,[93],'new-photo'),
('uuvowelsignbeng','◌ূ','মূল',16,61,[28,36,44],'new-photo'),
('ruubeng','রূ','অপরূপ',7,42,[31,41],'new-photo'),
('nababeng','ন্ব','সমন্বয়ের',16,52,[30],'new-photo'),
('sarabeng','স্র','স্রোত',14,61,[19],'new-photo'),
('shababeng','শ্ব','বিশ্বের',12,52,[28],'new-photo'),
('nyacabeng','ঞ্চ','অঞ্চল',10,73,[33,39,50,79],'new-photo'),
('ivowelsign1beng','◌ি','ইঙ্গিত',11,61,[20,56],'new-photo'),
('nuktabeng','◌়','ভারতীয়',14,42,[34],'photo-derived'),
('ssatthabeng','ষ্ঠ','জনগোষ্ঠী',2,52,[3,52],'photo-derived'),
('satabeng','স্ত','বিস্তীর্ণ',6,61,[10,20,58],'photo-derived'),
('darabeng','দ্র','সমুদ্র',5,42,[24],'photo-derived'),
('samabeng','স্ম','স্মিথ',16,42,[3],'photo-derived'),
('ivowelsign2beng','◌ি','স্মিথ',16,42,[3],'photo-derived'),
('uuvowelsigntallbeng','◌ূ','ভারতভূমিতে',10,42,[22],'photo-derived'),
]

def separation(name,x,y):
 # Disentangle only named, visually reviewed shared joins in a local working
 # copy. No invented pixels. Report these as adaptations, never as direct.
 if name=='darabeng':return (x>=352.25)&((y<204.2)|(x>358.0))
 if name=='samabeng':return (y>=582.93)&(x>=264.2)
 if name=='ivowelsign2beng':return (y<582.45)|((x>=260.95)&(x<263.95))
 if name=='uuvowelsigntallbeng':return (y>=371.45)&(x>=135.0)
 if name=='satabeng':return y>=225.04
 return True

NOTES={'nuktabeng':'dot selected from photographed য়', 'ssatthabeng':'ষ্ঠ body separated from the adjoining short ī-kār', 'satabeng':'স্ত body below the shared headstroke with ī-kār', 'darabeng':'trailing দ্র separated at its shared headstroke without borrowing the preceding উ-কার', 'samabeng':'স্ম body segmented at the shared ি headstroke', 'ivowelsign2beng':'Contextual ি arch and stem separated from স্মি at the shared headstroke', 'uuvowelsigntallbeng':'lower long-ূ loop and tail separated at the join with ভ'}

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def trim(im):
 a=np.asarray(im.convert('L'));x,y,w,h=cv2.boundingRect((a<165).astype('uint8'));return im.crop((max(0,x-2),max(0,y-2),min(im.width,x+w+2),min(im.height,y+h+2)))

def fit(im,w,h):
 s=min(w/im.width,h/im.height);return im.resize((max(1,round(s*im.width)),max(1,round(s*im.height))),Image.Resampling.LANCZOS)

def run(atlas,photo,donor,out):
 sys.path.insert(0,str(atlas));from components import rowmask,S,X0
 assert sha(photo)=='340cf00ef77099164cd139cb3e08577f1cffa4719ed99c8ba333e7043fa96594', 'not the reviewed source'
 orig=Image.open(photo).convert('RGB');rm=lru_cache(None)(rowmask);don=TTFont(donor);of=don.getGlyphOrder();hf=hb.Font(hb.Face(donor.read_bytes()));out.mkdir(exist_ok=False,parents=True);(out/'crops').mkdir();records=[];u=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14);bn=ImageFont.truetype(str(donor),23,layout_engine=ImageFont.Layout.RAQM);bw=810;rh=108;panel=Image.new('RGB',(bw,rh*((len(PICKS)+1)//2)+32),'#faf8f1');d=ImageDraw.Draw(panel);d.text((12,6),'Untouched local photo fragment  →  selected photographic ink',font=u,fill='#29435e');
 for i,(key,label,word,row,th,picks,kind) in enumerate(PICKS):
  b=hb.Buffer();b.add_str(word);b.guess_segment_properties();b.language='bn';hb.shape(hf,b);sequence=[of[z.codepoint] for z in b.glyph_infos];assert key in sequence or key=='nuktabeng' and 'yyabeng' in sequence,(key,sequence)
  _,ids,_,top,strength=rm(row,th);iscore=np.isin(ids,picks);assert all(np.sum(ids==x)>0 for x in picks);x,y,w,h=cv2.boundingRect(iscore.astype('uint8'));l,t=max(0,x-4*S),max(0,y-4*S);r,b=min(ids.shape[1],x+w+4*S),min(ids.shape[0],y+h+4*S);core=iscore[t:b,l:r];other=(ids[t:b,l:r]!=0)&~core;fg=cv2.distanceTransform((~core).astype('uint8'),cv2.DIST_L2,cv2.DIST_MASK_PRECISE);bg=cv2.distanceTransform((~other).astype('uint8'),cv2.DIST_L2,cv2.DIST_MASK_PRECISE) if other.any() else np.full(core.shape,999.);region=(fg<=bg)&(fg<=1.12*S);level=min(max(th-18,31.),44.);soft=np.clip((strength[t:b,l:r]-level+8.)/16.,0,1)*region;crop=Image.fromarray(np.uint8(np.rint(255-255*soft)));name=f'crops/{key}.png';crop.save(out/name);box=[int(np.floor(X0+x/S)),int(np.floor(top+y/S)),int(np.ceil(X0+(x+w)/S)),int(np.ceil(top+(y+h)/S))];x0,y0,x1,y1=box
  if key in NOTES and key!='nuktabeng':
   iy,ix=np.indices(soft.shape);gx=X0+(l+ix+.5)/S;gy=top+(t+iy+.5)/S;soft*=separation(key,gx,gy);crop=Image.fromarray(np.uint8(np.rint(255-255*soft)));crop.save(out/name);ax,ay,ww,hh=cv2.boundingRect((soft>.47).astype('uint8'));assert ww and hh;box=[int(np.floor(X0+(l+ax)/S)),int(np.floor(top+(t+ay)/S)),int(np.ceil(X0+(l+ax+ww)/S)),int(np.ceil(top+(t+ay+hh)/S))];x0,y0,x1,y1=box
  records.append(dict(glyph=key,label=label,status=kind,word=word,row=row,source_xyxy=box,seed_level=th,component_ids=picks,image=name,sha256=sha(out/name),method=NOTES.get(key,'direct selected pen components in cited word')))
  xx=i%2*405;yy=32+i//2*rh;d.text((xx+7,yy+1),f'{i+1}. {key}',font=u,fill='#27394e');d.text((xx+185,yy-2),f'{label}  /  {word}',font=bn,fill='#193651',language='bn');pic=fit(orig.crop((x0-3,y0-3,x1+3,y1+3)).resize(((x1-x0+6)*7,(y1-y0+6)*7),Image.Resampling.LANCZOS),130,67);panel.paste(pic,(xx+36+(122-pic.width)//2,yy+31+(67-pic.height)//2));sample=fit(trim(crop),120,63);panel.paste(sample,(xx+219+(120-sample.width)//2,yy+32+(64-sample.height)//2));d.line((xx,yy+rh-1,xx+400,yy+rh-1),fill='#cbc8bc')
 panel.save(out/'source-review.png');(out/'photo.json').write_text(json.dumps({'photo_sha256':sha(photo),'glyphs':records},ensure_ascii=False,indent=2)+'\n');print(f'{len(records)} reviewed candidate pen shapes in {out}')
if __name__=='__main__':
 p=argparse.ArgumentParser();[p.add_argument('--'+k,required=True,type=Path) for k in ('atlas-dir','photo','donor','out')];a=p.parse_args();run(a.atlas_dir,a.photo,a.donor,a.out)
