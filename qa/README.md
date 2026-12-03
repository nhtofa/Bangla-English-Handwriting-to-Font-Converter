# Verify the public studio

The public checks use generated ink and the fonts in this repository. Run them from the repository root with **Node.js**, **Python** and a Pillow build with FreeType/RAQM. The `source/` folder is an archive of the original specimen research: its separate tests depend on first-version fonts, coverage files and private working materials that are deliberately not distributed. The default pytest configuration runs `qa/` and does not require any notebook photos.

```sh
python -m venv .venv
# Activate the environment, then:
python -m pip install -r qa/requirements.txt
node --test qa/*.test.mjs
python -m pytest -q
```

To check the browser journey, install Puppeteer (`npm install --no-save --package-lock=false puppeteer@24.38.0`) and start a local server in a separate shell:

```sh
python -m http.server 8765 --bind 127.0.0.1
```

Back at the repo root, point `PUPPETEER_EXECUTABLE_PATH` at your Chrome executable if you're not using Puppeteer’s bundled Chrome. Use a fresh output directory:

```sh
out=$(mktemp -d)
node qa/browser.cjs http://127.0.0.1:8765/ "$out" && \
  python qa/check_export.py web/font/starter.ttf "$out/export.ttf" > "$out/font.json"
```

For a deployment, use its URL including the repository prefix and trailing slash. Use the starter from that same revision. Both browser and Python checks must report `ok: true`. `browser.json` records completed checks and any failed stage; `export.ttf` is Chrome’s actual download, not a copy of the starter.

- At 320, 390 and 1280 CSS pixels, both pages must fit. Tab and Enter navigate to the specimen and studio. Typing changes the specimen; its original ZIP link returns ZIP bytes.
- Mobile touch draws on the pad. Desktop mouse input supplies `ক`, a generated image of a hollow rectangle supplies `A`, and both are saved in **Field Notes QA**. A guide is not ink. Chrome must use the downloaded PostScript face for the preview; its two edited letters must rasterize like the downloaded bytes.
- Python checks Unicode coverage, OpenType tables, family and PostScript names, visibly changed outlines, the hole in the imported `A`, and an unaffected `B`. HarfBuzz exercises Bengali marks and conjuncts as well as English words.
