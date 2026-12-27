/**
 * 종이 위에 칸 머리 · 특이 사항 상자 · 강조 테두리 · 자재표 칸 선 · 배율 · 고정과 문제 표시 · 시트 수를 그린다.
 * - 칸 머리는 `view.layer` 에 그려 내보내는 그림에도 찍힌다. 칸 그림과 글자의 실제 자리 바로 위라 손으로 옮겨도 따라간다. 칸으로 정리한
 *   시트에서만 그린다. 배율 · 고정 · 문제 표시와 '종류 확인' 머리는 `view.badges` 에 그려 화면에만 보인다.
 * - 배율은 머리 오른쪽 끝 위에 띄운다. 머리 가운데에 걸치면 좁은 칸에서 글을 가린다. 자재표 칸은 크기를 바꾸지 않아 배율이 없다.
 * - 서로 겹친 그림과 치수 글자를 읽기 어려운 그림에는 주황 테두리와 딱지를 붙인다. 사람이 눈으로 하나하나 찾지 않게 한다.
 */
import type { Box, Sheet, SheetForm, SheetObject, TextObject } from '../core/types';
import { el } from '../el';
import type { LayoutPicture } from '../part/layout-groups';
import { COLGAP, HEAD_MIN_W, MIN_TEXT, NOTE_MIN_W, NOTE_PAD_X, NOTE_PAD_Y, STAMP_PAD } from './layout-base';
import { HEAD } from './pack';
import { isReady, letterOf, lowestOf, type Pill, type ReadyView, type View } from './parts';
import { stayBox } from './plan';
import { boundsOf, noteKind, role, slotBox, textBox, title } from './slots';
import type { Grouped, PicSlot, Plan } from './types';

const PILL_UP = 18; // 배율 표시의 위끝. 높이가 22px 라 머리 글 윗선까지만 내려온다
const OVER_TOL = 2; // 이만큼(px)까지 겹친 것은 겹쳤다고 하지 않는다
const WARN_PAD = 3;
const PIN_ROW = 24; // 고정 그림에서는 딱지를 '고정' 표시 아래 줄에 둔다

/** 머리를 다는 칸. */
type HeadKey = PicSlot | 'bom' | 'notes';
const HEAD_ORDER: HeadKey[] = ['photo', 'bom', 'notes', 'main', 'iso', 'detail', 'plan', 'unsorted'];

/** 칸 머리의 글. `check` 는 화면에만 그리는 주황 머리다. */
interface HeadText { badge: string; name: string; meta?: string; side?: string; check?: boolean }

function place<T extends HTMLElement>(n: T, x: number, y: number, w?: number, h?: number): T {
  n.style.left = Math.round(x) + 'px';
  n.style.top = Math.round(y) + 'px';
  if (w != null) { n.style.width = Math.round(w) + 'px'; }
  if (h != null) { n.style.height = Math.round(h) + 'px'; }
  return n;
}

/** 네모를 사방으로 넓힌 자리에 놓는다. */
function around<T extends HTMLElement>(n: T, b: Box, padX: number, padY = padX): T {
  return place(n, b.x - padX, b.y - padY, b.w + 2 * padX, b.h + 2 * padY);
}

/** 아래 띠의 칸 이름을 붙인 규격과 색상. 영업이 적은 글 그대로라 '폭'이라고 단정하지 않는다. */
function metaOf(form: SheetForm): string {
  return [['현장규격', form.site_spec], ['색상', form.color]].map(function ([name, text]) {
    const v = String(text || '').replace(/\s+/g, ' ').trim();
    return v ? name + ' ' + v : '';
  }).filter(Boolean).join(' · ');
}

/** 큰 그림 칸과 입체 칸의 머리. 칸 이름은 든 그림의 종류다. */
function bigHead(key: 'main' | 'iso', { plan, sheet }: ReadyView): HeadText {
  const labels = plan.g[key].map(function (o) { return plan.g.labels[o.id] || ''; });
  const side = ['내부', '도어'].filter(function (word) { return labels.some(function (l) { return l.endsWith(word); }); }).join(' · ');
  const head = { badge: letterOf(plan.letters, key), name: title(key, plan.g, plan.kitchen), side: side };
  return key === 'main' && !plan.kitchen ? { ...head, meta: metaOf(sheet.form) } : head;
}

