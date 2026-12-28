/** 저장하는 값의 모양 만들기와 불러온 값 고르기. */
import { sanitize as sanitizeCalc } from '../bom/calc';
import { sanitize as sanitizeReview } from '../review/memo';
import { CHECK_KEYS } from './config';
import { canSave, defaults } from './load';
import { isOrdererLogo, isPartnerLogoOrder } from './logo';
import { moveBomRowTop, seedPresetObjects } from './new-sheet';
import type { RawForm, RawObject, RawPart, RawSheet, RawState } from './raw-types';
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
import type {
  FormField, LineObject, Part, PartLabel, PenObject, PlacedBox, ShapeObject, Sheet, SheetForm, SheetObject,
  TextObject, WizardState,
} from './types';

/** 글이 아니라서 따로 다루는 칸. */
const NOT_TEXT = ['checks', 'layout', 'cell_font'];

/** 글 칸을 모두 글자로 바꾼다. 나머지 칸은 부르는 쪽이 이 뒤에 붙인다. */
function formTexts(from: RawForm): SheetForm {
  const f = {} as SheetForm;
  Object.keys(from).forEach(function (k) {
    if (NOT_TEXT.indexOf(k) >= 0) { return; }
    const value = from[k as FormField];
    f[k as FormField] = (value == null) ? '' : String(value);
  });
  return f;
}

export function cloneForm(d: RawForm | null | undefined): SheetForm {
  d = d || {};
  const f = formTexts(d);
  const ck = d.checks || {};
  f.checks = {};
  CHECK_KEYS.forEach(function (k) { f.checks[k] = !!ck[k]; });
  f.layout = sanitizeLayout(d.layout);
  f.cell_font = sanitizeCellFont(d.cell_font);
  return f;
}

/* 시트에 올린 것은 저장할 때와 불러올 때의 모양이 조금 다르다. 저장할 때만 자리와 크기를 한도 안의 정수로 맞춘다. */

type Turned<T> = { o: RawObject; id: string; type: T; rotation: number };

function lineOf({ o, id, type, rotation }: Turned<LineObject['type']>): LineObject {
  return {
    id: id, type: type, points: normalizePoints(o.points),
    stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth), rotation: rotation
  };
}

function penOf(o: RawObject, id: string, rotation: number): PenObject {
  const pen: PenObject = {
    id: id, type: 'pen', points: normalizePenPoints(o.points),
    stroke: colorOrDefault(o.stroke), strokeWidth: penWidthOrDefault(o.strokeWidth), rotation: rotation
  };
  const opacity = penOpacityOrNull(o.opacity);
  if (opacity != null) { pen.opacity = opacity; }
  return pen;
}

function savedBox(o: RawObject) { return { x: clampCoord(o.x), y: clampCoord(o.y), w: clampDim(o.w), h: clampDim(o.h) }; }

function shapeOf({ o, id, type, rotation }: Turned<ShapeObject['type']>, box: ReturnType<typeof savedBox>): ShapeObject {
  return {
    id: id, type: type, ...box,
    stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth), rotation: rotation
  };
}

function savedText(o: RawObject, id: string, rotation: number): TextObject {
  const txt: TextObject = {
    id: id, type: 'text',
    x: clampCoord(o.x), y: clampCoord(o.y), w: clampDim(o.w),
    text: String(o.text || ''), size: sizeOrDefault(o.size),
    color: colorOrDefault(o.color), bold: !!o.bold,
    align: (o.align === 'center') ? 'center' : 'left', rotation: rotation
  };
  const runs = sanitizeRuns(o.runs);
  if (runs) {
    txt.runs = runs;
    txt.text = runs.map(function (r) { return r.t; }).join('');   // 서버는 조각을 이은 글이 본문과 같은지 본다
    txt.color = runs[0]!.c; txt.bold = !!runs[0]!.b;
  }
  if (o.autoWidth === false) { txt.autoWidth = false; }
  return txt;
}

function serializeObjCore(o: RawObject): SheetObject | null {
  const id = o.id as string, rotation = normalizeRotation(o.rotation);
  if (o.type === 'image') {
    return {
      id: id, type: 'image', ...savedBox(o),
      key: o.key as string, natural_w: num(o.natural_w, 0), natural_h: num(o.natural_h, 0), rotation: rotation
    };
  }
  if (o.type === 'rect' || o.type === 'ellipse') { return shapeOf({ o: o, id: id, type: o.type, rotation: rotation }, savedBox(o)); }
  if (o.type === 'arrow' || o.type === 'line') { return lineOf({ o: o, id: id, type: o.type, rotation: rotation }); }
  if (o.type === 'pen') {
    const pen = penOf(o, id, rotation);
    return pen.points.length < 4 ? null : pen;   // 점이 하나뿐인 획은 서버가 받지 않는다
  }
  return o.type === 'text' ? savedText(o, id, rotation) : null;
}

