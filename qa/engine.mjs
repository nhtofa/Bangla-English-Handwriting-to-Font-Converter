import assert from 'node:assert/strict';
import {readFileSync, writeFileSync} from 'node:fs';
import {buildTTF} from '../web/engine.mjs';
const root=new URL('../web/font/',import.meta.url);
const base=new Uint8Array(readFileSync(new URL('starter.ttf',root)));
const targets=JSON.parse(readFileSync(new URL('targets.json',root)));
const poly=[[[0,0],[100,0],[100,100],[0,100]],[[20,20],[20,80],[80,80],[80,20]]];
const edits=['A','ক','ক্ষ'].map(text=>({id:targets.find(t=>t.text===text).id,contours:poly}));
// Exceed both old maxPoints and old maxCompositePoints (e.g. Aacute -> A).
const dense=Array.from({length:256},(_,i)=>[100*i/256,0]);
edits[0].contours=[[...dense,...poly[0].slice(1)],poly[1]];
// Python supplies a verified composite target, not necessarily in the selector.
if(process.argv[3]) edits.push({id:Number(process.argv[3]),contours:poly});
const build=(family='Ink বাংলা',e=edits)=>buildTTF(base,family,e);
for(const family of ['', '  ', 'NOto HAND','Ink\nMark','Duplex Script Starter']) assert.throws(()=>build(family));
for(const e of [[],[edits[0],edits[0]],...[0,-1,99999,1.1].map(id=>[{id,contours:poly}]),
 ...[[],[[]],[[[0,1],[1,1],[2,1]]],[[[0,0],[Infinity,1],[2,0]]],[poly[1]], [poly[0], [...poly[0]].reverse()]].map(contours=>[{...edits[0],contours}])]) assert.throws(()=>build(undefined,e));
const before=base.slice(),out=build('  Ink বাংলা  ');assert.ok(out instanceof Uint8Array);assert.deepEqual(base,before);
if(process.argv[2]) writeFileSync(process.argv[2],out);
if(process.argv[4]) writeFileSync(process.argv[4],build('Every Target',targets.map(({id})=>({id,contours:poly}))));
