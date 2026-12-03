"""Public visitor entry points and immutable downloadable specimen. Stdlib only."""
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import re, unittest

ROOT = Path(__file__).resolve().parents[1]
TITLE = 'Bangla English Handwriting to Font Converter'
SLUG = TITLE.replace(' ', '-')
LIVE = f'https://nhtofa.github.io/{SLUG}/'

class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(); self.nodes=[]; self.feed(text)
    def handle_starttag(self, tag, attrs): self.nodes.append((tag, dict(attrs)))
    def tags(self, tag): return [a for t,a in self.nodes if t==tag]

class Visitor(unittest.TestCase):
    def test_repository_readme_has_real_starting_points(self):
        doc=(ROOT/'README.md').read_text(); self.assertIn('# '+TITLE+'\n', doc)
        for expected in (LIVE+'studio.html', LIVE+'#specimen', 'Boichitro-Notebook-Hand-2.zip', 'docs/বাংলা.md', 'docs/design.md'):
            self.assertIn(expected,doc)
        self.assertRegex(doc,r'!\[[^\]]{14,}\]\(docs/images/[^)]+\)')
        self.assertNotIn('boichitro-notebook-hand/main',doc)
    def test_landing_is_keyboard_and_no_js_usable(self):
        p=ROOT/'index.html';self.assertTrue(p.exists(),'Missing public landing page')
        text=p.read_text();page=Page(text);self.assertIn(TITLE,text);self.assertEqual(len(page.tags('h1')),1)
        self.assertEqual(len(page.tags('main')),1); self.assertEqual(page.tags('html')[0]['lang'],'en')
        ids=[a['id'] for _,a in page.nodes if 'id' in a]; self.assertEqual(len(ids),len(set(ids)))
        links={a['href'] for a in page.tags('a')}; self.assertTrue({'#main','studio.html','#specimen','Boichitro-Notebook-Hand-2.zip'}<=links)
        self.assertIn('specimen-text',ids); self.assertIn('specimen-text',{x.get('for') for x in page.tags('label')}); self.assertTrue(all('alt' in a for a in page.tags('img')))
        for h in links:
            if h.startswith('#'): self.assertIn(h[1:],ids)
        for t in ['script','img','link']:
            for a in page.tags(t): self.assertFalse(a.get('src',a.get('href','')).startswith(('http://','https://','//')),'no external runtime dependencies')
    def test_bilingual_guide_and_research_credit(self):
        p=ROOT/'docs'/'বাংলা.md';self.assertTrue(p.is_file());self.assertIn('ফন্ট',p.read_text());self.assertIn(LIVE+'studio.html',p.read_text())
        q=ROOT/'docs/design.md';self.assertTrue(q.is_file());text=q.read_text()
        for ref in ('docs.github.com/', 'w3.org/WAI/tips/writing', 'w3.org/WAI/tips/designing', 'target-size-minimum'): self.assertIn(ref,text)
    def test_original_font_kit_is_not_repacked(self):
        self.assertEqual(sha256((ROOT/'Boichitro-Notebook-Hand-2.zip').read_bytes()).hexdigest(),'e3376823b6d5723e31f8b83c774d39ea3fd18ff1e62845c652cca52bf8f450c6')
        for line in (ROOT/'SHA256SUMS.txt').read_text().splitlines():
            digest,name=line.split('  ',1); self.assertEqual(sha256((ROOT/name).read_bytes()).hexdigest(),digest,name)
if __name__=='__main__': unittest.main()
