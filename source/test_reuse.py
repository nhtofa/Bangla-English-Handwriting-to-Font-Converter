import json
import unittest
from pathlib import Path
from io import BytesIO

import uharfbuzz as hb
from fontTools.ttLib import TTFont
from reuse import borrow

ROOT = next(p for p in Path(__file__).resolve().parents if (p/'Working materials/coverage.json').exists())
V1 = ROOT/'BoichitroNotebookHand-Regular.ttf'
BASE = Path.home()/'.hermes/skills/creative/draw-your-font/assets/bengali/NotoSansBengali-Regular.ttf'

def box(g): return g.xMin, g.yMin, g.xMax, g.yMax

def run(font, text):
    out = BytesIO(); font.save(out)
    f = hb.Font(hb.Face(out.getvalue())); b = hb.Buffer(); b.add_str(text); b.guess_segment_properties(); hb.shape(f,b)
    return [(font.getGlyphName(i.codepoint), tuple(p.position)) for i,p in zip(b.glyph_infos,b.glyph_positions)]

class TestReuse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = TTFont(BASE); cls.c = TTFont(V1)
        cls.photos = {r['glyph'] for r in json.loads((ROOT/'Working materials/coverage.json').read_text())['changed']}

    def get(self, name, sources=None):
        self.assertIsNotNone(borrow, 'reuse.borrow not implemented')
        got = borrow(self.d,self.c,name,self.photos if sources is None else sources)
        self.assertIsNotNone(got,name)
        glyph, names, note = got
        self.assertTrue(names and note); self.assertEqual(box(glyph),box(self.d['glyf'][name]))
        return glyph,names

    def test_i_arch_does_not_scale_stem_or_tip(self):
        for v in ('short','1','2','3','4'):
            n='ivowelsign'+v+'beng'; g,names=self.get(n); s=self.c['glyf']['ivowelsignbeng']
            self.assertEqual(names,['ivowelsignbeng']); self.assertEqual(g.flags,s.flags)
            self.assertEqual(list(g.endPtsOfContours),list(s.endPtsOfContours))
            for (x,y),(xx,yy) in zip(s.coordinates,g.coordinates):
                self.assertEqual(y,yy)
                if y<=622: self.assertEqual(x,xx)
                if x>s.xMax-45: self.assertEqual(xx-x,g.xMax-s.xMax)
            self.assertEqual(self.get(n)[0].coordinates,g.coordinates)
        g,_=self.get('iivowelsignshortbeng'); s=self.c['glyf']['iivowelsignbeng'];self.assertEqual(g.flags,s.flags)
        self.assertEqual([(x,y) for x,y in g.coordinates if x>=0],[(x,y) for x,y in s.coordinates if x>=0])

    def test_u_variants_move_attachment_not_lower_bowl(self):
        for stem in ('uvowelsign','uuvowelsign'):
            src=stem+'beng'; s=self.c['glyf'][src]
            for k in ('long','lower','tall'):
                g,names=self.get(stem+k+'beng',{src});self.assertEqual(names,[src]); self.assertEqual(s.flags,g.flags)
                self.assertEqual([(x,y-s.yMin) for x,y in s.coordinates if y<-75],[(xx,yy-g.yMin) for (x,y),(xx,yy) in zip(s.coordinates,g.coordinates) if y<-75])
        g,names=self.get('uinterpolatelowerbeng'); self.assertEqual(names,['uvowelsignbeng'])

    def test_initial_marks_gain_handwritten_left_join(self):
        for pre in ('e','ai'):
            src=pre+'vowelsigninibeng';g,names=self.get(pre+'vowelsignbeng',{src,'ivowelsignbeng'})
            s=self.c['glyf'][src];self.assertEqual(set(names),{src,'ivowelsignbeng'})
            self.assertEqual(list(g.coordinates[:len(s.coordinates)]),list(s.coordinates));self.assertEqual(g.numberOfContours,s.numberOfContours+1)

    def test_au_uses_witnessed_o_body_and_ai_crest(self):
        glyph,names=self.get('aubeng')
        self.assertEqual(set(names),{'obeng','aibeng'})
        from vowel_parts import field
        import numpy as np
        masks=[field(x,self.c['glyf'])>0 for x in (glyph,self.c['glyf']['obeng'],self.c['glyf']['aibeng'])]
        g,o,ai=masks; lower=slice(0,170); upper=slice(365,None)
        for chunk,source in ((lower,o),(upper,ai)):
            inter=(g[chunk]&source[chunk]).sum(); union=(g[chunk]|source[chunk]).sum()
            self.assertGreater(inter/union,.90)
        self.assertIsNone(borrow(self.d,self.c,'aubeng',{'obeng'}))

    def test_double_danda_repeats_the_notebook_stroke(self):
        glyph,names=self.get('dbldandadeva')
        self.assertEqual(names,['dandadeva'])
        slash=self.c['glyf']['dandadeva']
        n=len(slash.coordinates)
        self.assertEqual(list(glyph.coordinates[:n]),list(slash.coordinates))
        self.assertEqual(list(glyph.coordinates[n:]),[(x+220,y) for x,y in slash.coordinates])
        self.assertIsNone(borrow(self.d,self.c,'dbldandadeva',set()))

    def test_squish_and_exclusions(self):
        g,names=self.get('natasquishbeng');self.assertEqual(names,['natabeng']);self.assertEqual(g.flags,self.c['glyf']['natabeng'].flags)
        for n in ('iivowelsignaltbeng','ivowelsigncandrabindbeng','uvowelsignlowbeng','katabeng','space','not-a-record'):
            self.assertIsNone(borrow(self.d,self.c,n,self.photos),n)
        self.assertIsNone(borrow(self.d,self.c,'ivowelsign1beng',set()))

    def test_shaped_words_before_and_after(self):
        words=['ভিন্ন','শক্তি']; f=TTFont(V1); before=[run(f,t) for t in words]
        self.assertIn('ivowelsignbeng',[n for n,_ in before[0]]);self.assertIn('ivowelsign1beng',[n for n,_ in before[1]])
        old=f['glyf']['ivowelsign1beng'].coordinates;g,_=self.get('ivowelsign1beng');f['glyf']['ivowelsign1beng']=g
        self.assertNotEqual(g.coordinates,old);self.assertEqual(before,[run(f,t) for t in words])

if __name__=='__main__': unittest.main()
