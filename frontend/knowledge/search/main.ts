/**
 * 찾기 · 지식 목록 화면([data-ds-search-page]).
 *
 * - 찾기: 찾는 말 → GET /api/brain/search?q= → 같은 표에 유형별 묶음 줄(앞 몇 개 · 수 · '목록에서 모두 보기').
 * - 지식 목록: 찾는 말이 없으면 표 — 유형을 안 고르면 모든 유형 → GET /api/brain/table(거르기 여덟 · 정렬 · 쪽).
 * - [내보내기](data-export-url 이 있을 때): 지금 거른 표의 CSV 주소를 표를 읽을 때마다 맞춘다(찾는 말 묶음에서는 숨김).
 * - 주소는 history.replaceState 로 맞춘다. 줄을 누르거나 Enter 면 오른쪽 미리 보기, 이름 링크는 상세로 간다.
 */

import { clear, getJson, safeJsonParse, setStatus } from '../shell/dom';
import { pager as pagerInfo, tableParams } from '../shell/view';
import { startPreview, type Preview } from './preview';
import { groupRow, itemRow, noteRow } from './rows';
import type { Context, Row, SearchAnswer, TableAnswer } from './types';
import { label, num, pageQuery, pagerText } from './view';

interface State {
  mode: 'table' | 'search';
  query: string;
  type: string;
  page: number;
  seq: number;
  items: Record<string, Row>;
}

let root: HTMLElement;
let preview: Preview;
let ctx: Context;
let state: State;
let input: HTMLInputElement, filters: HTMLElement;
let status: HTMLElement | null;
let body: HTMLElement, pager: HTMLElement, pageText: HTMLElement;
let prev: HTMLButtonElement, next: HTMLButtonElement;
let tree: HTMLElement | null;
let exportLink: HTMLAnchorElement | null;

/** 화면의 data-* 를 읽는다. */
function readContext(): Context {
  return {
    display: safeJsonParse(root.getAttribute('data-display'), {}),
    icons: safeJsonParse(root.getAttribute('data-type-icons'), {}),
    counts: safeJsonParse(root.getAttribute('data-type-counts'), {}),
    itemBase: root.getAttribute('data-item-base') || '/brain/items/',
    itemApi: root.getAttribute('data-item-api') || '/api/brain/items/',
    pageUrl: root.getAttribute('data-page-url') || '/brain',
    searchUrl: root.getAttribute('data-search-url'), tableUrl: root.getAttribute('data-table-url'),
    exportUrl: root.getAttribute('data-export-url'), usage: root.hasAttribute('data-usage')
  };
}

function findNodes(): void {
  const one = <T extends Element = HTMLElement>(selector: string): T => root.querySelector<T>(selector)!;
  input = one<HTMLInputElement>('[data-ds-search-input]');
  filters = one('[data-ds-search-filters]');
  status = one('[data-ds-search-status]');
  body = one('[data-ds-search-body]');
  pager = one('[data-ds-search-pager]');
  pageText = one('[data-ds-page-text]');
  prev = one<HTMLButtonElement>('[data-ds-page-prev]');
  next = one<HTMLButtonElement>('[data-ds-page-next]');
  tree = document.querySelector<HTMLElement>('[data-ds-search-tree]');
  exportLink = one<HTMLAnchorElement>('[data-ds-export]');
}

function places(): HTMLElement[] {
  return [root, tree].filter(Boolean) as HTMLElement[];
}

function syncUrl(): void {
  const value = state.mode === 'table' ? state.type : state.query;
  window.history.replaceState(null, '', ctx.pageUrl + pageQuery(state.mode, value));
}

/** 고른 유형 · '모든 유형' 표시와 펼친 묶음, 거르기 · 쪽 보이기를 지금 화면에 맞춘다. */
function markNav(): void {
  places().forEach(function (place) {
    place.querySelectorAll<HTMLElement>('[data-ds-type], [data-ds-search-all]').forEach(function (node) {
      const on = node.hasAttribute('data-ds-search-all') ? state.mode === 'search' || !state.type
        : state.mode === 'table' && node.getAttribute('data-ds-type') === state.type;
      if (node.classList.contains('f-btn')) return;  // 묶음 줄의 '표에서 모두 보기' 단추
      node.classList.toggle('is-selected', on);
      if (on) node.setAttribute('aria-current', 'page');
      else node.removeAttribute('aria-current');
      if (on && node.closest('details')) node.closest('details')!.open = true;
      if (on && node.hasAttribute('data-ds-chip-more')) node.hidden = false;  // '그 밖' 칩도 고르면 보인다
    });
  });
  filters.hidden = state.mode !== 'table';
  pager.hidden = state.mode !== 'table';
  if (exportLink) exportLink.hidden = state.mode !== 'table';
}

