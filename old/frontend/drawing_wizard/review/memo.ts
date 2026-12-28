/**
 * 시트를 읽어 확실히 잘못된 것만 메모한다. 화면은 건드리지 않고 시트의 그림도 고치지 않는다.
 * 끈 메모와 이미 보인 메모의 이름은 시트의 `review` 에 남아 저장할 때 같이 나간다.
 */
import type { BomRows, Compared, WantedLine } from '../bom/compare';
import type { Box, FormField, ImageObject, ReviewNotes, Sheet, TextObject } from '../core/types';

/** 메모 하나. `ids` 는 [보기]로 고를 그림, `field` 는 [보기]로 갈 머리칸이다. */
export interface ReviewMemo { rule: string; keys: string[]; text: string; ids: string[]; field: FormField | null }

/** 마법사가 재어 건네는 것. 없는 것으로는 그 메모를 내지 않는다. */
export interface ReviewContext {
  /** '미분류' 이름표. */
  unsure?: string;
  border?: { x0: number; y0: number; x1: number; y1: number } | null;
  /** 치수 글자가 이보다 작게 보이면 메모한다. */
  minText?: number;
  bom?: {
    parseBom(texts: (string | null | undefined)[]): BomRows;
    compare(lines: WantedLine[], rows: BomRows): Compared[];
  } | null;
  /** 그림 속 치수 글자의 높이. 모르면 0 이다. */
  textOf?(o: ImageObject): number;
  rectOf?(o: ImageObject): Box | null;
}

/** 규칙 하나가 찾은 것. */
interface Found { key: string; ids?: string[]; field?: FormField; name?: string; px?: number; note?: string }
interface Rule { name: string; find(s: Sheet, ctx: ReviewContext): Found[]; say(fs: Found[], ctx: ReviewContext): string }
type MaybeSheet = Sheet | null | undefined;

export const KEY_RE = /^[0-9A-Za-z가-힣:_.-]{1,40}$/; // 서버가 받는 이름의 모양과 같다
export const MAX_KEYS = 40;
const EDGE = 2; // 테두리에 딱 붙인 그림은 밖이 아니다(px)
const BOM_SHOW = 3; // 자재표 다른 줄은 3줄까지 적고 나머지는 '외 N줄'
const HEAD: [FormField, string][] = [['customer_name', '고객명'], ['phone', '연락처'], ['address', '주소'], ['sales_manager', '영업 담당']];
const NO_TEXT: Record<string, boolean> = { '사진': true, '그림 아님': true }; // 치수 글자를 따지지 않는 종류

function images(s: MaybeSheet): ImageObject[] { return ((s && s.objects) || []).filter(function (o): o is ImageObject { return o && o.type === 'image'; }); }

function blank(v: unknown): boolean { return typeof v !== 'string' || !v.trim(); }

/** 이름으로 쓸 수 있는 글자만 남긴다. */
function keys(v: unknown): string[] { return Array.isArray(v) ? v.filter(function (k: unknown): k is string { return typeof k === 'string' && KEY_RE.test(k); }) : []; }

/** 자재표 칸 이름을 메모 이름에 쓸 글로 바꾼다. 쓸 수 없는 글자는 빼고 빈칸은 '_' 로 둔다. */
export function keyOf(text: string | null | undefined): string {
  return String(text == null ? '' : text).trim().replace(/\s+/g, '_').replace(/[^0-9A-Za-z가-힣_.-]/g, '').slice(0, 30) || 'x';
}

/** 앞뒤 순서를 지키며 합친다 — 넘치면 오래된 것부터 버린다. */
function merge(a: unknown, b: unknown): string[] {
  const out: string[] = [];
  keys(a).concat(keys(b)).forEach(function (k) { if (out.indexOf(k) < 0) { out.push(k); } });
  return out.slice(-MAX_KEYS);
}

