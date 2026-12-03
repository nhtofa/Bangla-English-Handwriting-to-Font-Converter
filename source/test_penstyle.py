"""Run with dyf-bengali Python; PEN_SPECIMEN=/path.png saves the proof."""
import json
import os
import unittest
from pathlib import Path
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw
import numpy as np
import cv2

ROOT = next((p for p in Path(__file__).resolve().parents if (p/'Working materials/coverage.json').exists()), None)
DONOR = Path.home()/'.hermes/skills/creative/draw-your-font/assets/bengali/NotoSansBengali-Regular.ttf'

class CalibrationTest(unittest.TestCase):
    def test_glyphs(self):
        import penstyle as ps
        donor = TTFont(DONOR)
        v1 = TTFont(ROOT/'BoichitroNotebookHand-Regular.ttf')
        source = {r['glyph'] for r in json.loads((ROOT/'Working materials/coverage.json').read_text())['changed']}
        profile = json.loads(json.dumps(ps.learn(donor, v1, source), allow_nan=False))
        self.assertEqual(len(profile['source_glyphs']),55)
        self.assertNotEqual(profile['traced']['widths'],profile['donor']['widths'])
        names = [donor.getBestCmap()[ord(c)] for c in 'ঘছফ০১২৩৪৫৬৭৮৯ঁঃ়্']+['kassabeng','janyabeng']
        sheet = Image.new('RGB',(5*190,4*125),'white'); draw = ImageDraw.Draw(sheet)
        for i,n in enumerate(names):
            src = donor['glyf'][n]; raw = src.compile(donor['glyf']); g = ps.make_glyph(donor,n,profile)
            self.assertEqual(src.compile(donor['glyf']),raw,n)
            self.assertNotEqual(g.compile(donor['glyf']),raw,n)
            self.assertEqual(g.numberOfContours,src.numberOfContours,n)
            self.assertEqual(tuple(getattr(g,k) for k in ('xMin','yMin','xMax','yMax')),tuple(getattr(src,k) for k in ('xMin','yMin','xMax','yMax')),n)
            masks=[ps._mask(ps._paths(x,donor['glyf']),src,0.40)[0] for x in (src,g)]
            self.assertEqual(ps._topology(masks[0]),ps._topology(masks[1]),n)
            self.assertGreater(np.count_nonzero(masks[0]!=masks[1])/np.count_nonzero(masks[0]|masks[1]),0.035,n)
            dx=i%5*190;dy=i//5*125
            for j,m in enumerate(masks):
                a = Image.fromarray(np.flipud(255-m)); a.thumbnail((90,97),Image.Resampling.LANCZOS);sheet.paste(a,(dx+j*92,dy))
            draw.text((dx,dy+98),n,fill='black')
        if os.environ.get('PEN_SPECIMEN'): sheet.save(os.environ['PEN_SPECIMEN'])

if __name__=='__main__': unittest.main()
