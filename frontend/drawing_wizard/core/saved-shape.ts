// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 저장하는 값의 모양 만들기와 불러온 값 고르기. */
import { CHECK_KEYS } from './config';
import { canSave, defaults } from './load';
import { isOrdererLogo, isPartnerLogoOrder } from './logo';
import { moveBomRowTop, seedPresetObjects } from './new-sheet';
import {
  clampCoord,
  clampDim,
  colorOrDefault,
  isFiniteNum,
  normalizePenPoints,
  normalizePoints,
  normalizeRotation,
  num,
  penOpacityOrNull,
  penWidthOrDefault,
  rid,
  sanitizeCellFont,
  sanitizeLayout,
  sizeOrDefault,
  strokeOrDefault,
} from './rules';
import { wiz } from './state';
import { sanitizeRuns, syncTextFromRuns } from './text-runs';

export function cloneForm(d) {
  d = d || {};
  const f = {};
  Object.keys(d).forEach(function (k) {
    if (k === 'checks' || k === 'layout' || k === 'cell_font') { return; }
    f[k] = (d[k] == null) ? '' : String(d[k]);
  });
  const ck = d.checks || {};
  f.checks = {};
  CHECK_KEYS.forEach(function (k) { f.checks[k] = !!ck[k]; });
  f.layout = sanitizeLayout(d.layout);
  f.cell_font = sanitizeCellFont(d.cell_font);
  return f;
}

/* ========================================================================
 * [6] save / load
 * ====================================================================== */
function serializeObjCore(o) {
  const rot = normalizeRotation(o.rotation);
  if (o.type === 'image') {
    return {
      id: o.id, type: 'image',
      x: clampCoord(o.x), y: clampCoord(o.y), w: clampDim(o.w), h: clampDim(o.h),
      key: o.key, natural_w: num(o.natural_w, 0), natural_h: num(o.natural_h, 0), rotation: rot
    };
  }
  if (o.type === 'rect' || o.type === 'ellipse') {
    return {
      id: o.id, type: o.type,
      x: clampCoord(o.x), y: clampCoord(o.y), w: clampDim(o.w), h: clampDim(o.h),
      stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth), rotation: rot
    };
  }
  if (o.type === 'arrow' || o.type === 'line') {
    return {
      id: o.id, type: o.type, points: normalizePoints(o.points),
      stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth), rotation: rot
    };
  }
  if (o.type === 'pen') {
    const penPts = normalizePenPoints(o.points);
    if (penPts.length < 4) { return null; }   // 점 부족 획은 저장에서 제외(서버 400 예방)
    const pen = {
      id: o.id, type: 'pen', points: penPts,
      stroke: colorOrDefault(o.stroke), strokeWidth: penWidthOrDefault(o.strokeWidth), rotation: rot
    };
    const penOp = penOpacityOrNull(o.opacity);   // 형광펜 반투명 보존(불투명이면 필드 생략)
    if (penOp != null) { pen.opacity = penOp; }
    return pen;
  }
  if (o.type === 'text') {
    const txt = {
      id: o.id, type: 'text',
      x: clampCoord(o.x), y: clampCoord(o.y), w: clampDim(o.w),
      text: String(o.text || ''), size: sizeOrDefault(o.size),
      color: colorOrDefault(o.color), bold: !!o.bold,
      align: (o.align === 'center') ? 'center' : 'left', rotation: rot
    };
    const runs = sanitizeRuns(o.runs);
    if (runs) {
      txt.runs = runs;
      txt.text = runs.map(function (r) { return r.t; }).join('');   // 서버 계약: join(t)==text
      txt.color = runs[0].c; txt.bold = !!runs[0].b;
    }
    if (o.autoWidth === false) { txt.autoWidth = false; }   // fixed 폭만 명시 저장(auto=기본, 미지정)
    return txt;
  }
  return null;
}

/* 그림 종류 이름표(part) — 서버 계약(foms/api/drawing/wizard.py _validate_part)과 같은 닫힌 목록.
   순서 = 숫자키 1~9, 마지막 '미분류' = 0. */
// 숫자키 1~9 = 앞 아홉, 0 = 미분류(맨 끝). 탑뷰 · 사이드뷰(2026-10-28 사용자 요청)는 숫자키 없이 종류 칸에서 고른다.
export const PART_LABELS = ['정면·내부', '정면·도어', '입체·내부', '입체·도어', '평면·상판', '서랍 단면', '부품 상세', '사진', '그림 아님', '탑뷰', '사이드뷰', '미분류'];

