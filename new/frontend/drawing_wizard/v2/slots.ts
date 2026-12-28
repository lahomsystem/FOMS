/**
 * 시트에 올린 것을 칸으로 묶는다. 화면은 건드리지 않는다. 칸은 따로 저장하지 않고 올린 것에서 읽는다.
 * - 그림은 종류 이름표로, 자재표는 '[SR]' 처럼 첫 줄이 대괄호 머리글인 글자로, 특이 사항과 강조 문구는 id 의 앞 글자로 가린다.
 * - 고정된 것은 배치가 옮기지 않는다. 그림은 잠갔거나 돌렸거나 손으로 옮긴 것이고, 칸 머리 위 글자는 잠갔거나 양식의 `v2_pin` 에 적힌 것이다.
 *   자재표는 한 열만 고정이어도 줄 전체를 둔다. 열 사이는 사람이 맞춘 것이다.
 * - AI 가 세부 종류는 몰라도 칸은 짐작한 그림(`v2_ai`)은 그 칸에 놓는다. 이름표는 미분류 그대로 두어 사람이 확인하게 한다.
 */
import type { Box, ImageObject, Part, PartLabel, SheetObject, TextObject } from '../core/types';
import { hit } from '../part/pack';
import type { Family, Grouped, Guess, IdSet, Kind, Letters, PicSlot, V2Settings } from './types';

const FRONT: PartLabel[] = ['정면·내부', '정면·도어', '사이드뷰']; // 사이드뷰는 정면 칸에 같은 배율로
const ISO: PartLabel[] = ['입체·내부', '입체·도어'];
const DETAIL: PartLabel[] = ['서랍 단면', '부품 상세'];
/** 짐작한 칸의 대표 이름표. AI 가 처음 짐작한 종류가 다른 칸이면 이것으로 놓는다. */
const FAM: Record<Family, PartLabel> = { f: '정면·내부', i: '입체·내부', d: '부품 상세' };
export const FAM_OF: { [label in PartLabel]?: Family } = { '정면·내부': 'f', '정면·도어': 'f', '입체·내부': 'i', '입체·도어': 'i', '서랍 단면': 'd', '부품 상세': 'd' };
const GUESS_MAX = 500; // 서버가 받는 양식 한 칸의 글자 수
export const MOVE_TOL = 6; // 이만큼(px)까지 어긋난 것은 옮긴 것으로 치지 않는다(끌기 시작 3px + 손떨림)
export const KINDS: { key: Kind; name: string }[] = [
  { key: 'closet', name: '붙박이장류' },
  { key: 'kitchen', name: '주방' },
  { key: 'fridge', name: '냉장고장' },
  { key: 'other', name: '그 밖 가구' }
];
const KITCHEN_WORDS = /부엌|주방|싱크|아일랜드|하부장|상부장|홈카페|홈바/;

/** 고정인지 가릴 때 보는 설정. */
type FixedOptions = Partial<Pick<V2Settings, 'lockMoved'>>;

export interface GroupOptions extends FixedOptions, Partial<Pick<V2Settings, 'lowToUnsorted'>> {
  kitchen?: boolean;
  guess?: Record<string, Guess>;
  pins?: IdSet;
}

type Role = 'image' | 'bom' | 'note' | 'stamp' | 'free';

export function isBom(o: SheetObject): o is TextObject { return o.type === 'text' && /^\s*\[[^\]\n]{1,12}\]/.test(o.text || ''); }

/** 무엇으로 쓰는 것인지. 'free' 는 그 밖의 글자 · 도형 · 펜이다. */
export function role(o: SheetObject): Role {
  if (o.type === 'image') { return 'image'; }
  if (o.type !== 'text') { return 'free'; }
  const id = String(o.id || '');
  if (/^st-/.test(id)) { return 'stamp'; }
  if (/^nc?-/.test(id)) { return 'note'; }
  return isBom(o) ? 'bom' : 'free';
}

/** 특이 사항 종류 — 'make'(실선 · 제작) · 'site'(점선 · 현장/고객). */
export function noteKind(o: { id: string }): 'site' | 'make' { return /^nc-/.test(o.id) ? 'site' : 'make'; }

/** 그려 보기 전 글자 폭 어림 — 한글·한자는 크기의 0.95, 그 밖은 0.58(새 시트 자리표는 폭이 1 로 저장돼 있다). */
function estWidth(text: string, size: number): number {
  let best = 0;
  String(text || '').split('\n').forEach(function (line) {
    let w = 0;
    for (let i = 0; i < line.length; i++) { w += line.charCodeAt(i) >= 0x1100 ? size * 0.95 : size * 0.58; }
    best = Math.max(best, w);
  });
  return Math.max(1, Math.round(best));
}

