/** 시트에 사람이 친 자재표를 읽어 계산한 줄과 하나씩 맞춰 본다. 화면은 건드리지 않는다. */
import type { Section } from './calc';

/** 시트에 사람이 친 줄. */
interface SizeRow { sec: string; a: number; b: number | null; q: number; text: string; ea?: number; bojo?: undefined }
interface SpareRow { sec: string; bojo: true; q: number; text: string; ea?: undefined }
export type BomRow = SizeRow | SpareRow;
/** 맞춰 볼 계산 줄. 시트에 남긴 계산 글을 다시 읽은 줄도 된다. */
export type WantedLine = { head: Section } | (BomRow & { head?: undefined });
/** `orphans` 는 머리글 없이 쳐서 읽지 못한 줄의 수다. */
export type BomRows = BomRow[] & { orphans: number };

/** 맞춰 본 결과 한 줄. */
export interface Compared { sec: string; text: string; kind: 'ok' | 'warn' | 'bad' | 'todo' | 'extra'; note: string }

const ALIAS: Record<string, string> = { SR: 'SR', '스라': 'SR', EP: 'EP', DOOR: 'DOOR', '도어': 'DOOR', '옷봉': '옷봉', '마이다': '마이다' };

/** 머리글이 있는 줄이면 칸 이름과 머리글 뒤에 이어 쓴 글. '[SR] 60*2440=2' 처럼 한 줄에 쓰기도 한다. */
function readHead(line: string): { sec: string; rest: string } | null {
  const h = /^\[\s*([^\]]+?)\s*\]/.exec(line);
  if (!h) { return null; }
  const w = h[1]!.replace(/\s+/g, '');
  return { sec: ALIAS[w.toUpperCase()] || ALIAS[w] || ('기타 ' + w), rest: line.slice(h[0].length).trim() };
}

/** 앞줄의 문에 딸린 손잡이 줄. 개수를 그 문에 더한다. */
function addHandles(rows: BomRow[], line: string): void {
  const e = /(\d{1,2})\s*EA/i.exec(line), last = rows[rows.length - 1];
  if (e && last && !last.bojo) { last.ea = (last.ea || 0) + Number(e[1]); }
}

/** 머리글 아래의 한 줄. 크기로 읽히지 않으면 버린다. */
function readRow(rows: BomRow[], sec: string, line: string): void {
  const bj = /보조목\s*[=:]?\s*(\d{1,3})/.exec(line);
  if (bj) { rows.push({ sec: sec, bojo: true, q: Number(bj[1]), text: line }); return; }
  if (/^(ㄴ|L)/.test(line)) { addHandles(rows, line); return; }
  const m = /^(\d{2,4})\s*[*xX+]\s*(\d{2,4})\s*[=:]\s*(\d{1,3})/.exec(line);
  if (m) { rows.push({ sec: sec, a: Number(m[1]), b: Number(m[2]), q: Number(m[3]), text: line }); return; }
  const o = /^(\d{2,4})\s*[=:]\s*(\d{1,3})/.exec(line);
  if (o) { rows.push({ sec: sec, a: Number(o[1]), b: null, q: Number(o[2]), text: line }); }
}

/** 글 상자마다 자재표 줄을 읽는다. 머리글 없이 친 크기 줄은 버리고 그 수만 `orphans` 에 적는다. 계산 칸이 '머리글과 한 상자에 써 달라'고 알린다. */
export function parseBom(texts: (string | null | undefined)[] | null): BomRows {
  const rows: BomRows = Object.assign([] as BomRow[], { orphans: 0 });
  (texts || []).forEach(function (text) {
    let cur: string | null = null;
    String(text || '').split(/\r?\n/).forEach(function (raw) {
      let line = raw.replace(/＊|×/g, '*').replace(/＝/g, '=').trim();
      const h = readHead(line);
      if (h) { cur = h.sec; line = h.rest; }
      if (!line) { return; }
      if (cur) { readRow(rows, cur, line); return; }
      if (/^\d{2,4}\s*([*xX+]\s*\d{2,4}\s*)?[=:]\s*\d{1,3}/.test(line)) { rows.orphans += 1; }
    });
  });
  return rows;
}

