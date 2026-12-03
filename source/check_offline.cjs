'use strict';
// Usage: node check_offline.cjs <tester.html> <expected.ttf> [screenshot-directory]
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const fs = require('node:fs/promises');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const puppeteer = require('puppeteer');

const family = 'Boichitro Notebook Hand 2';
const postScript = 'BoichitroNotebookHand2-Regular';
const phrase = 'ঝিঁঝিঁর শব্দে ক্ষুদ্র প্রজাপতি উড়ল ০১২৩৪৫৬৭৮৯';
const sha = bytes => createHash('sha256').update(bytes).digest('hex');

async function run(html, ttf, screenshots, ...extra) {
  assert(html && ttf && !extra.length, 'Usage: node check_offline.cjs <tester.html> <expected.ttf> [screenshot-directory]');
  const url = pathToFileURL(path.resolve(html)).href;
  const expected = sha(await fs.readFile(ttf));
  const browser = await puppeteer.launch({ executablePath: '/usr/local/bin/google-chrome', pipe: true,
    args: ['--disable-background-networking', '--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND',
      ...(process.getuid?.() === 0 ? ['--no-sandbox'] : [])] });
  try {
    const page = await browser.newPage();
    const errors = [], denied = [], hashes = new Set(), viewports = [];
    page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
    page.on('pageerror', e => errors.push(e.message));
    page.on('requestfailed', r => errors.push(`Failed ${r.resourceType()}: ${r.failure()?.errorText}`));
    await page.setOfflineMode(true);
    await page.setRequestInterception(true);
    page.on('request', async r => {
      const u = r.url();
      if (u !== url && !u.startsWith('data:')) {
        denied.push(u.slice(0, 200)); return r.abort();
      }
      if (r.resourceType() === 'font') {
        const match = /^data:[^,]*;base64,([\s\S]+)$/i.exec(u);
        hashes.add(match ? sha(Buffer.from(match[1], 'base64')) : 'not embedded base64');
      }
      await r.continue();
    });
    const cdp = await page.createCDPSession();
    await cdp.send('DOM.enable'); await cdp.send('CSS.enable');
    for (const width of [360, 960]) {
      await page.setViewport({ width, height: 800 });
      await page.goto(url, { waitUntil: 'load' });
      assert.equal(page.url(), url);
      await page.click('#sample[contenteditable]');
      await page.keyboard.down('Control'); await page.keyboard.press('a'); await page.keyboard.up('Control');
      await page.keyboard.type(phrase); // Unicode insertion via Chrome's input API, not an OS IME.
      await page.evaluate(async () => { await document.fonts.ready; });
      const layout = await page.$eval('#sample', el => {
        const range = document.createRange(); range.selectNodeContents(el);
        const box = el.getBoundingClientRect();
        return { text: el.innerText, width: innerWidth, fits: box.left >= 0 && box.right <= innerWidth &&
          document.documentElement.scrollWidth <= innerWidth && el.scrollWidth <= el.clientWidth &&
          [...range.getClientRects()].every(r => r.left >= box.left - 1 && r.right <= box.right + 1) };
      });
      assert.equal(layout.text, phrase, 'Keyboard input did not replace the specimen');
      assert.equal(layout.width, width); assert(layout.fits, `Horizontal clipping at ${width}px`);
      assert.deepEqual([...hashes], [expected], 'Requested embedded font SHA-256 differs from expected TTF');
      const { root } = await cdp.send('DOM.getDocument');
      const { nodeId } = await cdp.send('DOM.querySelector', { nodeId: root.nodeId, selector: '#sample' });
      const { fonts } = await cdp.send('CSS.getPlatformFontsForNode', { nodeId });
      assert(fonts.length === 1 && fonts[0].isCustomFont && fonts[0].glyphCount > 0 &&
        fonts[0].familyName === family && fonts[0].postScriptName === postScript,
        `Unexpected physical font(s): ${JSON.stringify(fonts)}`);
      viewports.push({ width, fits: layout.fits, face: fonts[0] });
      if (screenshots) {
        await fs.mkdir(screenshots, { recursive: true });
        await page.screenshot({ path: path.join(screenshots, `offline-${width}.png`), fullPage: true });
      }
    }
    assert.deepEqual(denied, [], 'Unexpected resource request'); assert.deepEqual(errors, [], 'Chrome errors');
    return { ok: true, chrome: await browser.version(), protocol: 'file:', offline: true, text: phrase,
      embeddedSha256: [...hashes][0], viewports, deniedRequests: denied, errors };
  } finally { await browser.close(); }
}
run(...process.argv.slice(2)).then(result => console.log(JSON.stringify(result))).catch(e => {
  console.log(JSON.stringify({ ok: false, error: e.message })); process.exitCode = 1;
});
