/**
 * 지식 카드의 '연결된 지식' 탭([data-brain-nb]).
 *
 * - 진짜 화면은 서버가 그려 둔 1단계 목록이고 그림은 돕는 쪽이다. 그림의 점을 누르면 목록 줄이, 목록에서 고르면 그림의 점이 골라진다.
 *   고른 것과 이어지지 않은 것은 숨기지 않고 흐리게 둔다.
 * - 단계 1 · 2 와 연결 종류 칩을 바꾸면 GET /api/brain/around 를 다시 읽는다(보기 범위는 서버가 건다).
 * - 그림 라이브러리는 이 탭을 처음 열 때만 import() 한다. 못 읽어도 목록만으로 모든 동작을 할 수 있다.
 */

import type { Display } from '../lib/types';
import { clear, el, getJson, safeJsonParse, setStatus, typeChip } from '../shell/dom';
import { itemHref, linkInfo, stateClasses } from '../shell/view';
import { aroundElements, aroundParams, chipModel, graphStyle, listRows, related, toggleKind } from './graph-view';
import type { Around } from './types';

interface State {
  depth: number;
  kinds: string[];
  data: Around | null;
  counts: Record<number, Record<string, number>>;
  selected: string | null;
}

interface Collection {
  remove(): void;
  removeClass(names: string): void;
}

interface Element_ {
  id(): string;
  data(name: string): unknown;
  addClass(name: string): void;
  empty(): boolean;
}

interface Tap {
  target: Element_;
}

/** 그림 라이브러리에서 쓰는 것만 적는다. */
interface Graph {
  elements(): Collection;
  add(elements: object[]): void;
  layout(options: object): { run(): void };
  nodes(): { forEach(each: (node: Element_) => void): void };
  edges(): { forEach(each: (edge: Element_) => void): void };
  getElementById(id: string): Element_;
  resize(): void;
  fit(elements: undefined, padding: number): void;
  on(event: string, handler: (event: Tap) => void): void;
  on(event: string, selector: string, handler: (event: Tap) => void): void;
}

let root: HTMLElement;
let display: Display;
let order: string[];
let canvas: HTMLElement;
let list: HTMLElement, chips: HTMLElement;
let status: HTMLElement | null;
let startKey: string;
let itemBase: string;
let state: State;
let cy: Graph | null;
let started: boolean;
let seq: number;

function fetchAround(depth: number, kinds: string[]) {
  return getJson<Around>(root.getAttribute('data-around-url') + '?' +
                     aroundParams({ key: startKey, depth: depth, kinds: kinds, limit: 120 }));
}

function renderChips(): void {
  clear(chips);
  chipModel(state.counts[state.depth] || {}, display, state.kinds, order).forEach(function (chip) {
    const b = el('button', { cls: 'brain-nb__chip brain-link--' + chip.kind, attrs: {
      type: 'button', 'data-brain-nb-kind': chip.kind, 'aria-pressed': chip.on ? 'true' : 'false' } });
    b.appendChild(el('span', { cls: 'brain-swatch', attrs: { 'aria-hidden': 'true' } }));
    b.appendChild(document.createTextNode(chip.label + ' ' + chip.count));
    chips.appendChild(b);
  });
}

function renderList(data: Around): void {
  clear(list);
  const rows = listRows(data);
  rows.forEach(function (it) {
    const row = el('li', { cls: ['brain-item', 'brain-type--' + it.type].concat(stateClasses(it)).join(' '),
                             attrs: { 'data-brain-nb-key': it.key } });
    row.appendChild(typeChip(display, it.type));
    row.appendChild(el('button', { cls: 'brain-nb__pick', text: it.name, attrs: {
      type: 'button', 'data-brain-nb-select': it.key, 'aria-pressed': 'false', title: '그림에서 선택' } }));
    row.appendChild(el('span', { cls: 'brain-nb__via', text: it.depth + '단계: ' + it.via.map(function (k) {
      return linkInfo(display, k).label;
    }).join(', ') }));
    row.appendChild(el('a', { cls: 'brain-btn', text: '열기', attrs: { href: itemHref(itemBase, it.key) } }));
    list.appendChild(row);
  });
  if (!rows.length) list.appendChild(el('li', { cls: 'brain-empty', text: '연결 없음' }));
}

function layout(): object {
  return { name: 'concentric', animate: false, fit: true, padding: 24, minNodeSpacing: 46, startAngle: Math.PI / 2,
           concentric: function (node: Element_) { return 3 - (node.data('depth') as number); }, levelWidth: function () { return 1; } };
}

function renderGraph(data: Around): void {
  if (!cy) return;
  cy.elements().remove();
  cy.add(aroundElements(data, display));
  cy.layout(layout()).run();
}

/** 그림에서 고른 점과 이어진 선을 밝게, 나머지를 흐리게. */
function paintGraph(key: string | null, keep: string[]): void {
  if (!cy) return;
  cy.elements().removeClass('is-dim is-selected is-lit');
  if (!key) return;
  cy.nodes().forEach(function (n) { if (keep.indexOf(n.id()) < 0) n.addClass('is-dim'); });
  cy.edges().forEach(function (e) {
    const touch = e.data('source') === key || e.data('target') === key;
    e.addClass(touch ? 'is-lit' : 'is-dim');
  });
  cy.getElementById(key).addClass('is-selected');
}

