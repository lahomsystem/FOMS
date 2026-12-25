/** 급한 전화에 붙일 주문을 찾는다. */
import { offer } from '../../shell/hub';

const MODAL_ID = 'fomsUrgentCallModal';
const SEARCH_MIN = 2;
const SEARCH_DEBOUNCE_MS = 200;
const SEARCH_LIMIT = 8;
let current = null; // { id, label } | null
let searchSeq = 0;
let searchTimer = null;

function q(sel) { const r = document.getElementById(MODAL_ID); return r ? r.querySelector(sel) : null; }

function toggle(el, on) { if (el) el.classList.toggle('d-none', !on); }

function orderLabel(id, name) {
  const n = String(name || '').replace(/^#\d+\s*·\s*/, '').trim();
  return '#' + id + (n ? ' ' + n : '');
}

function render() {
  const picked = q('[data-foms-urgent-order-picked]');
  const add = q('[data-foms-urgent-order-add]');
  const search = q('[data-foms-urgent-order-search]');
  const label = q('[data-foms-urgent-order-label]');
  if (current) {
    if (label) label.textContent = current.label || ('#' + current.id);
    toggle(picked, true); toggle(add, false); toggle(search, false);
  } else {
    toggle(picked, false); toggle(add, true); toggle(search, false);
  }
}

function collectHits(data) {
  const groups = (data && data.data) || {};
  const all = [].concat(groups.customer || [], groups.order || [], groups.drawing || []);
  const seen = {};
  const out = [];
  all.forEach(function (h) {
    if (!h || h.order_id == null || seen[h.order_id]) return;
    seen[h.order_id] = true;
    out.push(h);
  });
  return out.slice(0, SEARCH_LIMIT);
}

function searchUrl(query) {
  return '/api/foms/search?group=all&q=' + encodeURIComponent(String(query));
}

/** 미리 고른 주문의 고객명을 모르면 통합 검색으로 번호를 찾아 채운다(못 찾으면 #번호 그대로). */
function resolveLabel(id) {
  fetch(searchUrl(id), { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
    .then(function (res) { return res.json(); })
    .then(function (data) {
      const hits = collectHits(data);
      for (let i = 0; i < hits.length; i += 1) {
        if (String(hits[i].order_id) === String(id) && current && String(current.id) === String(id)) {
          current.label = orderLabel(id, hits[i].title);
          render();
          return;
        }
      }
    })
    .catch(function () { /* #번호 그대로 둔다 */ });
}

function renderResults(hits, query) {
  const box = q('[data-foms-urgent-order-results]');
  if (!box) return;
  box.textContent = '';
  if (!hits.length) {
    const empty = document.createElement('div');
    empty.className = 'list-group-item small text-muted';
    empty.textContent = '"' + query + '" 에 맞는 주문이 없어요.';
    box.appendChild(empty);
    return;
  }
  hits.forEach(function (h) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'list-group-item list-group-item-action foms-urgent-order__hit';
    b.setAttribute('data-foms-urgent-order-hit', String(Number(h.order_id)));
    b.setAttribute('data-order-label', orderLabel(h.order_id, h.title));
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
    box.appendChild(b);
  });
}

function showSearchError() {
  const box = q('[data-foms-urgent-order-results]');
  if (!box) return;
  box.textContent = '';
  const err = document.createElement('div');
  err.className = 'list-group-item small text-danger';
  err.textContent = '주문을 찾지 못했어요. 잠시 뒤 다시 적어 주세요.';
  box.appendChild(err);
}

function runSearch(query) {
  const seq = ++searchSeq;
  fetch(searchUrl(query), { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
    .then(function (res) {
      if (!res.ok) throw new Error('HTTP ' + res.status);
      return res.json();
    })
    .then(function (data) {
      if (seq !== searchSeq) return; // 늦게 온 옛 결과는 버린다
      if (!data || data.success === false) throw new Error('search error');
      renderResults(collectHits(data), query);
    })
    .catch(function () {
      if (seq === searchSeq) showSearchError();
    });
}

/** @param {{id: (string|number), label: (string|undefined)}|null} order */
function set(order) {
  const id = order && order.id != null ? String(order.id) : '';
  current = /^\d+$/.test(id) ? { id: id, label: order.label ? String(order.label) : '' } : null;
  if (current && !current.label) {
    current.label = '#' + current.id;
    render();
    resolveLabel(current.id);
    return;
  }
  render();
}

function get() { return current ? { id: current.id, label: current.label } : null; }

function clear() { current = null; render(); }

function openSearch() {
  toggle(q('[data-foms-urgent-order-add]'), false);
  toggle(q('[data-foms-urgent-order-search]'), true);
  const input = q('[data-foms-urgent-order-q]');
  if (input) { input.value = ''; if (typeof input.focus === 'function') input.focus(); }
  const box = q('[data-foms-urgent-order-results]');
  if (box) box.textContent = '';
}

function onInput(input) {
  const query = String(input.value || '').trim();
  if (searchTimer) clearTimeout(searchTimer);
  if (query.length < SEARCH_MIN) {
    searchSeq += 1;
    const box = q('[data-foms-urgent-order-results]');
    if (box) box.textContent = '';
    return;
  }
  searchTimer = setTimeout(function () { runSearch(query); }, SEARCH_DEBOUNCE_MS);
}

function pick(hit) {
  current = { id: hit.getAttribute('data-foms-urgent-order-hit'), label: hit.getAttribute('data-order-label') || '' };
  render();
}

export function startUrgentCall(): void {
  if (window.fomsUrgentOrder) return;

  offer('fomsUrgentOrder', {
    /** @param {{id: (string|number), label: (string|undefined)}|null} order */
    set: set,
    get: get,
    clear: clear,
    openSearch: openSearch,
    onInput: onInput,
    pick: pick
  }, { forOldScripts: true });
}
