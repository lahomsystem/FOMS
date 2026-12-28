/**
 * 왼쪽 칸 맨 위의 '확인할 그림' 상자. 종류를 사람이 골라야 하는 그림만 모아 미리보기와 종류 단추를 보여 준다.
 * - 누르면 바로 바꾸고 다음 그림의 첫 단추로 초점을 옮긴다. 고를 것이 그대로면 다시 그릴 때 상자를 새로 만들지 않는다. 누르는 사이에
 *   단추가 바뀌면 눌림이 사라진다.
 * - 앱바의 '미분류' 칩과 카드의 '?' 딱지는 이 상자로 데려온다. 칩을 거듭 누르면 다음 그림으로 간다.
 */
import type { ImageObject, Part, PartLabel, Sheet } from '../core/types';
import { el } from '../el';
import { waiting } from '../part/status';
import { setTab } from './left';
import { FAM_OF } from './slots';
import type { CheckView, Family, Grouped, V2Api } from './types';

const FRONT: PartLabel[] = ['정면·내부', '정면·도어'];
const ISO: PartLabel[] = ['입체·내부', '입체·도어'];
const DETAIL: PartLabel[] = ['서랍 단면', '부품 상세'];
const ALL: PartLabel[] = [...FRONT, '사이드뷰', ...ISO, '평면·상판', '탑뷰', ...DETAIL, '사진', '그림 아님'];
const ROW = 80; // 읽는 순서를 정할 때 한 줄로 치는 높이. 앱바 칩과 같다
const PAD = 6; // 짚는 테가 그림 밖으로 나오는 여백(스테이지 px)
const CHIP_TITLE = '왼쪽 \'확인할 그림\' 상자로 — 그림을 보고 종류를 골라요';

/** 종류 단추. `quick` 은 바로 보이는 2~4개, `rest` 는 '그 밖'에 드는 나머지다. */
export interface Choices { quick: PartLabel[]; rest: PartLabel[] }

/** 확인할 그림 하나와 그 단추. */
interface Ask extends Choices { o: ImageObject }

/** `init` 이 넣는다. 그 전에는 상자가 없어 아무 일도 하지 않는다. */
let api!: V2Api;
const els: { box: HTMLElement | null; point: HTMLElement | null; ids: string[] } = { box: null, point: null, ids: [] };
let sig: string | null = null;
let want: string | null = null;
let pointed: string | null = null;
let lastShown: string | null = null;

function nice(label: PartLabel): string { return label.replace('·', ' · '); }

/** 확인할 그림(종이 읽는 순서) — 이름표가 미분류, 또는 이름표가 없고 알아보는 중이 아닌 그림. */
export function pending(sheet: Sheet, isWaiting: boolean): ImageObject[] {
  return sheet.objects.filter(function (o): o is ImageObject {
    if (o.type !== 'image') { return false; }
    return o.part && o.part.label ? o.part.label === '미분류' : !isWaiting;
  }).sort(function (a, b) {
    return (Math.round((a.y || 0) / ROW) - Math.round((b.y || 0) / ROW)) || ((a.x || 0) - (b.x || 0));
  });
}

/** 짐작한 칸에 드는 종류. 주방은 정면과 입체를 다른 칸에 놓으므로 짐작한 쪽만 준다. */
function familyLabels(fam: Family | undefined, kitchen: boolean): PartLabel[] {
  if (fam === 'd') { return DETAIL; }
  if (!fam) { return []; }
  const [near, far] = fam === 'f' ? [FRONT, ISO] : [ISO, FRONT];
  return kitchen ? near : near.concat(far);
}

/** 고를 수 있는 종류를 AI 첫 짐작 → 짐작한 칸의 종류 → 큰 그림 차례로 늘어놓고 앞의 넷까지 단추로 낸다. */
export function choices(o: ImageObject, g: Pick<Grouped, 'guess'>, kitchen: boolean): Choices {
  const { ai }: Partial<Part> = o.part || {}, guess = g.guess[o.id], fam = guess ? guess.fam : (ai && FAM_OF[ai]);
  const likely: (PartLabel | undefined)[] = [ai];
  if (ai === '평면·상판') { likely.push('탑뷰'); }   // AI 는 아직 탑뷰를 몰라 평면·상판으로 짐작한다
  const known = new Set(ALL.filter(function (l) { return likely.includes(l); }).concat(familyLabels(fam || undefined, kitchen)));
  if (known.size < 2) { FRONT.concat(ISO).forEach(function (l) { known.add(l); }); }
  const quick = [...known].slice(0, 4);
  return { quick: quick, rest: ALL.filter(function (l) { return quick.indexOf(l) < 0; }) };
}

function findImage(id: string | null): ImageObject | null {
  const sh = api.core.sheet();
  return (id && sh && sh.objects.find(function (x): x is ImageObject { return x.id === id && x.type === 'image'; })) || null;
}