export function sanitizePart(p) {
  if (!p || typeof p !== 'object' || PART_LABELS.indexOf(p.label) < 0 || (p.src !== 'ai' && p.src !== 'user')) { return null; }
  const out = { label: p.label, src: p.src };
  if (PART_LABELS.indexOf(p.ai) >= 0) { out.ai = p.ai; }
  if (typeof p.conf === 'number' && p.conf >= 0 && p.conf <= 1) { out.conf = Math.round(p.conf * 1000) / 1000; }
  if (typeof p.head === 'string' && /^[A-Za-z0-9._-]{1,16}$/.test(p.head)) { out.head = p.head; }
  // arr = 자동 배치가 놓은 자리 [x, y, w, h](정수) — 지금 자리와 견줘 사람이 옮긴 거리를 잰다(서버 _validate_part 와 같은 범위)
  if (Array.isArray(p.arr) && p.arr.length === 4 && p.arr.every(function (v, i) {
    return isFiniteNum(v) && (i < 2 ? v >= -2000 && v <= 5000 : v >= 1 && v <= 5000);
  })) { out.arr = p.arr.map(function (v) { return Math.round(v); }); }
  return out;
}

/* 잠금(locked)·이미지 뒤집기(flipX/flipY)·종류 이름표(part) 공통 보존 — 있을 때만 필드 저장. */
function withLockFlip(src, out) {
  if (!out) { return out; }
  if (src.locked === true) { out.locked = true; }
  if (out.type === 'image') {
    if (src.flipX === true) { out.flipX = true; }
    if (src.flipY === true) { out.flipY = true; }
    const part = sanitizePart(src.part);
    if (part) { out.part = part; }
  }
  return out;
}

function serializeObj(o) { return withLockFlip(o, serializeObjCore(o)); }

export function normalizeObj(o) { return withLockFlip(o, normalizeObjCore(o)); }

function serializeForm(f) {
  f = f || {};
  const o = {};
  Object.keys(f).forEach(function (k) {
    if (k === 'checks' || k === 'layout' || k === 'cell_font') { return; }
    o[k] = (f[k] == null) ? '' : String(f[k]);
  });
  o.checks = {};
  const ck = f.checks || {};
  Object.keys(ck).forEach(function (k) { o.checks[k] = !!ck[k]; });
  o.layout = sanitizeLayout(f.layout);
  o.cell_font = sanitizeCellFont(f.cell_font);
  return o;
}

/** 시트 1장 → 직렬화 객체(저장·버전 스냅샷 공용). */
export function serializeSheet(s) {
  const out = {
    id: s.id, name: s.name, form: serializeForm(s.form),
    objects: (s.objects || []).map(serializeObj).filter(function (o) { return !!o; })
  };
  // 제품별 시트 승격 값(서버가 그대로 보존): 인덱스·도면탭 첨부 식별자.
  if (isFiniteNum(s.product_index) && s.product_index >= 0 && s.product_index <= 199) {
    out.product_index = Math.round(s.product_index);
  }
  if (isFiniteNum(s.attachment_id) && s.attachment_id >= 0) {
    out.attachment_id = Math.round(s.attachment_id);
  }
  if (s.presets_seeded === true) { out.presets_seeded = true; }   // 기본 프리셋 1회 배치 표시
  // 자재표 계산 칸 입력·계산 글자(설계서 §3.6). bom-calc.js 를 못 불러왔으면 받은 그대로 되돌려 보낸다.
  if (s.calc && typeof s.calc === 'object') {
    const calc = window.FomsBomCalc ? window.FomsBomCalc.sanitize(s.calc) : s.calc;
    if (calc) { out.calc = calc; }
  }
  // AI 도면팀원 검수 메모 기록(끈 메모 · 보인 메모 key — 설계서 2026-10-27 A1). 그림과 무관해 지문(sheetSig)에서 뺀다.
  if (s.review && typeof s.review === 'object') {
    const review = window.FomsReviewMemo ? window.FomsReviewMemo.sanitize(s.review) : s.review;
    if (review) { out.review = review; }
  }
  return out;
}

export function serializeState() {
  return { v: 1, sheets: wiz.state.sheets.map(serializeSheet) };
}