/** 짝이면 차이의 크기 `d` 와, 꼭 맞지 않을 때 보일 글. 짝이 아니면 null 이다. */
type Match = { d: number; kind?: undefined } | { d: number; kind: 'warn' | 'bad'; note: string };
type Test = (r: SizeRow, l: SizeRow) => Match | null;

/** 크기가 꼭 같다. 수량까지 같은 줄을 먼저 짝짓는다. */
function exact(r: SizeRow, l: SizeRow): Match | null { return (r.a === l.a && r.b === l.b) ? { d: r.q === l.q ? 0 : 0.5 } : null; }

/** 한 치수만 다르면 그 차이. 두 치수가 다 다르거나 둘 다 같으면 0 이다. */
function offBy(r: SizeRow, l: SizeRow): number {
  const da = r.a - l.a, db = (r.b == null || l.b == null) ? 0 : r.b - l.b;
  return (da === 0) ? db : (db === 0 ? da : 0);
}

/** 한 치수는 같고 다른 치수가 ±20 안 — '여유 +13(시트 496*2160=1)'. 수량까지 다르면 빨강으로 '수량 다름'도 적는다. */
function nearMiss(r: SizeRow, l: SizeRow): Match | null {
  const d = offBy(r, l);
  if (!d || d > 20 || d < -20) { return null; }
  const qty = r.q === l.q ? '' : ' · 수량 다름';
  return { d: Math.abs(d), kind: (d > 0 && !qty) ? 'warn' : 'bad',
    note: (d > 0 ? '여유 +' : '짧음 ') + d + qty + '(시트 ' + r.text + ')' };
}

function nearSameQty(r: SizeRow, l: SizeRow): Match | null { return r.q === l.q ? nearMiss(r, l) : null; }

function nearOtherQty(r: SizeRow, l: SizeRow): Match | null { return r.q !== l.q ? nearMiss(r, l) : null; }

const DIMS: Record<string, string[]> = { SR: ['폭', '길이'], EP: ['폭', '길이'], '옷봉': ['길이'] }; // 그 밖(DOOR·마이다)은 너비·높이
// 한 치수가 이보다 더 다르면 다른 물건으로 보고 '시트에 없음'과 '계산에 없음' 두 줄로 가른다. 문 높이만 표준 높이 두 칸(200)까지 한 물건으로 본다.
const ONE_DIM_MAX = 100;
const DOOR_H_MAX = 200;

/** 어느 치수만 다른지. 0 은 앞 치수, 1 은 뒤 치수, -1 은 한 치수만 다른 것이 아니다. */
function changedSide(r: SizeRow, l: SizeRow): 0 | 1 | -1 {
  if (r.a === l.a && r.b != null && l.b != null && r.b !== l.b) { return 1; }
  return (r.a !== l.a && r.b === l.b) ? 0 : -1;
}

/** 수량이 같고 한 치수만 다른 줄. 두 줄로 가르지 않고 '높이 +100(시트 2260)' 한 줄로 보인다. 차이는 여유 · 짧음과 같이 시트에서 계산을 뺀 것이다. */
function oneDim(r: SizeRow, l: SizeRow): Match | null {
  if (r.q !== l.q) { return null; }
  const names = DIMS[l.sec] || ['너비', '높이'];
  const i = changedSide(r, l);
  if (i < 0) { return null; }
  const mine = i ? l.b! : l.a, theirs = i ? r.b! : r.a, d = theirs - mine;
  if (Math.abs(d) > (l.sec === 'DOOR' && i ? DOOR_H_MAX : ONE_DIM_MAX)) { return null; }
  return { d: Math.abs(d), kind: 'bad', note: names[i] + ' ' + (d > 0 ? '+' : '') + d + '(시트 ' + theirs + ')' };
}