/** 스테이지에 붙여 둔 파란 테. 화면을 다시 만들었으면 새로 붙인다. `.dws-ui` 라 내보내기 때 숨는다. */
function ringIn(host: HTMLElement): HTMLElement {
  if (els.point && els.point.parentNode === host) { return els.point; }
  els.point = el('div', 'dws-v2-point dws-ui');
  els.point.setAttribute('aria-hidden', 'true');
  host.appendChild(els.point);
  return els.point;
}

/** 종이에서 그 그림을 파란 테로 짚는다(id 없음 = 걷기). 스테이지 안 층이라 확대해도 따라간다. */
export function point(id: string | null): void {
  const o = findImage(id), host = document.getElementById('dws-stage');
  pointed = o && host ? id : null;
  if (!o || !host) { if (els.point) { els.point.hidden = true; } return; }
  const ring = ringIn(host);
  cover(ring, o);
  ring.hidden = false;
}

/** 테를 그림의 자리와 각도에 맞춘다. */
function cover(ring: HTMLElement, o: ImageObject): void {
  const s = ring.style;
  s.left = Math.round((o.x || 0) - PAD) + 'px';
  s.top = Math.round((o.y || 0) - PAD) + 'px';
  s.width = Math.round((o.w || 0) + PAD * 2) + 'px';
  s.height = Math.round((o.h || 0) + PAD * 2) + 'px';
  s.transformOrigin = PAD + 'px ' + PAD + 'px';   // 그림판의 그림은 왼쪽 위를 축으로 돈다
  s.transform = o.rotation ? 'rotate(' + o.rotation + 'deg)' : '';
}

function rowOf(node: Element | null): Element | null { return node ? node.closest('.dws-v2-check-row') : null; }

function focusedId(): string | null {
  const r = rowOf(document.activeElement);
  return r && els.box && els.box.contains(r) ? r.getAttribute('data-id') : null;
}

/** 그 그림 줄로 초점(label = 같은 단추, 없으면 첫 단추). 줄이 없으면 첫 줄. reveal = 줄이 보이게 왼쪽 칸을 굴린다. */
function focusRow(box: HTMLElement, id: string | null, label: string | null, reveal: boolean): void {
  const rows = [...box.querySelectorAll('.dws-v2-check-row')], r = rows.filter(function (x) { return x.getAttribute('data-id') === id; }).pop() || rows[0];
  if (!r) { return; }
  const same = label !== null ? r.querySelector<HTMLElement>('[data-label="' + label + '"]') : null;
  const t = same || r.querySelector<HTMLElement>('.dws-v2-check-btn') || r.querySelector<HTMLElement>('.dws-v2-check-more');
  if (t) { t.focus({ preventScroll: true }); }
  if (reveal) { reach(r); }
}

/** 보이는 데까지 굴린다. */
function reach(node: Element): void { if (node.scrollIntoView) { node.scrollIntoView({ block: 'nearest' }); } }

/** 종류를 고른다 — 바로 바꾸고, 다시 그린 뒤 다음 그림(마지막이면 남은 첫 그림)의 첫 단추로 초점. */
function pick(id: string, label: PartLabel): void {
  const ids = els.ids, at = ids.indexOf(id), rest = ids.filter(function (x) { return x !== id; });
  want = rest.length ? (ids[at + 1] || rest[0]!) : null;
  api.relabel(id, label);
}

/** 미리보기. 누르면 종이에서 고르고, 마우스를 올리면 종이의 그림을 짚는다. */
function preview(o: ImageObject, n: number): HTMLButtonElement {
  const pic = el('button', 'dws-v2-check-pic'), img = el('img', 'dws-v2-check-img');
  pic.type = 'button';
  pic.title = '종이에서 이 그림 고르기';
  pic.setAttribute('aria-label', n + '번째 확인할 그림 — 종이에서 고르기');
  img.alt = '';
  img.src = api.core.viewUrl(o.key);
  pic.appendChild(img);
  pic.addEventListener('click', function () { api.selectIds([o.id]); });
  pic.addEventListener('mouseenter', function () { point(o.id); });
  pic.addEventListener('mouseleave', function () { point(focusedId()); });
  return pic;
}

function row({ o, quick, rest }: Ask, n: number): HTMLDivElement {
  const ai = o.part ? o.part.ai : undefined, r = el('div', 'dws-v2-check-row');
  r.setAttribute('data-id', o.id);
  r.appendChild(preview(o, n));
  const picks = el('div', 'dws-v2-check-picks');
  quick.forEach(function (l) {
    const b = el('button', 'dws-v2-check-btn' + (l === ai ? ' dws-v2-check-btn-ai' : ''), nice(l));
    b.type = 'button';
    b.setAttribute('data-label', l);
    if (l === ai) { b.title = 'AI 첫 짐작'; }
    b.addEventListener('click', function () { pick(o.id, l); });
    picks.appendChild(b);
  });
  picks.appendChild(moreMenu(o.id, rest));
  r.appendChild(picks);
  r.addEventListener('focusin', function () { point(o.id); });
  return r;
}