function mergeFormDefaults(saved) {
  const base = {};
  const d = defaults || {};
  Object.keys(d).forEach(function (k) { if (k !== 'checks') { base[k] = d[k]; } });
  saved = saved || {};
  Object.keys(saved).forEach(function (k) { if (k !== 'checks' && k !== 'layout' && k !== 'cell_font') { base[k] = saved[k]; } });
  const checks = {}, dk = d.checks || {}, sk = saved.checks || {};
  CHECK_KEYS.forEach(function (k) { checks[k] = (k in sk) ? !!sk[k] : !!dk[k]; });
  base.checks = checks;
  // 협력사 주문: 예전에 저장된 'haud'/'lahom' 이 남아 있어도 서버 기본값(협력사 로고/빈칸)을 쓴다.
  if (isPartnerLogoOrder()) { base.logo = d.logo; }
  // 등록 발주사(출고 설정 '발주사 로고')가 맞으면 서버 기본값이 'orderer:<id>' 이다.
  // 예전 자동값(하우드/없음/빈칸/옛 'benissimo')이 저장돼 있어도 그 로고로 맞춘다. 라홈 · 다른 발주사를 직접 고른 값은 유지한다.
  else if (isOrdererLogo(d.logo) && isAutoLogoValue(base.logo)) { base.logo = d.logo; }
  base.layout = sanitizeLayout(saved.layout);
  base.cell_font = sanitizeCellFont(saved.cell_font);
  return base;
}

function isAutoLogoValue(v) { return !v || v === 'haud' || v === 'none' || v === 'benissimo'; }

/** 저장 상태 → 런타임 객체. v1(text/image, rotation 없음)은 기본값 보충해 무손실 로드. */
function normalizeObjCore(o) {
  const rot = num(o.rotation);
  if (o.type === 'image') {
    return {
      id: o.id || rid('o-'), type: 'image',
      x: num(o.x), y: num(o.y), w: num(o.w, 200), h: num(o.h, 150),
      key: o.key || '', natural_w: num(o.natural_w, 0), natural_h: num(o.natural_h, 0), rotation: rot
    };
  }
  if (o.type === 'rect' || o.type === 'ellipse') {
    return {
      id: o.id || rid('o-'), type: o.type,
      x: num(o.x), y: num(o.y), w: num(o.w, 80), h: num(o.h, 60),
      stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth), rotation: rot
    };
  }
  if (o.type === 'arrow' || o.type === 'line') {
    return {
      id: o.id || rid('o-'), type: o.type, points: normalizePoints(o.points),
      stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth), rotation: rot
    };
  }
  if (o.type === 'pen') {
    const pen = {
      id: o.id || rid('o-'), type: 'pen', points: normalizePenPoints(o.points),
      stroke: colorOrDefault(o.stroke), strokeWidth: penWidthOrDefault(o.strokeWidth), rotation: rot
    };
    const penOp = penOpacityOrNull(o.opacity);   // 형광펜 반투명 로드 보존(누락=불투명)
    if (penOp != null) { pen.opacity = penOp; }
    return pen;
  }
  const text = {
    id: o.id || rid('o-'), type: 'text',
    x: num(o.x), y: num(o.y), w: num(o.w, 220),
    text: String(o.text || ''), size: sizeOrDefault(o.size), color: colorOrDefault(o.color),
    bold: !!o.bold, align: (o.align === 'center') ? 'center' : 'left', rotation: rot
  };
  if (o.autoWidth === false) { text.autoWidth = false; }   // fixed 폭 로드 보존(미지정=auto 기본)
  if (o.runs) { text.runs = o.runs; syncTextFromRuns(text); }   // 런 있으면 불변식 동기(text/color/bold)
  return text;
}

export function normalizeState(st) {
  const sheets = ((st && st.sheets) || []).map(function (s) {
    const sheet = {
      id: s.id || rid('s-'),
      name: s.name || '도면',
      form: serializeForm(mergeFormDefaults(s.form)),
      objects: (s.objects || [])
        .filter(function (o) { return o && ['text', 'image', 'rect', 'ellipse', 'arrow', 'line', 'pen'].indexOf(o.type) >= 0; })
        .map(normalizeObj)
    };
    if (isFiniteNum(s.product_index)) { sheet.product_index = Math.round(s.product_index); }
    if (isFiniteNum(s.attachment_id)) { sheet.attachment_id = Math.round(s.attachment_id); }
    if (s.calc && typeof s.calc === 'object') { sheet.calc = s.calc; }
    if (s.review && typeof s.review === 'object') { sheet.review = s.review; }
    /* 기본 프리셋 이전에 만든 시트: 빈 시트면 한 번만 자리표를 깔고, 깔았든 안 깔았든 표시를 남겨
       지운 프리셋이 다시 열 때 되살아나지 않게 한다. 저장 권한이 없으면 건드리지 않는다. */
    if (s.presets_seeded === true) { sheet.presets_seeded = true; }
    else if (canSave) {
      if (!sheet.objects.length) { sheet.objects = seedPresetObjects(); }
      sheet.presets_seeded = true;
    }
    if (canSave) { moveBomRowTop(sheet); }
    return sheet;
  });
  // 빈 배열은 그대로 반환 — 기본 시트 자동 생성 없음(제품 클릭/+시트로만 생성).
  return { v: 1, sheets: sheets };
}
