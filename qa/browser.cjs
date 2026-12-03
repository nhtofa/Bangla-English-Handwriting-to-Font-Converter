'use strict';
const fs = require('node:fs/promises');
const path = require('node:path');
const assert = require('node:assert/strict');
const {setTimeout: delay} = require('node:timers/promises');
const puppeteer = require('puppeteer'); // Normal Node module resolution (also honors NODE_PATH).
const family = 'Field Notes QA';
const [url, dest] = process.argv.slice(2);
if (!dest || !/^https?:\/\/.+\/$/.test(url)) throw Error('usage: node qa/browser.cjs <http(s)://site/path/> <out-dir>');
const base = new URL(url), out = path.resolve(dest);
const report = {ok:false, base:url, checks:[], external:[], writes:[], pageErrors:[]};
let browser, downloadDir, stage = 'launch';

async function tabTo(page, selector) {
  for (let n=0; n<100; n++) {
    await page.keyboard.press('Tab');
    if (await page.evaluate(s => document.activeElement.matches(s) && document.activeElement.matches(':focus-visible'), selector)) return;
  }
  throw Error(`Not keyboard reachable with visible focus: ${selector}`);
}
async function fits(page, width) {
  const sizes = await page.evaluate(() => ({viewport:innerWidth, document:document.documentElement.scrollWidth, body:document.body.scrollWidth}));
  assert.equal(sizes.viewport,width,'incorrect viewport (mobile meta tag?)');
  assert.ok(Math.max(sizes.document,sizes.body)<=width+1,`overflow: ${JSON.stringify(sizes)}`);
}
async function choose(page, script, char) {
  await page.select('#script-select', script);
  await page.waitForFunction(c => [...document.querySelector('#glyph-select').options].some(o => o.value===c), {}, char);
  assert.deepEqual(await page.select('#glyph-select',char), [char]);
}
async function draw(page, touch) {
  const pad = await page.waitForSelector('#ink-pad',{visible:true});
  await pad.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));
  const {x,y,width:w,height:h} = await pad.boundingBox();
  assert.ok(w>32 && h>32,'pad too small');
  const fingerprint = () => pad.evaluate(c=>c.toDataURL());
  const before = await fingerprint();
  const points = [[.25,.25],[.33,.40],[.45,.65],[.60,.52],[.75,.32]].map(([u,v])=>({x:x+w*u,y:y+h*v}));
  if (touch) {
    const s = await page.createCDPSession();
    for(const [i,p] of points.entries()) {
      await s.send('Input.dispatchTouchEvent',{type:i?'touchMove':'touchStart',touchPoints:[p]});
    }
    await s.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]}); await s.detach();
  } else {
    await page.mouse.move(points[0].x,points[0].y); await page.mouse.down();
    for(const p of points.slice(1)) await page.mouse.move(p.x,p.y,{steps:5});
    await page.mouse.up();
  }
  await page.waitForFunction(b=>document.querySelector('#ink-pad').toDataURL()!==b,{},before);
  return before;
}
async function kit(page) {
  const data = await page.evaluate(async()=>{
    const a = [...document.links].find(e=>/\.zip(?:[?#]|$)/i.test(e.href));
    if (!a) throw Error('no kit ZIP link');
    const res = await fetch(a.href,{headers:{Range:'bytes=0-3'}}), reader = res.body.getReader();
    const prefix=[]; while(prefix.length<4){const {value,done}=await reader.read(); if(done) break; prefix.push(...value.subarray(0,4-prefix.length));} await reader.cancel();
    return {href:a.href,status:res.status,prefix};
  });
  assert.ok([200,206].includes(data.status)); assert.deepEqual(data.prefix,[80,75,3,4],'kit is not a ZIP'); return data.href;
}
async function landing(page,width) {
  const response = await page.goto(url,{waitUntil:'networkidle0'}); assert.ok(response.ok(),`landing HTTP ${response.status()}`);
  const studio = 'a[href$="studio.html"]'; assert.ok(await page.$(studio),'landing missing studio link');
  await fits(page,width);
  const href=await kit(page);
  await tabTo(page,'a[href$="#specimen"]'); await page.keyboard.press('Enter');
  await page.waitForFunction(()=>location.hash==='#specimen' && !!document.querySelector(':target'));
  if(!await page.evaluate(()=>document.activeElement.matches('textarea#specimen-text'))) await tabTo(page,'textarea#specimen-text');
  await page.keyboard.down('Control'); await page.keyboard.press('a'); await page.keyboard.up('Control'); await page.keyboard.sendCharacter('কথা A quick note');
  assert.equal(await page.$eval('#specimen-text',e=>e.value),'কথা A quick note');
  await page.focus('#specimen-size'); await page.keyboard.press('ArrowRight');
  assert.equal(await page.$eval('#specimen-text',e=>getComputedStyle(e).fontSize),'48px');
  await page.select('#specimen-preset','digits'); await page.focus('#load-sample'); await page.keyboard.press('Enter');
  assert.ok((await page.$eval('#specimen-text',e=>e.value)).includes('০১২৩৪৫৬৭৮৯'));
  await tabTo(page,studio); await Promise.all([page.waitForNavigation({waitUntil:'networkidle0'}),page.keyboard.press('Enter')]);
  assert.equal(new URL(page.url()).pathname,new URL('studio.html',base).pathname);
  const project = 'Bangla English Handwriting to Font Converter';
  assert.ok((await page.title()).includes(project), 'the studio tab should identify the project');
  assert.ok(await page.$$eval('header, footer', (regions, name) => regions.some(region =>
    region.innerText.toLowerCase().includes(name.toLowerCase())), project), 'visitors need the project name on the studio page');
  await fits(page,width); report.checks.push({width,landing:'keyboard specimen and studio navigation',kit:href});
}
async function downloadFile() {
  for(let n=0;n<200;n++) {
    const files=await fs.readdir(downloadDir);
    if(files.length===1 && !files[0].endsWith('.crdownload') && !files[0].startsWith('.')) {
      const file=path.join(downloadDir,files[0]); const bytes=await fs.readFile(file);
      if(bytes.length && bytes.readUInt32BE(0)===0x00010000) return {file,bytes};
    }
    await delay(100);
  }
  throw Error('no completed TrueType download');
}
async function desktop(page) {
  await choose(page,'bn','ক'); await draw(page,false); await page.click('#save-glyph');
  await choose(page,'en','A'); await page.click('#clear-ink');
  const blank=await page.$eval('#ink-pad',c=>c.toDataURL());
  const png=await page.evaluate(()=>{
    const c=document.createElement('canvas'); c.width=c.height=96; const g=c.getContext('2d');
    g.fillStyle='white'; g.fillRect(0,0,96,96); g.fillStyle='black'; g.fillRect(16,12,64,72); g.fillStyle='white'; g.fillRect(34,30,28,36);
    return c.toDataURL('image/png').split(',')[1];
  });
  const fixture=path.join(out,'synthetic-ring.png'); await fs.writeFile(fixture,Buffer.from(png,'base64'));
  await (await page.$('#source-image')).uploadFile(fixture);
  await page.waitForFunction(b=>document.querySelector('#ink-pad').toDataURL()!==b,{},blank);
  await page.click('#save-glyph'); await page.focus('#family-name'); await page.keyboard.down('Control'); await page.keyboard.press('a'); await page.keyboard.up('Control'); await page.keyboard.type(family);
  const client=await page.createCDPSession();
  await client.send('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:downloadDir});
  await page.click('#export-font'); const {file,bytes}=await downloadFile();
  const target=path.join(out,'export.ttf'); await fs.rename(file,target); report.download={path:target,bytes:bytes.length};
  const preview='#generated-preview'; await page.waitForSelector(preview,{visible:true});
  await page.waitForFunction(s=>{const first=getComputedStyle(document.querySelector(s)).fontFamily.split(',')[0].trim().replace(/["']/g,'');
    return [...document.fonts].some(f=>f.status==='loaded' && f.family.replace(/["']/g,'')===first);},{},preview);
  // Compare the preview's effective face to an independent load of the exact downloaded bytes.
  const used=await page.evaluate(async(b64)=>{
    const face=new FontFace('IndependentQADownload',Uint8Array.from(atob(b64), c=>c.charCodeAt(0)));
    await face.load(); document.fonts.add(face);
    const el=document.querySelector('#generated-preview'), css=getComputedStyle(el).fontFamily;
    function pixels(f,t){const c=document.createElement('canvas');c.width=300;c.height=220;const g=c.getContext('2d');g.font=`96px ${f}`;g.fillText(t,20,145);return c.toDataURL();}
    const matches=['ক','A'].every(t=>pixels(css,t)===pixels('IndependentQADownload',t) && pixels(css,t)!==pixels('monospace',t));
    const probe=document.createElement('span'); probe.id='qa-download-proof'; probe.style.fontFamily=face.family;
    probe.textContent='কA'; document.body.append(probe); return {css,matches};
  },bytes.toString('base64'));
  assert.ok(used.matches,'preview does not render both downloaded outlines');
  // Ask Chrome which fonts painted real text, including a textarea's UA shadow tree.
  await client.send('DOM.enable'); await client.send('CSS.enable');
  const {root}=await client.send('DOM.getDocument',{depth:-1,pierce:true});
  async function painted(id) {
    const fonts=[];
    async function visit(n,inScope){
      const attrs=n.attributes||[];
      inScope ||= attrs.some((a,i)=>i%2===0 && a==='id' && attrs[i+1]===id);
      if(inScope && n.nodeType===1){const result=await client.send('CSS.getPlatformFontsForNode',{nodeId:n.nodeId});
        fonts.push(...result.fonts.filter(f=>f.isCustomFont && f.glyphCount>0));}
      for(const child of [...(n.children||[]),...(n.shadowRoots||[])])await visit(child,inScope);
    }
    await visit(root,false);return [...new Set(fonts.map(f=>f.postScriptName))];
  }
  const reference=await painted('qa-download-proof'); used.painted=await painted('generated-preview');
  assert.ok(reference.some(ps=>ps && used.painted.includes(ps)),`download not painted in preview: ${JSON.stringify(used)}`);
  await page.$eval('#qa-download-proof',e=>e.remove());
  report.checks.push({width:1280,mouse:true,upload:'synthetic rectangular ring',saved:['ক','A'],preview:used});
}
(async()=>{
  try {
    await fs.mkdir(out,{recursive:true}); downloadDir=await fs.mkdtemp(path.join(out,'downloads-'));
    browser=await puppeteer.launch({headless:true,executablePath:process.env.PUPPETEER_EXECUTABLE_PATH||puppeteer.executablePath(),args:process.getuid?.()===0?['--no-sandbox']:[]});
    for(const width of [320,390,1280]) {
      const page=await browser.newPage(); page.setDefaultTimeout(12000);
      await page.setViewport({width,height:800,deviceScaleFactor:1,isMobile:width<500,hasTouch:width<500});
      // Each viewport exercises a cold visit, not a 304 from an earlier tab.
      await page.setCacheEnabled(false); await page.setBypassServiceWorker(true); await page.setRequestInterception(true);
      const network=await page.createCDPSession(); await network.send('Network.enable');
      for(const event of ['Network.webSocketCreated','Network.webTransportCreated']) network.on(event,({url})=>{
        if(new URL(url.replace(/^ws/, 'http')).origin!==base.origin) report.external.push(url);
      });
      page.on('request',r=>{const u=new URL(r.url());const bad=!['data:','about:'].includes(u.protocol) && u.origin!==base.origin;
        if(/^https?:$/.test(u.protocol) && !['GET','HEAD'].includes(r.method()))report.writes.push({method:r.method(),path:u.pathname});
        if(bad)report.external.push(r.url()); (bad?r.abort():r.continue()).catch(()=>{});});
      page.on('pageerror',e=>report.pageErrors.push(String(e)));
      stage=`landing ${width}`; await landing(page,width);
      stage=`studio ${width}`; await tabTo(page,'#script-select'); await tabTo(page,'#glyph-select');
      // A tracing reference is a visual layer, not saved handwriting.
      const noInk = await page.$eval('#ink-pad', c=>c.toDataURL());
      assert.ok(await page.$('#guide-toggle'), 'missing optional tracing guide');
      await page.waitForFunction(()=>document.querySelector('#guide-toggle').checked && !document.querySelector('#pad-guide').hidden);
      await tabTo(page,'#guide-toggle'); await page.keyboard.press('Space');
      assert.ok(await page.$eval('#pad-guide',e=>e.hidden));
      assert.equal(await page.$eval('#ink-pad', c=>c.toDataURL()),noInk);
      assert.ok(await page.$eval('#save-glyph', b=>b.disabled), 'a printed reference must not count as ink');
      if(width<500){await choose(page,'bn','ক'); await page.click('#clear-ink'); const before=await draw(page,true);
        await page.tap('#clear-ink'); await page.waitForFunction(b=>document.querySelector('#ink-pad').toDataURL()===b,{},before);
        report.checks.push({width,touch:'canvas changed and cleared'});
      } else await desktop(page);
      // CDP CSS inspection can enqueue DevTools-only stylesheet loads. Wait on the
      // user's actual rendering condition instead of those unrelated requests.
      await page.evaluate(()=>document.fonts.ready.then(()=>true)); await fits(page,width); await page.close();
    }
    assert.deepEqual(report.external,[],'off-origin requests'); assert.deepEqual(report.writes,[],'no handwriting or preview submissions'); assert.deepEqual(report.pageErrors,[],'page errors'); report.ok=true;
  } catch(e) {report.failure={stage,message:String(e)}; process.exitCode=1;}
  finally {if(browser)await browser.close(); if(downloadDir && !(await fs.readdir(downloadDir)).length)await fs.rmdir(downloadDir);
    const json=JSON.stringify(report,null,2); await fs.writeFile(path.join(out,'browser.json'),json+'\n');console.log(json);}
})().catch(e=>{console.error(e);process.exitCode=1;});
