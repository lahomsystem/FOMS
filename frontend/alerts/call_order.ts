/** 긴급 호출에 붙일 주문. 골라 둔 주문을 보이거나, 이름 · 전화 · 주소 · 주문번호로 찾아 고른다. */
import { find, toggle } from './call_window';

type OrderId = string | number;

export interface CallOrder {
  id: string;
  label: string;
}

/** 통합 검색이 찾은 한 줄. 묶음마다 채우는 칸이 다르다. */
interface Hit {
  order_id?: OrderId | null;
  title?: string | null;
  phone?: string | null;
  address?: string | null;
  stage_label?: string | null;
}

interface SearchAnswer {
  success?: boolean;
  data?: { customer?: Array<Hit | null>; order?: Array<Hit | null>; drawing?: Array<Hit | null> } | null;
}

const SEARCH_MIN = 2;
const SEARCH_DEBOUNCE_MS = 200;
const SEARCH_LIMIT = 8;
let current: CallOrder | null = null;
let searchSeq = 0;
let searchTimer: number | null = null;

/** 검색 결과의 제목은 묶음에 따라 '#번호 · 이름' 으로도 온다. 번호가 두 번 보이지 않게 떼고 붙인다. */
function orderLabel(id: OrderId, name: string | null | undefined): string {
  const n = String(name || '').replace(/^#\d+\s*·\s*/, '').trim();
  return '#' + id + (n ? ' ' + n : '');
}

/** 고른 주문이 있으면 그 주문을, 없으면 '주문 추가' 단추를 보인다. */
function render(): void {
  const picked = find('[data-foms-urgent-order-picked]');
  const add = find('[data-foms-urgent-order-add]');
  const search = find('[data-foms-urgent-order-search]');
  const label = find('[data-foms-urgent-order-label]');
  if (current) {
    if (label) label.textContent = current.label || ('#' + current.id);
    toggle(picked, true); toggle(add, false); toggle(search, false);
  } else {
    toggle(picked, false); toggle(add, true); toggle(search, false);
  }
}

/** 세 묶음을 합친다. 같은 주문은 먼저 나온 것 하나만 남긴다. */
function collectHits(data: SearchAnswer | null): Hit[] {
  const groups = (data && data.data) || {};
  const all = ([] as Array<Hit | null>).concat(groups.customer || [], groups.order || [], groups.drawing || []);
  const seen: Record<OrderId, boolean> = {};
  const out: Hit[] = [];
  all.forEach(function (h) {
    if (!h || h.order_id == null || seen[h.order_id]) return;
    seen[h.order_id] = true;
    out.push(h);
  });
  return out.slice(0, SEARCH_LIMIT);
}

function searchUrl(query: string): string {
  return '/api/foms/search?group=all&q=' + encodeURIComponent(String(query));
}

/** 미리 고른 주문의 고객 이름을 모르면 번호로 찾아 채운다. 못 찾으면 번호만 보인다. */
function resolveLabel(id: string): void {
  fetch(searchUrl(id), { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
    .then(function (res) { return res.json(); })
    .then(function (data: SearchAnswer | null) {
      const hits = collectHits(data);
      for (let i = 0; i < hits.length; i += 1) {
        if (String(hits[i]!.order_id) === String(id) && current && String(current.id) === String(id)) {
          current.label = orderLabel(id, hits[i]!.title);
          render();
          return;
        }
      }
    })
    .catch(function () { /* 번호만 보인 채로 둔다. 이름을 몰라도 호출은 보낼 수 있다. */ });
}

function buildHit(h: Hit): HTMLButtonElement {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'list-group-item list-group-item-action foms-urgent-order__hit';
  b.setAttribute('data-foms-urgent-order-hit', String(Number(h.order_id)));
  b.setAttribute('data-order-label', orderLabel(h.order_id!, h.title));
  const top = document.createElement('div');
  top.className = 'foms-urgent-order__hit-top';
  const name = document.createElement('span');
  name.className = 'foms-urgent-order__hit-name';
  name.textContent = String(h.title || '').replace(/^#\d+\s*·\s*/, '') || ('주문 #' + h.order_id);
  top.appendChild(name);
  if (h.stage_label) {
    const stage = document.createElement('span');
    stage.className = 'badge bg-light text-dark border';
    stage.textContent = String(h.stage_label);
    top.appendChild(stage);
  }
  const sub = document.createElement('div');
  sub.className = 'foms-urgent-order__hit-sub';
  sub.textContent = ['#' + h.order_id, h.phone, h.address].filter(Boolean).join(' · ');
  b.appendChild(top);
  b.appendChild(sub);
  return b;
}

/** 결과 자리를 비우고 안내 한 줄만 보인다. */
function showNote(tone: string, text: string): void {
  const box = find('[data-foms-urgent-order-results]');
  if (!box) return;
  box.textContent = '';
  const note = document.createElement('div');
  note.className = 'list-group-item small ' + tone;
  note.textContent = text;
  box.appendChild(note);
}

function renderResults(hits: Hit[], query: string): void {
  if (!hits.length) {
    showNote('text-muted', '"' + query + '" 에 맞는 주문이 없어요.');
    return;
  }
  const box = find('[data-foms-urgent-order-results]');
  if (!box) return;
  box.textContent = '';
  hits.forEach(function (h) { box.appendChild(buildHit(h)); });
}

function showSearchError(): void {
  showNote('text-danger', '주문을 찾지 못했어요. 잠시 뒤 다시 적어 주세요.');
}

function runSearch(query: string): void {
  const seq = ++searchSeq;
  fetch(searchUrl(query), { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
    .then(function (res) {
      if (!res.ok) throw new Error('HTTP ' + res.status);
      return res.json();
    })
    .then(function (data: SearchAnswer | null) {
      if (seq !== searchSeq) return; // 그사이 글자를 더 적었으면 늦게 온 답은 버린다
      if (!data || data.success === false) throw new Error('search error');
      renderResults(collectHits(data), query);
    })
    .catch(function () {
      if (seq === searchSeq) showSearchError();
    });
}

/** 주문을 미리 골라 둔다. 번호가 숫자가 아니면 고르지 않은 것으로 본다. */
export function setOrder(order: { id?: OrderId | null; label?: string | null } | null): void {
  const id = order && order.id != null ? String(order.id) : '';
  current = /^\d+$/.test(id) ? { id: id, label: order!.label ? String(order!.label) : '' } : null;
  if (current && !current.label) {
    current.label = '#' + current.id;
    render();
    resolveLabel(current.id);
    return;
  }
  render();
}

export function getOrder(): CallOrder | null { return current ? { id: current.id, label: current.label } : null; }

export function clearOrder(): void { current = null; render(); }

export function openSearch(): void {
  toggle(find('[data-foms-urgent-order-add]'), false);
  toggle(find('[data-foms-urgent-order-search]'), true);
  const input = find<HTMLInputElement>('[data-foms-urgent-order-q]');
  if (input) { input.value = ''; input.focus(); }
  const box = find('[data-foms-urgent-order-results]');
  if (box) box.textContent = '';
}

/** 두 글자부터, 잠깐 멈췄을 때 찾는다. 글자를 지우면 가는 중이던 검색도 버린다. */
export function onSearchInput(input: HTMLInputElement): void {
  const query = String(input.value || '').trim();
  if (searchTimer) clearTimeout(searchTimer);
  if (query.length < SEARCH_MIN) {
    searchSeq += 1;
    const box = find('[data-foms-urgent-order-results]');
    if (box) box.textContent = '';
    return;
  }
  searchTimer = setTimeout(function () { runSearch(query); }, SEARCH_DEBOUNCE_MS);
}

export function pickOrder(hit: Element): void {
  current = { id: hit.getAttribute('data-foms-urgent-order-hit')!, label: hit.getAttribute('data-order-label') || '' };
  render();
}
