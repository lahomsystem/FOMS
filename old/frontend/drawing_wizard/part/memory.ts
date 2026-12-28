/**
 * 그림 종류 기억. 사람이 고른 종류를 그림의 특징과 함께 서버에 남기고, 새 그림이 비슷한 그림의 종류를 따르게 한다.
 */
import type { ImageObject, Part, PartLabel, Sheet, SheetObject, WizardConfig } from '../core/types';
import { cached, classify, UNSURE, type PartGuess } from './ai';
import type { Picture } from './pixels';

type Policy = Partial<NonNullable<WizardConfig['part_memory']>>;

/** 새 그림이 따를 종류. */
export interface Verdict { label: PartLabel; sim: number; n: number; scope: string; conflict?: boolean }

/** 같이 바꿀 그림과 닮은 정도. */
export interface Lookalike { id: string; sim: number }

/** 서버가 기억에 답하는 것. 묻는 것에 따라 칸이 다르다. */
interface Answer { enabled?: boolean; missing?: string[]; items?: Record<string, Verdict | null>; ids?: Lookalike[] }

interface MemoryReply { status: number; data: { success?: boolean; data?: Answer } }

export interface MemorySetup {
  base: string;
  orderId: string | number;
  fetch(url: string, options: RequestInit): Promise<MemoryReply>;
  policy: Policy;
  sheets(): Sheet[];
  /** 불러 둔 그림. 없으면 null. */
  imageFor(key: string): Picture | null;
}

/** 서버에 남길 줄. 이름표만 바뀌었으면 특징(`f` · `fv`)이 없고, 특징만 채울 때는 이름표가 없다. */
interface MemoryItem {
  key: string;
  f?: string;
  fv?: string;
  label?: PartLabel;
  src?: Part['src'];
  ai?: PartLabel;
  conf?: number;
  head?: string;
}

/** 이 창에서 남기거나 물을 때 쓰는 알아본 결과. */
type Guess = Pick<PartGuess, 'feat' | 'fv'> & Partial<PartGuess>;

const MAX_ITEMS = 30;
const FOLLOW_WAIT_MS = 1500;
const SYNC_DELAY_MS = 1500;
const FLUSH_DELAY_MS = 800;
const BACKFILL_MAX = 40;
const VIEW: { [label in PartLabel]?: 'f' | 'i' } = { '정면·내부': 'f', '정면·도어': 'f', '입체·내부': 'i', '입체·도어': 'i' };
let cfg: MemorySetup | null = null;
let queue: Promise<void> = Promise.resolve();
let buffer: MemoryItem[] = [];
let flushTimer = 0;
let syncTimer = 0;
const sent: Record<string, string> = {}; // 그림 키 → 지난번에 보낸 '이름표|출처'
const sims: Record<string, number> = {}; // 그림 id → 따라 한 그림과 닮은 정도(이 창에서만)
let tried: Record<string, boolean> = {};
let backfilled = 0;

/** 바깥에서 받은 설정을 넣는다. 넣기 전에는 아무것도 남기거나 묻지 않는다. */
export function init(setup: MemorySetup | null): void { cfg = setup || null; }

/** 따라 한 그림과 닮은 정도를 적어 둔다. */
export function noteSim(id: string, sim: number | undefined): void { if (typeof sim === 'number') { sims[id] = sim; } }

export function simOf(id: string): number | null { return sims[id] ?? null; }

function on(name: keyof Policy): boolean { return !!(cfg && cfg.policy && cfg.policy[name]); }

/** 이 주문의 그림 파일인가. */
function keyOk(key: string | undefined): key is string {
  return !!cfg && typeof key === 'string' && key.indexOf('orders/' + cfg.orderId + '/drawing_wizard/assets/') === 0;
}

/* 특징은 값이 −1 에서 1 사이라 절반 길이(float16)로 줄여 보내도 된다. */
const f32 = new Float32Array(1);
const u32 = new Uint32Array(f32.buffer);

/** 숫자 하나를 float16 비트로. */
function half(v: number): number {
  f32[0] = v;
  const x = u32[0]!, sign = (x >>> 16) & 0x8000, exp = (x >>> 23) & 0xff, mant = x & 0x7fffff;
  if (exp === 0xff) { return sign | 0x7c00 | (mant ? 0x200 : 0); }
  const e = exp - 127 + 15;
  if (e >= 0x1f) { return sign | 0x7c00; }
  if (e <= 0) {
    if (e < -10) { return sign; }
    return sign | (((mant | 0x800000) >> (1 - e)) + 0x1000 >> 13);
  }
  return sign | ((e << 10) + ((mant + 0x1000) >> 13));
}

