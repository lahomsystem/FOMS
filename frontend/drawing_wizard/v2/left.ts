/**
 * 왼쪽 칸. 제품 · 그림 · 실측 사진 탭과 제품 종류, 칸마다의 카드를 그린다.
 * - 제품과 실측 사진 탭은 예전 화면의 목록을 옮겨 담는다. 누르거나 끌어 넣는 일이 그대로 된다.
 * - 카드의 작은 그림마다 바로 밑에 종류 딱지를 붙인다. 작은 그림을 누르면 종이에서 고르고, 다른 카드로 끌어 놓으면 그 칸의 종류로 바꾼다.
 *   칸 하나에 종류가 여럿이면 어느 것인지 묻는다. '?' 가 붙은 딱지를 누르면 '확인할 그림' 상자의 그 그림으로 간다.
 */
import type { ImageObject, PartLabel, SheetForm } from '../core/types';
import { el } from '../el';
import * as check from './check';
import * as notes from './notes';
import { button, byId, every, isReady, letterOf, percent, pictureCount } from './parts';
import { KINDS, title } from './slots';
import type { PicSlot, ReadyView, V2Api, View } from './types';

/** `init` 이 넣는다. */
let api!: V2Api;
let els!: { cards: HTMLElement | null; kind: HTMLSelectElement | null; kindAuto: HTMLElement | null };
/** 특이 사항을 치는 중이라 다시 그리기를 미뤄 두었다. */
let isDeferred = false;
const DRAG = 'application/x-dws-v2-id';
const FRONT: PartLabel[] = ['정면·내부', '정면·도어'];
const ISO: PartLabel[] = ['입체·내부', '입체·도어'];
const PLAN: PartLabel[] = ['평면·상판', '탑뷰'];

export function setTab(name: string | null): void {
  every('[data-v2-tab]').forEach(function (b) {
    const on = b.getAttribute('data-v2-tab') === name;
    b.setAttribute('aria-selected', on ? 'true' : 'false');
    b.classList.toggle('dws-v2-tab-on', on);
  });
  every('[data-v2-pane]').forEach(function (p) { p.hidden = p.getAttribute('data-v2-pane') !== name; });
}

/** 예전 화면의 목록을 탭 안으로 옮긴다. */
function adoptLists(): void {
  ([['dws-product-list', 'products'], ['dws-pending', 'products'], ['dws-photos', 'photos']] as const).forEach(function ([id, name]) {
    const n = byId(id), pane = document.querySelector('[data-v2-pane="' + name + '"]');
    if (n && pane) { pane.appendChild(n); }
  });
}

/** 사람이 고른 제품 종류를 양식에 적는다. 저절로 고른 것과 같으면 비워 둔다. */
function changeKind(kind: string): void {
  const core = api.core, sh = core.sheet(), plan = api.plan();
  if (!sh || !plan || !core.canSave()) { return; }
  core.recordUndo();
  sh.form.v2_kind = kind === plan.kindAuto ? '' : kind;
  core.markDirty();
  if (api.mode() === 'auto' && plan.laid) { api.arrange('kind', {}); } else { api.refresh(); }
}

export function init(given: V2Api): void {
  api = given;
  els = { cards: byId('dws-v2-cards'), kind: byId<HTMLSelectElement>('dws-v2-kind'), kindAuto: byId('dws-v2-kind-auto') };
  adoptLists();
  every('[data-v2-tab]').forEach(function (b) { b.addEventListener('click', function () { setTab(b.getAttribute('data-v2-tab')); }); });
  const kind = els.kind;
  if (kind) { kind.addEventListener('change', function () { changeKind(kind.value); }); }
  setTab('slots');
  check.init(given);
}