function headText(key: HeadKey, view: ReadyView): HeadText {
  const { g, letters, kitchen } = view.plan;
  switch (key) {
    case 'photo': return { badge: '사진', name: '실측 사진', meta: '현장' };
    case 'bom': return { badge: '자재', name: '자재표', meta: '열 ' + g.bom.length };
    case 'notes': return { badge: '특이', name: '특이 사항', side: '실선 제작 · 점선 현장' };
    case 'detail': return { badge: letterOf(letters, key), name: title(key, g, kitchen) };
    case 'plan': return { badge: letterOf(letters, key), name: '평면 · 상판' };
    case 'unsorted': return { badge: '?', name: '종류 확인', meta: g.unsorted.length + '장', check: true };
    default: return bigHead(key, view);
  }
}

/** 칸 머리를 그리고 그린 자리를 준다. */
function drawHead(layer: HTMLElement, key: HeadKey, b: Box, view: ReadyView): Box {
  const t = headText(key, view), w = Math.max(b.w, key === 'notes' ? NOTE_MIN_W : HEAD_MIN_W), at = { x: b.x, y: b.y - HEAD, w: w, h: HEAD };
  const head = place(el('div', 'dws-v2-head' + (t.check ? ' dws-v2-head-check' : '')), at.x, at.y, at.w, at.h);
  head.appendChild(el('span', 'dws-v2-head-badge' + (t.badge.length > 1 ? ' dws-v2-head-badge-word' : ''), t.badge));
  head.appendChild(el('span', 'dws-v2-head-name', t.name));
  if (t.meta) { head.appendChild(el('span', 'dws-v2-head-meta', t.meta)); }
  if (t.side) { head.appendChild(el('span', 'dws-v2-head-side', t.side)); }
  layer.appendChild(head);
  return at;
}

function drawBomLines(layer: HTMLElement, bom: TextObject[]): void {
  const cols = bom.map(textBox).sort(function (a, c) { return a.x - c.x; });
  const top = Math.min.apply(null, cols.map(function (c) { return c.y; }));
  const bottom = Math.max.apply(null, cols.map(function (c) { return c.y + c.h; }));
  cols.forEach(function (c) { layer.appendChild(place(el('div', 'dws-v2-bom-line'), c.x + c.w + COLGAP / 2, top, 1, bottom - top)); });
}

/** 특이 사항 상자와 강조 문구 테두리. */
function drawFrames(layer: HTMLElement, g: Grouped): void {
  g.notes.forEach(function (o) {
    layer.appendChild(around(el('div', 'dws-v2-note' + (noteKind(o) === 'site' ? ' dws-v2-note-site' : '')), textBox(o), NOTE_PAD_X, NOTE_PAD_Y));
  });
  if (g.stamp) { layer.appendChild(around(el('div', 'dws-v2-stamp'), textBox(g.stamp), STAMP_PAD)); }
}

function drawPill(badges: HTMLElement, head: Box, { text, tone }: Pill): void {
  badges.appendChild(place(el('span', 'dws-v2-pill dws-v2-pill-' + tone, text), head.x + head.w, head.y - PILL_UP));
}

/** 칸의 배율 표시. 사진 칸은 저절로 고른 사진인지만 알린다. 표시할 것이 없으면 null. */
function pillOf(key: HeadKey, view: ReadyView): Pill | null {
  if (key === 'bom' || key === 'notes') { return null; }
  const list = view.plan.g[key];
  if (key === 'photo') { return list.some(function (o) { return view.autoPhoto[o.id]; }) ? { text: '사진 자동', tone: 'green' } : null; }
  return lowestOf(key, view);
}

/** 고정한 자재표 열 가운데 맨 왼쪽 것. */
function firstPin(g: Grouped): TextObject | undefined {
  return g.bom.filter(function (o) { return g.pins[o.id]; }).sort(function (a, b) { return a.x - b.x; })[0];
}

/** 고정한 그림이나 글자에 다는 '고정' 표시. 달지 않으면 null. */
function pinFor(o: SheetObject, g: Grouped): HTMLElement | null {
  if (o.type === 'image' && g.fixed[o.id]) { return place(el('span', 'dws-v2-pin', '고정'), (o.x || 0) + 4, (o.y || 0) + 4); }
  if (o.type !== 'text' || !g.pins[o.id]) { return null; }
  const b = textBox(role(o) === 'bom' ? firstPin(g) ?? o : o);
  return place(el('span', 'dws-v2-pin dws-v2-pin-text', '고정'), b.x - 2, b.y - 8);   // 글자 윗선에 걸친 작은 딱지
}

