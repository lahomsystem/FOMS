/**
 * 도면 작업실 PC 첫 화면 새 판(B4) — 검색 칸에서 판 밖 주문(지난 기록) 찾기.
 * 보드 검색은 이미 올라온 줄만 거른다. 시공 완료 · 판 날짜 밖 생산 · 시공 주문은 보드에 없어서, 글을 넣으면(입력 멈춤 300ms 뒤, 2자 이상)
 * 읽기 전용 API(GET /erp/api/drawing-workbench/as-search)로 찾아 검색 칸 바로 아래 작은 목록으로 보인다.
 * 줄을 누르면 상세 화면(AS 도면은 거기서 시작)으로 간다. 결과가 없거나 검색 칸이 비면 숨긴다. 보드에 이미 있는 주문은 뺀다.
 */
(function () {
  'use strict';
  if (window.FomsB4AsSearch) return;

  var ROOT_SEL = '.b4-root[data-board-rows]';
  var API = '/erp/api/drawing-workbench/as-search';
  var DETAIL_PREFIX = '/erp/drawing-workbench/';
  var WAIT_MS = 300;
  var MIN_CHARS = 2;

  function parseRows(root) {
    try {
      var rows = JSON.parse(root.getAttribute('data-board-rows') || '[]');
      return Array.isArray(rows) ? rows : [];
    } catch (err) {
      return [];
    }
  }

  function boardIds(root) {
    var ids = {};
    parseRows(root).forEach(function (r) {
      if (r && r.id != null) ids[String(r.id)] = true;
    });
    return ids;
  }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }

  function safeUrl(url, id) {
    var s = String(url || '');
    return s.indexOf(DETAIL_PREFIX) === 0 ? s : DETAIL_PREFIX + Number(id);
  }

  function itemNode(it) {
    var a = el('a', 'b4-as-it');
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
    var input = root.querySelector('[data-b4-q]');
    var panel = root.querySelector('[data-b4-as]');
    if (!input || !panel) return;
    root.setAttribute('data-b4-as-bound', '1');
    var timer = 0;
    var seq = 0;
    var ctrl = null;

    function hide() {
      seq += 1;
      if (ctrl) { ctrl.abort(); ctrl = null; }
      show(panel, []);
    }

    async function search(q) {
      var mine = ++seq;
      if (ctrl) ctrl.abort();
      ctrl = typeof AbortController === 'function' ? new AbortController() : null;
      try {
        var resp = await fetch(API + '?q=' + encodeURIComponent(q), {
          credentials: 'same-origin',
          headers: { Accept: 'application/json' },
          signal: ctrl ? ctrl.signal : undefined
        });
        var data = await resp.json();
        if (mine !== seq) return;
        if (!data || !data.success) throw new Error((data && data.error) || 'as-search failed');
        var onBoard = boardIds(root);
        var items = ((data.data && data.data.items) || []).filter(function (it) { return it && !onBoard[String(it.id)]; });
        if (!items.length) { show(panel, []); return; }
        var nodes = [el('p', 'b4-as-h', '지난 기록에서 찾았어요 · 누르면 주문 화면으로 가요')];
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
      var q = (input.value || '').trim();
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

  window.FomsB4AsSearch = { init: init };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
  document.addEventListener('foms:erp-shell-fragment-swapped', init);
})();