/** 단추로 내지 않은 종류를 고르는 목록. */
function moreMenu(id: string, rest: PartLabel[]): HTMLSelectElement {
  const more = el('select', 'dws-v2-check-more');
  more.setAttribute('aria-label', '그 밖 종류');
  more.setAttribute('data-label', '');
  more.appendChild(option('', '그 밖 ▾'));
  rest.forEach(function (l) { more.appendChild(option(l, nice(l))); });
  more.addEventListener('change', function () {
    const label = rest.find(function (l) { return l === more.value; });
    if (label) { pick(id, label); }
  });
  return more;
}

function option(value: string, text: string): HTMLOptionElement {
  const op = el('option', '', text);
  op.value = value;
  return op;
}

function draw(box: HTMLElement, asks: Ask[]): void {
  box.textContent = '';
  box.hidden = !asks.length;
  if (!asks.length) { return; }
  const head = el('div', 'dws-v2-check-head');
  head.appendChild(el('strong', 'dws-v2-check-title', '확인할 그림 ' + asks.length + '장'));
  head.appendChild(el('span', 'dws-v2-check-text', '그림을 보고 종류를 골라 주세요'));
  box.appendChild(head);
  asks.forEach(function (one, i) { box.appendChild(row(one, i + 1)); });
}

/** 상자를 새로 만들고, 초점은 같은 그림 · 같은 단추로 돌려준다. 다음 그림으로 갈 차례면 그대로 둔다. */
function redraw(box: HTMLElement, asks: Ask[]): void {
  const act = document.activeElement, keep = box.contains(act), held = keep ? rowOf(act) : null;
  const label = act ? act.getAttribute('data-label') : null;
  els.ids = asks.map(function (one) { return one.o.id; });
  draw(box, asks);
  if (want == null && keep && asks.length) { focusRow(box, held ? held.getAttribute('data-id') : '', label, false); }
}

/** 지금 물어볼 그림. 저장할 수 없는 사람에게는 묻지 않는다. */
function asksOf({ sheet, plan }: CheckView): Ask[] {
  if (!sheet || !plan || !api.core.canSave()) { return []; }
  return pending(sheet, waiting()).map(function (o) { return { o: o, ...choices(o, plan.g, plan.kitchen) }; });
}

/** 앱바 칩을 누르면 이 상자로 온다고 알린다. */
function nameChip(): void {
  const chip = document.querySelector<HTMLElement>('.dws-part-status-unsure');
  if (chip && chip.title !== CHIP_TITLE) { chip.title = CHIP_TITLE; }
}

/** 고를 것이 바뀔 때만 상자를 새로 만든다. */
export function render(view: CheckView): void {
  const box = els.box;
  if (!box) { return; }
  const asks = asksOf(view), next = want;
  const s = asks.map(function ({ o, quick }) { return [o.id, o.key, quick.join(',')].join(':'); }).join('|');
  if (s !== sig) {
    sig = s;
    redraw(box, asks);
  }
  want = null;
  if (asks.length) {
    if (next != null) { focusRow(box, next, null, true); }
    nameChip();
  }
  point(pointed !== null && els.ids.indexOf(pointed) >= 0 ? pointed : null);   // 배치로 그림이 옮겨졌으면 테도 따라간다
}

/** 이 상자로 데려온다(칩 · 카드 '?' 딱지). id 없음 = 지난번 다음 그림(칩을 거듭 누르면 차례로). */
export function show(id: string | null): void {
  const { box, ids } = els;
  if (!box || !ids.length) { return; }
  setTab('slots');
  const at = id ? ids.indexOf(id) : ((lastShown === null ? -1 : ids.indexOf(lastShown)) + 1) % ids.length;
  lastShown = ids[at < 0 ? 0 : at]!;
  reach(box);
  focusRow(box, lastShown, null, true);
  point(lastShown);
}

/** 칩의 원래 일(종이에서 다음 미분류 그림 고르기)을 건너뛰게 표시만 한다. 막아 버리면 열린 메뉴가 문서 누름으로 닫히지 않는다. */
function onChip(e: MouseEvent): void {
  const chip = e.target instanceof Element ? e.target.closest('.dws-part-status-unsure') : null;
  if (!chip || !els.box || els.box.hidden) { return; }   // 상자에 그림이 없으면 칩의 원래 일을 한다
  e.preventDefault();
  show(null);
}

export function init(given: V2Api): void {
  api = given;
  const box = document.getElementById('dws-v2-unsorted');
  els.box = box;
  if (!box) { return; }
  box.addEventListener('focusout', function (e) {
    if (!(e.relatedTarget instanceof Node) || !box.contains(e.relatedTarget)) { point(null); }
  });
  document.addEventListener('click', onChip, true);
}