function setFilter(name: string, value: string): void {
  const select = filters.querySelector<HTMLSelectElement>('[data-ds-filter="' + name + '"]');
  if (select) select.value = value;
}

function readFilters(): Record<string, string | number> {
  const out: Record<string, string | number> = { page: state.page };
  filters.querySelectorAll<HTMLSelectElement>('[data-ds-filter]').forEach(function (select) {
    out[select.getAttribute('data-ds-filter')!] = select.value;
  });
  return out;
}

/** 유형 고르기 칸의 이름 옆에 수(볼 수 있는 것만 — 표 답의 type_counts). */
function updateTypeCounts(counts: Record<string, number>): void {
  const select = filters.querySelector<HTMLSelectElement>('[data-ds-filter="type"]');
  if (!select) return;
  Array.prototype.forEach.call(select.options, function (option) {
    if (!option.value) return;  // '모든 유형'에는 수를 붙이지 않는다(판 ⑦)
    option.textContent = (option.getAttribute('data-label') || option.textContent) + ' (' + num(counts[option.value]) + ')';
  });
}

function listKeys(): void {
  const keys = Array.prototype.map.call(body.querySelectorAll('[data-ds-row-key]'), function (tr) {
    return tr.getAttribute('data-ds-row-key')!;
  }) as string[];
  preview.setRows(keys, state.items);
}

function addRow(item: Row): void {
  state.items[item.key] = item;
  body.appendChild(itemRow(ctx, item));
}

/** index 째 줄을 고른 줄로(표시만 — 미리 보기는 부른 쪽이). */
function highlight(index: number): void {
  body.querySelectorAll('[data-ds-row-key]').forEach(function (tr, i) {
    tr.classList.toggle('is-selected', i === index);
    tr.setAttribute('aria-selected', i === index ? 'true' : 'false');
    if (i === index && tr.scrollIntoView) tr.scrollIntoView({ block: 'nearest' });
  });
}

function pick(tr: Element): void {
  const all = Array.prototype.slice.call(body.querySelectorAll('[data-ds-row-key]'));
  const index = all.indexOf(tr);
  if (index < 0) return;
  highlight(index);
  preview.show(index);
}

async function runSearch(text: string | null): Promise<void> {
  state.query = String(text || '').trim();
  if (!state.query) { openTable(''); return; }  // 찾을 말이 없으면 모든 유형 표(D232)
  syncUrl();
  clear(body);
  state.items = {};
  const mine = ++state.seq;
  setStatus(status, '검색 중…');
  const res = await getJson<SearchAnswer>(ctx.searchUrl + '?q=' + encodeURIComponent(state.query));
  if (mine !== state.seq) return;  // 더 늦은 찾기 · 표가 이미 나갔다
  if (!res.ok) {
    setStatus(status, res.error, 'error');
    listKeys();
    return;
  }
  const groups = res.data.groups || [];
  setStatus(status, groups.length ? num(res.data.total) + '개를 찾았습니다.' : '검색 결과가 없습니다. 다른 말로 검색해 보세요.');
  groups.forEach(function (group) {
    body.appendChild(groupRow(ctx, group));
    (group.items || []).forEach(addRow);
  });
  listKeys();
}

