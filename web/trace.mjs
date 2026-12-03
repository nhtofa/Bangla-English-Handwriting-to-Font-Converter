// Trace a dark glyph on light paper. Coordinates are pixel-edge coordinates
// (y down); rings close implicitly. Larger absolute areas come first, so a
// containing ring precedes its counters. No canvas, DOM, or network required.
const MAX_SIDE = 512, MAX_EDGES = 32768, MAX_RINGS = 256;
function noisy() { throw new RangeError('Glyph is too noisy or complex; crop or clean the image.'); }

function makeMask({width:w,height:h,data}, threshold) {
  if (![w,h].every(n=>Number.isInteger(n) && n>0 && n<=MAX_SIDE))
    throw new RangeError('Image dimensions must each be 1–512 pixels.');
  if (Object.prototype.toString.call(data)!=='[object Uint8ClampedArray]' || data.length!==4*w*h)
    throw new TypeError('Expected a Uint8ClampedArray of width × height × 4 RGBA bytes.');
  const stride=w+2, mask=new Uint8Array(stride*(h+2));
  let count=0;
  for (let y=0,i=0;y<h;y++) for (let x=0;x<w;x++,i+=4) {
    // Integer Rec.709 luminance composited over white. Pure paper is never ink.
    const dark=(255000-212*data[i]-715*data[i+1]-73*data[i+2])*data[i+3];
    if (dark>0 && dark>=(255-threshold)*255000) {
      mask[(y+1)*stride+x+1]=1; count++;
    }
  }
  if (!count) throw new Error('Blank glyph: no dark ink found.');
  // Only remote single pixels are candidates for dust, and only if a body
  // exists. Never erode a stroke or discard a dot merely for being small.
  const singles=[];
  for (let y=1;y<=h;y++) for (let x=1;x<=w;x++) {
    const p=y*stride+x;
    if (mask[p] && !mask[p-1] && !mask[p+1] && !mask[p-stride] && !mask[p+stride]) {
      singles.push(p);
      if (singles.length>MAX_RINGS) noisy();
    }
  }
  if (count-singles.length>=16) {
    const reach=Math.max(4,Math.ceil(Math.max(w,h)/12));
    for (const p of singles) {
      const py=Math.floor(p/stride), px=p%stride;
      let near=false;
      for (let y=Math.max(1,py-reach);!near && y<=Math.min(h,py+reach);y++)
        for (let x=Math.max(1,px-reach);x<=Math.min(w,px+reach);x++) {
          const q=y*stride+x;
          if (p!==q && mask[q]) { near=true; break; }
        }
      if (!near) mask[p]=0;
    }
  }
  return mask;
}

export function traceInk(imageData, options={}) {
  const {threshold=176}=options;
  if (!Number.isFinite(threshold) || threshold<0 || threshold>255)
    throw new RangeError('threshold must be a number from 0 to 255.');
  const mask=makeMask(imageData ?? {},threshold);
  const {width:w,height:h}=imageData, stride=w+1;
  const edges=new Uint8Array(stride*(h+1)), delta=[1,stride,-1,-stride];
  let edgeCount=0;
  // Clockwise edges keep ink to the right; shared pixel edges disappear.
  for (let y=0;y<h;y++) for (let x=0;x<w;x++) {
    const p=(y+1)*(w+2)+x+1, v=y*stride+x;
    if (!mask[p]) continue;
    if (!mask[p-w-2]) { edges[v]|=1; edgeCount++; }
    if (!mask[p+1]) { edges[v+1]|=2; edgeCount++; }
    if (!mask[p+w+2]) { edges[v+1+stride]|=4; edgeCount++; }
    if (!mask[p-1]) { edges[v+stride]|=8; edgeCount++; }
    if (edgeCount>MAX_EDGES) noisy();
  }
  const remaining=edges.slice(), rings=[];
  const dx=[1,0,-1,0], dy=[0,1,0,-1];
  for (let start=0;start<edges.length;start++) while (remaining[start]) {
    if (rings.length>=MAX_RINGS) noisy();
    const first=31-Math.clz32(remaining[start]&-remaining[start]);
    let v=start, d=first;
    const ring=[];
    do {
      remaining[v]&=~(1<<d);
      v+=delta[d];
      const out=edges[v], x=v%stride, y=Math.floor(v/stride);
      // At a diagonal kiss, take the right turn (4-connected ink) and
      // bevel that ambiguous corner by 1/4 px so rings cannot self-touch.
      const saddle=(out & (out-1))!==0;
      const next=saddle ? (d+1)%4 : 31-Math.clz32(out);
      if (saddle) ring.push([x-dx[d]/4,y-dy[d]/4],[x+dx[next]/4,y+dy[next]/4]);
      else if (next!==d) ring.push([x,y]); // exact collinear simplification
      d=next;
    } while (v!==start || d!==first);
    const area=ring.reduce((sum,[x,y],i)=>{
      const [u,t]=ring[(i+1)%ring.length]; return sum+x*t-y*u;
    },0);
    rings.push({ring,size:Math.abs(area)});
  }
  return rings.sort((a,b)=>b.size-a.size).map(item=>item.ring);
}
