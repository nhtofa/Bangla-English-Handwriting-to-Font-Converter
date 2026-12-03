import test from 'node:test';
import assert from 'node:assert/strict';
import { traceInk } from '../web/trace.mjs';

function raster(w, h, color) {
  const data = new Uint8ClampedArray(w*h*4);
  for (let y=0;y<h;y++) for (let x=0;x<w;x++) data.set(color(x,y),4*(y*w+x));
  return {width:w,height:h,data};
}
const mask = rows => raster(rows[0].length,rows.length,(x,y) => rows[y][x]==='#' ? [0,0,0,255] : [255,255,255,255]);
const area = r => r.reduce((a,[x,y],i) => { const [u,v]=r[(i+1)%r.length]; return a+(x*v-u*y)/2; },0);

test('offset O: exterior then counter, four exact corners each', () => {
  const rings=traceInk(mask(['.......','..####.','..#..#.','..#..#.','..####.']));
  assert.deepEqual(rings.map(area),[16,-4]);
  assert.deepEqual(rings.map(r=>r.length),[4,4]);
  assert.ok(rings[0].some(([x,y])=>x===2 && y===1));
});
test('detached Bengali-style dot retained; distant dust ignored', () => {
  const rings=traceInk(raster(48,40,(x,y)=>
    ((x>=8 && x<18 && y>=8 && y<12) || (x===12 && y===15) || (x===43 && y===36)) ? [16,32,128,255] : [242,235,220,255]));
  assert.deepEqual(rings.map(area),[40,1]);
});
test('edge neighbors merge; diagonal contacts have distinct simple boundaries', () => {
  assert.deepEqual(traceInk(mask(['##'])).map(area),[2]);
  const rings=traceInk(mask(['#.','.#']));
  assert.equal(rings.length,2); assert.ok(rings.every(r=>area(r)>0));
  const pinched=traceInk(mask(['###','#.#','##.']));
  for (const r of pinched) assert.equal(new Set(r.map(String)).size,r.length);
});
test('transparent RGB and near-transparent black are paper, opaque blue is ink', () => {
  const image=raster(4,1,x=>[[0,0,0,0],[0,0,0,8],[4,20,200,255],[255,255,255,255]][x]);
  assert.deepEqual(traceInk(image).map(area),[1]);
});
test('threshold is explicit, including zero, without mutating the source', () => {
  const image=raster(3,1,x=>[x*100,x*100,x*100,255]); const copy=image.data.slice();
  assert.deepEqual(traceInk(image,{threshold:0}).map(area),[1]);
  assert.deepEqual(traceInk(image,{threshold:100}).map(area),[2]);
  assert.deepEqual(image.data,copy);
  for (const threshold of [-1,256,NaN,'80',null]) assert.throws(()=>traceInk(image,{threshold}),/threshold/i);
});
test('blank, oversized, malformed and excessively noisy inputs fail clearly', () => {
  assert.throws(()=>traceInk(mask(['...'])),/blank|ink/i);
  for (const width of [513,0,-1,2.5]) assert.throws(()=>traceInk({width,height:2,data:new Uint8ClampedArray(0)}),/dimension|512/i);
  assert.throws(()=>traceInk({width:2,height:2,data:new Uint8ClampedArray(4)}),/RGBA|length/i);
  assert.throws(()=>traceInk(raster(100,100,(x,y)=>(x+y)%2?[0,0,0,255]:[255,255,255,255])),/nois|complex/i);
});
test('every nonempty 3×3 mask round-trips via oriented winding at pixel centers', () => {
  function winding(rings,x,y) {
    let n=0;
    for (const r of rings) for (let i=0;i<r.length;i++) {
      const [a,b]=r[i], [c,d]=r[(i+1)%r.length];
      if ((b>y)!==(d>y) && a+(y-b)*(c-a)/(d-b)>x) n+=d>b?1:-1;
    }
    return n;
  }
  for (let bits=1;bits<512;bits++) {
    const ink=(x,y)=>(bits>>(3*y+x))&1;
    const rings=traceInk(raster(3,3,(x,y)=>ink(x,y)?[0,0,0,255]:[255,255,255,255]));
    for (const r of rings) assert.equal(new Set(r.map(String)).size,r.length);
    for (let y=0;y<3;y++) for (let x=0;x<3;x++)
      assert.equal(winding(rings,x+0.5,y+0.5),ink(x,y),`mask ${bits}, pixel ${x},${y}`);
  }
});
test('full-size input accepted with exact source-space bounds', () => {
  const [r]=traceInk(raster(512,512,(x,y)=>x===511?[0,0,0,255]:[255,255,255,255]));
  assert.equal(area(r),512); assert.ok(r.some(([x,y])=>x===512 && y===512));
});
