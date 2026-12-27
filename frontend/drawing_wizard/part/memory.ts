// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 그림 조각 — part-memory. */

const MAX_ITEMS = 30;
const FOLLOW_WAIT_MS = 1500;
const SYNC_DELAY_MS = 1500;
const FLUSH_DELAY_MS = 800;
const BACKFILL_MAX = 40;
const VIEW = { '정면·내부': 'f', '정면·도어': 'f', '입체·내부': 'i', '입체·도어': 'i' };
let cfg = null;
let queue = Promise.resolve();
let buffer = [];
let flushTimer = 0;
let syncTimer = 0;
const sent = {}; // 그림 키 → '이름표|출처' 지난번 보낸 것
const sims = {}; // 그림 id → 따른 기억 닮음(이 창에서만)
let tried = {};
let backfilled = 0;

function on(name) { return !!(cfg && cfg.policy && cfg.policy[name]); }

function keyOk(key) {
  return !!cfg && typeof key === 'string' && key.indexOf('orders/' + cfg.orderId + '/drawing_wizard/assets/') === 0;
}

/* float32 → float16(IEEE 754 반정밀도) 비트. 특징은 L2 정규화라 값이 −1~1 이다. */
const f32 = new Float32Array(1);
const u32 = new Uint32Array(f32.buffer);

function half(v) {
  f32[0] = v;
  const x = u32[0], sign = (x >>> 16) & 0x8000, exp = (x >>> 23) & 0xff, mant = x & 0x7fffff;
  if (exp === 0xff) { return sign | 0x7c00 | (mant ? 0x200 : 0); }
  const e = exp - 127 + 15;
  if (e >= 0x1f) { return sign | 0x7c00; }
  if (e <= 0) {
    if (e < -10) { return sign; }
    return sign | (((mant | 0x800000) >> (1 - e)) + 0x1000 >> 13);
  }
  return sign | ((e << 10) + ((mant + 0x1000) >> 13));
}

/** 특징(Float32Array) → float16 little-endian 바이트 → base64(768개면 2,048자). */
export function f16b64(feat) {
  let bytes = new Uint8Array(feat.length * 2), s = '';
  for (let i = 0; i < feat.length; i++) { const h = half(feat[i]); bytes[2 * i] = h & 0xff; bytes[2 * i + 1] = h >> 8; }
  for (let j = 0; j < bytes.length; j += 0x2000) { s += String.fromCharCode.apply(null, bytes.subarray(j, j + 0x2000)); }
  return window.btoa(s);
}

function post(path, body) {
  return cfg.fetch(cfg.base + path, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
  }).then(function (r) {
    return (r && r.status === 200 && r.data && r.data.success) ? (r.data.data || {}) : null;
  }, function () { return null; });
}

/** 차례차례 — 앞의 것이 실패해도 다음은 간다. */
function enqueue(fn) {
  const job = queue.then(fn, fn);
  queue = job.then(function () {}, function () {});
  return job;
}

function flush() {
  clearTimeout(flushTimer);
  flushTimer = 0;
  while (buffer.length) {
    (function (chunk) {
      enqueue(function () {
        return post('/drawing-wizard/part-memory', { items: chunk }).then(function (d) {
          if (!d) { chunk.forEach(function (it) { if (it.label) { delete sent[it.key]; } }); return; }   // 다음 동기화 때 다시
          backfill(d.missing);
        });
      });
    })(buffer.splice(0, MAX_ITEMS));
  }
}

function push(item) {
  buffer.push(item);
  if (buffer.length >= MAX_ITEMS) { flush(); return; }
  if (!flushTimer) { flushTimer = setTimeout(flush, FLUSH_DELAY_MS); }
}

/** 분류 직후 — 특징과 지금 이름표를 남긴다(o.part 는 follow · 짝 규칙을 거친 최종 이름표). */
export function remember(o, res) {
  if (!on('store') || !o || !keyOk(o.key) || !res || !res.feat || !res.fv) { return; }
  const p = o.part || {}, src = p.src === 'user' ? 'user' : 'ai', label = p.label || res.label;
  const item = { key: o.key, f: f16b64(res.feat), fv: res.fv, label: label, src: src };
  if (res.ai) { item.ai = res.ai; }
  if (typeof res.conf === 'number') { item.conf = res.conf; }
  if (res.head) { item.head = String(res.head).replace(/\.m$/, ''); }
  sent[o.key] = label + '|' + src;
  push(item);
}

/** 이 주문 그림 키 → {label, src}. 같은 그림이 여러 시트에 있으면 사람 이름표가 이기고, 그다음은 나중 것. */
export function labelMap(sheets) {
  const map = {};
  (sheets || []).forEach(function (s) {
    ((s && s.objects) || []).forEach(function (o) {
      if (!o || o.type !== 'image' || !o.key || !o.part || !o.part.label) { return; }
      const cur = { label: o.part.label, src: o.part.src === 'user' ? 'user' : 'ai' }, prev = map[o.key];
      if (!prev || cur.src === 'user' || prev.src !== 'user') { map[o.key] = cur; }
    });
  });
  return map;
}