function thumb(o: ImageObject, view: ReadyView): HTMLElement {
  const core = api.core, { fixed, labels } = view.plan.g, isFixed = !!fixed[o.id];
  const b = button(null, 'dws-v2-thumb' + (isFixed ? ' dws-v2-thumb-fixed' : ''), function () { api.selectIds([o.id]); });
  b.title = (labels[o.id] || '미분류') + ' — 눌러서 종이에서 고르기 · 다른 칸으로 끌어서 종류 바꾸기' +
    (isFixed ? ' · 고정(손으로 옮겼거나 잠근 그림 — 다시 배치해도 그대로)' : '');
  const img = el('img', 'dws-v2-thumb-img');
  img.alt = labels[o.id] || '그림';
  img.loading = 'lazy';
  img.src = core.viewUrl(o.key);
  b.appendChild(img);
  if (isFixed) { b.appendChild(el('span', 'dws-v2-thumb-pin', '고정')); }
  if (core.canSave()) {
    b.draggable = true;
    b.addEventListener('dragstart', function (e) {
      try { e.dataTransfer!.setData(DRAG, o.id); e.dataTransfer!.effectAllowed = 'move'; } catch { /* 끌지 못하는 브라우저에서는 누르기만 된다 */ }
    });
  }
  return b;
}

/** 카드 아래에 '어느 종류인가요?' 를 묻는다. */
function askLabel(card: HTMLElement, id: string, labels: PartLabel[]): void {
  card.querySelector('.dws-v2-choose')?.remove();
  const box = el('div', 'dws-v2-choose');
  box.appendChild(el('span', 'dws-v2-choose-text', '어느 종류인가요?'));
  labels.forEach(function (l) { box.appendChild(button(l, 'dws-v2-choose-btn', function () { box.remove(); api.relabel(id, l); })); });
  card.appendChild(box);
}

/** 그 칸에 놓을 수 있는 종류. 하나뿐이면 묻지 않고 바꾼다. */
function labelsFor(slot: string, kitchen: boolean): PartLabel[] {
  switch (slot) {
    case 'photo': return ['사진'];
    case 'plan': return PLAN;
    case 'unsorted': return ['미분류'];
    case 'main': return FRONT.concat(kitchen ? [] : ISO, ['사이드뷰']);
    case 'iso': return kitchen ? ISO : FRONT.concat(ISO, ['사이드뷰']);
    default: return [];
  }
}

/** 카드에 끌어 놓은 그림을 그 칸의 종류로 바꾼다. */
function dropTo(card: HTMLElement, slot: string, id: string, view: ReadyView): void {
  const cur = view.plan.g.labels[id], labels = labelsFor(slot, view.plan.kitchen), [only] = labels;
  if (slot === 'detail') { api.relabel(id, cur === '서랍 단면' ? cur : '부품 상세'); return; }
  if (only && labels.length === 1) { api.relabel(id, only); return; }
  if (labels.length && !(cur && labels.indexOf(cur) >= 0)) { askLabel(card, id, labels); }
}

function acceptDrop(card: HTMLElement, slot: string, view: ReadyView): void {
  if (!api.core.canSave()) { return; }
  card.addEventListener('dragover', function (e) {
    if (e.dataTransfer && Array.from(e.dataTransfer.types || []).indexOf(DRAG) >= 0) { e.preventDefault(); card.classList.add('dws-v2-card-drop'); }
  });
  card.addEventListener('dragleave', function () { card.classList.remove('dws-v2-card-drop'); });
  card.addEventListener('drop', function (e) {
    card.classList.remove('dws-v2-card-drop');
    const id = e.dataTransfer && e.dataTransfer.getData(DRAG);
    if (!id) { return; }
    e.preventDefault();
    dropTo(card, slot, id, view);
  });
}

/** 종류를 물어봐야 하는 그림의 딱지. 누르면 '확인할 그림' 상자로 간다. */
function askTag(o: ImageObject, view: ReadyView): HTMLElement {
  const g = view.plan.g, guess = g.guess[o.id], t = el('button', 'dws-v2-tag dws-v2-tag-guess', guess ? g.lay[o.id] + '?' : g.labels[o.id] || '미분류');
  t.title = guess ? 'AI 가 칸만 짐작했어요(칸 확신 ' + percent(guess.conf) + ') — 눌러서 종류 고르기' : '종류를 몰라요 — 눌러서 종류 고르기';
  t.type = 'button';
  t.disabled = !api.core.canSave();
  t.addEventListener('click', function () { check.show(o.id); });
  return t;
}

