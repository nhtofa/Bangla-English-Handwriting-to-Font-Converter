import test from 'node:test';
import assert from 'node:assert/strict';
import * as studio from '../web/studio.mjs';
const outline = [[[1,1],[2,1],[2,2]]];

test('switching with ink requires explicit discard and leaves the selection intact otherwise', () => {
  const s = new studio.Session();
  s.select(4); s.markInk();
  assert.equal(s.select(7), false);
  assert.equal(s.current,4); assert.equal(s.dirty,true);
  assert.equal(s.select(7,true),true); assert.equal(s.dirty,false);
});
test('both scripts accumulate, replacement is unique, and removal is per glyph', () => {
  const s = new studio.Session();
  for (const id of [4,7,4]) { s.select(id); s.markInk(); s.save(outline, 'pad'+id); }
  assert.deepEqual(s.edits(), [4,7].map(id => ({id,contours:outline})));
  assert.equal(s.saved.get(4).pad,'pad4');
  s.remove(4); assert.deepEqual(s.edits().map(e=>e.id),[7]);
});
test('export requires a saved glyph and no pending ink, empty outlines cannot replace saved work', () => {
  const s = new studio.Session(); s.select(4);
  assert.equal(s.canExport,false); s.markInk(); s.save(outline,'first');
  assert.equal(s.canExport,true); s.markInk(); assert.equal(s.canExport,false);
  assert.equal(s.save([],'blank'),false); assert.equal(s.saved.get(4).pad,'first');
  s.discard(); assert.equal(s.canExport,true); s.remove(4); assert.equal(s.canExport,false);
});
test('pointer positions follow the canvas backing pixels at any display scale', () => {
  assert.deepEqual(studio.padPoint({left:10,top:20,width:200,height:100},400,200,60,95),[100,150]);
});
