/* 생산 파트 도면 '크게 보기' — 그날 도면을 옆으로 넘겨 모두 보기(사장님 2026-12-23 "좌우로 넘김 or 스와이핑 해서 그 날 전체 도면을 다 볼 수 있게").
 *   차례 = 판에 놓인 카드 순서 그대로. 파트 직원이 담아 '내 공정' 탭으로 간 장(판에는 없고 숨은 묶음 [data-pp-awaybox] 에 있다)도 제자리에 끼운다
 *   — 그 장의 자리 = data-pp-at(서버 part_board.build_pane_board · 방금 담은 장은 flow.js leave 가 여기 leaveTo 로 옮긴다).
 *   손짓: 1배에서 손가락 하나를 옆으로 90px 넘게 밀면 다음 · 앞 장, 모자라면 제자리로. 끝 장에서는 1/4 만 끌린다. 키운 동안 · 펜으로 쓰는 동안은
 *   밀어도 넘기지 않는다(확대 · 이동은 parts-zoom.js, 쓰기는 pen.js 몫). ◀ ▶ 단추 · 화살표 키도 같은 길(step).
 *   고객이 바뀌면 그 이름을 1초쯤 띄운다(답 "띄우기"). 새 그림이 뜰 때까지 앞 도면은 감춘다 — 새 이름 아래 앞 고객 도면이 보이면 안 된다.
 *   지금 그림이 다 뜨면 가던 쪽 세 장 · 뒤 한 장을 가까운 장부터 하나씩 미리 받아 둔다(near) — 넘길 때 빈 화면이 안 보이게(사장님 2026-12-23).
 *   그래도 아직이면 카드의 작은 그림을 먼저 보여 준다(soon, 2027-01-02 사장님 "버튼이 눌러도 안 먹히는 때가 있네" — 빈 화면이 안 눌린 것처럼 보였다).
 *   잇달아 누르면 누른 만큼 넘어간다(2027-01-01) — 미끄러지는 0.15초를 기다리지 않고 바로 그 장을 연다.
 * 셸 조각 교체로 다시 실행된다 — 화면마다 한 번(__FOMS_PROD_PARTS_BOUND.swipe), 문서 리스너는 한 번(.swipeDoc). */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  var board = window.FomsPartsBoard;
  if (!root || !board || board.root !== root) { return; }
  var bound = window.__FOMS_PROD_PARTS_BOUND = window.__FOMS_PROD_PARTS_BOUND || {};
  if (bound.swipe === root) { return; }
  bound.swipe = root;

  var TURN_PX = 90, SLIDE_MS = 150, QUICK_MS = 300, EASE = 'transform .15s ease-out';
  var viewer = root.querySelector('[data-pp-viewer]');
  var stage = viewer && viewer.querySelector('[data-pp-v-zoom]');
  var img = stage && stage.querySelector('[data-pp-v-img]');
  function toArr(list) { return Array.prototype.slice.call(list || []); }
  function attr(el, name) { return (el && el.getAttribute(name)) || ''; }
  function uiZoom() { var z = typeof window.fomsUiZoom === 'function' ? Number(window.fomsUiZoom()) : 1; return z > 0 ? z : 1; }

  // ── 넘길 장 차례 ──
  function listOf(pane) {
    var list = board.cardsOf(pane).filter(function (c) { return !c.classList.contains('fpf-off'); }); // '내 공정' 날짜 띠로 거른 장은 뺀다
    toArr(pane.querySelectorAll('[data-pp-away]')).sort(function (a, b) { return Number(attr(a, 'data-pp-at')) - Number(attr(b, 'data-pp-at')); })
      .forEach(function (c) { list.splice(Math.min(Number(attr(c, 'data-pp-at')) || 0, list.length), 0, c); });
    return list;
  }
  // 머리 줄 "도면 1 · 2" = 지금 고객 장만, 장 번호 순. 같은 장이 두 번 선 화면(여러 파트)은 한 번(지금 보는 카드가 먼저)
  function sheetsOf(list, index) {
    var now = list[index], seen = {};
    seen[attr(now, 'data-key')] = true;
    return list.map(function (card, i) { return { card: card, i: i }; }).filter(function (s) {
      if (s.i === index) { return true; }
      var key = attr(s.card, 'data-key');
      if (attr(s.card, 'data-order-id') !== attr(now, 'data-order-id') || seen[key]) { return false; }
      seen[key] = true;
      return true;
    }).sort(function (a, b) { return Number(attr(a.card, 'data-no')) - Number(attr(b.card, 'data-no')); });
  }
  // 담은 장을 판에서 숨은 묶음으로(flow.js leave) — 묶음이 없는 판이면 거짓
  function leaveTo(card, pane) {
    var box = pane && pane.querySelector('[data-pp-awaybox]');
    if (!box) { return false; }
    card.setAttribute('data-pp-at', String(Math.max(0, listOf(pane).indexOf(card))));
    card.setAttribute('data-pp-away', '');
    card.removeAttribute('data-pp-card');
    box.appendChild(card);
    return true;
  }

  // ── 이름표 · 앞 도면 감추기 ──
  function text(card, sel) { var el = card.querySelector(sel); return el ? el.textContent.trim() : ''; }
  function moved(was, card) {
    if (!viewer || !card || was === card) { return; }
    if (!img.hidden && !(img.complete && img.naturalWidth)) { img.classList.add('is-wait'); dropFar(); }
    if (!was || attr(was, 'data-order-id') === attr(card, 'data-order-id')) { return; }
    var tag = viewer.querySelector('[data-pp-v-flash]');
    if (!tag) { return; }
    tag.textContent = text(card, '.fph-dr__nm b') + ' ' + text(card, '.fph-dr__nm small');
    tag.classList.remove('is-on');
    void tag.offsetWidth; // 연달아 넘겨도 처음부터 다시 뜨게
    tag.classList.add('is-on');
  }

  // ── 큰 그림이 뜰 때까지 그 장의 작은 그림 ── 여는 순간 · 넘기는 순간 viewer 의 render 가 부른다. 펜 기록 그림은 작은 그림에 글씨가 없어 비워 둔다
  var drawn = '';
  function soonOff() { if (stage) { stage.style.backgroundImage = ''; } }
  function soon(card) {
    var src = attr(img, 'src'), thumb = card.querySelector('img.pp-thumb');
    if (src === drawn) { return; } // 같은 장을 다시 그렸다
    drawn = src;
    soonOff();
    if (thumb && !img.hidden && src === attr(card, 'data-big-url') && !(img.complete && img.naturalWidth)) { stage.style.backgroundImage = 'url(' + JSON.stringify(thumb.src) + ')'; }
  }

  // ── 앞뒤 그림 미리 받기 ── 받은 그림을 kept 가 쥐고 있어야 같은 주소가 곧바로 뜬다. 네 장만 쥔다(태블릿 메모리)
  var kept = [], dir = 1, AHEAD = 8;
  function near() {
    if (!viewer || viewer.hidden || !board.srcOf) { return; }
    var at = board.at(), old = kept, now = img.getAttribute('src');
    at.list.slice(Math.max(0, at.index - AHEAD), at.index + AHEAD + 1).forEach(function (c) { var t = c.querySelector('img.pp-thumb'); if (t) { t.loading = 'eager'; } }); // 아래로 안 내려 본 카드의 작은 그림도 미리
    kept = [1, 2, 3, -1].map(function (n) { return at.list[at.index + n * dir]; }).filter(Boolean).map(board.srcOf).filter(Boolean).map(function (src) {
      return old.filter(function (k) { return k.src === src && !k.bad; })[0] || { src: src, done: src === now };
    });
    old.forEach(function (k) { if (kept.indexOf(k) < 0) { drop(k, now); } });
    next();
  }
  // 한 장을 다 받으면 그다음 장 — 지금 보는 그림이 아직이면 멈춘다(그 그림이 뜨면 near 가 다시 부른다)
  function next() {
    var one = kept.filter(function (k) { return !k.done; })[0];
    if (!one || one.pic || viewer.hidden || !img.complete) { return; }
    var pic = one.pic = new Image();
    pic.onload = function () { one.done = true; next(); };
    pic.onerror = function () { one.done = one.bad = true; next(); }; // 못 받은 그림은 다음에 다시
    pic.src = one.src;
    if (pic.decode) { pic.decode().then(null, function () { /* 못 받으면 넘길 때 받는다 */ }); }
  }
  function drop(k, now) {
    if (!k.pic || k.done || k.src === now) { return; }
    k.pic.onload = k.pic.onerror = null;
    k.pic.src = '';
  }
  // 잇달아 넘겨 건너뛴 장을 받고 있었으면 그만둔다 — 지금 볼 그림이 먼저다
  function dropFar() {
    var now = img.getAttribute('src');
    kept = kept.filter(function (k) { drop(k, now); return k.done; });
  }

  // ── 넘기기 ──
  var drag = null, turning = null, swallow = false, calm = 0, pressedAt = 0;
  function big() { var z = window.FomsPartsZoom; return !!z && z.state().scale > 1; }
  function idle() { var p = window.FomsPen; return !!img && !viewer.hidden && !turning && !(p && p.editing && p.editing(viewer)); }
  function free() { return idle() && !big(); }
  // 다 미끄러지면 전환을 비운다 — 남아 있으면 확대 · 이동이 손가락보다 0.15초 늦게 따라온다(W8)
  function slide(px, anim) {
    window.clearTimeout(calm);
    img.style.transition = anim ? EASE : 'none';
    img.style.transform = px ? 'translateX(' + (px / uiZoom()) + 'px)' : '';
    if (anim && !px) { calm = window.setTimeout(function () { img.style.transition = ''; }, SLIDE_MS); }
  }
  function rest() { window.clearTimeout(calm); img.style.transition = ''; img.style.transform = ''; }
  // 넘어가던 장을 연다. 넘기는 사이 닫거나 · 다른 장을 고르거나 · 쓰기 시작했으면 제자리로
  function land(anim) {
    var t = turning, at = board.at(), to = at.index + t.d;
    window.clearTimeout(t.timer);
    turning = null;
    if (big()) { img.style.transition = ''; return; }
    rest();
    if (!idle() || board.current() !== t.card || to < 0 || to >= at.list.length) { return; }
    board.go(to);
    if (!anim) { return; }
    slide(t.d * t.wide, false);
    void img.offsetWidth;
    slide(0, true);
  }
  function step(d) {
    var at = board.at(), from = at.index, quick = Date.now() - pressedAt < QUICK_MS;
    if (turning) { // 미끄러지는 사이 또 누름 — 버리지 않고 그만큼 더 간다
      window.clearTimeout(turning.timer);
      if (board.current() === turning.card) { from += turning.d; }
      turning = null; quick = true;
      rest();
    }
    if (!idle()) { return; }
    pressedAt = Date.now();
    var to = Math.max(0, Math.min(from + d, at.list.length - 1));
    if (to === at.index) { if (!big()) { slide(0, true); } return; }
    dir = d;
    if (big()) { board.go(to); return; } // 키운 채 ◀ ▶ = 미끄러짐 없이 바로 다음 장, 1배로(손으로 미는 것만 막는다)
    if (quick) { rest(); board.go(to); return; }
    var wide = stage.getBoundingClientRect().width;
    slide(-d * wide, true);
    turning = { card: at.list[at.index], d: d, wide: wide, timer: window.setTimeout(function () { land(true); }, SLIDE_MS) };
  }

  if (img) {
    img.addEventListener('load', function () { img.classList.remove('is-wait'); soonOff(); near(); });
    img.addEventListener('error', function () { img.classList.remove('is-wait'); soonOff(); drawn = ''; });
    stage.addEventListener('dragstart', function (e) { e.preventDefault(); });
    stage.addEventListener('pointerdown', function (e) {
      swallow = false;
      if (!e.isPrimary) { if (drag) { drag = null; rest(); } return; } // 두 번째 손가락 = 확대
      if (turning) { land(false); }
      if (!free() || e.button > 0) { return; }
      drag = { id: e.pointerId, x: e.clientX, y: e.clientY, dx: 0 };
      if (stage.setPointerCapture) { try { stage.setPointerCapture(e.pointerId); } catch (err) { /* 이미 뗀 손가락 — 잡지 않아도 된다 */ } }
    });
    stage.addEventListener('pointermove', function (e) {
      if (!drag || e.pointerId !== drag.id) { return; }
      if (!free()) { drag = null; return; }
      var at = board.at();
      drag.dx = e.clientX - drag.x;
      drag.dy = e.clientY - drag.y;
      if (Math.abs(drag.dx) > 10) { swallow = true; }
      var end = drag.dx < 0 ? at.index >= at.list.length - 1 : at.index <= 0;
      slide(end ? drag.dx / 4 : drag.dx, false);
    });
    stage.addEventListener('pointerup', function (e) {
      if (!drag || e.pointerId !== drag.id) { return; }
      var d = drag;
      drag = null;
      if (!free()) { return; }
      if (Math.abs(d.dx) > TURN_PX && Math.abs(d.dx) > Math.abs(d.dy || 0)) { step(d.dx < 0 ? 1 : -1); } else if (d.dx) { slide(0, true); }
    });
    stage.addEventListener('pointercancel', function () { if (drag) { drag = null; if (free()) { slide(0, true); } } });
    stage.addEventListener('click', function (e) { // 옆으로 민 뒤 따라오는 누름 — 그림이 아닌 파일 장을 새 창으로 열지 않게
      if (swallow) { swallow = false; e.preventDefault(); e.stopPropagation(); }
    }, true);
  }

  window.FomsPartsSwipe = { list: listOf, sheets: sheetsOf, leaveTo: leaveTo, moved: moved, soon: soon, step: step,
    onKey: function (e) {
      var modal = root.querySelector('[data-pp-modal]'), ask = root.querySelector('[role="dialog"]:not([hidden]):not([data-pp-viewer])');
      var typing = e.target && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName || '');
      if (!viewer || viewer.hidden || (modal && !modal.hidden) || (ask && ask.offsetParent) || typing) { return; }
      e.preventDefault();
      step(e.key === 'ArrowRight' ? 1 : -1);
    } };
  if (!bound.swipeDoc) {
    bound.swipeDoc = true;
    document.addEventListener('keydown', function (e) {
      var s = window.FomsPartsSwipe;
      if (s && (e.key === 'ArrowLeft' || e.key === 'ArrowRight') && !e.altKey && !e.ctrlKey && !e.metaKey) { s.onKey(e); }
    });
  }
})();
