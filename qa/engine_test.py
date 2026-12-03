"""Independent binary, shaping, and FreeType raster checks. Run directly."""
import json
from collections import Counter
from io import BytesIO
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
import unicodedata
import unittest

from fontTools.ttLib import TTFont
from PIL import ImageFont
import uharfbuzz as hb

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / 'web/font'


def shape(blob, text):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    buf.flags = hb.BufferFlags.DO_NOT_INSERT_DOTTED_CIRCLE
    hb.shape(hb.Font(hb.Face(blob)), buf)
    return [(i.codepoint, i.cluster, p.x_advance, p.y_advance, p.x_offset, p.y_offset)
            for i, p in zip(buf.glyph_infos, buf.glyph_positions)]


class Engine(unittest.TestCase):
    def test_foundation_and_selector(self):
        self.assertTrue((FONT/'starter.ttf').is_file(), 'static template must ship')
        src = (FONT/'starter.ttf').read_bytes()
        font = TTFont(BytesIO(src)); targets = json.loads((FONT/'targets.json').read_text())
        self.assertEqual(len(font.getBestCmap()), 444); self.assertEqual(len(font.getGlyphOrder()), 730)
        self.assertNotIn('fvar', font)
        texts = {t['text'] for t in targets}; self.assertTrue(set('কখগঘঙহঅআঋ১২৩০aAzZ09ািং') | {'ক্ষ','জ্ঞ'} <= texts)
        for key in ('id','text'):
            self.assertEqual(len({t[key] for t in targets}), len(targets))
        for t in targets:
            self.assertEqual([g[0] for g in shape(src, t['text'])], [t['id']], t)
            if unicodedata.category(t['text'][0]).startswith('M'):
                self.assertIn('◌', t['label'])
        print('Selectable targets:', Counter(t['script'] for t in targets), 'conjuncts:',sum('্' in t['text'] and len(t['text'])>1 for t in targets))

    def test_mixed_export(self):
        self.assertTrue((ROOT/'web/engine.mjs').is_file(), 'browser engine must ship')
        src = (FONT/'starter.ttf').read_bytes(); f = TTFont(BytesIO(src)); order = f.getGlyphOrder()
        extra = next(f.getGlyphID(n) for n in order if f['glyf'][n].isComposite() and n not in [order[shape(src,t)[0][0]] for t in ('A','ক','ক্ষ')])
        with TemporaryDirectory() as d:
            out = Path(d)/'mixed.ttf'
            all_path = Path(d)/'all.ttf'
            subprocess.run(['node',ROOT/'qa/engine.mjs',out,str(extra),all_path],check=True)
            data = out.read_bytes(); all_font = TTFont(all_path,checkChecksums=2)
            all_targets = json.loads((FONT/'targets.json').read_text()); raster = ImageFont.truetype(str(all_path),48)
            for t in all_targets:
                self.assertEqual(all_font['glyf'][order[t['id']]].numberOfContours,2,t)
                self.assertGreater(sum(raster.getmask(t['text'])),0,t)
            all_font.close()
        g = TTFont(BytesIO(data), checkChecksums=2); self.assertEqual(order,g.getGlyphOrder())
        self.assertEqual(sum(x[0] for x in struct.iter_unpack('>I',data)) & 0xffffffff,0xB1B0AFBA)
        for tag in f.reader.keys():
            if tag not in {'head','loca','name','glyf','maxp'}:
                self.assertEqual(f.reader[tag],g.reader[tag],tag)
        edited = {shape(src,t)[0][0] for t in ['A','ক','ক্ষ']} | {extra}
        for i,n in enumerate(order):
            a,b=f['glyf'][n],g['glyf'][n]
            if i in edited:
                self.assertEqual(b.numberOfContours,2)
                self.assertEqual([getattr(a,k) for k in ('xMin','yMin','xMax','yMax')],[getattr(b,k) for k in ('xMin','yMin','xMax','yMax')]); self.assertEqual(len(b.coordinates),263 if n=='A' else 8)
            else:
                self.assertEqual(a.compile(f['glyf'],recalcBBoxes=False),b.compile(g['glyf'],recalcBBoxes=False),n)
        for t in ['ক্ষ','ক','A','জ্ঞ','কর্মী','দৃষ্টি','একটি বাক্য','Hand 019']:
            self.assertEqual(shape(src,t),shape(data,t),t)
        for t in ['A','ক','ক্ষ']:
            def mask(blob): return bytes(ImageFont.truetype(BytesIO(blob),72).getmask(t))
            self.assertNotEqual(mask(src),mask(data)); self.assertGreater(sum(mask(data)),0)
        a_mask = ImageFont.truetype(BytesIO(data),72).getmask('A'); w,h = a_mask.size
        self.assertEqual(a_mask[(h//2)*w + w//2], 0, 'counter must stay transparent')
        self.assertGreater(a_mask[(h//2)*w + w//10], 200, 'left stroke must stay solid')
        for t in json.loads((FONT/'targets.json').read_text()):
            self.assertEqual(shape(src,t['text']),shape(data,t['text']),t)
        for tag in g.reader.keys(): g.reader[tag]  # strict table checksum validation
        self.assertEqual(g['name'].getDebugName(1),'Ink বাংলা'); self.assertNotIn('Noto',g['name'].getDebugName(6))
        self.assertIn((FONT/'OFL.txt').read_text().strip(),g['name'].getDebugName(13)); self.assertIn('Noto Project Authors',g['name'].getDebugName(0))
        maxima = ['maxPoints','maxContours','maxCompositePoints','maxCompositeContours','maxComponentDepth','maxComponentElements']
        recorded = [getattr(g['maxp'],k) for k in maxima]; g['maxp'].recalc(g)
        for k,v in zip(maxima,recorded): self.assertGreaterEqual(v,getattr(g['maxp'],k),k)


if __name__ == '__main__': unittest.main()
