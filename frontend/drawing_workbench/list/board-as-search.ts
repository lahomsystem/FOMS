/** 도면 작업판 목록 — workbench-board-as-search. */

const ROOT_SEL = '.b4-root[data-board-rows]';
const API = '/erp/api/drawing-workbench/as-search';
const DETAIL_PREFIX = '/erp/drawing-workbench/';
const WAIT_MS = 300;
const MIN_CHARS = 2;

function parseRows(root) {
  try {
    const rows = JSON.parse(root.getAttribute('data-board-rows') || '[]');
    return Array.isArray(rows) ? rows : [];
  } catch (err) {
    return [];
  }
}

function boardIds(root) {
  const ids = {};
  parseRows(root).forEach(function (r) {
    if (r && r.id != null) ids[String(r.id)] = true;
  });
  return ids;
}

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text != null) node.textContent = text;
  return node;
}

function safeUrl(url, id) {
  const s = String(url || '');
  return s.indexOf(DETAIL_PREFIX) === 0 ? s : DETAIL_PREFIX + Number(id);
}

function itemNode(it) {
  const a = el('a', 'b4-as-it');
  a.setAttribute('href', safeUrl(it.url, it.id));
  a.appendChild(el('span', 'nm', it.customer || '이름 없음'));
  a.appendChild(el('span', 'no', ' #' + it.id));
  a.appendChild(el('span', 'stg', ' · ' + (it.stage_label || '')));
  if (it.as_open) a.appendChild(el('span', 'open', 'AS 도면 진행 중'));
  return a;
}

function show(panel, nodes) {
  panel.textContent = '';
  nodes.forEach(function (n) { panel.appendChild(n); });
  panel.hidden = !nodes.length;
}

function bind(root) {
  if (!root || root.getAttribute('data-b4-as-bound') === '1') return;
  const input = root.querySelector('[data-b4-q]');
  const panel = root.querySelector('[data-b4-as]');
  if (!input || !panel) return;
  root.setAttribute('data-b4-as-bound', '1');
  let timer = 0;
  let seq = 0;
  let ctrl = null;

  function hide() {
    seq += 1;
    if (ctrl) { ctrl.abort(); ctrl = null; }
    show(panel, []);
  }

  async function search(q) {
    const mine = ++seq;
    if (ctrl) ctrl.abort();
    ctrl = typeof AbortController === 'function' ? new AbortController() : null;
    try {
      const resp = await fetch(API + '?q=' + encodeURIComponent(q), {
        credentials: 'same-origin',
        headers: { Accept: 'application/json' },
        signal: ctrl ? ctrl.signal : undefined
      });
      const data = await resp.json();
      if (mine !== seq) return;
      if (!data || !data.success) throw new Error((data && data.error) || 'as-search failed');
      const onBoard = boardIds(root);
      const items = ((data.data && data.data.items) || []).filter(function (it) { return it && !onBoard[String(it.id)]; });
      if (!items.length) { show(panel, []); return; }
      const nodes = [el('p', 'b4-as-h', '지난 기록에서 찾았어요 · 누르면 주문 화면으로 가요')];
      items.forEach(function (it) { nodes.push(itemNode(it)); });
      show(panel, nodes);
    } catch (err) {
      if (mine !== seq || (err && err.name === 'AbortError')) return;
      show(panel, [el('p', 'b4-as-h', '지난 기록은 지금 찾지 못했어요. 잠시 뒤 다시 입력해 주세요.')]);
      if (window.console) window.console.error('[drawing-board-as-search]', err);
    }
  }

  function schedule() {
    window.clearTimeout(timer);
    const q = (input.value || '').trim();
    if (q.replace(/\s+/g, '').length < MIN_CHARS) { hide(); return; }
    timer = window.setTimeout(function () { search(q); }, WAIT_MS);
  }

  input.addEventListener('input', schedule);
  // 판이 저장해 둔 검색어를 되살린 채 열렸으면 바로 찾는다.
  if ((input.value || '').trim()) schedule();
}

function init() {
  document.querySelectorAll(ROOT_SEL).forEach(bind);
}