function texts(s: MaybeSheet): string[] {
  return ((s && s.objects) || []).filter(function (o): o is TextObject { return o && o.type === 'text'; }).map(function (o) { return o.text; });
}

/** 그림을 한데 묶은 메모. 그림이 없으면 메모도 없다. */
function pictures(key: string, ids: string[]): Found[] { return ids.length ? [{ key: key, ids: ids }] : []; }

/** 묶은 그림의 수. */
function n(fs: Found[]): number { return fs[0]!.ids!.length; }

function findHead(s: Sheet): Found[] {
  const form = (s && s.form) || {};
  return HEAD.filter(function (f) { return blank(form[f[0]]); })
    .map(function (f) { return { key: 'head:' + f[0], field: f[0], name: f[1] }; });
}

function findUnsorted(s: Sheet, ctx: ReviewContext): Found[] {
  return pictures('unsorted', images(s).filter(function (o) { return o.part && o.part.label === ctx.unsure; }).map(function (o) { return o.id; }));
}

function findDup(s: Sheet): Found[] {
  const seen: Record<string, boolean> = {}, ids: string[] = [];
  images(s).forEach(function (o) {
    if (!o.key) { return; }
    if (seen[o.key]) { ids.push(o.id); } else { seen[o.key] = true; }
  });
  return pictures('dup', ids);
}

function findOutside(s: Sheet, ctx: ReviewContext): Found[] {
  const B = ctx.border, rectOf = ctx.rectOf;
  if (!B || !rectOf) { return []; }
  return pictures('outside', images(s).filter(function (o) {
    const r = rectOf(o);
    return r && (r.x < B.x0 - EDGE || r.y < B.y0 - EDGE || r.x + r.w > B.x1 + EDGE || r.y + r.h > B.y1 + EDGE);
  }).map(function (o) { return o.id; }));
}

function minTextOf(ctx: ReviewContext): number { return ctx.minText && ctx.minText > 0 ? ctx.minText : 8; }

/** 치수 글자가 시트에서 보이는 높이. 자동 배치와 같은 잣대로 잰다. 글자가 없거나 재지 못하면 null 이다. */
function seenTextPx(o: ImageObject, textOf: (o: ImageObject) => number): number | null {
  if (o.part && NO_TEXT[o.part.label]) { return null; }
  const tx = textOf(o), nw = o.natural_w || o.w;
  return (tx > 0 && nw > 0 && o.w > 0) ? tx * o.w / nw : null;
}

function findSmallText(s: Sheet, ctx: ReviewContext): Found[] {
  const ids: string[] = [], min = minTextOf(ctx), textOf = ctx.textOf;
  let least = Infinity;
  if (!textOf) { return []; }
  images(s).forEach(function (o) {
    const px = seenTextPx(o, textOf);
    if (px != null && px < min) { ids.push(o.id); least = Math.min(least, px); }
  });
  return ids.length ? [{ key: 'text', ids: ids, px: least }] : [];
}

/** 계산 칸이 마지막으로 셈해 시트에 남긴 글을 다시 읽어, 시트에 친 자재표와 줄마다 맞춰 본다. 칸마다 처음 다른 줄만 적는다. */
function findBom(s: Sheet, ctx: ReviewContext): Found[] {
  const C = ctx.bom, out = (s && s.calc && typeof s.calc.out === 'string') ? s.calc.out : '';
  if (!C || !out.trim()) { return []; }
  const got: Record<string, boolean> = {}, fs: Found[] = [];
  C.compare(C.parseBom([out]), C.parseBom(texts(s))).forEach(function (r) {
    if (r.kind !== 'bad') { return; }
    const key = 'bom:' + keyOf(r.sec);
    if (got[key]) { return; }
    got[key] = true;
    fs.push({ key: key, name: r.sec, note: r.note });
  });
  return fs;
}

function sayBom(fs: Found[]): string {
  const shown = fs.slice(0, BOM_SHOW).map(function (f) { return f.name + ' ' + f.note; }).join(' · ');
  return '자재표가 계산 칸과 달라요 — ' + shown + (fs.length > BOM_SHOW ? ' 외 ' + (fs.length - BOM_SHOW) + '줄' : '');
}

