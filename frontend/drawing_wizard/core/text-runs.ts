// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 글자마다 색과 굵기가 다른 글을 다루기. */
import { ANNO_FONT } from './config';
import { clamp, colorOrDefault } from './rules';

/* ---- 텍스트 스타일 런(글자 단위 색상/굵기) 공용 헬퍼 --------------------
   스키마: text 객체의 optional runs = [{t, c '#rrggbb', b bool}]. 개행은 t 안의
   '\n'. text(플레인 합본)=join(runs.t), color/bold=첫 런 값으로 항상 동기(SSOT).
   runs 없는 객체 = 기존 단색 Konva.Text 경로(무변경). ------------------------ */
const MAX_TEXT_RUNS = 60;
let _measureCanvas = null;

/** raw runs → 검증·병합된 [{t,c,b}] 또는 null(런 없음/단일 스타일=단색 경로). */
export function sanitizeRuns(rawRuns) {
  if (!Array.isArray(rawRuns) || !rawRuns.length || rawRuns.length > MAX_TEXT_RUNS) { return null; }
  const out = [];
  for (let i = 0; i < rawRuns.length; i++) {
    const r = rawRuns[i];
    if (!r || typeof r.t !== 'string' || r.t === '') { continue; }
    const c = colorOrDefault(r.c), b = !!r.b;
    const last = out[out.length - 1];
    if (last && last.c === c && last.b === b) { last.t += r.t; }
    else { out.push({ t: r.t, c: c, b: b }); }
  }
  if (out.length <= 1) { return null; }   // 0/1 런 = 단색 경로(상태 비대 방지)
  const first = out[0];
  const allSame = out.every(function (x) { return x.c === first.c && x.b === first.b; });
  return allSame ? null : out;
}

/** runs 불변식 강제: text=join(t), color/bold=첫 런. 무효 런은 제거(단색 폴백). */
export function syncTextFromRuns(o) {
  const runs = sanitizeRuns(o.runs);
  if (!runs) { delete o.runs; return; }
  o.runs = runs;
  o.text = runs.map(function (r) { return r.t; }).join('');
  o.color = runs[0].c;
  o.bold = !!runs[0].b;
}

/** canvas 2d measureText 로 런 폭 계산(Konva 내부와 동일 엔진 → 렌더 정합). */
export function measureRunWidth(text, size, bold) {
  if (!_measureCanvas) { _measureCanvas = document.createElement('canvas'); }
  const ctx = _measureCanvas.getContext('2d');
  ctx.font = (bold ? 'bold ' : '') + size + 'px ' + ANNO_FONT;
  return ctx.measureText(String(text)).width;
}

/** runs → 줄 시퀀스[[{t,c,b}...], ...] ('\n' 기준 분할, 개행 문자는 제거). */
export function runsToLines(runs) {
  const lines = [[]];
  runs.forEach(function (r) {
    const parts = String(r.t).split('\n');
    for (let i = 0; i < parts.length; i++) {
      if (i > 0) { lines.push([]); }
      if (parts[i] !== '') { lines[lines.length - 1].push({ t: parts[i], c: r.c, b: r.b }); }
    }
  });
  return lines;
}

/* ---- 리치 편집: DOM ↔ 런 변환 헬퍼 ------------------------------------- */
/** computed color 문자열('rgb(r,g,b)') → '#rrggbb'. 파싱 실패 시 검정. */
function rgbToHex(rgb) {
  const m = /rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/i.exec(String(rgb || ''));
  if (!m) { return '#000000'; }
  function h(n) { const s = clamp(parseInt(n, 10) || 0, 0, 255).toString(16); return s.length === 1 ? '0' + s : s; }
  return '#' + h(m[1]) + h(m[2]) + h(m[3]);
}

/** computed fontWeight('700'/'bold'/…) → bold 여부(≥600). */
function isBoldWeight(w) {
  if (w === 'bold' || w === 'bolder') { return true; }
  const n = parseInt(w, 10);
  return isFinite(n) && n >= 600;
}

/** contenteditable DOM → raw 런 배열([{t,c,b}]). <br>/블록(div/p) 경계는 '\n'. */
export function extractRuns(rootEl) {
  const raw = [];
  function lastChar() {
    for (let i = raw.length - 1; i >= 0; i--) { if (raw[i].t.length) { return raw[i].t.charAt(raw[i].t.length - 1); } }
    return '';
  }
  function nl() {
    const last = raw[raw.length - 1];   // 개행 스타일 = 직전 런(스타일 감지에 중립)
    raw.push({ t: '\n', c: last ? last.c : '#000000', b: last ? last.b : false });
  }
  function emit(text, styleEl) {
    if (!text) { return; }
    const cs = window.getComputedStyle(styleEl);
    raw.push({ t: text, c: rgbToHex(cs.color), b: isBoldWeight(cs.fontWeight) });
  }
  function walk(node, styleEl) {
    for (let child = node.firstChild; child; child = child.nextSibling) {
      if (child.nodeType === 3) {
        emit(child.nodeValue, styleEl);
      } else if (child.nodeType === 1) {
        const tag = child.tagName;
        if (tag === 'BR') {
          if (child.nextSibling) { nl(); }   // 블록 끝의 filler <br> 은 무시(중복 개행 방지)
        } else if (tag === 'DIV' || tag === 'P') {
          if (raw.length && lastChar() !== '\n') { nl(); }
          walk(child, child);
        } else {
          walk(child, child);   // span/b/font 등 인라인: 스타일은 자기 요소에서
        }
      }
    }
  }
  walk(rootEl, rootEl);
  return raw;
}

/** raw 런에서 첫 유효(개행 제외) 런 — 단색 폴백 시 색/굵기 근거. */
export function firstStyleRun(raw) {
  for (let i = 0; i < raw.length; i++) {
    if (String(raw[i].t).replace(/\n/g, '') !== '') { return raw[i]; }
  }
  return null;
}