/** 글자 상자(스테이지 좌표) — 마법사 글자 노드와 같은 셈: 폭 = 그린 자연폭 w(없으면 어림), 높이 = 줄 수 × 크기 × 1.25. */
export function textBox(o: TextObject): Box {
  const size = o.size > 0 ? o.size : 20;
  const lines = String(o.text || '').split('\n').length;
  const w = o.w > 1 ? o.w : estWidth(o.text, size);
  return { x: o.x || 0, y: o.y || 0, w: w, h: Math.round(lines * size * 1.25) };
}

function rotated(o: SheetObject): boolean { const r = Math.round(o.rotation || 0) % 360; return r !== 0; }

/** 자동 배치가 놓은 자리(part.arr)에서 사람이 옮기거나 크기를 바꿨나(MOVE_TOL 넘게). arr 가 없으면 false. */
export function moved(o: SheetObject): boolean {
  const a = o.type === 'image' && o.part ? o.part.arr : undefined, t = MOVE_TOL;
  if (o.type !== 'image' || !a || a.length !== 4) { return false; }
  return Math.abs(a[0] - o.x) > t || Math.abs(a[1] - o.y) > t || Math.abs(a[2] - o.w) > t || Math.abs(a[3] - o.h) > t;
}

export function isFixed(o: SheetObject, opts: FixedOptions): boolean {
  return !!o.locked || rotated(o) || (opts.lockMoved !== false && moved(o));
}

/**
 * 겹쳐서 고정을 풀어야 하는 그림들. 고정끼리 겹치면 배치가 둘 다 옮기지 않아 겹친 채 남는다.
 * 방금 옮긴 것(keep)과 잠그거나 돌린 것은 남고, 나머지는 넓은 것부터 남긴다.
 */
export function clashes(objects: SheetObject[], opts: FixedOptions, keep: string[] = []): string[] {
  const imgs = objects.filter(function (o): o is ImageObject { return o.type === 'image' && isFixed(o, opts); });
  const won: ImageObject[] = [], out: string[] = [];
  const free = imgs.filter(function (o) { const stay = o.locked || rotated(o) || keep.indexOf(o.id) >= 0; if (stay) { won.push(o); } return !stay; });
  free.sort(function (a, b) { return b.w * b.h - a.w * a.h; }).forEach(function (o) {
    if (won.some(function (w) { return hit(o, w); })) { out.push(o.id); } else { won.push(o); }
  });
  return out;
}

/** 고정을 푼다. 지금 자리를 배치가 놓은 자리로 적는다. */
export function release(objects: SheetObject[], ids: string[]): void {
  objects.forEach(function (o) { if (ids.indexOf(o.id) >= 0 && o.type === 'image' && o.part) { o.part.arr = [o.x, o.y, o.w, o.h]; } });
}

/** 화면에 보일 이름표. 확신이 낮은 것도 놓는 설정이면 미분류 대신 AI 가 짐작한 것을 쓴다. */
function labelOf(o: ImageObject, opts: GroupOptions): PartLabel {
  const p: Partial<Part> = o.part || {}, label = p.label || '미분류';
  if (label === '미분류' && opts.lowToUnsorted === false && p.ai && p.ai !== '그림 아님') { return p.ai; }
  return label;
}

export function slotOf(label: PartLabel, kitchen: boolean): PicSlot {
  if (label === '사진') { return 'photo'; }
  if (FRONT.includes(label)) { return 'main'; }
  if (ISO.includes(label)) { return kitchen ? 'iso' : 'main'; }
  if (DETAIL.includes(label)) { return 'detail'; }
  if (label === '평면·상판' || label === '탑뷰') { return 'plan'; }
  return 'unsorted';
}

/** 양식의 `v2_ai` 글자를 그림마다의 짐작으로 푼다. 'o-ab12=f68 o-cd34=d55' 꼴이고, 숫자는 확신(%)이다. */
export function parseGuess(text: string | undefined): Record<string, Guess> {
  const out: Record<string, Guess> = {};
  String(text || '').split(' ').forEach(function (part) {
    const m = /^([^\s=]{1,48})=([fid])(\d{1,3})$/.exec(part);
    if (m) { out[m[1]!] = { fam: m[2] as Family, conf: Math.min(100, Number(m[3])) / 100 }; }
  });
  return out;
}

/** 짐작을 양식에 적을 글자로. 시트에 없는 그림은 빼고 폼 한 칸 한도 안에서 끊는다. */
export function formatGuess(map: Record<string, Guess>, objects: SheetObject[]): string {
  return joined(Object.entries(map).filter(function ([, v]) { return FAM[v.fam]; }).map(function ([id, v]) {
    return { id: id, text: id + '=' + v.fam + Math.round((v.conf || 0) * 100) };
  }), objects, 'image');
}