/** 특징을 float16 바이트(작은 자리 먼저)로 줄여 base64 글로 만든다. */
export function f16b64(feat: Float32Array): string {
  let bytes = new Uint8Array(feat.length * 2), s = '';
  for (let i = 0; i < feat.length; i++) { const h = half(feat[i]!); bytes[2 * i] = h & 0xff; bytes[2 * i + 1] = h >> 8; }
  for (let j = 0; j < bytes.length; j += 0x2000) { s += String.fromCharCode(...bytes.subarray(j, j + 0x2000)); }
  return window.btoa(s);
}

/** 서버에 보낸다. 실패하면 null 이고 예외는 나지 않는다. */
function post(path: string, body: object): Promise<Answer | null> {
  return cfg!.fetch(cfg!.base + path, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
  }).then(function (r) {
    return (r && r.status === 200 && r.data && r.data.success) ? (r.data.data || {}) : null;
  }, function () { return null; });
}

/** 차례차례 — 앞의 것이 실패해도 다음은 간다. */
function enqueue<T>(fn: () => Promise<T>): Promise<T> {
  const job = queue.then(fn, fn);
  queue = job.then(function () {}, function () {});
  return job;
}

function flush(): void {
  clearTimeout(flushTimer);
  flushTimer = 0;
  while (buffer.length) {
    (function (chunk: MemoryItem[]) {
      enqueue(function () {
        return post('/drawing-wizard/part-memory', { items: chunk }).then(function (d) {
          if (!d) { chunk.forEach(function (it) { if (it.label) { delete sent[it.key]; } }); return; }   // 다음 동기화 때 다시
          backfill(d.missing);
        });
      });
    })(buffer.splice(0, MAX_ITEMS));
  }
}

function push(item: MemoryItem): void {
  buffer.push(item);
  if (buffer.length >= MAX_ITEMS) { flush(); return; }
  if (!flushTimer) { flushTimer = setTimeout(flush, FLUSH_DELAY_MS); }
}

/** 알아본 결과를 서버에 남길 줄로. 이름표는 기억과 짝 규칙까지 거친 것을 쓰고, 없으면 AI 가 붙인 것을 쓴다. */
function memoryItem(o: ImageObject, res: PartGuess): MemoryItem {
  const src = o.part && o.part.src === 'user' ? 'user' : 'ai', label = (o.part && o.part.label) || res.label;
  const item: MemoryItem = { key: o.key, f: f16b64(res.feat), fv: res.fv, label: label, src: src };
  if (res.ai) { item.ai = res.ai; }
  if (typeof res.conf === 'number') { item.conf = res.conf; }
  if (res.head) { item.head = String(res.head).replace(/\.m$/, ''); }
  return item;
}

/** 그림을 알아본 바로 뒤에 특징과 지금 이름표를 남긴다. */
export function remember(o: ImageObject | null, res: PartGuess | null): void {
  if (!on('store') || !o || !keyOk(o.key) || !res || !res.feat || !res.fv) { return; }
  const item = memoryItem(o, res);
  sent[o.key] = item.label + '|' + item.src;
  push(item);
}

/** 이 주문 그림 키 → {label, src}. 같은 그림이 여러 시트에 있으면 사람 이름표가 이기고, 그다음은 나중 것. */
export function labelMap(sheets: Sheet[]): Record<string, Pick<Part, 'label' | 'src'>> {
  const map: Record<string, Pick<Part, 'label' | 'src'>> = {};
  sheets.forEach(function (s) {
    ((s && s.objects) || []).forEach(function (o) {
      if (!o || o.type !== 'image' || !o.key || !o.part || !o.part.label) { return; }
      const cur: Pick<Part, 'label' | 'src'> = { label: o.part.label, src: o.part.src === 'user' ? 'user' : 'ai' }, prev = map[o.key];
      if (!prev || cur.src === 'user' || prev.src !== 'user') { map[o.key] = cur; }
    });
  });
  return map;
}

/** 지난번에 보낸 뒤로 바뀐 이름표만 보낸다. */
function syncNow(): void {
  syncTimer = 0;
  const map = labelMap(cfg!.sheets());
  Object.keys(map).forEach(function (key) {
    const m = map[key]!, sig = m.label + '|' + m.src;
    if (sent[key] !== sig && keyOk(key)) { sent[key] = sig; push({ key: key, label: m.label, src: m.src }); }
  });
  flush();
}

/** 이름표가 바뀌었다. 잠깐 모았다가 한 번에 보낸다. */
export function labelsChanged(): void {
  if (!on('store')) { return; }
  clearTimeout(syncTimer);
  syncTimer = setTimeout(syncNow, SYNC_DELAY_MS);
}

