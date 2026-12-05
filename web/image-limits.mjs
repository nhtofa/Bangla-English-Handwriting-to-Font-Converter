// Inspect the file container before handing compressed data to a browser decoder.
const MAX_BYTES = 12 * 1024 * 1024;
const MAX_PIXELS = 16_000_000;
const MAX_ANIMATION_PIXELS = 32_000_000;
const invalid = () => new Error('Choose a valid PNG, JPEG, or WebP image.');
const tooLarge = () => new Error('Crop or resize the image to 16 megapixels or less. For long animations, export a single frame.');

function checkSize(width, height, frames = 1) {
  if (!width || !height || !frames) throw invalid();
  if (width * height > MAX_PIXELS || frames > 64 || width * height * frames > MAX_ANIMATION_PIXELS) throw tooLarge();
  return [width, height];
}

const tag = (v, p) => String.fromCharCode(...new Uint8Array(v.buffer, v.byteOffset + p, 4));
const little24 = (v, p) => v.getUint16(p, true) + v.getUint8(p + 2) * 65536;

function png(v) {
  if (v.byteLength < 33 || v.getUint32(0) !== 0x89504e47 || v.getUint32(4) !== 0x0d0a1a0a ||
      v.getUint32(8) !== 13 || tag(v, 12) !== 'IHDR') throw invalid();
  const size = checkSize(v.getUint32(16), v.getUint32(20));
  let declaredFrames = 0, frameCount = 0;
  for (let p = 33; p + 12 <= v.byteLength;) {
    const length = v.getUint32(p), type = tag(v, p + 4);
    if (length > v.byteLength - p - 12) throw invalid();
    if (type === 'IHDR') throw invalid();
    if (type === 'acTL') {
      if (length !== 8 || declaredFrames) throw invalid();
      declaredFrames = v.getUint32(p + 8);
      checkSize(...size, declaredFrames);
    }
    if (type === 'fcTL') {
      if (length !== 26 || ++frameCount > declaredFrames) throw invalid();
      const [w, h] = checkSize(v.getUint32(p + 12), v.getUint32(p + 16));
      if (v.getUint32(p + 20) + w > size[0] || v.getUint32(p + 24) + h > size[1]) throw invalid();
    }
    if (type === 'IEND') {
      if (length || frameCount !== declaredFrames) throw invalid();
      return size;
    }
    p += length + 12;
  }
  throw invalid();
}

function jpeg(v) {
  if (v.byteLength < 4 || v.getUint16(0) !== 0xffd8) throw invalid();
  for (let p = 2; p + 3 <= v.byteLength;) {
    if (v.getUint8(p++) !== 0xff) throw invalid();
    while (p < v.byteLength && v.getUint8(p) === 0xff) p++;
    if (p >= v.byteLength) throw invalid();
    const marker = v.getUint8(p++);
    if (marker === 0xd9 || marker === 0xda || p + 2 > v.byteLength) throw invalid();
    if (marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) continue;
    const len = v.getUint16(p);
    if (len < 2 || len > v.byteLength - p) throw invalid();
    if (marker >= 0xc0 && marker <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(marker)) {
      if (len < 8) throw invalid();
      return checkSize(v.getUint16(p + 5), v.getUint16(p + 3));
    }
    p += len;
  }
  throw invalid();
}

function webp(v) {
  if (v.byteLength < 30 || tag(v, 0) !== 'RIFF' || tag(v, 8) !== 'WEBP' || v.getUint32(4, true) !== v.byteLength - 8) throw invalid();
  let canvas, imageCount = 0, frames = 0;
  function chunks(start, end, frameSize) {
    for (let p = start; p < end;) {
      if (p + 8 > end) throw invalid();
      const kind = tag(v, p), len = v.getUint32(p + 4, true), q = p + 8;
      const next = q + len + len % 2;
      if (next > end) throw invalid();
      let size;
      if (kind === 'VP8X') {
        if (frameSize || canvas || p !== 12 || len !== 10) throw invalid();
        canvas = checkSize(1 + little24(v, q + 4), 1 + little24(v, q + 7));
      } else if (kind === 'ANMF') {
        if (frameSize || !canvas || len < 16) throw invalid();
        checkSize(...canvas, ++frames);
        const bounds = checkSize(1 + little24(v, q + 6), 1 + little24(v, q + 9));
        if (2 * little24(v, q) + bounds[0] > canvas[0] || 2 * little24(v, q + 3) + bounds[1] > canvas[1]) throw invalid();
        const before = imageCount;
        chunks(q + 16, q + len, bounds);
        if (imageCount !== before + 1) throw invalid();
      } else if (kind === 'VP8 ') {
        if (len < 10 || v.getUint8(q + 3) !== 0x9d || v.getUint16(q + 4) !== 0x012a) throw invalid();
        size = checkSize(v.getUint16(q + 6, true) & 0x3fff, v.getUint16(q + 8, true) & 0x3fff);
      } else if (kind === 'VP8L') {
        if (len < 5 || v.getUint8(q) !== 0x2f) throw invalid();
        const bits = v.getUint32(q + 1, true);
        size = checkSize(1 + (bits & 0x3fff), 1 + ((bits >>> 14) & 0x3fff));
      }
      if (size) {
        const expected = frameSize || canvas || size;
        if (expected[0] !== size[0] || expected[1] !== size[1]) throw invalid();
        canvas ||= size;
        imageCount++;
      }
      p = next;
    }
  }
  chunks(12, v.byteLength);
  if (!canvas || imageCount !== (frames || 1)) throw invalid();
  return canvas;
}

export async function checkImageFile(file) {
  if (file.size > MAX_BYTES) throw new Error('Choose an image smaller than or equal to 12 MiB.');
  const format = new Map([['image/png', png], ['image/jpeg', jpeg], ['image/webp', webp]]).get(file.type);
  if (!format) throw invalid();
  return format(new DataView(await file.arrayBuffer()));
}
