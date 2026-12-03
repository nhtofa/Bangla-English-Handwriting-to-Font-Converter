# Studio acceptance checks

Serve the **integrated** static directory containing `index.html` and `studio.html` (normally the repository root). From that directory:

```sh
python3 -m http.server 8765 --bind 127.0.0.1
```

In another shell at the repository root, use a fresh output directory outside the site:

```sh
out=$(mktemp -d)
node qa/browser.cjs http://127.0.0.1:8765/ "$out" && \
  /root/.hermes/venvs/dyf-bengali/bin/python qa/check_export.py \
    web/font/starter.ttf "$out/export.ttf" > "$out/font.json"
```

For a deployment, substitute its URL **including the trailing slash and repository prefix**. Compare against the starter from that same deployment. Browser dependencies: Puppeteer and Chrome. Normal Node package resolution applies; set `NODE_PATH=/root/node_modules` (or your module directory) if needed, and `PUPPETEER_EXECUTABLE_PATH` to override `/usr/local/bin/google-chrome`. The Python interpreter can be any environment with `fonttools`, `uharfbuzz`, and `Pillow`.

Both commands must exit zero and report `ok: true`. `browser.json` records the completed checks, attempted off-origin requests, uncaught page errors, and the failed stage if applicable. `synthetic-ring.png` is generated locally; `export.ttf` is the actual Chrome download, not a copied starter. Only inspect a font from a successful browser run. No private inputs or external font services are required.

- At 320, 390, and 1280 CSS pixels the landing and studio must fit. Tab and Enter reach the specimen and studio; the specimen textarea accepts new Bengali and English text. The linked ZIP must respond with a ZIP header.
- Mobile touch must visibly change the ink canvas and Clear must restore it. Desktop mouse drawing supplies `ক`, a generated hollow rectangle PNG supplies `A`, and both are saved under **Field Notes QA**. Chrome must paint the downloaded PostScript face in the preview; rasterized `ক` and `A` must match independent rendering of the download.
- The Python check independently verifies family and PostScript names, required OpenType tables, starter Unicode coverage, changed `ক`/`A` outlines, unchanged `B` outline and metrics, and a rendered counter in `A`. HarfBuzz runs include `ক্ষি`, `কীট`, and `ABack`; missing glyphs, a lost conjunct, or altered cluster boundaries fail.

**Baseline:** The pre-studio tree at `7ba0dda` has neither a landing-to-studio link nor `web/font/starter.ttf`. Serving that root yields `ok: false`, stage `landing 320`, `landing missing studio link`; invoking the font check there reports the missing starter. Those are expected baseline failures, not an integrated pass.
