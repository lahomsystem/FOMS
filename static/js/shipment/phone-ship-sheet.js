/**
 * 폰 출고 새 화면(③ 하루 출고표 · 검색 결과) — 줄을 누르면 아래에서 올라오는 세부 창.
 * 설계서 docs/specs/2026-12-03-mobile-shipment-my-schedule_SPEC.md §4.1 · §5, 목업 docs/design/mockups/mobile-shipment-schedule-bc.html.
 *
 * - 줄([data-ship-ph-row])을 누르면 그 줄의 data-ship-ph-sheet 주소(시트 라우트 face=phone)를 받아 창에 넣는다(목록은 세부를 미리 읽지 않는다).
 * - 닫기 = [닫기] · 어두운 바탕 · Esc. 창이 열린 동안 Tab 은 창 안을 돈다. 닫으면 누른 줄로 돌아간다.
 * - [도면 n장]은 누를 때 도면 미리보기를 받아 넣는다(part=drawings). 넣은 뒤 지금 카드와 같은 큰 그림 보기에 묶는다.
 * - [다른 날] 날짜를 고르면 그 날로 간다(GET 폼 — 셸이 조각만 바꾼다).
 * - [출고 정보 수정] 저장 뒤(shipment_mobile_edit_sheet.html 이 'foms:ship-phone-edit-saved' 를 알린다) 화면을 다시 받는다.
 * - 셸이 조각을 바꾸면 고른 날짜 칩이 보이게 칩 줄을 민다.
 * 문서 위임 싱글턴(G4 — window.__FOMS_SHIP_PHONE_BOUND). jQuery 없음. 싣는 곳 = js_chains/shipment-entry.html.
 */