/** 그림 종류. 서버가 받는 이름과 같다. 차례대로 숫자키 1~9 이고 맨 끝 '미분류'는 0 이다. 탑뷰 · 사이드뷰는 숫자키가 없다. */
export const PART_LABELS: readonly PartLabel[] = ['정면·내부', '정면·도어', '입체·내부', '입체·도어', '평면·상판', '서랍 단면', '부품 상세', '사진', '그림 아님', '탑뷰', '사이드뷰', '미분류'];

function isPartLabel(v: string | undefined): v is PartLabel { return PART_LABELS.indexOf(v as PartLabel) >= 0; }

function isPlacedBox(arr: number[] | undefined): arr is PlacedBox {
  return Array.isArray(arr) && arr.length === 4 && arr.every(function (v, i) {
    return isFiniteNum(v) && (i < 2 ? v >= -2000 && v <= 5000 : v >= 1 && v <= 5000);
  });
}

/** 이름표를 서버가 받는 모양으로 고른다. 종류나 붙인 쪽이 틀리면 null, 나머지 칸은 틀린 것만 뺀다. */
export function sanitizePart(p: RawPart | null | undefined): Part | null {
  if (!p || typeof p !== 'object' || !isPartLabel(p.label) || (p.src !== 'ai' && p.src !== 'user')) { return null; }
  const out: Part = { label: p.label, src: p.src };
  if (isPartLabel(p.ai)) { out.ai = p.ai; }
  if (isFiniteNum(p.conf) && p.conf >= 0 && p.conf <= 1) { out.conf = Math.round(p.conf * 1000) / 1000; }
  if (typeof p.head === 'string' && /^[A-Za-z0-9._-]{1,16}$/.test(p.head)) { out.head = p.head; }
  if (isPlacedBox(p.arr)) { out.arr = p.arr.map(function (v) { return Math.round(v); }) as PlacedBox; }
  return out;
}

