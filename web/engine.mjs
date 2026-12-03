// Static TrueType writer for the bundled starter. No DOM, fetch, or runtime dependencies.
const fail = message => { throw new Error(message); };
const view = bytes => new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
const align4 = n => Math.ceil(n / 4) * 4;
const u16 = (b, i) => view(b).getUint16(i);
const i16 = (b, i) => view(b).getInt16(i);
const u32 = (b, i) => view(b).getUint32(i);
const tagAt = (b, i) => String.fromCharCode(...b.subarray(i, i + 4));

function tablesOf(src) {
  if (!(src instanceof Uint8Array) || src.length < 12 || u32(src,0) !== 0x10000)
    fail('Choose the supplied static TrueType starter.');
  const tables = new Map(), n = u16(src,4);
  if (12 + n * 16 > src.length) fail('The starter directory is incomplete.');
  for (let j = 0; j < n; j++) {
    const at = 12 + j*16, tag = tagAt(src,at), pos = u32(src,at+8), len = u32(src,at+12);
    if (pos+len > src.length || tables.has(tag)) fail('The starter table directory is invalid.');
    tables.set(tag,src.subarray(pos,pos+len));
  }
  for (const tag of ['glyf','loca','head','maxp','name','hmtx','cmap'])
    if (!tables.has(tag)) fail(`The starter lacks its ${tag} table.`);
  if (tables.has('fvar')) fail('Use the static starter, not a variable font.');
  return tables;
}

function unpackGlyphs(tables) {
  const head=tables.get('head'), maxp=tables.get('maxp'), loca=tables.get('loca'), glyf=tables.get('glyf');
  const format=i16(head,50), count=u16(maxp,4);
  if (![0,1].includes(format) || maxp.length < 32 || u32(maxp,0)!==0x10000 || loca.length < (count+1)*(format?4:2))
    fail('The starter glyph index is invalid.');
  const offset = i => format ? u32(loca,4*i) : 2*u16(loca,2*i);
  return Array.from({length:count}, (_,i) => {
    const a=offset(i), b=offset(i+1);
    if (a>b || b>glyf.length || (a!==b && b-a<10)) fail('Invalid starter glyph bounds.');
    return glyf.subarray(a,b);
  });
}

// Encode on-curve polygons. Fit both axes exactly: side bearings, baseline,
// join height and the coordinate frame of the original layout anchors stay fixed.
function replacement(source, contours) {
  if (!source.length || !i16(source,0)) fail('This target has no original ink to fit.');
  if (!Array.isArray(contours) || !contours.length || contours.length>32767) fail('Trace at least one valid contour.');
  let left=Infinity,top=Infinity,right=-Infinity,bottom=-Infinity,total=0;
  for (const ring of contours) {
    if (!Array.isArray(ring) || ring.length<3 || (total+=ring.length)>65535) fail('Each contour needs at least three points; simplify very large traces.');
    for (const p of ring) {
      if (!Array.isArray(p) || p.length!==2 || !Number.isFinite(p[0]) || !Number.isFinite(p[1])) fail('Each outline point must contain two finite coordinates.');
      left=Math.min(left,p[0]); right=Math.max(right,p[0]); top=Math.min(top,p[1]); bottom=Math.max(bottom,p[1]);
    }
  }
  const [xmin,ymin,xmax,ymax]=[2,4,6,8].map(i=>i16(source,i));
  if (!(right>left && bottom>top && xmax>xmin && ymax>ymin) || !Number.isFinite(right-left) || !Number.isFinite(bottom-top)) fail('The outline or target has no usable surface.');
  const ends=10+2*contours.length, flags=ends+2, xs=flags+total, ys=xs+2*total;
  const data=new Uint8Array(ys+2*total), dv=view(data);
  data.set(source.subarray(2,10),2); dv.setInt16(0,contours.length);
  data.fill(1,flags,xs); // on-curve, signed 16-bit x and y deltas, no instructions
  let lastX=0,lastY=0,n=0,signedArea=0;
  contours.forEach((ring,idx)=>{
    let first, prev, area=0;
    for (const [px,py] of ring) {
      const x=xmin+Math.round((px-left)/(right-left)*(xmax-xmin));
      const y=ymax-Math.round((py-top)/(bottom-top)*(ymax-ymin));
      const dx=x-lastX,dy=y-lastY;
      if (Math.min(dx,dy)<-32768 || Math.max(dx,dy)>32767) fail('Outline exceeds TrueType coordinate limits.');
      if (prev) area+=prev[0]*y-prev[1]*x; else first=[x,y];
      prev=[x,y]; dv.setInt16(xs+2*n,dx); dv.setInt16(ys+2*n,dy); lastX=x; lastY=y; n++;
    }
    area+=prev[0]*first[1]-prev[1]*first[0];
    if (!area) fail('A contour vanishes at font resolution; simplify or remove it.');
    signedArea+=area; dv.setUint16(10+2*idx,n-1);
  });
  if (signedArea>=0) fail('The trace has no filled surface. Use clockwise outer contours in image coordinates.');
  return data;
}

