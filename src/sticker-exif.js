'use strict';

/**
 * sticker-exif.js — metadata WA + hash audio untuk stiker bersuara.
 *
 * Klien WhatsApp membaca `sound-sha256` dari chunk EXIF di dalam WebP sebelum
 * memutar audio. Tanpa hash itu klien menolak audio dan hanya menampilkan
 * "Tidak bisa memutar suara stiker". Stiker biasa tetap tampil tanpa EXIF,
 * jadi blok ini hanya wajib untuk stiker bersuara.
 *
 * Tata letak (mengikuti stiker bersuara asli WhatsApp):
 *   RIFF/WEBP -> VP8X (flag EXIF + animasi) -> ANIM/ANMF -> ... -> EXIF
 *   EXIF = TIFF big-endian, satu entri IFD0, tag 0x5741 ("WA"), JSON UTF-8.
 */

const STICKER_SIDE_PX = 512;

function makeWebpChunk(fourcc, data) {
  const payload = Buffer.isBuffer(data) ? data : Buffer.from(data);
  const pad = payload.length & 1;
  const out = Buffer.alloc(8 + payload.length + pad);
  out.write(fourcc, 0, 4, 'ascii');
  out.writeUInt32LE(payload.length, 4);
  payload.copy(out, 8);
  return out;
}

function readWebpChunks(bufIn) {
  const buf = Buffer.isBuffer(bufIn) ? bufIn : Buffer.from(bufIn);
  if (buf.length < 12 || buf.toString('ascii', 0, 4) !== 'RIFF' || buf.toString('ascii', 8, 12) !== 'WEBP') {
    throw new Error('wadah WebP tidak sah');
  }
  const chunks = [];
  let offset = 12;
  while (offset + 8 <= buf.length) {
    const fourcc = buf.toString('ascii', offset, offset + 4);
    const size = buf.readUInt32LE(offset + 4);
    const dataEnd = offset + 8 + size;
    if (dataEnd > buf.length) throw new Error(`chunk ${fourcc} terpotong di ${offset}`);
    chunks.push({ fourcc, data: buf.subarray(offset + 8, dataEnd) });
    offset = dataEnd + (size & 1);
  }
  return chunks;
}

function writeUInt24LE(buf, offset, value) {
  buf[offset] = value & 0xff;
  buf[offset + 1] = (value >> 8) & 0xff;
  buf[offset + 2] = (value >> 16) & 0xff;
}

function readUInt24LE(buf, offset) {
  return buf[offset] | (buf[offset + 1] << 8) | (buf[offset + 2] << 16);
}

/** TIFF big-endian, satu entri: tag 0x5741, tipe UNDEFINED, JSON di offset 26. */
function buildWhatsAppExif(meta) {
  const jsonBytes = Buffer.from(JSON.stringify(meta), 'utf8');
  const header = Buffer.alloc(26);
  header[0] = 0x4d;
  header[1] = 0x4d;
  header[2] = 0x00;
  header[3] = 0x2a;
  header.writeUInt32BE(8, 4);
  header.writeUInt16BE(1, 8);
  header.writeUInt16BE(0x5741, 10);
  header.writeUInt16BE(7, 12);
  header.writeUInt32BE(jsonBytes.length, 14);
  header.writeUInt32BE(26, 18);
  header.writeUInt32BE(0, 22);
  return Buffer.concat([header, jsonBytes]);
}

/** Metadata yang dibaca kembali dari WebP. Dipakai uji mandiri. */
function extractWhatsAppExifMeta(bufIn) {
  const chunks = readWebpChunks(bufIn);
  const exif = chunks.find((c) => c.fourcc === 'EXIF');
  if (!exif || exif.data.length <= 26) return null;
  const payload = exif.data;
  if (payload[0] === 0x4d && payload[1] === 0x4d && payload.readUInt16BE(10) === 0x5741) {
    const len = payload.readUInt32BE(14);
    const off = payload.readUInt32BE(18);
    if (off + len <= payload.length) {
      return JSON.parse(payload.subarray(off, off + len).toString('utf8'));
    }
  }
  return null;
}

function inferDimensions(chunks) {
  const vp8x = chunks.find((c) => c.fourcc === 'VP8X');
  if (vp8x && vp8x.data.length >= 10) {
    return { width: readUInt24LE(vp8x.data, 4) + 1, height: readUInt24LE(vp8x.data, 7) + 1 };
  }
  const vp8l = chunks.find((c) => c.fourcc === 'VP8L');
  if (vp8l && vp8l.data.length >= 5 && vp8l.data[0] === 0x2f) {
    const bits = vp8l.data.readUInt32LE(1);
    return { width: (bits & 0x3fff) + 1, height: ((bits >> 14) & 0x3fff) + 1 };
  }
  const vp8 = chunks.find((c) => c.fourcc === 'VP8 ');
  if (vp8 && vp8.data.length >= 10 && vp8.data[3] === 0x9d && vp8.data[4] === 0x01 && vp8.data[5] === 0x2a) {
    return { width: vp8.data.readUInt16LE(6) & 0x3fff, height: vp8.data.readUInt16LE(8) & 0x3fff };
  }
  return { width: STICKER_SIDE_PX, height: STICKER_SIDE_PX };
}