async function loadTable(): Promise<void> {
  const wanted = readFilters();
  const mine = ++state.seq;
  setStatus(status, '불러오는 중…');
  const res = await getJson<TableAnswer>(ctx.tableUrl + '?' + tableParams(wanted));
  if (mine !== state.seq) return;
  if (!res.ok) {
    setStatus(status, res.error, 'error');
    return;
  }
  const data = res.data;
  state.page = data.page;
  updateTypeCounts(data.type_counts || {});
  clear(body);
  state.items = {};
  data.rows.forEach(addRow);
  if (exportLink) {
    delete wanted.page;
    exportLink.href = ctx.exportUrl + '?' + tableParams(wanted);
  }
  if (!data.rows.length) body.appendChild(noteRow('조건에 맞는 지식이 없습니다.'));
  const info = pagerInfo(data.page, data.pages, data.total, data.per_page);
  pageText.textContent = pagerText(data.page, data.per_page, data.total, label(ctx.display, 'sorts', wanted.sort as string));
  prev.disabled = !info.hasPrev;
  next.disabled = !info.hasNext;
  setStatus(status, '');
  listKeys();
}

function openTable(type: string | null): void {
  state.mode = 'table';
  state.type = (ctx.display.type_order || []).indexOf(type as string) >= 0 ? type as string : '';  // 없으면 모든 유형
  state.page = 1;
  setFilter('type', state.type);
  markNav();
  syncUrl();
  loadTable();
}

function openSearch(text: string): void {
  state.mode = 'search';
  markNav();
  runSearch(text);
}

/** 유형 나무 · 유형 칩 · '모든 유형' · '다른 유형' 누름. */
function onPlaceClick(event: Event): void {
  const target = event.target as Element;
  const typeLink = target.closest('[data-ds-type]');
  const all = target.closest('[data-ds-search-all]');
  const toggle = target.closest('[data-ds-chip-toggle]');
  if (typeLink) {
    event.preventDefault();
    openTable(typeLink.getAttribute('data-ds-type'));
  } else if (all) {
    event.preventDefault();
    input.value = '';
    openTable('');
  } else if (toggle) {
    const open = toggle.getAttribute('aria-expanded') !== 'true';
    toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    root.querySelectorAll<HTMLElement>('[data-ds-chip-more]').forEach(function (chip) { chip.hidden = !open; });
  }
}

/** 찾기 칸 · 유형 고르는 자리의 듣개. */
function bindNav(): void {
  root.querySelector('[data-ds-search-form]')!.addEventListener('submit', function (event) {
    event.preventDefault();
    openSearch(input.value);
  });

  places().forEach(function (place) {
    place.addEventListener('click', onPlaceClick);
  });
}

/** 거르기와 쪽 넘김. */
function bindFilters(): void {
  filters.addEventListener('change', function (event) {
    const select = (event.target as Element).closest<HTMLSelectElement>('[data-ds-filter]');
    if (!select) return;
    state.page = 1;
    if (select.getAttribute('data-ds-filter') === 'type') {
      state.type = select.value;
      markNav();
      syncUrl();
    }
    loadTable();
  });
  prev.addEventListener('click', function () { state.page = Math.max(1, state.page - 1); loadTable(); });
  next.addEventListener('click', function () { state.page += 1; loadTable(); });
}

/** 표 줄 누름 · Enter · 빈칸. */
function bindRows(): void {
  body.addEventListener('click', function (event) {
    const target = event.target as Element;
    if (target.closest('a')) return;  // 이름 · '목록에서 모두 보기' 링크는 링크대로
    const tr = target.closest('[data-ds-row-key]');
    if (tr) pick(tr);
  });
  body.addEventListener('keydown', function (event) {
    const tr = (event.target as Element).closest('[data-ds-row-key]');
    if (tr && event.target === tr && (event.key === 'Enter' || event.key === ' ')) {
      event.preventDefault();
      pick(tr);
    }
  });
}

/** 화면을 켠다. */
export function startSearch(page: HTMLElement, aside: Preview): void {
  root = page;
  preview = aside;
  ctx = readContext();
  findNodes();
  state = { mode: root.getAttribute('data-ds-search-mode') === 'table' ? 'table' : 'search',
            query: root.getAttribute('data-start-query') || '', type: '', page: 1, seq: 0, items: {} };
  bindNav();
  bindFilters();
  bindRows();
  preview.init(ctx, highlight);
  if (state.mode === 'table') openTable(root.getAttribute('data-start-type') || '');
  else openSearch(state.query);
}

const aside = document.querySelector<HTMLElement>('[data-ds-search-aside]');
const side = aside ? startPreview(aside) : null;
const page = document.querySelector<HTMLElement>('[data-ds-search-page]');
if (page && side) startSearch(page, side);
