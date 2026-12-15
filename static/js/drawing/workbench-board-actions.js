/**
 * 도면 작업실 PC 첫 화면 새 판(B4) — 누르기(시안 drawing-workbench-mockup.html L826-848).
 * 날짜 칸 · 단계 켜고 끄기 · 기준 바꾸기 · 내 할 일만 · 카드 고르기 · 할 일 단추.
 * 도면 담당자 지정 = 기존 담당 지정 창(window.openSingleAssignModal) — 저장하면 그 창이 화면을 다시 읽어 판을 새로 받는다.
 * 그 밖의 단추(생산으로 넘기기 포함)는 상세 화면(작업실)으로 간다. 찾기 칸 Enter = 완료 주문까지 찾는 옛 검색.
 */
(function () {
  'use strict';
  if (window.FomsB4Actions) return;
  var D = window.FomsB4Data;
  var R = window.FomsB4Render;
  if (!D || !R) return;

  var ROOT_SEL = '.b4-root[data-board-rows]';

  function say(root, text) {
    var el = root.querySelector('[data-b4-dmsg]') || root.querySelector('[data-b4-toast]');
    if (el) el.textContent = text;
  }

  function findRow(ctx, id) {
    var hit = null;
    ctx.all.forEach(function (r) { if (r.id === id) hit = r; });
    return hit;
  }

  function onClick(root, ctx, e) {
    var t = e.target.closest('button, a');
    if (!t || !root.contains(t)) return;
    var S = ctx.S;
    var ds = t.dataset;
    if (t.hasAttribute('data-b4-mine')) { S.mine = !S.mine; R.render(root, ctx); return; }
    if (ds.st2) { S.hide[ds.st2] = !S.hide[ds.st2]; R.render(root, ctx); return; }
    if (ds.k) { S.key = ds.k; R.render(root, ctx); return; }
    if (ds.day) { S.day = ds.day; R.render(root, ctx); return; }
    if (t.hasAttribute('data-b3mine')) { S.b3mine = !S.b3mine; R.render(root, ctx); return; }
    if (ds.o4) {
      S.sel = Number(ds.o4);
      R.render(root, ctx);
      var card = root.querySelector('[data-o4="' + Number(ds.o4) + '"]');
      if (card) card.focus();
      return;
    }
    if (ds.assign) {
      var id = Number(ds.assign);
      if (typeof window.openSingleAssignModal === 'function') {
        say(root, D.MSG.ASSIGN);
        window.openSingleAssignModal(id);
      } else {
        var row = findRow(ctx, id);
        if (row) window.location.href = R.safeUrl(row.url);
      }
      return;
    }
    if (ds.a) {
      var r = findRow(ctx, Number(ds.a));
      if (r && ctx.meta.role !== 'SALES') say(root, D.MSG[r.st] || '');
      // 링크 기본 동작(상세 화면 열기)은 그대로 둔다.
    }
  }

  function onKey(root, ctx, e) {
    var input = e.target;
    if (!input || !input.hasAttribute || !input.hasAttribute('data-b4-q')) return;
    if (e.key !== 'Enter' || e.isComposing) return;
    e.preventDefault();
    var q = input.value.trim();
    if (!q) return;
    // 옛 검색 — 완료 주문까지 찾는 지금 목록 화면의 검색(?q=)으로 간다.
    var base = R.safeUrl(ctx.meta.list_url);
    if (base === '#') return;
    window.location.href = base + (base.indexOf('?') === -1 ? '?' : '&') + 'q=' + encodeURIComponent(q);
  }

  function onInput(root, ctx, e) {
    var input = e.target;
    if (!input || !input.hasAttribute || !input.hasAttribute('data-b4-q')) return;
    ctx.S.q = input.value;
    R.render(root, ctx);
  }

  // 판 높이 — 위 머리 줄 · 날짜 줄 · 아래 알림 줄 높이를 재서 판이 창 바닥에 딱 닿게 한다(CSS --b4-main-top).
  function fit(root) {
    var main = root.querySelector('.b4-main');
    if (!main) return;
    var box = main.getBoundingClientRect();
    // 판 아래 알림 줄(b4-toast) 높이까지 빼야 판 전체가 한 화면에 들어온다.
    var below = root.getBoundingClientRect().bottom - box.bottom;
    root.style.setProperty('--b4-main-top', Math.round(box.top + (window.scrollY || 0) + below) + 'px');
  }

  function fitAll() {
    document.querySelectorAll(ROOT_SEL).forEach(fit);
  }

  function bind(root) {
    if (!root || root.getAttribute('data-b4-bound') === '1') return;
    root.setAttribute('data-b4-bound', '1');
    var meta = D.safeJsonParse(root.getAttribute('data-board-meta'), null) || {};
    var rows = D.safeJsonParse(root.getAttribute('data-board-rows'), []);
    var ctx = { meta: meta, all: D.prepare(rows, meta), S: D.loadState() };
    var input = root.querySelector('[data-b4-q]');
    if (input) input.value = ctx.S.q || '';
    root.addEventListener('click', function (e) { onClick(root, ctx, e); });
    root.addEventListener('keydown', function (e) { onKey(root, ctx, e); });
    root.addEventListener('input', function (e) { onInput(root, ctx, e); });
    try {
      R.render(root, ctx);
      fit(root);
    } catch (err) {
      say(root, '판을 그리지 못했어요. [목록으로 보기]를 눌러 주세요.');
      if (window.console) window.console.error('[drawing-board-b4]', err);
    }
  }

  function init() {
    document.querySelectorAll(ROOT_SEL).forEach(bind);
  }

  window.FomsB4Actions = { init: init };
  window.addEventListener('resize', fitAll);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
  document.addEventListener('foms:erp-shell-fragment-swapped', init);
})();