/**
 * Sisipkan EXIF WA ke WebP. Stiker diam dengan audio dibungkus jadi animasi
 * satu bingkai, karena klien hanya memutar audio pada stiker animasi.
 */
function injectWhatsAppExif(bufIn, meta, { forceAnimatedDurationMs = 0 } = {}) {
  const chunks = readWebpChunks(bufIn);
  const exifBytes = buildWhatsAppExif(meta);
  const { width, height } = inferDimensions(chunks);
  const hasAnim = chunks.some((c) => c.fourcc === 'ANIM') && chunks.some((c) => c.fourcc === 'ANMF');
  const vp8xChunk = chunks.find((c) => c.fourcc === 'VP8X');
  const hasAlpha = Boolean(
    (vp8xChunk && (vp8xChunk.data[0] & 0x10))
    || chunks.some((c) => c.fourcc === 'ALPH' || c.fourcc === 'VP8L'),
  );

  let outChunks;
  if (hasAnim) {
    const xmp = chunks.filter((c) => c.fourcc === 'XMP ');
    const filtered = chunks.filter((c) => c.fourcc !== 'EXIF' && c.fourcc !== 'VP8X' && c.fourcc !== 'XMP ');
    const vp8x = Buffer.alloc(10);
    vp8x[0] = ((vp8xChunk ? vp8xChunk.data[0] : 0) | 0x02 | 0x08 | (hasAlpha ? 0x10 : 0));
    writeUInt24LE(vp8x, 4, width - 1);
    writeUInt24LE(vp8x, 7, height - 1);
    outChunks = [
      makeWebpChunk('VP8X', vp8x),
      ...filtered.map((c) => makeWebpChunk(c.fourcc, c.data)),
      makeWebpChunk('EXIF', exifBytes),
      ...xmp.map((c) => makeWebpChunk(c.fourcc, c.data)),
    ];
  } else {
    const frames = chunks.filter((c) => c.fourcc === 'ALPH' || c.fourcc === 'VP8 ' || c.fourcc === 'VP8L');
    if (!frames.some((c) => c.fourcc === 'VP8 ' || c.fourcc === 'VP8L')) {
      throw new Error('WebP tidak berisi bitstream VP8/VP8L');
    }
    const framePayload = Buffer.concat(frames.map((c) => makeWebpChunk(c.fourcc, c.data)));
    if (forceAnimatedDurationMs > 0) {
      const vp8x = Buffer.alloc(10);
      vp8x[0] = 0x02 | 0x08 | (hasAlpha ? 0x10 : 0);
      writeUInt24LE(vp8x, 4, width - 1);
      writeUInt24LE(vp8x, 7, height - 1);
      const anim = Buffer.alloc(6);
      const anmf = Buffer.alloc(16);
      writeUInt24LE(anmf, 0, 0);
      writeUInt24LE(anmf, 3, 0);
      writeUInt24LE(anmf, 6, width - 1);
      writeUInt24LE(anmf, 9, height - 1);
      writeUInt24LE(anmf, 12, Math.max(100, Math.min(0xffffff, Math.round(forceAnimatedDurationMs))));
      anmf[15] = 0x02;
      outChunks = [
        makeWebpChunk('VP8X', vp8x),
        makeWebpChunk('ANIM', anim),
        makeWebpChunk('ANMF', Buffer.concat([anmf, framePayload])),
        makeWebpChunk('EXIF', exifBytes),
      ];
    } else {
      const vp8x = Buffer.alloc(10);
      vp8x[0] = 0x08 | (hasAlpha ? 0x10 : 0);
      writeUInt24LE(vp8x, 4, width - 1);
      writeUInt24LE(vp8x, 7, height - 1);
      outChunks = [makeWebpChunk('VP8X', vp8x), framePayload, makeWebpChunk('EXIF', exifBytes)];
    }
  }

  const body = Buffer.concat(outChunks);
  const riff = Buffer.alloc(12);
  riff.write('RIFF', 0, 4, 'ascii');
  riff.writeUInt32LE(4 + body.length, 4);
  riff.write('WEBP', 8, 4, 'ascii');
  return Buffer.concat([riff, body]);
}

module.exports = { injectWhatsAppExif, extractWhatsAppExifMeta, buildWhatsAppExif, readWebpChunks };