/** 고르기 — 그림 · 목록 둘 다. 고른 것과 이어지지 않은 점 · 선은 흐리게(숨기지 않음). */
function select(key: string | null, from?: 'graph' | 'list' | 'refresh'): void {
  state.selected = key;
  const keep = key ? related(state.data ? state.data.edges : [], key) : [];
  list.querySelectorAll<HTMLElement>('[data-brain-nb-key]').forEach(function (row) {
    const on = row.getAttribute('data-brain-nb-key') === key;
    row.classList.toggle('is-selected', on);
    row.classList.toggle('is-dim', !!key && keep.indexOf(row.getAttribute('data-brain-nb-key') as string) < 0);
    const pick = row.querySelector('[data-brain-nb-select]');
    if (pick) pick.setAttribute('aria-pressed', on ? 'true' : 'false');
    if (on && from === 'graph') row.scrollIntoView({ block: 'nearest' });
  });
  paintGraph(key, keep);
  const name = key && cy && !cy.getElementById(key).empty() ? cy.getElementById(key).data('label') : '';
  if (key && from !== 'refresh') {
    setStatus(status, (name || key) + '에 연결된 지식 ' + (keep.length - 1) + '개를 밝게 표시했습니다.');
  }
}

function summary(data: Around): string {
  return state.depth + '단계 안에 연결된 지식 ' + data.total + '개' + (data.truncated ? '(앞의 ' + data.items.length + '개만 표시)' : '') +
         '. 이름을 누르면 연결된 지식만 밝게 표시합니다.';
}

async function refresh(): Promise<void> {
  const mine = ++seq;
  setStatus(status, '불러오는 중…');
  const wants = [fetchAround(state.depth, state.kinds)];
  if (state.kinds.length && !state.counts[state.depth]) wants.push(fetchAround(state.depth, []));
  const results = await Promise.all(wants);
  if (mine !== seq) return;  // 더 늦은 바꿈이 이미 나갔다
  const failed = results.find(function (r) { return !r.ok; });
  if (failed) {
    setStatus(status, failed.error, 'error');
    return;
  }
  const data = results[0]!.data as Around;
  if (!state.kinds.length) state.counts[state.depth] = data.counts;
  else if (results[1]) state.counts[state.depth] = (results[1].data as Around).counts;
  state.data = data;
  renderChips();
  renderList(data);
  renderGraph(data);
  setStatus(status, summary(data));
  if (state.selected && (state.selected === startKey || data.items.some(function (i) { return i.key === state.selected; }))) {
    select(state.selected, 'refresh');  // 다시 읽어도 고른 것은 그대로(알림 줄은 새 요약)
  } else {
    state.selected = null;
  }
}

async function loadGraph(): Promise<void> {
  try {
    const mod = await import(/* @vite-ignore */ root.getAttribute('data-cytoscape-url') as string) as { default: unknown };
    const cytoscape = mod.default as (options: object) => Graph;
    if (typeof cytoscape !== 'function') throw new Error('library shape');
    cy = cytoscape({ container: canvas, elements: [], style: graphStyle(window.getComputedStyle(document.body).fontFamily),
                     minZoom: 0.3, maxZoom: 3, boxSelectionEnabled: false, autoungrabify: false });
    cy.on('tap', 'node', function (event) { select(event.target.id(), 'graph'); });
    cy.on('tap', function (event) { if ((event.target as unknown) === cy) select(null); });
    cy.on('dbltap', 'node', function (event) {
      if (event.target.id() !== startKey) window.location.href = itemHref(itemBase, event.target.id());
    });
  } catch (error) {
    cy = null;
    canvas.classList.add('is-failed');
    setStatus(status, '그림을 그리지 못했습니다. 목록은 그대로 쓸 수 있습니다.', 'error');
  }
}

async function open(): Promise<void> {
  if (started) {
    if (cy) { cy.resize(); cy.fit(undefined, 24); }
    return;
  }
  started = true;
  await loadGraph();
  await refresh();
}

/** 단계 단추 · 종류 칩 · 목록의 고르기. */
function onClick(event: Event): void {
  const target = event.target as Element;
  const depth = target.closest('[data-brain-nb-depth]');
  if (depth) {
    state.depth = Number(depth.getAttribute('data-brain-nb-depth')) === 2 ? 2 : 1;
    root.querySelectorAll('[data-brain-nb-depth]').forEach(function (b) {
      b.setAttribute('aria-pressed', b === depth ? 'true' : 'false');
    });
    refresh();
    return;
  }
  const chip = target.closest('[data-brain-nb-kind]');
  if (chip) {
    const available = chipModel(state.counts[state.depth] || {}, display, [], order).map(function (c) { return c.kind; });
    state.kinds = toggleKind(state.kinds, chip.getAttribute('data-brain-nb-kind') as string, available);
    refresh();
    return;
  }
  const pick = target.closest('[data-brain-nb-select]');
  if (pick) select(pick.getAttribute('data-brain-nb-select'), 'list');
}

export function startNeighbours(panel: HTMLElement, card: HTMLElement): void {
  root = panel;
  display = safeJsonParse<Display>(card.getAttribute('data-display'), {});
  order = safeJsonParse<string[]>(root.getAttribute('data-link-order'), []);
  canvas = root.querySelector('[data-brain-nb-canvas]') as HTMLElement;
  list = root.querySelector('[data-brain-nb-list]') as HTMLElement;
  chips = root.querySelector('[data-brain-nb-chips]') as HTMLElement;
  status = root.querySelector('[data-brain-nb-status]');
  startKey = card.getAttribute('data-brain-key') as string;
  itemBase = card.getAttribute('data-item-base') as string;
  state = { depth: 1, kinds: [], data: null, counts: {}, selected: null };
  cy = null;
  started = false;
  seq = 0;
  root.addEventListener('click', onClick);
  const button = document.getElementById('brain-card-neighbours-btn');
  if (button) button.addEventListener('shown.bs.tab', open);
}