/** 메모는 이 차례로 나온다. */
const RULES: Rule[] = [
  { name: 'head', find: findHead, say: function (fs) { return '머리칸이 비었어요 — ' + fs.map(function (f) { return f.name; }).join(' · '); } },
  { name: 'unsorted', find: findUnsorted, say: function (fs) { return '미분류 그림 ' + n(fs) + '장 — 종류를 골라 주세요'; } },
  { name: 'dup', find: findDup, say: function (fs) { return '같은 그림이 두 번 놓였어요 — ' + n(fs) + '장'; } },
  { name: 'outside', find: findOutside, say: function (fs) { return '테두리 밖으로 나간 그림 ' + n(fs) + '장 — 전달 그림에서 잘려 보일 수 있어요'; } },
  { name: 'text', find: findSmallText, say: function (fs, ctx) {
    return '치수 글자가 ' + minTextOf(ctx) + 'px 보다 작은 그림 ' + n(fs) + '장(가장 작은 글자 약 ' + Math.max(1, Math.round(fs[0]!.px!)) +
      'px) — 시트를 나누면 커져요';
  } },
  { name: 'bom', find: findBom, say: sayBom },
];

/** 시트 하나를 읽어 메모를 낸다. 사람이 끈 메모는 뺀다. 규칙 하나가 터져도 나머지 메모는 그대로 낸다. */
export function check(sheet: Sheet, ctx?: ReviewContext): ReviewMemo[] {
  const c = ctx || {}, off: Record<string, boolean> = {}, memos: ReviewMemo[] = [];
  keys(sheet && sheet.review && sheet.review.off).forEach(function (k) { off[k] = true; });
  RULES.forEach(function (R) {
    let fs: Found[];
    try { fs = R.find(sheet, c); } catch (e) { fs = []; }
    fs = fs.filter(function (f) { return KEY_RE.test(f.key) && !off[f.key]; });
    if (!fs.length) { return; }
    const ids = [...new Set(fs.flatMap(function (f) { return f.ids || []; }))];
    let text: string;
    try { text = R.say(fs, c); } catch (e) { return; }
    memos.push({ rule: R.name, keys: fs.map(function (f) { return f.key; }), text: text, ids: ids, field: fs[0]!.field || null });
  });
  return memos;
}

/** 저장할 모양으로 다듬는다. 남길 것이 없으면 null 이다. */
export function sanitize(review: unknown): ReviewNotes | null {
  if (!review || typeof review !== 'object') { return null; }
  const raw = review as { off?: unknown; seen?: unknown }, off = merge(raw.off, []), seen = merge(raw.seen, []), out: ReviewNotes = {};
  if (off.length) { out.off = off; }
  if (seen.length) { out.seen = seen; }
  return (off.length || seen.length) ? out : null;
}

type HasKeys = Pick<ReviewMemo, 'keys'> | null | undefined;

function allKeys(memos: HasKeys[] | null | undefined): string[] {
  return (memos || []).flatMap(function (m) { return (m && m.keys) || []; });
}

/** 이번에 보인 메모를 더한 새 기록. 시트는 바꾸지 않으니 부르는 쪽이 넣는다. */
export function note(sheet: MaybeSheet, memos: HasKeys[] | null): ReviewNotes | null {
  const r = sanitize(sheet && sheet.review) || {};
  return sanitize({ off: r.off, seen: merge(r.seen, allKeys(memos)) });
}

/** [끄기]를 누른 메모를 더한 새 기록. */
export function off(sheet: MaybeSheet, memo: HasKeys): ReviewNotes | null {
  const r = sanitize(sheet && sheet.review) || {}, k = allKeys([memo]);
  return sanitize({ off: merge(r.off, k), seen: merge(r.seen, k) });
}
