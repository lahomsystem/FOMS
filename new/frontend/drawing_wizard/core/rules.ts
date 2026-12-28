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
import type { LineObject, PenObject, ShapeObject, TableLayout } from './types';

export function rid(prefix: string): string { return prefix + Math.random().toString(36).slice(2, 8) + Date.now().toString(36).slice(-3); }

export function newObjId(): string { return rid('o-'); }

export function clamp(v: number, lo: number, hi: number): number { return Math.max(lo, Math.min(hi, v)); }

export function num(v: unknown, def?: number): number { return (typeof v === 'number' && isFinite(v)) ? v : (def || 0); }

/* 저장할 때 · 불러올 때 · 그릴 때 함께 쓰는 다듬기. 쓸 수 없는 값은 기본값으로 바꾼다. */
export function sizeOrDefault(s: number | undefined): number { return (ALLOWED_SIZES.indexOf(s as number) >= 0) ? s as number : 20; }

export function loadPreferredTextSize(): number {
  try { return sizeOrDefault(parseInt(window.localStorage.getItem(TEXT_SIZE_STORAGE_KEY) as string, 10)); } catch (e) { return 20; }
}

export function savePreferredTextSize(size: number): void {
  if (ALLOWED_SIZES.indexOf(size) < 0) { return; }
  try { window.localStorage.setItem(TEXT_SIZE_STORAGE_KEY, String(size)); } catch (e) { /* 저장 불가 브라우저는 무시 */ }
}

export function colorOrDefault(c: string | null | undefined): string { return /^#[0-9a-fA-F]{6}$/.test(c as string) ? c as string : '#000000'; }

export function strokeOrDefault(s: number | null | undefined): number { return (ALLOWED_STROKES.indexOf(s as number) >= 0) ? s as number : 2; }

export function clampCoord(v: unknown): number { return clamp(Math.round(num(v)), -2000, 4000); }

export function clampDim(v: unknown): number { return clamp(Math.round(num(v, 1)), 1, 3000); }

export function normalizeRotation(r: number | undefined): number { r = Math.round(num(r, 0)); return ((r % 360) + 360) % 360; }

/** 화살표 · 선의 점. 언제나 숫자 네 개다. */
export function normalizePoints(pts: number[] | undefined): number[] {
  const out: number[] = [];
  const src = Array.isArray(pts) ? pts : [];
  for (let i = 0; i < 4; i++) { out.push(clamp(Math.round(num(src[i])), -2000, 4000)); }
  return out;
}

export function isShapeType(t: string | undefined): t is (ShapeObject | LineObject)['type'] { return SHAPE_TYPES.indexOf(t as string) >= 0; }

export function isFiniteNum(v: unknown): v is number { return typeof v === 'number' && isFinite(v); }

/** 선 색과 굵기가 있는 것인지. 고르고 옮길 때는 펜 획도 선처럼 다룬다. */
export function isStrokeType(t: string | undefined): t is (ShapeObject | LineObject | PenObject)['type'] { return isShapeType(t) || t === 'pen'; }

/** 펜 굵기를 1~20 정수로 맞춘다. 숫자가 아니면 4 다. */
export function penWidthOrDefault(w: unknown): number { return clamp(Math.round(num(w, PEN_WIDTH_DEFAULT)), PEN_MIN_WIDTH, PEN_MAX_WIDTH); }

/** 비치는 정도. 0과 1 사이면 소수 셋째 자리까지 남긴다. 비치지 않는 펜은 null 이고, 그때는 칸을 저장하지 않는다. */
export function penOpacityOrNull(v: unknown): number | null {
  if (typeof v === 'number' && isFinite(v) && v > 0 && v < 1) { return Math.round(v * 1000) / 1000; }
  return null;
}

/** 펜 획의 점. 짝이 없는 끝 숫자와 한도를 넘은 점은 버린다. */
export function normalizePenPoints(pts: number[] | undefined): number[] {
  const src = Array.isArray(pts) ? pts : [];
  let n = src.length - (src.length % 2);
  if (n > PEN_MAX_COORDS) { n = PEN_MAX_COORDS; }
  const out: number[] = [];
  for (let i = 0; i < n; i++) { out.push(clamp(Math.round(num(src[i])), -2000, 4000)); }
  return out;
}

/** 점을 모두 dx · dy 만큼 옮긴 새 목록. */
export function shiftPoints(points: number[] | undefined, dx: number, dy: number): number[] {
  const out: number[] = [];
  const src = Array.isArray(points) ? points : [];
  for (let i = 0; i + 1 < src.length; i += 2) { out.push(src[i]! + dx, src[i + 1]! + dy); }
  return out;
}

/** 줄 자리 목록을 쓸 수 있는지. 개수가 맞고, 차례대로 `gap` 이상 떨어져 `lo` 와 `hi` 안에 들어야 한다. */
function validBounds(arr: number[] | undefined, len: number, lo: number, hi: number, gap: number): arr is number[] {
  if (!Array.isArray(arr) || arr.length !== len) { return false; }
  let prev = lo;
  for (let i = 0; i < len; i++) {
    const at = arr[i];
    if (!isFiniteNum(at) || at < prev + gap) { return false; }
    prev = at;
  }
  return prev <= hi - gap;
}

/** 쓸 수 있는 줄 자리만 `out` 에 옮긴다. 가로줄은 표 윗줄 아래에 있어야 하므로 윗줄부터 정한다. */
function takeValidLines(raw: Partial<TableLayout>, out: TableLayout): void {
  if (validBounds(raw.cols, 8, TBL_X0, TBL_X1, COL_MIN_GAP)) { out.cols = raw.cols.map(function (v) { return Math.round(v); }); }
  const a = raw.addr;
  if (isFiniteNum(a) && a >= TBL_X0 + COL_MIN_GAP && a <= out.cols[2]! - COL_MIN_GAP) { out.addr = Math.round(a); }
  const t = raw.top;
  if (isFiniteNum(t) && t >= TOP_MIN && t <= TOP_MAX) { out.top = Math.round(t); }
  if (validBounds(raw.rows, 3, out.top, TBL_Y1, ROW_MIN_GAP)) { out.rows = raw.rows.map(function (v) { return Math.round(v); }); }
}

/** 저장돼 있던 표의 줄 자리. 쓸 수 없는 것은 기본 자리로 바꾼다. */
export function sanitizeLayout(raw: Partial<TableLayout> | null | undefined): TableLayout {
  const out = { cols: LAYOUT_DEFAULT.cols.slice(), addr: LAYOUT_DEFAULT.addr, rows: LAYOUT_DEFAULT.rows.slice(), top: LAYOUT_DEFAULT.top };
  if (raw && typeof raw === 'object') { takeValidLines(raw, out); }
  // 가로줄이 기본 자리로 돌아갔는데 윗줄이 그보다 아래면 윗줄을 끌어 올린다.
  const lowestTop = out.rows[0]! - ROW_MIN_GAP;
  if (out.top > lowestTop) { out.top = lowestTop; }
  return out;
}

/** 표 글자 크기를 12~24 정수로 맞춘다. 숫자가 아니면 16 이다. */
export function sanitizeCellFont(v: unknown): number {
  if (!isFiniteNum(v)) { return CELL_FONT_DEFAULT; }
  return clamp(Math.round(v), CELL_FONT_MIN, CELL_FONT_MAX);
}