function packGlyphs(glyphs,tables) {
  const loca=new Uint8Array(4*(glyphs.length+1)); let length=0;
  for (let i=0;i<glyphs.length;i++) {view(loca).setUint32(i*4,length); length+=align4(glyphs[i].length);}
  view(loca).setUint32(4*glyphs.length,length);
  const glyf=new Uint8Array(length); glyphs.forEach((g,i)=>glyf.set(g,u32(loca,4*i)));
  tables.set('loca',loca); tables.set('glyf',glyf);
  const head=tables.get('head').slice(); view(head).setInt16(50,1); head.fill(0,8,12); tables.set('head',head);
  // A component can reference a changed glyph, including through another composite.
  const maxp=tables.get('maxp').slice(), cache=new Map(), active=new Set();
  const raise=(off,value)=>{if(value>65535) fail('Too many points in a composite; simplify the outline.'); view(maxp).setUint16(off,Math.max(u16(maxp,off),value));};
  function metrics(id) {
    if (cache.has(id)) return cache.get(id);
    const g=glyphs[id]; if (!g || active.has(id)) fail('Invalid composite reference in the starter.');
    let points=0, contours=g.length?i16(g,0):0;
    if (contours>0) {
      points=1+u16(g,8+2*contours); raise(6,points); raise(8,contours);
    } else if (contours<0) {
      active.add(id); contours=0; let pos=10,flags;
      do {
        flags=u16(g,pos); const child=metrics(u16(g,pos+2)); points+=child[0]; contours+=child[1];
        pos+=4+(flags&1?4:2)+(flags&8?2:flags&64?4:flags&128?8:0);
      } while (flags&32);
      active.delete(id); raise(10,points); raise(12,contours);
    }
    cache.set(id,[points,contours]); return cache.get(id);
  }
  glyphs.forEach((_,id)=>metrics(id)); tables.set('maxp',maxp);
}