/** 시트에 있는 것의 글만 띄어쓰기로 잇는다. 한 칸 한도를 넘게 하는 것은 뺀다. */
function joined(parts: { id: string; text: string }[], objects: SheetObject[], type: 'image' | 'text'): string {
  const have = new Set(objects.filter(function (o) { return o.type === type; }).map(function (o) { return o.id; }));
  let out = '';
  parts.forEach(function ({ id, text }) {
    if (have.has(id) && out.length + text.length + 1 <= GUESS_MAX) { out += (out ? ' ' : '') + text; }
  });
  return out;
}

/** 칸과 짝을 정하는 이름표. 사람이 고르지 않은 미분류 그림에 칸 짐작이 있으면 그 칸의 이름표다. */
function layLabel(o: ImageObject, label: PartLabel, guess: Guess | undefined, opts: GroupOptions): PartLabel | null {
  const p: Partial<Part> = o.part || {};
  if (label !== '미분류' || p.src === 'user' || opts.lowToUnsorted === false || !guess || !FAM[guess.fam]) { return null; }
  return p.ai && FAM_OF[p.ai] === guess.fam ? p.ai : FAM[guess.fam];
}

/** 그림 하나를 제 칸에 넣는다. */
function addImage(g: Grouped, o: ImageObject, opts: GroupOptions): void {
  const label = labelOf(o, opts), guess = opts.guess ? opts.guess[o.id] : undefined, guessed = layLabel(o, label, guess, opts);
  if (guessed && guess) { g.guess[o.id] = guess; }
  const lay = guessed || label;
  g.labels[o.id] = label;
  g.lay[o.id] = lay;
  if (isFixed(o, opts)) { g.fixed[o.id] = true; }
  g[slotOf(lay, !!opts.kitchen)].push(o);
}

/** 배치가 옮기지 않을 자재표 · 특이 사항 · 강조 문구를 적는다. */
function markStay(g: Grouped, opts: GroupOptions): void {
  const pins = opts.lockMoved !== false && opts.pins ? opts.pins : {}, bomPin = g.bom.some(function (o) { return pins[o.id]; });
  g.bom.concat(g.notes, g.stamp ? [g.stamp] : []).forEach(function (o) {
    const pinned = pins[o.id] || (bomPin && role(o) === 'bom');
    if (pinned || o.locked) { g.stay[o.id] = true; }
    if (pinned && !o.locked) { g.pins[o.id] = true; }
  });
}

/** 시트에 올린 것을 칸으로 묶는다. 강조 문구는 하나만 칸에 들고 나머지는 그냥 글자로 본다. */
export function group(objects: SheetObject[], opts: GroupOptions): Grouped {
  const g: Grouped = { photo: [], main: [], iso: [], detail: [], plan: [], unsorted: [], bom: [], notes: [], stamp: null,
    free: [], fixed: {}, stay: {}, pins: {}, labels: {}, lay: {}, guess: {} };
  objects.forEach(function (o) {
    if (o.type === 'image') { addImage(g, o, opts); return; }
    const r = role(o);
    if (o.type !== 'text' || r === 'free' || (r === 'stamp' && g.stamp)) { g.free.push(o); return; }
    if (r === 'stamp') { g.stamp = o; return; }
    g[r === 'bom' ? 'bom' : 'notes'].push(o);
  });
  markStay(g, opts);
  return g;
}

/** 양식의 `v2_pin` 글자를 푼다. 손으로 옮겨 고정한 칸 머리 위 글자의 id 가 띄어쓰기로 이어져 있다. */
export function parsePins(text: string | undefined): IdSet {
  const out: IdSet = {};
  String(text || '').split(' ').forEach(function (id) { if (/^[\w-]{1,48}$/.test(id)) { out[id] = true; } });
  return out;
}

export function formatPins(map: IdSet, objects: SheetObject[]): string {
  return joined(Object.keys(map).map(function (id) { return { id: id, text: id }; }), objects, 'text');
}

/** 이름표를 칸 이름에 쓸 말로. */
function nameOf(label: PartLabel): string {
  const fam = FAM_OF[label];
  if (fam === 'f') { return '정면'; }
  return fam === 'i' ? '입체' : label.replace('·', ' · ');
}

/** 칸 이름 — 칸에 든 그림 종류로 짓는다. 큰 그림 = 정면 · 입체, 상세 = 서랍 단면 · 부품 상세. 빈 칸은 기본 이름. */
export function title(key: PicSlot, g: Pick<Grouped, PicSlot | 'labels' | 'lay'>, kitchen: boolean): string {
  const have = new Set(g[key].map(function (o) { return nameOf(g.lay[o.id] || g.labels[o.id]!); }));
  function pick(names: string[], empty: string): string { return names.filter(function (n) { return have.has(n); }).join(' · ') || empty; }
  const big = ['정면', '사이드뷰', '입체'];
  switch (key) {
    case 'main': return pick(big, kitchen ? '정면' : '큰 그림');
    case 'iso': return pick(big, '입체');
    case 'detail': return pick(['서랍 단면', '부품 상세'], '상세');
    case 'plan': return pick(['탑뷰', '평면 · 상판'], '평면 · 상판');
    case 'photo': return '실측 사진';
    default: return '기타 그림';
  }
}