/** 잠금 · 뒤집기 · 종류 이름표는 있을 때만 옮긴다. */
function withLockFlip<T extends SheetObject | null>(src: RawObject, out: T): T {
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

function serializeObj(o: RawObject): SheetObject | null { return withLockFlip(o, serializeObjCore(o)); }

export function normalizeObj(o: RawObject): SheetObject { return withLockFlip(o, normalizeObjCore(o)); }

function serializeForm(f: RawForm | null | undefined): SheetForm {
  f = f || {};
  const o = formTexts(f);
  const checks: Record<string, boolean> = {};
  Object.entries(f.checks || {}).forEach(function ([k, on]) { checks[k] = !!on; });
  o.checks = checks;
  o.layout = sanitizeLayout(f.layout);
  o.cell_font = sanitizeCellFont(f.cell_font);
  return o;
}

/** 자재표 계산, 검수 기록, 시공 체크리스트를 서버가 받는 모양으로 옮긴다. */
function copyNotes(s: RawSheet, out: Sheet): void {
  if (s.calc && typeof s.calc === 'object') {
    const calc = sanitizeCalc(s.calc);
    if (calc) { out.calc = calc; }
  }
  if (s.review && typeof s.review === 'object') {
    const review = sanitizeReview(s.review);
    if (review) { out.review = review; }
  }
  if (Array.isArray(s.checklist)) { out.checklist = s.checklist; }
}

/** 시트 하나를 저장할 모양으로 바꾼다. 저장과 버전 사본이 함께 쓴다. */
export function serializeSheet(s: RawSheet): Sheet {
  const out: Sheet = {
    id: s.id as string, name: s.name as string, form: serializeForm(s.form),
    objects: ((s.objects || []) as RawObject[]).map(serializeObj).filter(function (o) { return !!o; })
  };
  if (isFiniteNum(s.product_index) && s.product_index >= 0 && s.product_index <= 199) {
    out.product_index = Math.round(s.product_index);
  }
  if (isFiniteNum(s.attachment_id) && s.attachment_id >= 0) {
    out.attachment_id = Math.round(s.attachment_id);
  }
  if (s.presets_seeded === true) { out.presets_seeded = true; }
  copyNotes(s, out);
  return out;
}

export function serializeState(): WizardState {
  return { v: 1, sheets: wiz.state.sheets.map(serializeSheet) };
}

/** 저장된 양식에 없는 칸을 서버의 처음 값으로 채운다. */
function mergeFormDefaults(saved: RawForm | null | undefined): RawForm {
  const base: RawForm = {};
  const d: RawForm = defaults || {};
  Object.keys(d).forEach(function (k) { if (k !== 'checks') { base[k as FormField] = d[k as FormField]; } });
  const from: RawForm = saved || {};
  Object.keys(from).forEach(function (k) { if (NOT_TEXT.indexOf(k) < 0) { base[k as FormField] = from[k as FormField]; } });
  const checks: SheetForm['checks'] = {}, dk = d.checks || {}, sk = from.checks || {};
  CHECK_KEYS.forEach(function (k) { checks[k] = (k in sk) ? !!sk[k] : !!dk[k]; });
  base.checks = checks;
  if (usesDefaultLogo(d, base)) { base.logo = d.logo; }
  base.layout = sanitizeLayout(from.layout);
  base.cell_font = sanitizeCellFont(from.cell_font);
  return base;
}

/** 저장된 로고 대신 서버의 처음 값을 쓸지. 협력사 주문은 늘 그렇고, 로고를 등록한 발주사의 주문은 사람이 고른 로고가 없을 때만 그렇다. */
function usesDefaultLogo(d: RawForm, base: RawForm): boolean {
  return isPartnerLogoOrder() || (isOrdererLogo(d.logo) && isAutoLogoValue(base.logo));
}

function isAutoLogoValue(v: string | null | undefined): boolean { return !v || v === 'haud' || v === 'none' || v === 'benissimo'; }

function loadedText(o: RawObject, id: string, rotation: number): TextObject {
  const text: TextObject = {
    id: id, type: 'text',
    x: num(o.x), y: num(o.y), w: num(o.w, 220),
    text: String(o.text || ''), size: sizeOrDefault(o.size), color: colorOrDefault(o.color),
    bold: !!o.bold, align: (o.align === 'center') ? 'center' : 'left', rotation: rotation
  };
  if (o.autoWidth === false) { text.autoWidth = false; }
  if (o.runs) { text.runs = o.runs as TextObject['runs']; syncTextFromRuns(text); }
  return text;
}

/** 저장돼 있던 것을 화면이 쓰는 모양으로 바꾼다. 예전 도면에 없는 칸은 기본값으로 채운다. */
function normalizeObjCore(o: RawObject): SheetObject {
  const id = o.id || rid('o-'), rotation = num(o.rotation);
  if (o.type === 'image') {
    return {
      id: id, type: 'image',
      x: num(o.x), y: num(o.y), w: num(o.w, 200), h: num(o.h, 150),
      key: o.key || '', natural_w: num(o.natural_w, 0), natural_h: num(o.natural_h, 0), rotation: rotation
    };
  }
  if (o.type === 'rect' || o.type === 'ellipse') {
    return shapeOf({ o: o, id: id, type: o.type, rotation: rotation }, { x: num(o.x), y: num(o.y), w: num(o.w, 80), h: num(o.h, 60) });
  }
  if (o.type === 'arrow' || o.type === 'line') { return lineOf({ o: o, id: id, type: o.type, rotation: rotation }); }
  return o.type === 'pen' ? penOf(o, id, rotation) : loadedText(o, id, rotation);
}

const OBJECT_TYPES = ['text', 'image', 'rect', 'ellipse', 'arrow', 'line', 'pen'];

/**
 * 자재 자리표가 없던 때에 만든 시트면, 비어 있을 때 한 번만 깐다.
 * 깔지 않았어도 표시를 남겨, 지운 자리표가 다시 열 때 되살아나지 않게 한다. 저장할 수 없는 사람의 화면에서는 건드리지 않는다.
 */
function seedOnce(sheet: Sheet, s: RawSheet): void {
  if (s.presets_seeded === true) { sheet.presets_seeded = true; }
  else if (canSave) {
    if (!sheet.objects.length) { sheet.objects = seedPresetObjects(); }
    sheet.presets_seeded = true;
  }
  if (canSave) { moveBomRowTop(sheet); }
}

function normalizeSheet(s: RawSheet): Sheet {
  const sheet: Sheet = {
    id: s.id || rid('s-'),
    name: s.name || '도면',
    form: serializeForm(mergeFormDefaults(s.form)),
    objects: (s.objects || [])
      .filter(function (o): o is RawObject { return !!o && OBJECT_TYPES.indexOf(o.type as string) >= 0; })
      .map(normalizeObj)
  };
  if (isFiniteNum(s.product_index)) { sheet.product_index = Math.round(s.product_index); }
  if (isFiniteNum(s.attachment_id)) { sheet.attachment_id = Math.round(s.attachment_id); }
  if (s.calc && typeof s.calc === 'object') { sheet.calc = s.calc; }
  if (s.review && typeof s.review === 'object') { sheet.review = s.review; }
  if (Array.isArray(s.checklist)) { sheet.checklist = s.checklist; }
  seedOnce(sheet, s);
  return sheet;
}

/** 서버가 준 도면을 화면이 쓰는 모양으로 바꾼다. 시트가 없으면 없는 대로 둔다. */
export function normalizeState(st: RawState | null | undefined): WizardState {
  return { v: 1, sheets: ((st && st.sheets) || []).map(normalizeSheet) };
}