function utf16(s) {
  const b=new Uint8Array(s.length*2),dv=view(b);
  for(let i=0;i<s.length;i++) dv.setUint16(2*i,s.charCodeAt(i));
  return b;
}
function renamed(name,family) {
  // Every record in the bundled static starter is Windows Unicode (en-US).
  // Keep non-identity records, including credits, complete OFL and feature names.
  if (u16(name,0)!==0) fail('Unsupported starter name format.');
  const count=u16(name,2), base=u16(name,4), rows=[];
  let hash=2166136261;
  for (const b of utf16(family)) hash=Math.imul(hash^b,16777619)>>>0;
  const stem=family.normalize('NFKD').replace(/[^A-Za-z0-9]/g,'').slice(0,38)||'Hand';
  const ps=`${stem}-${hash.toString(16)}-Regular`;
  const values=new Map([[1,family],[2,'Regular'],[3,`1.000;STUD;${ps}`],[4,`${family} Regular`],[6,ps],[16,family],[17,'Regular'],[21,family],[22,'Regular']]);
  for(let i=0;i<count;i++) {
    const pos=6+12*i, id=u16(name,pos+6),off=base+u16(name,pos+10),length=u16(name,pos+8);
    if (u16(name,pos)!==3 || off+length>name.length) fail('Use the bundled Unicode starter template.');
    const old=name.subarray(off,off+length);
    if (id===1 && new TextDecoder('utf-16be').decode(old).toLowerCase()===family.toLowerCase()) fail('Give your exported font a new family name.');
    rows.push([name.subarray(pos,pos+8),values.has(id)?utf16(values.get(id)):old]);
  }
  const dataStart=6+12*rows.length, size=dataStart+rows.reduce((a,r)=>a+r[1].length,0);
  if (size>65535) fail('The font naming records are too large.');
  const b=new Uint8Array(size),dv=view(b); dv.setUint16(2,rows.length);dv.setUint16(4,dataStart);
  let end=dataStart;
  rows.forEach(([hdr,txt],i)=>{const p=6+12*i;b.set(hdr,p);dv.setUint16(p+8,txt.length);dv.setUint16(p+10,end-dataStart);b.set(txt,end);end+=txt.length;});
  return b;
}

function checksum(b) {
  let sum=0;
  for(let i=0;i<b.length;i+=4) sum=(sum+((b[i]<<24)|((b[i+1]||0)<<16)|((b[i+2]||0)<<8)|(b[i+3]||0)))>>>0;
  return sum;
}
function sfnt(tables) {
  const tags=[...tables.keys()].sort(), count=tags.length, start=12+16*count;
  const out=new Uint8Array(start+tags.reduce((a,t)=>a+align4(tables.get(t).length),0));
  const dv=view(out), exponent=Math.floor(Math.log2(count)), range=16*(2**exponent);
  dv.setUint32(0,0x10000); dv.setUint16(4,count);dv.setUint16(6,range);dv.setUint16(8,exponent);dv.setUint16(10,16*count-range);
  let off=start,head;
  tags.forEach((tag,i)=>{const p=12+16*i,b=tables.get(tag);if(tag==='head') head=off;
    for(let k=0;k<4;k++) out[p+k]=tag.charCodeAt(k);
    dv.setUint32(p+4,checksum(b));dv.setUint32(p+8,off);dv.setUint32(p+12,b.length);out.set(b,off);off+=align4(b.length);
  });
  dv.setUint32(head+8,(0xB1B0AFBA-checksum(out))>>>0);return out;
}

/** Synchronously build a new font from the shipped static starter and y-down polygon rings. */
export function buildTTF(templateBytes,familyName,edits) {
  const family=typeof familyName==='string'?familyName.trim():'';
  if (!family || family.length>80 || !/[\p{L}\p{N}]/u.test(family) || /[\p{Cc}\p{Cf}\p{Cs}\p{Zl}\p{Zp}]/u.test(family)) fail('Use a family name of 1–80 characters without control characters.');
  if (/noto/i.test(family.normalize('NFKC'))) fail('Choose a family name without the donor name “Noto”.');
  if (!Array.isArray(edits) || !edits.length) fail('Add at least one handwriting edit before exporting.');
  try {
    const tables=tablesOf(templateBytes), glyphs=unpackGlyphs(tables), seen=new Set();
    tables.set('name',renamed(tables.get('name'),family));
    for (const e of edits) {
      if (!e || !Number.isInteger(e.id) || e.id<=0 || e.id>=glyphs.length || seen.has(e.id)) fail('Choose a valid, distinct glyph for each edit.');
      seen.add(e.id);glyphs[e.id]=replacement(glyphs[e.id],e.contours);
    }
    packGlyphs(glyphs,tables);return sfnt(tables);
  } catch(error) {if(error instanceof RangeError) fail('The starter or outline exceeds supported TrueType bounds.');throw error;}
}