/** 그림 한 장의 종류 딱지. ✓ 는 사람이 골랐거나 AI 의 확신이 충분한 것이다. */
function tag(o: ImageObject, view: ReadyView): HTMLElement {
  const { labels, guess } = view.plan.g, label = labels[o.id] || '미분류', byUser = o.part?.src === 'user', conf = o.part?.conf;
  if (guess[o.id] || label === '미분류') { return askTag(o, view); }
  const sure = byUser || (typeof conf === 'number' && conf >= api.core.threshold());
  const t = el('span', 'dws-v2-tag ' + (sure ? 'dws-v2-tag-ok' : 'dws-v2-tag-ai'), (sure ? '✓ ' : '') + label);
  t.title = byUser ? '사람이 고른 종류'
    : 'AI 짐작' + (typeof conf === 'number' ? ' · 확신 ' + percent(conf) : '') + (sure ? '' : ' — 맞으면 그림을 고르고 Enter');
  return t;
}

/** 카드 머리와 아래에 적는 글. */
interface CardText { badge: string; title: string; chip?: string; tone?: string; meta?: string }

function card(slot: string, text: CardText, list: ImageObject[], view: ReadyView, extra?: HTMLElement): HTMLElement {
  const c = el('div', 'dws-v2-card'), h = el('div', 'dws-v2-card-head');
  c.setAttribute('data-slot', slot);
  h.appendChild(el('span', 'dws-v2-card-badge' + (text.badge.length > 1 ? ' dws-v2-card-badge-word' : ''), text.badge));
  h.appendChild(el('span', 'dws-v2-card-title', text.title));
  if (text.chip) { h.appendChild(el('span', 'dws-v2-chip dws-v2-chip-' + text.tone, text.chip)); }
  c.appendChild(h);
  if (list.length) {
    const figs = el('div', 'dws-v2-figs');
    list.forEach(function (o) {
      const f = el('div', 'dws-v2-fig');
      f.appendChild(thumb(o, view));
      f.appendChild(tag(o, view));
      figs.appendChild(f);
    });
    c.appendChild(figs);
  }
  if (text.meta) { c.appendChild(el('span', 'dws-v2-card-meta', text.meta)); }
  if (extra) { c.appendChild(extra); }
  acceptDrop(c, slot, view);
  return c;
}

/** 자재표의 빈칸을 넣는다. 저절로 놓는 시트면 자재 칸에 놓는다. */
function addBom(): void {
  const core = api.core, ids = core.addPresets(), sh = core.sheet();
  if (!ids.length) { return; }
  if (api.mode() === 'auto' && sh && sh.form.v2_layout) { api.arrange('bom', {}); } else { api.refresh(); }
  core.toast('자재표 칸 ' + ids.length + '개를 넣었어요 — 머리글을 눌러 내용을 써요 · 되돌리기 Ctrl+Z');
}

function bomTools(n: number): HTMLElement {
  const box = el('div', 'dws-v2-card-tools');
  if (!n) {
    const add = button('자재표 칸 넣기', 'dws-v2-bom-add', addBom);
    add.title = '[SR] [EP] [DOOR] [옷봉] [마이다] 빈 칸을 넣어 자재 칸에 놓아요 · 되돌리기 Ctrl+Z';
    add.disabled = !api.core.canSave();
    box.appendChild(add);
  }
  box.appendChild(button('계산해 보기 (참고용)', 'dws-v2-link', function () { byId('dws-btn-calc')?.click(); }));
  return box;
}

/** 규격과 색상. 아래 띠의 칸 이름을 붙여 무슨 숫자인지 알게 한다. */
function metaOf(form: SheetForm): string {
  const parts = ([['현장규격', form.site_spec], ['색상', form.color]] as const).map(function ([name, text]) { return [name, String(text || '').trim()]; });
  return parts.filter(function ([, text]) { return text; }).map(function (part) { return part.join(' '); }).join(' · ');
}

function photoCard(view: ReadyView): HTMLElement {
  const list = view.plan.g.photo, auto = list.some(function (o) { return view.autoPhoto[o.id]; });
  const more = button(list.length ? '다른 사진' : '실측 사진 보기', 'dws-v2-link', function () { setTab('photos'); });
  return card('photo', { badge: '사진', title: '실측 사진 ' + list.length + '장', chip: auto ? '자동' : '', tone: 'green',
    meta: auto ? '실측 사진 중 방 전체가 잘 보이는 사진을 골랐어요' : (list.length ? '' : '실측 사진 탭에서 눌러 넣어요') }, list, view, more);
}