function syncNow() {
  syncTimer = 0;
  const map = labelMap(cfg.sheets());
  Object.keys(map).forEach(function (key) {
    const m = map[key], sig = m.label + '|' + m.src;
    if (sent[key] !== sig && keyOk(key)) { sent[key] = sig; push({ key: key, label: m.label, src: m.src }); }
  });
  flush();
}

export function labelsChanged() {
  if (!on('store')) { return; }
  clearTimeout(syncTimer);
  syncTimer = setTimeout(syncNow, SYNC_DELAY_MS);
}

/** 서버에 특징이 없는 그림 — 모델이 이 브라우저에 이미 있으면 특징만 다시 뽑아 보낸다(24MB 를 새로 받지는 않는다). */
function backfill(missing) {
  const ai = window.FomsPartAI;
  if (!missing || !missing.length || !cfg.imageFor || !ai || typeof ai.cached !== 'function') { return; }
  ai.cached().then(function (has) {
    if (!has) { return; }
    missing.forEach(function (key) {
      if (tried[key] || backfilled >= BACKFILL_MAX || !keyOk(key)) { return; }
      const img = cfg.imageFor(key);
      if (!img) { return; }
      tried[key] = true;
      backfilled += 1;
      ai.classify(img).then(function (res) {
        if (res && res.feat && res.fv) { push({ key: key, f: f16b64(res.feat), fv: res.fv }); }
      });
    });
  }, function () {});
}

/** 새 그림이 따를 사람 종류 — {label, sim, n, scope} 또는 null(꺼짐 · 없음 · 갈림 · 1.5초 넘음). */
export function follow(o, res) {
  if (!on('follow') || !o || !res || !res.feat || !res.fv) { return Promise.resolve(null); }
  const id = String(o.id);
  const ask = post('/drawing-wizard/part-memory/match', { mode: 'follow', items: [{
    id: id, f: f16b64(res.feat), fv: res.fv, key: o.key || '', ai: res.ai || '', label: res.label || '',
    conf: typeof res.conf === 'number' ? res.conf : 0
  }] }).then(function (d) {
    const v = (d && d.enabled && d.items) ? d.items[id] : null;
    return (v && v.label && !v.conflict) ? v : null;
  });
  const late = new Promise(function (resolve) { setTimeout(function () { resolve(null); }, FOLLOW_WAIT_MS); });
  return Promise.race([ask, late]);
}

/** 내부/도어로 고친 그림의 주방 짝 — 같은 보기(정면 · 입체) 그림이 딱 하나 더 있으면 그 id. */
export function partnerOf(sheet, o, label) {
  const v = VIEW[label];
  if (!v || !sheet) { return null; }
  const same = (sheet.objects || []).filter(function (x) {
    return x && x !== o && x.type === 'image' && x.part && VIEW[x.part.label] === v;
  });
  return same.length === 1 ? same[0].id : null;
}

/** 사람이 o 를 label 로 고쳤다 — 같은 시트의 닮은 AI 이름표 그림 [{id, sim}]. 사람 이름표 · 잠금 · 짝은 뺀다. */
export function spread(sheet, o, label) {
  if (!on('spread') || !sheet || !o || !keyOk(o.key)) { return Promise.resolve([]); }
  const partner = partnerOf(sheet, o, label), items = [];
  (sheet.objects || []).forEach(function (x) {
    if (!x || x === o || x.type !== 'image' || !keyOk(x.key) || !x.part || x.part.src === 'user' || x.locked) { return; }
    if (x.id === partner || x.part.label === label) { return; }
    items.push({ id: String(x.id), key: x.key, label: x.part.label || '미분류' });
  });
  if (!items.length) { return Promise.resolve([]); }
  flush();   // 고친 그림의 특징 줄이 먼저 들어간 뒤에 묻는다
  return enqueue(function () {
    return post('/drawing-wizard/part-memory/match', { mode: 'spread', key: o.key, label: label, items: items.slice(0, MAX_ITEMS) });
  }).then(function (d) { return (d && d.enabled && d.ids) ? d.ids : []; }, function () { return []; });
}

export function isMem(part) { return !!part && part.src !== 'user' && /\.m$/.test(String(part.head || '')); }

/** 기억을 따른 이름표의 판 표시 — 'h1' → 'h1.m'(서버 head 규칙 16자 안). */
export function memHead(head) {
  const h = String(head || 'h0').replace(/\.m$/, '');
  return (h.length > 14 ? h.slice(0, 14) : h) + '.m';
}
