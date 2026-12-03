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
 * 문서 위임 싱글턴(G4 — window.__FOMS_SHIP_PHONE_BOUND). jQuery 없음. 싣는 곳 = shipment-entry.js CHAIN.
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

  // 저장 스크립트는 수정 서랍을 닫으면서 알린다 — 서랍이 다 닫힌 뒤(가림막이 걷힌 뒤) 화면을 바꾼다.
  document.addEventListener('foms:ship-phone-edit-saved', function () {
    var sheet = document.getElementById('erp-shipment-mobile-edit-sheet');
    if (!sheet || !(sheet.classList.contains('show') || sheet.classList.contains('hiding'))) { reloadScreen(); return; }
    var fired = false;
    var go = function () { if (fired) return; fired = true; reloadScreen(); };
    sheet.addEventListener('hidden.bs.offcanvas', go, { once: true });
    window.setTimeout(go, 800);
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