interface Pair { li: number; i: number; m: Match }

/** 계산 줄마다 짝지은 시트 줄. 짝이 없으면 null 이다. */
function pairUp(calcLines: BomRow[], rows: BomRow[]): (Pair | null)[] {
  const used = rows.map(function () { return false; });
  const hit = calcLines.map(function (): Pair | null { return null; });
  const tests: Test[] = [exact, nearSameQty, oneDim, nearOtherQty];
  tests.forEach(function (test) {
    const pairs: Pair[] = [];
    calcLines.forEach(function (l, li) {
      if (hit[li] || l.bojo) { return; }
      rows.forEach(function (r, i) {
        const m = (used[i] || r.bojo || r.sec !== l.sec) ? null : test(r, l);
        if (m) { pairs.push({ li: li, i: i, m: m }); }
      });
    });
    pairs.sort(function (x, y) { return (x.m.d - y.m.d) || (x.li - y.li) || (x.i - y.i); });
    pairs.forEach(function (p) {
      if (!hit[p.li] && !used[p.i]) { used[p.i] = true; hit[p.li] = p; }
    });
  });
  return hit;
}

type Verdict = Pick<Compared, 'kind' | 'note'>;

/** 짝지은 줄이 얼마나 맞는지. */
function verdictOf(l: BomRow, r: BomRow, m: Match): Verdict {
  if (m.kind) { return { kind: m.kind, note: m.note }; }
  return r.q === l.q ? { kind: 'ok', note: '같음' } : { kind: 'bad', note: '수량 다름(시트 ' + r.q + ')' };
}

/** 문에 딸린 손잡이 개수가 맞는지. */
function handleVerdict(l: BomRow, r: BomRow): Verdict {
  if (r.ea === l.ea) { return { kind: 'ok', note: '같음' }; }
  return { kind: 'bad', note: r.ea ? '시트 ' + r.ea + 'EA' : '시트에 없음' };
}

/**
 * 계산한 줄과 시트에 친 줄을 맞춰 본다.
 * 짝짓는 차례는 꼭 맞는 줄, 수량이 같고 ±20 안, 수량이 같고 한 치수만 다름(±100, 문 높이 ±200), 수량이 다르고 ±20 안이다.
 * 차례를 나누어야 덜 맞는 줄이 더 나은 짝을 먼저 가져가지 않는다. 같은 차례 안에서는 차이가 작은 짝부터 정한다.
 * 시트에 그 칸을 한 줄도 안 쳤으면 빨강 '시트에 없음' 대신 회색 '아직 안 침'으로 보인다.
 */
export function compare(lines: WantedLine[] | null, rows: BomRow[]): Compared[] {
  const calcLines = (lines || []).filter(function (l): l is BomRow { return !l.head; });
  const hit = pairUp(calcLines, rows);
  const typed: Record<string, boolean> = {}, res: Compared[] = [], used: Record<number, boolean> = {};
  rows.forEach(function (r) { typed[r.sec] = true; });
  calcLines.forEach(function (l, li) {
    const h = hit[li], r = h && rows[h.i];
    if (h) { used[h.i] = true; }
    const none: Verdict = typed[l.sec] ? { kind: 'bad', note: '시트에 없음' } : { kind: 'todo', note: '아직 안 침' };
    res.push({ sec: l.sec, text: l.text, ...(h && r ? verdictOf(l, r, h.m) : none) });
    // 문 줄이 시트에 없으면 손잡이도 문과 같이 '없음'이다.
    if (l.ea) { res.push({ sec: '손잡이', text: 'ㄴ피닉스바 ' + l.ea + 'EA', ...(r ? handleVerdict(l, r) : none) }); }
  });
  rows.forEach(function (r, i) {
    if (!used[i]) { res.push({ sec: r.sec, text: r.text, kind: 'extra', note: r.bojo ? '보조목은 아직 계산 안 함' : '계산에 없음' }); }
  });
  return res;
}
