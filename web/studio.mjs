import { checkImageFile } from './image-limits.mjs';

export class Session {
  current = null; dirty = false; saved = new Map();
  select(id, discard = false) {
    if (id === this.current) return true;
    if (this.dirty && !discard) return false;
    this.current = id; this.discard(); return true;
  }
  markInk() { this.dirty = true; }
  discard() { this.dirty = false; }
  save(contours, pad) {
    if (!this.dirty || this.current === null || !contours.length) return false;
    this.saved.set(this.current,{contours,pad}); this.discard(); return true;
  }
  remove(id) { this.saved.delete(id); }
  edits() { return Array.from(this.saved, ([id,{contours}]) => ({id,contours})); }
  get canExport() { return !!this.saved.size && !this.dirty; }
}
export function padPoint(rect, width, height, clientX, clientY) {
  return [(clientX-rect.left)*width/rect.width,(clientY-rect.top)*height/rect.height];
}

async function boot() {
  const el = id => document.getElementById(id);
  const say = text => { el('status').textContent = text; };
  async function asset(name, method) {
    const response = await fetch(new URL('./font/'+name, import.meta.url), {mode:'same-origin'});
    if (!response.ok) throw new Error('Missing '+name);
    return response[method]();
  }
  let targets, template, traceInk, buildTTF;
  try {
    const [rows, bytes, trace, engine] = await Promise.all([asset('targets.json','json'),asset('starter.ttf','arrayBuffer'),import('./trace.mjs'),import('./engine.mjs')]);
    targets = rows; template = new Uint8Array(bytes); traceInk = trace.traceInk; buildTTF = engine.buildTTF;
    if (!targets.some(t=>t.text==='ক') || !targets.some(t=>t.text==='A')) throw new Error('Missing targets');
  } catch { say('The studio files could not load. Reopen this page from the site or serve the folder over localhost, then reload.'); return; }
  const s = new Session();
  const guide = el('pad-guide'), toggle = el('guide-toggle');
  toggle.addEventListener('change', () => { guide.hidden = !toggle.checked; });
  const pad = el('ink-pad'), ctx = pad.getContext('2d',{willReadFrequently:true});
  const scripts = el('script-select'), glyphs = el('glyph-select'), file = el('source-image');
  const name = el('family-name'), save = el('save-glyph'), clear = el('clear-ink'), download = el('export-font');
  const preview = el('generated-preview'), again = el('again');
  const byId = new Map(targets.map(t=>[t.id,t]));
  const active = () => byId.get(s.current);
  let busy=false, pointer=null, last=null, padHasInk=false, revision=0, exported=0, previousURL=null, previousFace=null, serial=0;

  const exportMessage = text => { el('export-result').textContent = text; };
  const targetLabel = t => t.label || t.text;
  function wipe() { ctx.fillStyle='#fff'; ctx.fillRect(0,0,pad.width,pad.height); padHasInk=false; }
  function renderControls() {
    const hasSaved=s.saved.has(s.current);
    for (const control of [scripts,glyphs,file,name]) control.disabled=busy;
    clear.disabled=busy || !padHasInk; save.disabled=busy || !s.dirty;
    save.textContent=hasSaved?'Update saved glyph':'Save glyph';
    download.disabled=busy || !s.canExport || !name.value.trim();
    const state=el('ink-state'); state.dataset.dirty=String(s.dirty);
    state.textContent=s.dirty?'Unsaved ink':padHasInk?'Saved glyph':'Empty pad';
    el('export-help').textContent=s.dirty?'Save your current ink or clear the pad before exporting.':!s.saved.size?'Save at least one glyph to export.':!name.value.trim()?'Enter a font family name to export.':`${s.saved.size} saved ${s.saved.size===1?'glyph':'glyphs'} ready to export.`;
    for (const b of el('saved-list').querySelectorAll('button')) b.disabled=busy;
  }
  function lock(value) { busy=value; renderControls(); }
  function options(t) {
    scripts.value=t.script; glyphs.lang=t.script;
    glyphs.replaceChildren(...targets.filter(x=>x.script===t.script).map(x=>new Option(targetLabel(x),x.text)));
    glyphs.value=t.text;
    guide.lang=t.script; guide.textContent=targetLabel(t); el('mark-help').hidden=!targetLabel(t).includes('◌');
    pad.setAttribute('aria-label',`Drawing pad for ${targetLabel(t)}`);
  }
  function switchTo(t) {
    if (!t || busy) return;
    if (s.current===t.id) { options(t); return; }
    if (!s.select(t.id)) {
      if (!window.confirm('Discard the unsaved ink on this pad and switch glyphs?')) { options(active()); say('Stayed on the current glyph. Your ink is unchanged.'); return; }
      s.select(t.id,true);
    }
    options(t); wipe();
    if (s.saved.has(t.id)) { ctx.drawImage(s.saved.get(t.id).pad,0,0); padHasInk=true; }
    renderControls(); say(`Selected ${targetLabel(t)}. ${padHasInk?'Showing your saved ink.':'The pad is ready.'}`);
  }
  function drawList() {
    el('saved-count').textContent=s.saved.size; el('empty-note').hidden=!!s.saved.size;
    el('saved-list').replaceChildren(...Array.from(s.saved.keys(), id=>{
      const t=byId.get(id), li=document.createElement('li');
      for (const [action, text] of [['edit',t.text],['remove','Remove']]) {
        const b=document.createElement('button'); b.type='button'; b.className=action; b.textContent=text;
        if(action==='edit') b.lang=t.script;
        b.setAttribute('aria-label',`${action==='edit'?'Edit':'Remove'} saved glyph ${targetLabel(t)}`);
        b.addEventListener('click',()=>{
          if(busy) return;
          if(action==='edit') { switchTo(t); glyphs.focus(); return; }
          if (!window.confirm(`Remove ${t.text} from this font?${s.current===id && s.dirty?' This also discards the unsaved ink on its pad.':''}`)) return;
          s.remove(id); revision++; if(s.current===id) { wipe(); s.discard(); }
          drawList(); renderControls(); (el('saved-list').querySelector('button') || glyphs).focus(); say(`Removed your saved drawing for ${targetLabel(t)}.`);
        }); li.append(b);
      } return li;
    }));
  }
  scripts.onchange=()=>switchTo(targets.find(t=>t.script===scripts.value && t.text===(scripts.value==='bn'?'ক':'A')));
  glyphs.onchange=()=>switchTo(targets.find(t=>t.script===scripts.value && t.text===glyphs.value));
  name.oninput=renderControls;
  const position=e=>padPoint(pad.getBoundingClientRect(),pad.width,pad.height,e.clientX,e.clientY);
  // Keep Chromium's pan/tap recognizer from swallowing the next button tap
  // after a pen stroke. Only the ink surface owns touch; the page still scrolls.
  pad.addEventListener('touchstart', event => { if (event.cancelable) event.preventDefault(); }, {passive:false});
  pad.onpointerdown=e=>{
    if(busy || pointer!==null || e.button!==0) return;
    e.preventDefault(); pointer=e.pointerId; pad.setPointerCapture(pointer); last=position(e);
    ctx.fillStyle=ctx.strokeStyle='#192b29'; ctx.lineWidth=7; ctx.lineCap=ctx.lineJoin='round';
    ctx.beginPath(); ctx.arc(...last,ctx.lineWidth/2,0,2*Math.PI); ctx.fill();
    padHasInk=true; if(!s.dirty) say('Unsaved ink. Save this glyph when you finish drawing.'); s.markInk(); renderControls();
  };
  function stroke(e) {
    const p=position(e); ctx.beginPath(); ctx.moveTo(...last); ctx.lineTo(...p); ctx.stroke(); last=p;
  }
  pad.onpointermove=e=>{ if(pointer===e.pointerId && !busy) stroke(e); };
  pad.onpointerup=e=>{ if(pointer===e.pointerId) { if(!busy) stroke(e); pointer=null; } };
  pad.onpointercancel=pad.onlostpointercapture=e=>{ if(pointer===e.pointerId) pointer=null; };
  clear.onclick=()=>{ wipe(); s.discard(); renderControls(); say(s.saved.has(s.current)?'Pad cleared. The previously saved glyph stays in your font until updated or removed.':'Pad cleared.'); };
  file.onchange=async()=>{
    const selected=file.files[0]; file.value=''; if(!selected || busy) return;
    if (!['image/png','image/jpeg','image/webp'].includes(selected.type)) { say('Choose a PNG, JPEG, or WebP image. Your pad was not changed.'); return; }
    if (s.dirty && !window.confirm('Replace the unsaved ink on this pad with the selected image?')) { say('Import cancelled. Your ink is unchanged.'); return; }
    lock(true); let url;
    try {
      try { await checkImageFile(selected); }
      catch (err) { say(err.message || 'Could not inspect this image.'); return; }
      url=URL.createObjectURL(selected);
      const img=new Image(); img.src=url; await img.decode();
      const k=Math.min((pad.width-24)/img.naturalWidth,(pad.height-24)/img.naturalHeight);
      const w=img.naturalWidth*k,h=img.naturalHeight*k;
      wipe(); ctx.drawImage(img,(pad.width-w)/2,(pad.height-h)/2,w,h); padHasInk=true; toggle.checked=false; guide.hidden=true; s.markInk(); say('Image placed on the pad. Check it, then save the glyph.');
    } catch { say('Could not read that image. Try another PNG, JPEG, or WebP.'); }
    finally { if (url) URL.revokeObjectURL(url); lock(false); }
  };
  save.onclick=async()=>{
    if(!s.dirty || busy) return; lock(true);
    try {
      const contours=await traceInk(ctx.getImageData(0,0,pad.width,pad.height));
      if (!contours.length) { say('No dark ink found. Draw a letter or import a higher-contrast crop, then save again.'); return; }
      const snapshot=new Image(); snapshot.src=pad.toDataURL('image/png'); await snapshot.decode();
      s.save(contours,snapshot); revision++; drawList(); say(`Saved ${active().text}. Choose another glyph or export your font.`);
    } catch (err) { say(`Could not save this glyph. ${err.message || 'Try a clearer crop.'} Your ink is still on the pad.`); }
    finally { lock(false); }
  };
  download.onclick=async()=>{
    const family=name.value.trim(); if(busy || !s.canExport || !family) return;
    lock(true); exportMessage('Building your font…');
    try {
      const bytes=await buildTTF(template.slice(),family,s.edits());
      const url=URL.createObjectURL(new Blob([bytes],{type:'font/ttf'}));
      if(previousURL) URL.revokeObjectURL(previousURL); previousURL=url;
      again.href=url; again.download=(family.replace(/[^\p{L}\p{N} _-]/gu,'').trim() || 'My Hand')+'.ttf'; again.hidden=false; again.click(); exported=revision;
      try {
        const face=new FontFace(`StudioProof${++serial}`,bytes); await face.load(); document.fonts.add(face);
        if(previousFace) document.fonts.delete(previousFace); previousFace=face;
        preview.style.fontFamily=`"${face.family}", "Studio Base", sans-serif`;
        el('proof-note').textContent=`Showing your last export: ${family}.`;
        el('try-export').hidden=false; exportMessage(`Exported ${family}. Your font is ready to preview.`);
      } catch { el('try-export').hidden=true; preview.style.removeProperty('font-family'); el('proof-note').textContent='Browser preview unavailable; showing the starter font.'; exportMessage('Font downloaded. This browser could not load the preview.'); }
    } catch(err) { exportMessage(`Export failed. ${err.message || 'Try again.'} Your saved glyphs are still here.`); }
    finally { lock(false); }
  };
  window.addEventListener('beforeunload',event=>{ if(s.dirty || (s.saved.size && revision!==exported)) { event.preventDefault(); event.returnValue=''; } });
  switchTo(targets.find(t=>t.script==='bn' && t.text==='ক'));
}
if(typeof document!=='undefined') boot();
