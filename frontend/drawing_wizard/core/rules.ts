// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 좌표 · 크기 · 색 · 펜 점을 쓸 수 있는 값으로 다듬기. */
import {
  ALLOWED_SIZES,
  ALLOWED_STROKES,
  CELL_FONT_DEFAULT,
  CELL_FONT_MAX,
  CELL_FONT_MIN,
  COL_MIN_GAP,
  LAYOUT_DEFAULT,
  PEN_MAX_COORDS,
  PEN_MAX_WIDTH,
  PEN_MIN_WIDTH,
  PEN_WIDTH_DEFAULT,
  ROW_MIN_GAP,
  SHAPE_TYPES,
  TBL_X0,
  TBL_X1,
  TBL_Y1,
  TEXT_SIZE_STORAGE_KEY,
  TOP_MAX,
  TOP_MIN,
} from './config';

export function rid(prefix) { return prefix + Math.random().toString(36).slice(2, 8) + Date.now().toString(36).slice(-3); }

export function newObjId() { return rid('o-'); }

export function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

export function num(v, def) { return (typeof v === 'number' && isFinite(v)) ? v : (def || 0); }

/* 주석 필드 정규화 헬퍼(직렬화·역직렬화·노드 생성 공용) */
export function sizeOrDefault(s) { return (ALLOWED_SIZES.indexOf(s) >= 0) ? s : 20; }

export function loadPreferredTextSize() {
  try { return sizeOrDefault(parseInt(window.localStorage.getItem(TEXT_SIZE_STORAGE_KEY), 10)); } catch (e) { return 20; }
}

export function savePreferredTextSize(size) {
  if (ALLOWED_SIZES.indexOf(size) < 0) { return; }
  try { window.localStorage.setItem(TEXT_SIZE_STORAGE_KEY, String(size)); } catch (e) { /* 저장 불가 브라우저는 무시 */ }
}

export function colorOrDefault(c) { return /^#[0-9a-fA-F]{6}$/.test(c) ? c : '#000000'; }

export function strokeOrDefault(s) { return (ALLOWED_STROKES.indexOf(s) >= 0) ? s : 2; }

export function clampCoord(v) { return clamp(Math.round(num(v)), -2000, 4000); }

export function clampDim(v) { return clamp(Math.round(num(v, 1)), 1, 3000); }

export function normalizeRotation(r) { r = Math.round(num(r, 0)); return ((r % 360) + 360) % 360; }

export function normalizePoints(pts) {
  const out = [];
  const src = Array.isArray(pts) ? pts : [];
  for (let i = 0; i < 4; i++) { out.push(clamp(Math.round(num(src[i])), -2000, 4000)); }
  return out;
}

export function isShapeType(t) { return SHAPE_TYPES.indexOf(t) >= 0; }

export function isFiniteNum(v) { return typeof v === 'number' && isFinite(v); }

/* select 모드 미니툴바·이동에서 pen 을 line 처럼 다루기 위한 판별(그리기 세그/힌트에는 미포함). */
export function isStrokeType(t) { return isShapeType(t) || t === 'pen'; }

/** 펜 굵기 정규화: 1~20 정수(이상치는 기본 4). 팔레트 2/4/7·도형 편집 1~3 모두 포용. */
export function penWidthOrDefault(w) { return clamp(Math.round(num(w, PEN_WIDTH_DEFAULT)), PEN_MIN_WIDTH, PEN_MAX_WIDTH); }

/** 펜 불투명도 정규화: 반투명(0<x<1)이면 소수 3자리로 보존, 아니면 null(불투명=필드 생략).
    형광펜은 HI_OPACITY(0.35)로 저장되고 일반 펜은 필드 없음(=1, 하위호환). */
export function penOpacityOrNull(v) {
  if (typeof v === 'number' && isFinite(v) && v > 0 && v < 1) { return Math.round(v * 1000) / 1000; }
  return null;
}

/** 펜 획 좌표 정규화: 짝수 길이(불완전 trailing 제거) + 각 좌표 반올림·클램프 + 상한 절단. */
export function normalizePenPoints(pts) {
  const src = Array.isArray(pts) ? pts : [];
  let n = src.length - (src.length % 2);
  if (n > PEN_MAX_COORDS) { n = PEN_MAX_COORDS; }
  const out = [];
  for (let i = 0; i < n; i++) { out.push(clamp(Math.round(num(src[i])), -2000, 4000)); }
  return out;
}

/** points(x,y 쌍 나열)를 dx/dy 만큼 평행이동한 새 배열(가변 길이 — pen/arrow/line 공용). */
export function shiftPoints(points, dx, dy) {
  const out = [];
  const src = Array.isArray(points) ? points : [];
  for (let i = 0; i + 1 < src.length; i += 2) { out.push(src[i] + dx, src[i + 1] + dy); }
  return out;
}

/** 경계 배열 검증: 길이 정확 + 각 항목 숫자 + 최소간격 오름차순 + 외곽 여유. */
function validBounds(arr, len, lo, hi, gap) {
  if (!Array.isArray(arr) || arr.length !== len) { return false; }
  let prev = lo;
  for (let i = 0; i < len; i++) {
    if (!isFiniteNum(arr[i]) || arr[i] < prev + gap) { return false; }
    prev = arr[i];
  }
  return prev <= hi - gap;
}

/** form.layout → 검증·폴백된 {cols[8], addr, rows[3]}. 이상치는 v3 기본값으로. */
export function sanitizeLayout(raw) {
  const out = { cols: LAYOUT_DEFAULT.cols.slice(), addr: LAYOUT_DEFAULT.addr, rows: LAYOUT_DEFAULT.rows.slice(), top: LAYOUT_DEFAULT.top };
  if (raw && typeof raw === 'object') {
    if (validBounds(raw.cols, 8, TBL_X0, TBL_X1, COL_MIN_GAP)) { out.cols = raw.cols.map(function (v) { return Math.round(v); }); }
    const a = raw.addr;
    if (isFiniteNum(a) && a >= TBL_X0 + COL_MIN_GAP && a <= out.cols[2] - COL_MIN_GAP) { out.addr = Math.round(a); }
    const t = raw.top;   // top 먼저(절대범위 120~940). top↔rows 최소간격은 rows 하한=top 으로 강제.
    if (isFiniteNum(t) && t >= TOP_MIN && t <= TOP_MAX) { out.top = Math.round(t); }
    // rows 는 표 상단선(top) 아래에서만 유효 — 하한을 top 으로 두어 상단선 이동과 정합(레거시=899).
    if (validBounds(raw.rows, 3, out.top, TBL_Y1, ROW_MIN_GAP)) { out.rows = raw.rows.map(function (v) { return Math.round(v); }); }
  }
  // 불변식 강제: top+18 ≤ rows[0] (기본 rows 로 폴백 시 top 이 과도하면 끌어내림).
  if (out.top > out.rows[0] - ROW_MIN_GAP) { out.top = out.rows[0] - ROW_MIN_GAP; }
  return out;
}

/** form.cell_font → 12~24 정수(이상치는 16). */
export function sanitizeCellFont(v) {
  if (!isFiniteNum(v)) { return CELL_FONT_DEFAULT; }
  return clamp(Math.round(v), CELL_FONT_MIN, CELL_FONT_MAX);
}
