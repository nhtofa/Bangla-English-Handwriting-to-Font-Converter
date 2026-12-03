"""Rebuild the public static starter. Only fetch the two pinned public inputs."""
import hashlib
import json
import string
import unicodedata
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
import uharfbuzz as hb

DEST = Path(__file__).resolve().parents[1] / 'web/font'
BASE = 'https://raw.githubusercontent.com/google/fonts/659809eda7ec80537c26fcc286990c183a71dab0/ofl/notosansbengali/'
FAMILY = 'Duplex Script Starter'
CONJUNCTS = 'ক্ষ জ্ঞ ঙ্ক ঙ্গ চ্ছ ঞ্চ ঞ্জ ট্ট ড্ড ণ্ড ত্ত ত্র দ্দ দ্ধ দ্ব দ্ম ন্ত ন্দ ন্ধ ন্ন প্ত প্প ব্দ ব্ধ ব্ব ম্প ম্ব ম্ম ল্ল শ্চ শ্ব ষ্ক ষ্ট ষ্ঠ ষ্ণ স্ক স্ত স্থ স্ন স্প স্ব হ্ন হ্ম শ্র ক্র গ্র প্র ব্র ভ্র দ্র ধ্র ফ্র ক্ল গ্ল প্ল ব্ল'.split()


def fetch(name, digest):
    with urlopen(BASE+name, timeout=45) as response: data = response.read()
    if hashlib.sha256(data).hexdigest() != digest: raise ValueError(f'Unexpected SHA-256: {name}')
    return data


def targets(data, font):
    shaper = hb.Font(hb.Face(data)); used = set(); rows = []
    bn = [chr(cp) for cp in sorted(font.getBestCmap()) if 0x0980 <= cp <= 0x09ff] + ['।','॥'] + CONJUNCTS
    for script, texts in [('bn',bn),('en',string.ascii_uppercase+string.ascii_lowercase+string.digits+string.punctuation)]:
        for text in texts:
            buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
            buf.flags = hb.BufferFlags.DO_NOT_INSERT_DOTTED_CIRCLE
            hb.shape(shaper,buf); ids = [i.codepoint for i in buf.glyph_infos]
            if len(ids) != 1 or not ids[0] or ids[0] in used: continue
            glyph = font['glyf'][font.getGlyphName(ids[0])]
            if not glyph.numberOfContours: continue
            used.add(ids[0]); mark = unicodedata.category(text[0]).startswith('M')
            rows.append(dict(id=ids[0],text=text,label=('◌' if mark else '')+text,script=script))
    return rows


def main():
    source = fetch('NotoSansBengali%5Bwdth,wght%5D.ttf','dcd42978094e584a849c84a51450eeac40c8826057d566ea6d4b9627a403a05a')
    ofl = fetch('OFL.txt','754f0e221aa7d5a915489f3bf1f20fe53ddc35ab2834a4d91656d78f9622de70')
    font = TTFont(BytesIO(source), recalcTimestamp=False)
    instantiateVariableFont(font,{'wdth':100,'wght':400},inplace=True)
    name = font['name']; ps = FAMILY.replace(' ','')+'-Regular'
    for id_ in [1,2,3,4,6,7,11,13,16,17,18,21,22,25]: name.removeNames(nameID=id_)
    attrs = {1:FAMILY,2:'Regular',3:'1.000;STUD;'+ps,4:FAMILY+' Regular',5:'Version 1.000',6:ps,
             10:'Static derivative with outlines by the Noto Project Authors. Original design: Universal Thirst.',
             13:ofl.decode('utf-8'),14:'https://openfontlicense.org'}
    for k,v in attrs.items(): name.setName(v,k,3,1,0x409)
    font['head'].fontRevision = 1.0
    data = BytesIO(); font.save(data); blob = data.getvalue(); rows = targets(blob,font)
    DEST.mkdir(parents=True,exist_ok=True)
    for file, payload in [('starter.ttf',blob),('OFL.txt',ofl),('targets.json',(json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode())]:
        (DEST/file).write_bytes(payload); print(hashlib.sha256(payload).hexdigest(),file)


if __name__ == '__main__': main()