/** 서버에 특징이 없는 그림 — 모델이 이 브라우저에 이미 있으면 특징만 다시 뽑아 보낸다(모델을 새로 받지는 않는다). */
function backfill(missing: string[] | undefined): void {
  if (!missing || !missing.length) { return; }
  cached().then(function (has) {
    if (!has) { return; }
    missing.forEach(function (key) {
      if (tried[key] || backfilled >= BACKFILL_MAX || !keyOk(key)) { return; }
      const img = cfg!.imageFor(key);
      if (!img) { return; }
      tried[key] = true;
      backfilled += 1;
      classify(img).then(function (res) {
        if (res && res.feat && res.fv) { push({ key: key, f: f16b64(res.feat), fv: res.fv }); }
      });
    });
  }, function () {});
}

/** 새 그림이 따를 사람 종류 — {label, sim, n, scope} 또는 null(꺼짐 · 없음 · 갈림 · 1.5초 넘음). */
export function follow(o: ImageObject | null, res: Guess | null): Promise<Verdict | null> {
  if (!on('follow') || !o || !res || !res.feat || !res.fv) { return Promise.resolve(null); }
  const id = String(o.id);
  const ask = post('/drawing-wizard/part-memory/match', { mode: 'follow', items: [{
    id: id, f: f16b64(res.feat), fv: res.fv, key: o.key || '', ai: res.ai || '', label: res.label || '',
    conf: typeof res.conf === 'number' ? res.conf : 0
  }] }).then(function (d) {
    const v = (d && d.enabled && d.items) ? d.items[id]! : null;
    return (v && v.label && !v.conflict) ? v : null;
  });
  const late = new Promise<null>(function (resolve) { setTimeout(function () { resolve(null); }, FOLLOW_WAIT_MS); });
  return Promise.race([ask, late]);
}

/** 내부나 도어로 고친 그림의 주방 짝. 같은 보기(정면 · 입체)의 그림이 딱 하나 더 있으면 그 id 다. */
export function partnerOf(sheet: Sheet | null, o: ImageObject, label: PartLabel): string | null {
  const v = VIEW[label];
  if (!v || !sheet) { return null; }
  const same = (sheet.objects || []).filter(function (x) {
    return x && x !== o && x.type === 'image' && x.part && VIEW[x.part.label] === v;
  });
  return same.length === 1 ? same[0]!.id : null;
}

/** 같이 바꿔도 되는 그림인가. 사람이 정한 것 · 잠근 것 · 이미 그 이름인 것은 뺀다. */
function canSpreadTo(x: SheetObject, label: PartLabel): x is ImageObject & { part: Part } {
  return x.type === 'image' && keyOk(x.key) && !!x.part && x.part.src !== 'user' && !x.locked && x.part.label !== label;
}

/** 사람이 o 를 label 로 고쳤을 때 같이 바꿀, 같은 시트의 닮은 그림. 주방 짝은 뺀다. */
export function spread(sheet: Sheet | null, o: ImageObject | null, label: PartLabel): Promise<Lookalike[]> {
  if (!on('spread') || !sheet || !o || !keyOk(o.key)) { return Promise.resolve([]); }
  const partner = partnerOf(sheet, o, label), items: (Pick<ImageObject, 'id' | 'key'> & Pick<Part, 'label'>)[] = [];
  (sheet.objects || []).forEach(function (x) {
    if (!x || x === o || x.id === partner || !canSpreadTo(x, label)) { return; }
    items.push({ id: String(x.id), key: x.key, label: x.part.label || UNSURE });
  });
  if (!items.length) { return Promise.resolve([]); }
  flush();   // 고친 그림의 특징 줄이 먼저 들어간 뒤에 묻는다
  return enqueue(function () {
    return post('/drawing-wizard/part-memory/match', { mode: 'spread', key: o.key, label: label, items: items.slice(0, MAX_ITEMS) });
  }).then(function (d) { return (d && d.enabled && d.ids) ? d.ids : []; }, function () { return []; });
}

/** 기억을 따라 붙인 이름표인가. */
export function isMem(part: Part | null | undefined): boolean { return !!part && part.src !== 'user' && /\.m$/.test(String(part.head || '')); }

/** 기억을 따른 이름표는 분류기 판 이름 뒤에 '.m' 을 붙인다. 서버가 16자까지만 받는다. */
export function memHead(head: string | undefined): string {
  const h = String(head || 'h0').replace(/\.m$/, '');
  return (h.length > 14 ? h.slice(0, 14) : h) + '.m';
}
