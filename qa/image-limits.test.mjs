import { test } from 'node:test';
import assert from 'node:assert/strict';
import { checkImageFile } from '../web/image-limits.mjs';

const file = (bytes, type) => new Blob([bytes], {type});
const decode = s => Buffer.from(s, 'base64');

test('bounded input is checked before the file is read', async () => {
  let read = false;
  await assert.rejects(checkImageFile({type:'image/png', size:13*1024*1024, arrayBuffer() { read = true; }}), /12 MiB/);
  assert.equal(read, false);
});

test('unsupported, incomplete and incorrectly labeled inputs are rejected', async () => {
  await assert.rejects(checkImageFile(file([0], 'image/gif')), /valid/);
  await assert.rejects(checkImageFile(file(new Uint8Array(20), 'image/png')), /valid/);
  await assert.rejects(checkImageFile(file(Buffer.from('RIFF'), 'image/jpeg')), /valid/);
});

test('reads the dimensions of PNG', async () => {
  const bytes = decode('iVBORw0KGgoAAAANSUhEUgAAAAMAAAACCAIAAAASFvFNAAAAC0lEQVR4nGNgwAQAABQAAX3+Hu4AAAAASUVORK5CYII=');
  assert.deepEqual(await checkImageFile(file(bytes, 'image/png')), [3, 2]);
});

test('reads the dimensions of JPEG', async () => {
  const bytes = decode('/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAACAAMDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAj/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFAEBAAAAAAAAAAAAAAAAAAAAAP/EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAMAwEAAhEDEQA/AJ/AB//Z');
  assert.deepEqual(await checkImageFile(file(bytes, 'image/jpeg')), [3, 2]);
});

test('reads the dimensions of progressive JPEG', async () => {
  const bytes = decode('/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wgARCAACAAMDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAf/xAAUAQEAAAAAAAAAAAAAAAAAAAAA/9oADAMBAAIQAxAAAAGfg//EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAQUCf//EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQMBAT8Bf//EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQIBAT8Bf//EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEABj8Cf//EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAT8hf//aAAwDAQACAAMAAAAQA//EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQMBAT8Qf//EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQIBAT8Qf//EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAT8Qf//Z');
  assert.deepEqual(await checkImageFile(file(bytes, 'image/jpeg')), [3, 2]);
});

test('reads the dimensions of lossless WebP', async () => {
  const bytes = decode('UklGRhoAAABXRUJQVlA4TA4AAAAvAkAAAAcQEf0PRET/Aw==');
  assert.deepEqual(await checkImageFile(file(bytes, 'image/webp')), [3, 2]);
});

test('reads the dimensions of lossy WebP', async () => {
  const bytes = decode('UklGRiQAAABXRUJQVlA4IBgAAAAwAQCdASoDAAIAAgA0JaQAA3AA/vv9UAA=');
  assert.deepEqual(await checkImageFile(file(bytes, 'image/webp')), [3, 2]);
});

test('reads the dimensions of animated PNG', async () => {
  const bytes = decode('iVBORw0KGgoAAAANSUhEUgAAAAMAAAACCAIAAAASFvFNAAAACGFjVEwAAAACAAAAAPONk3AAAAAaZmNUTAAAAAAAAAADAAAAAgAAAAAAAAAAAAEACgAAP7ZcWAAAAAtJREFUeJxjYMAEAAAUAAF9/h7uAAAAGmZjVEwAAAABAAAAAwAAAAIAAAAAAAAAAAABAAoAAKTFtowAAAAaZmRBVAAAAAJ4nGP8//8/AwMDAwMDEwMMAAA2BgMBdwR2NAAAAABJRU5ErkJggg==');
  assert.deepEqual(await checkImageFile(file(bytes, 'image/png')), [3, 2]);
});

test('reads the dimensions of animated WebP', async () => {
  const bytes = decode('UklGRpQAAABXRUJQVlA4WAoAAAACAAAAAgAAAQAAQU5JTQYAAAAAAAAAAABBTk1GMAAAAAAAAAAAAAIAAAEAAGQAAAJWUDggGAAAADABAJ0BKgMAAgABQCYlpAADcAD+/TZoAEFOTUYwAAAAAAAAAAAAAgAAAQAAZAAAAFZQOCAYAAAANAEAnQEqAwACAAAAJiWkAANwAP789AAA');
  assert.deepEqual(await checkImageFile(file(bytes, 'image/webp')), [3, 2]);
});

test('checks the declared canvas budget before decoding', async () => {
  const png = decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aN2kAAAAASUVORK5CYII=');
  png.writeUInt32BE(5000, 16);
  png.writeUInt32BE(4000, 20);
  await assert.rejects(checkImageFile(file(png, 'image/png')), /16 megapixels/);
});