/** 제품 이름 · 시트 이름 → 제품 종류 키(주방 짝 규칙과 같은 말 — 냉장고는 주방이 아니다). */
export function detectKind(text: string | null | undefined): Kind {
  const t = String(text || '');
  if (/냉장고/.test(t)) { return 'fridge'; }
  if (KITCHEN_WORDS.test(t)) { return 'kitchen'; }
  return 'closet';
}

/** 네모들을 모두 감싸는 네모. 하나도 없으면 null. */
export function boundsOf(boxes: Box[]): Box | null {
  if (!boxes.length) { return null; }
  const x = Math.min(...boxes.map(function (b) { return b.x; })), y = Math.min(...boxes.map(function (b) { return b.y; }));
  return { x: x, y: y, w: Math.max(...boxes.map(function (b) { return b.x + b.w; })) - x, h: Math.max(...boxes.map(function (b) { return b.y + b.h; })) - y };
}

/** 종이 위 칸 머리가 놓이는 자리. 고정 그림은 칸 밖에 있을 수 있어 빼고 잰다(모두 고정이면 다 넣는다). 빈 칸은 null. */
export function slotBox(g: Pick<Grouped, PicSlot | 'fixed'>, key: PicSlot): Box | null {
  const list = g[key], loose = list.filter(function (o) { return !g.fixed[o.id]; });
  return boundsOf((loose.length ? loose : list).map(function (o) { return { x: o.x || 0, y: o.y || 0, w: o.w || 0, h: o.h || 0 }; }));
}

interface Placed { key: PicSlot; box: Box }

/** 한 방향으로 훑어 처음 나오는 틈에서 둘로 나눈다. 틈이 없으면 null. p · s 는 'y' · 'h'(위아래) 또는 'x' · 'w'(좌우)다. */
function cut(items: Placed[], p: 'x' | 'y', s: 'w' | 'h'): [Placed[], Placed[]] | null {
  const sorted = items.slice().sort(function (a, b) { return a.box[p] - b.box[p]; });
  let end = -Infinity;
  for (const [i, { box }] of sorted.entries()) {
    if (i > 0 && box[p] >= end) { return [sorted.slice(0, i), sorted.slice(i)]; }
    end = Math.max(end, box[p] + box[s]);
  }
  return null;
}

/** 읽는 순서 — 위아래로 틈이 있으면 위 무리부터, 없으면(위아래가 겹치면 같은 줄) 좌우 틈에서 왼쪽 무리부터 다시 읽는다.
    한 줄 안 기둥(왼쪽 기둥형의 상세 · 평면)은 그 기둥 안에서 위부터. 못 자르면 위 → 왼쪽 순. */
export function readOrder(items: Placed[]): PicSlot[] {
  const parts = items.length > 1 ? (cut(items, 'y', 'h') || cut(items, 'x', 'w')) : null;
  if (parts) { return readOrder(parts[0]).concat(readOrder(parts[1])); }
  return items.slice().sort(function (a, b) { return a.box.y - b.box.y || a.box.x - b.box.x; }).map(function (it) { return it.key; });
}

/**
 * 칸 글자 딱지 — 그림 없는 칸은 빼고 센다.
 * 정리 전 시트: 큰 그림 A, (주방) 입체 B, 상세 · 평면 · 기타 그림은 다음 글자.
 * 칸으로 정리한 시트(laid): 칸 머리 자리를 종이 왼쪽 위부터 읽는 순서로 붙인다. 틀에 따라 상세가 왼쪽에 와도 A, B, C 가 뒤섞이지 않는다.
 * 기타 그림은 머리가 화면에만 보이므로 글자를 받지 않는다. 받으면 전달한 도면의 글자가 하나 빈다.
 */
export function letters(g: Pick<Grouped, PicSlot | 'fixed'>, kitchen: boolean, laid: boolean): Letters {
  const all: PicSlot[] = ['main', ...(kitchen ? ['iso' as const] : []), 'detail', 'plan', ...(laid ? [] : ['unsorted' as const])];
  let keys = all.filter(function (k) { return g[k].length; });
  if (laid) { keys = readOrder(keys.map(function (k) { return { key: k, box: slotBox(g, k)! }; })); }
  const out: Letters = {};
  keys.forEach(function (k, i) { out[k] = 'ABCDEFG'.charAt(i); });
  return out;
}
