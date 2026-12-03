"""Regenerate the public README illustration. Uses only public type, never a photo.
Requires Pillow with RAQM and DejaVu fonts (pass --font-dir on non-Linux systems).
"""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]

def render(folder, dest):
    scale=2; w,h=1440,418
    im=Image.new('RGB',(w*scale,h*scale),'#f7f2df'); d=ImageDraw.Draw(im)
    def font(path,size): return ImageFont.truetype(str(path),size*scale,layout_engine=ImageFont.Layout.RAQM)
    def text(x,y,s,f,fill,**kw):d.text((x*scale,y*scale),s,font=f,fill=fill,**kw)
    def rect(coords,fill):d.rectangle(tuple(int(x*scale) for x in coords),fill=fill)
    def ln(points,c,weight=1): d.line(tuple(int(z*scale) for z in points),fill=c,width=max(1,round(weight*scale)))
    def mono(size):return font(folder/'DejaVuSansMono.ttf',size)
    def serif(size):return font(folder/'DejaVuSerif.ttf',size)
    def italic(size):return font(folder/'DejaVuSerif-Italic.ttf',size)
    paper='#f7f2df';ink='#203a31';deep='#103e34';mint='#c6e4cb';rust='#964525';grid='#cfcab5'
    rect((0,0,698,h),deep);rect((698,0,710,h),'#c9d8b8');rect((710,0,714,h),deep)
    ln((46,60,650,60),'#5d8373');text(48,28,'LIPI LAB   /   LETTERPRESS STUDIES',mono(16),mint,anchor='lt')
    text(43,82,'From pen',serif(89),paper,anchor='lt');text(41,182,'to type.',italic(90),mint,anchor='lt')
    ln((48,330,645,330),'#5d8373');text(48,355,'BANGLA  /  ENGLISH',mono(16),paper,anchor='lt');text(651,355,'ED. 01',mono(16),mint,anchor='rt')
    for yy in (103,166,229,292): ln((747,yy,1404,yy),grid)
    for xx in (787,1374):
        for yy in (103,292):ln((xx-7,yy,xx+7,yy),'#959e87');ln((xx,yy-7,xx,yy+7),'#959e87')
    text(763,33,'SPECIMEN  01',mono(16),ink,anchor='lt');text(1390,33,'BN  /  REGULAR',mono(16),rust,anchor='rt')
    face=font(ROOT/'BoichitroNotebookHand2-Regular.ttf',200); word='কলম';bbox=d.textbbox((0,0),word,font=face,language='bn');sw=bbox[2]-bbox[0];sh=bbox[3]-bbox[1];d.text(((1071*scale)-sw/2-bbox[0],(206*scale)-sh/2-bbox[1]),word,font=face,language='bn',fill=deep)
    rect((749,327,1401,329),ink);text(762,355,'BOICHITRO NOTEBOOK HAND 2',mono(16),ink,anchor='lt');text(1391,355,'PROOF A',mono(16),rust,anchor='rt');
    im=im.resize((w,h),Image.Resampling.LANCZOS);dest.parent.mkdir(parents=True,exist_ok=True);im.save(dest,optimize=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--font-dir',type=Path,default=Path('/usr/share/fonts/truetype/dejavu'));p.add_argument('--out',type=Path,default=ROOT/'docs/images/cover.png');a=p.parse_args();render(a.font_dir,a.out)