function bomCard(view: ReadyView): HTMLElement {
  const bom = view.plan.g.bom, heads = bom.map(function (o) { return String(o.text || '').split('\n')[0]!.trim(); }).join(' ');
  return card('bom', { badge: '자재', title: '자재표 ' + bom.length + '열', meta: heads || '자재표 글자가 없어요' }, [], view, bomTools(bom.length));
}

/** 그 칸에서 가장 작게 줄어든 그림의 비율. */
function lowPct(slot: PicSlot, view: ReadyView): Pick<CardText, 'chip' | 'tone'> {
  const list = view.plan.g[slot], ps = list.map(function (o) { return view.pct[o.id] ?? 0; }).filter(function (v) { return v > 0; });
  if (!ps.length) { return {}; }
  const isMin = list.some(function (o) { return o.id === view.minId; });
  return { chip: percent(Math.min.apply(null, ps)), tone: isMin ? 'orange' : (slot === 'main' || slot === 'iso' ? 'blue' : 'gray') };
}

/** 그림 칸의 카드. 종이의 칸 머리와 같은 글자 차례로 늘어놓고, 비어 있는 큰 그림 칸은 끌어 놓을 수 있게 맨 앞에 둔다. */
function pictureCards(view: ReadyView): HTMLElement[] {
  const { g, letters, kitchen } = view.plan, metas = { main: kitchen ? '' : metaOf(view.sheet.form), iso: '', detail: '작은 상세', plan: '', unsorted: '' };
  function rank(k: PicSlot): string { return letters[k] || (k === 'main' ? '' : '~'); }
  return (['main', 'iso', 'detail', 'plan', 'unsorted'] as const).filter(function (k) { return g[k].length || k === 'main'; })
    .sort(function (a, b) { return rank(a) < rank(b) ? -1 : (rank(a) > rank(b) ? 1 : 0); }).map(function (k) {
      return card(k, { badge: letterOf(letters, k), title: title(k, g, kitchen), ...lowPct(k, view),
        meta: g[k].length ? metas[k] : '큰 그림을 여기로 끌어 놓아요' }, g[k], view);
    });
}

function renderKind(view: ReadyView): void {
  const kind = els.kind, plan = view.plan;
  if (!kind) { return; }
  kind.textContent = '';
  KINDS.forEach(function (k) {
    const op = el('option', '', k.name + (k.key === plan.kindAuto ? ' (자동)' : ''));
    op.value = k.key;
    kind.appendChild(op);
  });
  kind.value = plan.kind;
  kind.disabled = !api.core.canSave();
  if (els.kindAuto) { els.kindAuto.hidden = !!view.sheet.form.v2_kind; }
}

function setCount(name: string, n: number): void {
  const box = document.querySelector('[data-v2-count="' + name + '"]');
  if (box) { box.textContent = String(n); }
}

/** 글을 치는 중이면 손을 뗄 때까지 다시 그리기를 미룬다. 카드를 다시 그리면 커서가 사라진다. */
function deferWhileTyping(cards: HTMLElement, act: Element | null): boolean {
  if (!act || !cards.contains(act) || !/^(INPUT|TEXTAREA)$/.test(act.tagName)) { return false; }
  if (!isDeferred) {
    isDeferred = true;
    act.addEventListener('blur', function () { isDeferred = false; api.refresh(); }, { once: true });
  }
  return true;
}

export function render(view: View): void {
  const { core } = api, { cards } = els;
  setCount('products', core.products().length);
  setCount('photos', core.photos().filter(core.photoVisible).length);
  if (!cards || !isReady(view)) {
    if (cards) { cards.textContent = ''; }
    check.render(view);
    setCount('slots', 0);
    return;
  }
  const act = document.activeElement, isAdding = !!(act && act.closest('.dws-v2-note-add'));   // 더하기 칸은 다시 그린 뒤 커서를 돌려준다. 이어서 칠 수 있게 한다
  setCount('slots', pictureCount(view.plan.g));
  if (!isAdding && deferWhileTyping(cards, act)) { return; }
  renderKind(view);
  cards.replaceChildren(photoCard(view), bomCard(view), ...pictureCards(view), notes.card(view, api));
  check.render(view);
  if (isAdding) { cards.querySelector<HTMLElement>('.dws-v2-note-add .dws-v2-note-input')?.focus(); }
}
