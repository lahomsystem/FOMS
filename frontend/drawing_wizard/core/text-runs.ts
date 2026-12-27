/** 글자마다 색과 굵기가 다른 글을 다루기. */
import { ANNO_FONT } from './config';
import type { RawTextStyle } from './raw-types';
import { clamp, colorOrDefault } from './rules';
import type { TextRun } from './types';

/* 글자마다 모양이 다른 글은 runs 에 조각으로 둔다. 줄바꿈은 조각의 글 안에 있다.
   text 는 조각을 이은 글, color · bold 는 첫 조각의 것과 늘 같아야 한다. 모양이 하나뿐인 글에는 runs 가 없다. */
const MAX_TEXT_RUNS = 60;
let _measureCanvas: HTMLCanvasElement | null = null;

/** 빈 조각을 버리고, 모양이 같은 이웃 조각을 잇는다. */
function joinSameStyle(rawRuns: (Partial<TextRun> | null)[]): TextRun[] {
  const out: TextRun[] = [];
  for (const r of rawRuns) {
    if (!r || typeof r.t !== 'string' || r.t === '') { continue; }
    const c = colorOrDefault(r.c), b = !!r.b;
    const last = out[out.length - 1];
    if (last && last.c === c && last.b === b) { last.t += r.t; }
    else { out.push({ t: r.t, c: c, b: b }); }
  }
  return out;
}

/** 저장할 조각들. 조각이 없거나 모양이 하나뿐이면 null 이고, 그런 글에는 runs 를 두지 않는다. */
export function sanitizeRuns(rawRuns: (Partial<TextRun> | null)[] | null | undefined): TextRun[] | null {
  if (!Array.isArray(rawRuns) || !rawRuns.length || rawRuns.length > MAX_TEXT_RUNS) { return null; }
  const out = joinSameStyle(rawRuns);
  if (out.length <= 1) { return null; }
  const first = out[0]!;
  const allSame = out.every(function (x) { return x.c === first.c && x.b === first.b; });
  return allSame ? null : out;
}

/** text · color · bold 를 runs 에 맞춘다. 쓸 수 없는 runs 는 지운다. */
export function syncTextFromRuns(o: RawTextStyle): void {
  const runs = sanitizeRuns(o.runs);
  if (!runs) { delete o.runs; return; }
  o.runs = runs;
  o.text = runs.map(function (r) { return r.t; }).join('');
  o.color = runs[0]!.c;
  o.bold = !!runs[0]!.b;
}

/** 글의 폭. Konva 와 같은 방법으로 재야 그린 것과 맞는다. */
export function measureRunWidth(text: string, size: number, bold: boolean): number {
  if (!_measureCanvas) { _measureCanvas = document.createElement('canvas'); }
  const ctx = _measureCanvas.getContext('2d')!;
  ctx.font = (bold ? 'bold ' : '') + size + 'px ' + ANNO_FONT;
  return ctx.measureText(String(text)).width;
}

/** 조각들을 줄마다 나눈다. 줄바꿈 글자는 뺀다. */
export function runsToLines(runs: TextRun[]): TextRun[][] {
  const lines: TextRun[][] = [[]];
  runs.forEach(function (r) {
    const parts = String(r.t).split('\n');
    parts.forEach(function (part, i) {
      if (i > 0) { lines.push([]); }
      if (part !== '') { lines[lines.length - 1]!.push({ t: part, c: r.c, b: r.b }); }
    });
  });
  return lines;
}

/** 브라우저가 준 색 'rgb(r, g, b)' 를 '#rrggbb' 로 바꾼다. 읽지 못하면 검정이다. */
function rgbToHex(rgb: string): string {
  const m = /rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/i.exec(String(rgb || ''));
  if (!m) { return '#000000'; }
  function h(n: string | undefined): string { const s = clamp(parseInt(n as string, 10) || 0, 0, 255).toString(16); return s.length === 1 ? '0' + s : s; }
  return '#' + h(m[1]) + h(m[2]) + h(m[3]);
}

/** 브라우저가 준 굵기가 굵은 글씨인지(600 이상). */
function isBoldWeight(w: string): boolean {
  if (w === 'bold' || w === 'bolder') { return true; }
  const n = parseInt(w, 10);
  return isFinite(n) && n >= 600;
}

/** 지금까지 읽은 글의 마지막 글자. */
function lastChar(raw: TextRun[]): string {
  for (let i = raw.length - 1; i >= 0; i--) { const t = raw[i]!.t; if (t.length) { return t.charAt(t.length - 1); } }
  return '';
}

/** 줄바꿈을 더한다. 모양은 앞 조각의 것을 따라, 줄바꿈 때문에 모양이 여럿으로 보이지 않게 한다. */
function pushNewline(raw: TextRun[]): void {
  const last = raw[raw.length - 1];
  raw.push({ t: '\n', c: last ? last.c : '#000000', b: last ? last.b : false });
}

function pushText(raw: TextRun[], text: string | null, styleEl: Element): void {
  if (!text) { return; }
  const cs = window.getComputedStyle(styleEl);
  raw.push({ t: text, c: rgbToHex(cs.color), b: isBoldWeight(cs.fontWeight) });
}

function readElement(raw: TextRun[], el: Element): void {
  const tag = el.tagName;
  if (tag === 'BR') {
    if (el.nextSibling) { pushNewline(raw); }   // 줄 끝에 브라우저가 채워 넣은 <br> 은 세지 않는다
    return;
  }
  if ((tag === 'DIV' || tag === 'P') && raw.length && lastChar(raw) !== '\n') { pushNewline(raw); }
  readInside(raw, el);
}

function readInside(raw: TextRun[], el: Element): void {
  for (let child = el.firstChild; child; child = child.nextSibling) {
    if (child.nodeType === 3) { pushText(raw, child.nodeValue, el); }
    else if (child.nodeType === 1) { readElement(raw, child as Element); }
  }
}

/** 고치던 글 칸을 조각들로 읽는다. <br> 과 문단이 바뀌는 자리는 줄바꿈이 된다. */
export function extractRuns(rootEl: Element): TextRun[] {
  const raw: TextRun[] = [];
  readInside(raw, rootEl);
  return raw;
}

/** 줄바꿈 말고 글이 있는 첫 조각. 모양이 하나뿐인 글로 되돌릴 때 이 조각의 색과 굵기를 쓴다. */
export function firstStyleRun(raw: TextRun[]): TextRun | null {
  return raw.find(function (r) { return String(r.t).replace(/\n/g, '') !== ''; }) || null;
}
