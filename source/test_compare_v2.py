import base64
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

SCRIPT = Path(__file__).with_name('compare_v2.py')
OLD = Path(os.environ.get('V1_TTF', '/root/Hermes Agent/Boichitro Notebook Hand/BoichitroNotebookHand-Regular.ttf'))
DONOR = Path(os.environ.get('DONOR_TTF', '/root/.hermes/skills/creative/draw-your-font/assets/bengali/NotoSansBengali-Regular.ttf'))


class Specimen(unittest.TestCase):
    def generate(self, old, new, root):
        return subprocess.run([sys.executable, str(SCRIPT), '--old', str(old), '--new', str(new), '--out', str(root/'comparison.png'), '--html', str(root/'Try-the-font.html')], capture_output=True, text=True)

    def test_rejects_duplicate_and_corrupt_fonts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad = root/'bad.ttf'
            bad.write_bytes(b'not a font')
            for new, msg in [(OLD, 'different'), (bad, 'font')]:
                result = self.generate(OLD, new, root)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(msg, result.stderr.lower())
                self.assertFalse((root/'comparison.png').exists())
                self.assertFalse((root/'Try-the-font.html').exists())

    def test_real_pair_font_payload_and_unclipped_ink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = self.generate(OLD, DONOR, root)
            self.assertEqual(result.returncode, 0, result.stderr)
            import compare_v2 as sheet
            html = (root/'Try-the-font.html').read_text()
            self.assertEqual(base64.b64decode(re.search(r'data:font/ttf;base64,([A-Za-z0-9+/=]+)', html)[1], validate=True), DONOR.read_bytes())
            for phrase in ("id='sample'", "lang='bn'", "contenteditable='plaintext-only'", 'Boichitro Notebook Hand 2', 'width=device-width'):
                self.assertIn(phrase, html)
            self.assertNotRegex(html, r'https?://|local\(')
            image = Image.open(root/'comparison.png').convert('L')
            content = ' '.join(t for _, lines in sheet.ROWS for t in lines)
            for word in ('হয়েছে', 'পৃথক', 'অপরূপ', 'সমুদ্র'):
                self.assertIn(word, content, 'The repair must be shown in real notebook words, not only an unchanged control.')
            for form in 'ঘ ঙ ছ ঝ ট ঠ ড ঢ ফ ঔ ক্ষ জ্ঞ ক্ত স্ব ণ্ড'.split() + list('০১২৩৪৫৬৭৮৯'):
                self.assertIn(form, content)
            for column, path in enumerate((OLD, DONOR)):
                for text, size, x, y, box in sheet.placements(OLD, DONOR, column):
                    # Independent, oversized white mask: ink must lie inside its cell
                    # and match every pixel drawn by the selected font at this position.
                    ref = Image.new('L', (image.width+400, image.height+400), 255)
                    font = ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)
                    ImageDraw.Draw(ref).text((x+200,y+200),text, font=font, fill=sheet.INK, anchor='ls', language='bn')
                    extent = tuple(i-200 for i in ImageChops.invert(ref).getbbox())
                    l,t,r,b = box
                    self.assertTrue(l < extent[0] < extent[2] < r and t < extent[1] < extent[3] < b, (text, extent, box))
                    self.assertIsNone(ImageChops.difference(ref.crop(tuple(i+200 for i in box)),image.crop(box)).getbbox(),text)


if __name__ == '__main__':
    unittest.main()
