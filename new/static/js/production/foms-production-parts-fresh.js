/* 생산 파트 도면 카드 — 내 쓰기 뒤 위 탭 숫자 · 다른 탭 사본을 바로 맞춘다(사장님 2026-11-27 "작업 시작하면 내 공정에 바로바로 반영").
 * 늦던 까닭 둘: (1) 위 탭 '남은 공정 N' · '바뀐 것 N'은 서버가 화면을 그릴 때만 적는다 — 카드 쓰기 응답 · 30초 받아 오기는 카드와
 *   판 칸 숫자(data-pp-count)만 고쳐, 화면을 다시 받을 때까지 옛 숫자였다. (2) 셸이 받아 둔 탭 사본(erp-shell.js 생산 첫 화면 60초 캐시)을
 *   그대로 끼워, 1분 안에 갔던 '남은 공정' 탭을 다시 누르면 쓰기 전 줄이 나왔다.
 * 그래서: 카드가 바뀌면(내 쓰기 · 받아 오기, foms:part-card-updated) 또는 내 쓰기가 성공하면(foms:prod-parts-written — parts.js) 위 탭
 *   주소 · 지금 주소의 셸 사본을 버린다(요청 0 — 다음 누름이 새로 받는다). 주문 칸이 바뀐 내 쓰기(첫 카드 = 제작 시작 · 시작 취소로
 *   그 제작 시작이 되돌려짐(run_cancelled, 11-27 — 제작 대기로) · 공정 칸이 켜지고 꺼짐 · 제작 완료)만 숫자 받기 한 번(GET ?view=counts — 화면 그리기 없이 숫자만, 쓰기 길에는 쿼리를 더하지 않는다).
 * 엣지 판 "같은 색 N장"(사장님 2026-12-02 답 227 — 서버 part_color.color_runs 와 같은 규칙): 서버가 같은 색끼리 붙여 세운 묶음(카드
 *   data-pp-run)마다 엣지를 안 끝낸 장 수를 묶음 첫 안 끝낸 카드 이름표 끝에(두 장 이상일 때만). 카드는 자리를 옮기지 않으니(받아 오기 ·
 *   내 누름은 그 자리 글만 고친다) 카드가 바뀌거나(foms:part-card-updated) 판에서 빠지면(flow.js 가 freshApi.recolor 를 부른다) 다시 센다. 요청 0.
 *   그린 때 상태 자리를 떠난 카드(미정 묶음에 섰다가 작업 중이 된 장 등)는 그 묶음에서 빼고 센다(서버도 다시 그리면 그 장을 옮겨 센다).
 * 셸 조각 교체로 다시 실행된다 — 문서 리스너는 한 번(.freshOnce), 지금 화면 함수(.freshApi)를 부른다. */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  if (!root) { return; }
  var bound = window.__FOMS_PROD_PARTS_BOUND = window.__FOMS_PROD_PARTS_BOUND || {};
  if (bound.fresh === root) { return; }
  bound.fresh = root;

  var COUNTS_URL = '/erp/production/home?view=counts';
  var ORDER_ACTIONS = ['complete', 'factory']; // 제작 완료 · 공장 제작 완료 — 주문 단계가 바뀐다
  function toArr(list) { return [].slice.call(list || []); }
  function tabs() { return toArr(root.querySelectorAll('.foms-prod-home__navtab[href]')); }
  function tabOf(a) {
    try { return new URL(a.href, window.location.origin).searchParams.get('tab') || 'date'; } catch (e) { return ''; }
  }

  // 위 탭 주소 · 지금 주소의 셸 사본을 버린다(셸이 없으면 아무것도 안 함 — 온전한 문서는 누르면 새로 받는다)
  function forget() {
    var shell = window.FOMS_ERP_SHELL;
    if (!shell || typeof shell.invalidateFragmentCache !== 'function') { return; }
    shell.invalidateFragmentCache(window.location.href);
    tabs().forEach(function (a) { shell.invalidateFragmentCache(a.href); });
  }
  function some(v) { return Array.isArray(v) ? v.length > 0 : !!v; }
  // 주문 칸이 바뀐 쓰기인가 — 첫 카드 제작 시작(run_started) · 그 시작 되돌림(run_cancelled) · 공정 칸 켜짐/꺼짐(order_step · order_steps) · 제작 완료
  function orderLevel(action, data) {
    if (ORDER_ACTIONS.indexOf(action) >= 0) { return true; }
    return some(data.run_started) || some(data.run_cancelled) || some(data.order_step) || some(data.order_steps);
  }
  function setCount(tab, n, hot) {
    tabs().forEach(function (a) {
      var small = tabOf(a) === tab ? a.querySelector('small') : null;
      if (!small || typeof n !== 'number') { return; }
      small.textContent = String(n);
      if (hot) { small.classList.toggle('is-hot', n > 0); } // '바뀐 것'만 숫자가 있으면 빨간 점(home_body.html 과 같은 규칙)
    });
  }
  function recount() {
    try {
      fetch(COUNTS_URL, { method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } })
        .then(function (res) { return res.ok ? res.json() : null; })
        .then(function (body) {
          var c = body && body.success === true && body.data ? body.data.counts : null;
          if (!c || !document.contains(root)) { return; }
          setCount('steps', c.making, false);
          setCount('changes', c.changed, true);
        })
        .catch(function () { /* 못 받으면 숫자는 그대로 — 다음에 화면을 받으면 맞는다 */ });
    } catch (e) { /* fetch 가 없으면 그대로 */ }
  }

  // ── 엣지 판 "같은 색 N장" 다시 세기 — 나란히 선 같은 묶음 번호(data-pp-run) 카드 가운데 안 끝낸 장(완료 · 기본 · 손 체크 밖) ──
  // 서버 묶음은 같은 상태 자리(내 작업 먼저 · 미정 → 작업 중 → 완료 → 막힘, part_board.sort_cards) 안에서만 붙는다. 카드는 자리를 옮기지
  // 않으니, 그린 때 자리를 떠난 카드(미정 → 작업 중 · 막힘 등)는 묶음에서 빼고 센다 — 전에는 그 카드에 글이 남아 '작업 중' 칸에 보였다.
  // 돌아오면(시작 취소 · 막힘 풀림) 다시 센다. 그린 때 자리는 화면을 열 때 한 번 적어 둔다(__ppPlace).
  var FINISHED = /^(done|basic|hand)$/;
  function place(card) {
    var st = card.getAttribute('data-state') || '';
    var rank = FINISHED.test(st) ? 3 : (card.hasAttribute('data-pp-block') || card.hasAttribute('data-pp-pre')) ? 4 : st === 'need' ? 1 : 0;
    return card.getAttribute('data-in-need') + ':' + rank;
  }
  toArr(root.querySelectorAll('[data-pp-run]')).forEach(function (card) { card.__ppPlace = place(card); });
  function recolor() {
    if (!root.querySelector('[data-pp-run]')) { return; } // 엣지 날짜 판이 아니면 할 일 없음(다른 파트 · 탭은 묶음이 없다)
    toArr(root.querySelectorAll('[data-pp-grid]')).forEach(function (grid) {
      var runs = [];
      toArr(grid.querySelectorAll('[data-pp-card]')).forEach(function (card) {
        var id = card.getAttribute('data-pp-run') || '';
        var last = runs[runs.length - 1];
        if (!last || last.id !== id) { last = { id: id, cards: [] }; runs.push(last); }
        last.cards.push(card);
      });
      runs.forEach(function (run) {
        var left = run.cards.filter(function (c) {
          return !FINISHED.test(c.getAttribute('data-state') || '') && (!c.__ppPlace || c.__ppPlace === place(c));
        });
        run.cards.forEach(function (c) {
          var n = c.querySelector('[data-pp-colorn]');
          if (!n) { return; }
          var on = !!run.id && left.length > 1 && c === left[0]; // 한 장뿐인 묶음은 글 없음 · 첫 카드가 끝나거나 빠지면 다음 카드로
          n.hidden = !on;
          n.textContent = on ? '같은 색 ' + left.length + '장' : '';
        });
      });
    });
  }

  bound.freshApi = {
    updated: function () { if (document.contains(root)) { forget(); recolor(); } },
    recolor: function () { if (document.contains(root)) { recolor(); } }, // 카드가 판에서 빠질 때(flow.js leave — 사건을 안 쏜다)
    written: function (detail) {
      if (!document.contains(root)) { return; }
      forget();
      // '남은 공정' 탭이 없는 화면(파트 계정 — D50)은 바뀔 숫자가 없어 받지 않는다('바뀐 것'은 카드 쓰기로 안 바뀐다)
      var steps = tabs().some(function (a) { return tabOf(a) === 'steps'; });
      if (steps && orderLevel(detail.action || '', detail.data || {})) { recount(); }
    },
  };
  if (!bound.freshOnce) {
    bound.freshOnce = true;
    document.addEventListener('foms:part-card-updated', function () { bound.freshApi.updated(); });
    document.addEventListener('foms:prod-parts-written', function (e) { bound.freshApi.written((e && e.detail) || {}); });
  }
})();