(function () {
  'use strict';
  if (window.__FOMS_SHIP_PHONE_BOUND) return;
  window.__FOMS_SHIP_PHONE_BOUND = true;

  var ROOT = '[data-ship-ph]';
  var FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])';
  var loadSeq = 0;
  var openRow = null;

  function rootOf(node) { return node && node.closest ? node.closest(ROOT) : null; }
  function liveRoot() { return document.querySelector(ROOT); }
  function drawerOf(root) { return root ? root.querySelector('[data-ship-ph-drawer]') : null; }
  function bodyOf(root) { return root ? root.querySelector('[data-ship-ph-body]') : null; }

  function setMessage(root, text, retry) {
    var body = bodyOf(root);
    if (!body) return;
    body.textContent = '';
    var p = document.createElement('p');
    p.className = 'ship-ph-drw__msg';
    p.setAttribute('role', 'status');
    p.textContent = text;
    body.appendChild(p);
    if (retry) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'ship-ph-btn';
      btn.textContent = '다시 불러오기';
      btn.addEventListener('click', function () { if (openRow) load(root, openRow); });
      p.appendChild(document.createElement('br'));
      p.appendChild(btn);
    }
  }

  function markOpen(root, row) {
    Array.prototype.forEach.call(root.querySelectorAll('[data-ship-ph-row]'), function (r) {
      r.classList.toggle('is-open', r === row);
    });
  }

  function show(root) {
    var drawer = drawerOf(root);
    root.classList.add('is-drawer');
    if (drawer) drawer.setAttribute('aria-hidden', 'false');
    document.documentElement.classList.add('ship-ph-lock');
  }

  function close(root) {
    root = root || liveRoot();
    if (!root || !root.classList.contains('is-drawer')) return;
    var drawer = drawerOf(root);
    root.classList.remove('is-drawer');
    if (drawer) drawer.setAttribute('aria-hidden', 'true');
    document.documentElement.classList.remove('ship-ph-lock');
    loadSeq++;
    markOpen(root, null);
    var back = openRow;
    openRow = null;
    if (back && back.isConnected) back.focus({ preventScroll: true });
  }

  async function load(root, row) {
    var seq = ++loadSeq;
    setMessage(root, '불러오는 중이에요…', false);
    try {
      var res = await fetch(row.getAttribute('data-ship-ph-sheet'), {
        credentials: 'same-origin',
        headers: { 'X-Requested-With': 'XMLHttpRequest', Accept: 'text/html' }
      });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      var html = await res.text();
      if (seq !== loadSeq || openRow !== row) return;
      var body = bodyOf(root);
      body.innerHTML = html;
      var first = body.querySelector('[data-ship-ph-close]');
      if (first) first.focus({ preventScroll: true });
    } catch (err) {
      console.error('[phone-ship-sheet] 세부 불러오기 실패:', err);
      if (seq === loadSeq && openRow === row) setMessage(root, '세부를 못 불러왔어요.', true);
    }
  }

  /**
   * 패킹 창을 닫은 뒤 — 패킹도 주문의 판 번호를 올리므로, 그대로 두면 이어서 고른 시공자 · 상차가 409 로 거절된다. 번호만 베끼지 않고
   * 세부를 새로 받아 끼워, 그사이 남이 고친 것도 보이게 한다. 고르다 만 상차나 열린 이름판이 있으면 손대지 않는다.
   */
  async function freshen(root, row) {
    var body = bodyOf(root), held = body && body.querySelector('[data-version]');
    if (!held) return;
    var seq = loadSeq;
    try {
      var res = await fetch(row.getAttribute('data-ship-ph-sheet'), {
        credentials: 'same-origin',
        headers: { 'X-Requested-With': 'XMLHttpRequest', Accept: 'text/html' }
      });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      var html = await res.text();
      if (seq !== loadSeq || body.querySelector('[data-load-orig]') || document.querySelector('.foms-ship-names')) return;
      var next = new DOMParser().parseFromString(html, 'text/html').querySelector('[data-version]');
      if (!next || !(Number(next.getAttribute('data-version')) > Number(held.getAttribute('data-version')))) return; // 그사이 저장했으면 그대로
      var scroller = body.querySelector('.ship-ph-sheet__scroll'), top = scroller ? scroller.scrollTop : 0;
      body.innerHTML = html;
      if ((scroller = body.querySelector('.ship-ph-sheet__scroll'))) scroller.scrollTop = top;
    } catch (err) {
      console.error('[phone-ship-sheet] 패킹 뒤 세부 다시 받기 실패:', err);
    }
  }

  function open(row) {
    var root = rootOf(row);
    if (!root) return;
    openRow = row;
    markOpen(root, row);
    show(root);
    load(root, row);
  }

  async function loadDrawings(btn) {
    var box = btn.closest('.ship-ph-sheet') && btn.closest('.ship-ph-sheet').querySelector('[data-ship-ph-drawings-box]');
    if (!box) return;
    if (btn.getAttribute('aria-expanded') === 'true') {
      box.hidden = true;
      btn.setAttribute('aria-expanded', 'false');
      return;
    }
    btn.setAttribute('aria-expanded', 'true');
    box.hidden = false;
    if (box.getAttribute('data-loaded') === '1') return;
    box.textContent = '도면을 불러오는 중이에요…';
    try {
      var res = await fetch(btn.getAttribute('data-ship-ph-drawings'), {
        credentials: 'same-origin',
        headers: { 'X-Requested-With': 'XMLHttpRequest', Accept: 'text/html' }
      });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      box.innerHTML = await res.text();
      box.setAttribute('data-loaded', '1');
      if (typeof window.fomsMountErpAttachmentPreviewGalleries === 'function') window.fomsMountErpAttachmentPreviewGalleries(box);
    } catch (err) {
      console.error('[phone-ship-sheet] 도면 불러오기 실패:', err);
      box.textContent = '도면을 못 불러왔어요. 다시 눌러 보세요.';
      btn.setAttribute('aria-expanded', 'false');
    }
  }

  function submitOtherDay(input) {
    var form = input.form;
    if (!form || !input.value) return;
    if (typeof form.requestSubmit === 'function') { form.requestSubmit(); return; }
    var go = document.createElement('button');
    go.type = 'submit';
    go.hidden = true;
    form.appendChild(go);
    go.click();
    form.removeChild(go);
  }

  function trapTab(e, root) {
    var drawer = drawerOf(root);
    var items = drawer ? Array.prototype.filter.call(drawer.querySelectorAll(FOCUSABLE), function (n) {
      return !n.hidden && n.getClientRects().length > 0;
    }) : [];
    if (!items.length) return;
    var first = items[0];
    var last = items[items.length - 1];
    if (!drawer.contains(document.activeElement)) { e.preventDefault(); first.focus(); return; }
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }

  /** 고른 날짜 칩이 보이게 칩 줄을 민다(오늘 · 고른 날이 칩 줄 밖이면). */
  function showSelectedChip() {
    var root = liveRoot();
    var chips = root ? root.querySelector('[data-ship-ph-chips]') : null;
    var on = chips ? chips.querySelector('.is-sel') : null;
    if (chips && on) chips.scrollLeft = Math.max(0, on.offsetLeft - chips.offsetLeft - 48);
  }

  /** 출고 정보 저장 뒤 — 같은 화면을 다시 받아 줄(시간 · 시공자 묶음)을 새 값으로. 셸이 없으면 새로 읽는다. */
  function reloadScreen() {
    var shell = window.FOMS_ERP_SHELL;
    var here = window.location.pathname + window.location.search;
    close();
    var done = function () { if (typeof window.fomsShowToast === 'function') window.fomsShowToast('저장했어요'); };
    if (shell && typeof shell.navigateByShell === 'function') {
      if (typeof shell.invalidateFragmentCache === 'function') shell.invalidateFragmentCache(here);
      Promise.resolve(shell.navigateByShell(here, { bypassCache: true, replaceHistory: true })).then(done, function (err) {
        console.error('[phone-ship-sheet] 화면 다시 받기 실패:', err);
        window.location.reload();
      });
      return;
    }
    window.location.reload();
  }

  document.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || !t.closest || !rootOf(t)) return;
    var row = t.closest('[data-ship-ph-row]');
    if (row) { e.preventDefault(); open(row); return; }
    if (t.closest('[data-ship-ph-close]')) { e.preventDefault(); close(rootOf(t)); return; }
    var drawings = t.closest('[data-ship-ph-drawings]');
    if (drawings) { e.preventDefault(); loadDrawings(drawings); }
  });

  document.addEventListener('change', function (e) {
    var input = e.target && e.target.closest ? e.target.closest('[data-ship-ph-other-date]') : null;
    if (input) submitOtherDay(input);
  });

  document.addEventListener('keydown', function (e) {
    var root = liveRoot();
    if (!root || !root.classList.contains('is-drawer')) return;
    // 부트스트랩 서랍(패킹 · 출고 정보 수정 · 타임라인)이 위에 열려 있으면 그 서랍이 키를 받는다.
    if (document.querySelector('.offcanvas.show, .modal.show')) return;
    if (e.key === 'Escape') { e.preventDefault(); close(root); return; }
    if (e.key === 'Tab') trapTab(e, root);
  });

  // 아래로 끌어 닫기(사장님 2026-12-20 '둘 다 고쳐' — 창을 끌어도 안 닫혀 멈춘 듯 보였다). 시공 완료 창과 같은 손짓.
  // 창 안이 맨 위일 때만 끈다 — 창 안을 내려 둔 채 끌면 원래대로 창 안이 움직인다. 입력 칸에서 시작한 손짓은 두고,
  // 옆으로 미는 손짓(날짜 칩 · 표)도 두며, 위에 다른 서랍이 떠 있으면 그 서랍 몫이다.
  var DRAG_CLOSE_PX = 90;
  var drag = null;
  document.addEventListener('touchstart', function (ev) {
    drag = null;
    var t = ev.target;
    if (ev.touches.length !== 1 || !t || !t.closest) return;
    var drawer = t.closest('[data-ship-ph-drawer]');
    var root = rootOf(drawer);
    if (!drawer || !root || !root.classList.contains('is-drawer')) return;
    if (t.closest('input, textarea, select') || document.querySelector('.offcanvas.show, .modal.show')) return;
    var scroller = t.closest('.ship-ph-sheet__scroll');
    if (scroller && scroller.scrollTop > 0) return;
    drag = { root: root, drawer: drawer, x0: ev.touches[0].clientX, y0: ev.touches[0].clientY, t0: Date.now(), dy: 0, on: false };
  }, { passive: true });
  document.addEventListener('touchmove', function (ev) {
    if (!drag || ev.touches.length !== 1) return;
    var dy = ev.touches[0].clientY - drag.y0;
    if (!drag.on) {
      var dx = Math.abs(ev.touches[0].clientX - drag.x0);
      if (dy < 8 || dx > dy) {
        if (dy < -4 || dx > 8) drag = null;  // 위로 올리거나 옆으로 밀면 창 안 스크롤에 맡긴다
        return;
      }
      drag.on = true;
      drag.drawer.classList.add('is-dragging');
    }
    drag.dy = Math.max(0, dy);
    drag.drawer.style.setProperty('--ship-ph-drag', drag.dy + 'px');
    if (ev.cancelable) ev.preventDefault();  // 창 뒤 화면이 같이 끌리거나 새로 고침되지 않게
  }, { passive: false });
  function endDrag() {
    var d = drag;
    drag = null;
    if (!d || !d.on) return;
    var fast = d.dy > 40 && d.dy / Math.max(1, Date.now() - d.t0) > 0.6;
    d.drawer.classList.remove('is-dragging');
    d.drawer.style.removeProperty('--ship-ph-drag');
    if (d.dy >= DRAG_CLOSE_PX || fast) close(d.root);
  }
  document.addEventListener('touchend', endDrag, { passive: true });
  document.addEventListener('touchcancel', endDrag, { passive: true });

  // 저장 스크립트는 수정 서랍을 닫으면서 알린다 — 서랍이 다 닫힌 뒤(가림막이 걷힌 뒤) 화면을 바꾼다.
  document.addEventListener('foms:ship-phone-edit-saved', function () {
    var sheet = document.getElementById('erp-shipment-mobile-edit-sheet');
    if (!sheet || !(sheet.classList.contains('show') || sheet.classList.contains('hiding'))) { reloadScreen(); return; }
    var fired = false;
    var go = function () { if (fired) return; fired = true; reloadScreen(); };
    sheet.addEventListener('hidden.bs.offcanvas', go, { once: true });
    window.setTimeout(go, 800);
  });
  document.addEventListener('hidden.bs.offcanvas', function (e) {
    var root = liveRoot();
    if (openRow && e.target.matches('[data-foms-packing-sheet]')) freshen(root, openRow);
  });
  document.addEventListener('foms:erp-shell-fragment-swapped', function () {
    openRow = null;
    loadSeq++;
    if (!liveRoot() || !liveRoot().classList.contains('is-drawer')) document.documentElement.classList.remove('ship-ph-lock');
    showSelectedChip();
  });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', showSelectedChip);
  else showSelectedChip();
})();