/** 자재표는 줄 전체가 고정되므로 맨 왼쪽 고정 열에 하나만 단다. */
function drawPins(badges: HTMLElement, sheet: Sheet, g: Grouped): void {
  const bom = sheet.objects.filter(function (o) { return role(o) === 'bom' && g.pins[o.id]; }), rest = new Set<SheetObject>(bom.slice(1));
  sheet.objects.forEach(function (o) {
    const pin = rest.has(o) ? null : pinFor(o, g);
    if (pin) { badges.appendChild(pin); }
  });
}

/** 높이 h 로 놓았을 때의 치수 글자 높이(px). 모르면 Infinity. */
function textPx(it: LayoutPicture | undefined, h: number): number {
  const tx = it?.tx ?? 0, nh = it?.nh ?? 0;
  return tx > 0 && nh > 0 ? tx * h / nh : Infinity;
}

function isOver(p: Box, q: Box): boolean {
  return Math.min(p.x + p.w, q.x + q.w) - Math.max(p.x, q.x) > OVER_TOL && Math.min(p.y + p.h, q.y + q.h) - Math.max(p.y, q.y) > OVER_TOL;
}

/**
 * 문제가 있는 그림과 딱지 글. 겹침은 돌린 모양을 감싼 네모끼리 재고 사진도 센다. 작은 글자는 자동 배치와 같은 잣대로 재고,
 * 사진과 종류를 모르는 그림은 뺀다.
 */
export function problems(sheet: Sheet, plan: Plan): Record<string, string[]> {
  const imgs = sheet.objects.filter(function (o) { return o.type === 'image'; }), boxes = imgs.map(stayBox), out: Record<string, string[]> = {};
  const skip = new Set(plan.g.photo.concat(plan.g.unsorted).map(function (o) { return o.id; }));
  function add(id: string, text: string): void { (out[id] ??= []).push(text); }
  imgs.forEach(function (o, i) { if (boxes.some(function (q, j) { return j !== i && isOver(boxes[i]!, q); })) { add(o.id, '그림 겹침'); } });
  imgs.forEach(function (o) {
    const px = textPx(plan.items[o.id], o.h);
    if (!skip.has(o.id) && px < MIN_TEXT) { add(o.id, '글자 작음 ' + Math.max(1, Math.floor(px)) + 'px'); }
  });
  return out;
}

function drawWarns(badges: HTMLElement, sheet: Sheet, plan: Plan): void {
  const bad = problems(sheet, plan);
  sheet.objects.forEach(function (o) {
    const words = bad[o.id];
    if (o.type !== 'image' || !words) { return; }
    const b = stayBox(o);
    badges.appendChild(around(el('div', 'dws-v2-warn'), b, WARN_PAD));
    badges.appendChild(place(el('span', 'dws-v2-warn-tag', words.join(' · ')), b.x + 4, b.y + 4 + (plan.g.fixed[o.id] ? PIN_ROW : 0)));
  });
}

/** 머리를 놓을 칸의 자리. */
function headBox(g: Grouped, key: HeadKey): Box | null {
  return key === 'bom' || key === 'notes' ? boundsOf(g[key].map(textBox)) : slotBox(g, key);
}

function drawHeads(layer: HTMLElement, view: ReadyView): void {
  const { badges, plan: { g } } = view;
  HEAD_ORDER.forEach(function (key) {
    const b = headBox(g, key), into = key === 'unsorted' ? badges : layer;   // 종류를 모르는 그림의 머리는 전달하는 도면에 찍히지 않게 한다
    if (!b || !into) { return; }
    const head = drawHead(into, key, b, view), pill = pillOf(key, view);
    if (badges && pill) { drawPill(badges, head, pill); }
  });
}

export function render(view: View): void {
  const { layer, badges } = view;
  if (!layer) { return; }
  layer.textContent = '';
  if (badges) { badges.textContent = ''; }
  if (view.pageTotal) { view.pageTotal.textContent = '/ ' + Math.max(1, view.sheets || 1); }
  if (!isReady(view)) { return; }
  const { sheet, plan } = view;
  drawFrames(layer, plan.g);
  if (!plan.laid) { return; }   // 칸으로 정리하기 전에는 머리를 그리지 않는다. 예전 화면에서 놓은 그대로다
  if (plan.g.bom.length > 1) { drawBomLines(layer, plan.g.bom); }
  drawHeads(layer, view);
  if (badges && view.mode === 'auto') { drawPins(badges, sheet, plan.g); drawWarns(badges, sheet, plan); }
}
