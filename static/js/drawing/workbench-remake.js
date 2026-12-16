/**
 * 도면 작업실 상세 재시공 카드 — [도면 그대로 공장으로] · [이 장 도면 고치기]
 * (설계서 docs/specs/2026-12-16-remake-one-item_SPEC.md §4 · §6, 시안 DrawingQueue.dc.html 44-48줄).
 *
 * - 둘 다 POST /api/orders/<id>/remake/decide {route, decided_reason} — fetch 는 try/catch, data.success 로 판정.
 *   공장으로 = route 'factory' · 까닭 '제작 잘못'(make), 고치기 = route 'fix' · 까닭은 카드가 실은 값(기사님 까닭, 제작 · 모름이면 도면 잘못).
 * - 되면: 공장으로는 화면을 다시 읽고(카드가 사라진다), 고치기는 평소 도면 창(마법사)을 연다.
 * - 안 되면 서버 글을 단추 옆 안내 자리에 한 줄로 보여 준다.
 * - ERP 셸 조각이 다시 실행해도 한 번만 묶는다(window.__DW_REMAKE_BOUND).
 */
(function () {
  'use strict';
  if (window.__DW_REMAKE_BOUND) { return; }
  window.__DW_REMAKE_BOUND = true;

  var FAIL = '저장하지 못했어요. 잠시 뒤 다시 해 주세요.';
  var OFFLINE = '인터넷 연결을 확인해 주세요.';
  var busy = false;

  function card() { return document.getElementById('rmk-card'); }

  function newKey() {
    if (window.crypto && typeof window.crypto.randomUUID === 'function') { return window.crypto.randomUUID(); }
    return 'rmk-' + Date.now() + '-' + Math.random().toString(16).slice(2);
  }

  async function decide(orderId, route, reason) {
    var data = {};
    try {
      var res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/remake/decide', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'Idempotency-Key': newKey() },
        body: JSON.stringify({ route: route, decided_reason: reason })
      });
      try { data = await res.json(); } catch (_) { data = {}; }
    } catch (e) {
      return { ok: false, message: OFFLINE };
    }
    if (!data || !data.success) {
      return { ok: false, message: (data && (data.error || data.message)) || FAIL };
    }
    return { ok: true, data: data.data || {} };
  }

  function setBusy(root, on) {
    root.querySelectorAll('[data-rmk-route]').forEach(function (b) { b.disabled = on; });
  }

  async function onClick(btn) {
    var root = card();
    if (!root || busy) { return; }
    var route = btn.getAttribute('data-rmk-route');
    var reason = route === 'factory' ? 'make' : (root.getAttribute('data-fix-reason') || 'drawing');
    var msg = root.querySelector('[data-rmk-msg]');
    busy = true;
    setBusy(root, true);
    var out = await decide(root.getAttribute('data-order-id'), route, reason);
    busy = false;
    if (!out.ok) {
      setBusy(root, false);
      if (msg) { msg.textContent = out.message; msg.classList.add('is-error'); }
      return;
    }
    if (route === 'fix') {
      window.location.assign(root.getAttribute('data-wizard-url'));
      return;
    }
    window.location.reload();
  }

  document.addEventListener('click', function (ev) {
    var btn = ev.target && ev.target.closest ? ev.target.closest('#rmk-card [data-rmk-route]') : null;
    if (!btn) { return; }
    ev.preventDefault();
    onClick(btn);
  });
})();
