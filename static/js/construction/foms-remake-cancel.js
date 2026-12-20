/**
 * 폰 시공 탭 [재시공 취소 · AS 접수] (사장님 2026-12-21 "재시공 접수 취소 및 as접수 할 수 있게").
 * 여는 단추 [data-remake-cancel="<주문 id>"](mobile_site_card.html · mobile_site_detail.html) 문서 위임 하나.
 * 확인 창 → POST /api/orders/<id>/remake/cancel → 이어서 [AS 접수] 창(dashboard.js openAsAcceptModal)을 연다.
 * 재시공 때 적은 글은 AS 내용 칸에 미리 넣는다. AS 창을 닫으면(접수했든 안 했든) 화면을 다시 읽는다.
 */
(function () {
  'use strict';
  if (window.__FOMS_REMAKE_CANCEL_BOUND) return;
  window.__FOMS_REMAKE_CANCEL_BOUND = true;
  var ASK = '재시공 접수를 취소하고 AS 접수로 바꿀까요?\n도면팀에도 잘못 접수해 취소했다고 알립니다.';
  var FAIL = '취소하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';
  var NET_ERR = '인터넷 연결을 확인해 주세요.';
  var busy = false;

  async function post(orderId, key) {
    try {
      var res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/remake/cancel', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'Idempotency-Key': key },
        body: JSON.stringify({ idempotency_key: key })
      });
      var data = null;
      try { data = await res.json(); } catch (err) { data = null; }
      if (data && typeof data.success === 'boolean') return data;
      return { success: false, error: FAIL };
    } catch (err) {
      return { success: false, error: NET_ERR };
    }
  }

  function openAs(orderId, note) {
    if (typeof window.openAsAcceptModal !== 'function') { window.location.reload(); return; }
    window.openAsAcceptModal(orderId);
    var content = document.getElementById('erp-cons-as-content');
    if (content && note) content.value = note;
    var modal = document.getElementById('erpConstructionAsAcceptModal');
    if (!modal) { window.location.reload(); return; }
    modal.addEventListener('hidden.bs.modal', function () { window.location.reload(); }, { once: true });
  }

  async function cancelRemake(btn) {
    var orderId = btn.getAttribute('data-remake-cancel');
    if (!orderId || busy) return;
    if (!window.confirm(ASK)) return;
    busy = true;
    btn.disabled = true;
    var res = await post(orderId, 'remake-cancel-' + orderId + '-' + Date.now());
    busy = false;
    btn.disabled = false;
    if (!res.success) { window.alert(res.message || res.error || FAIL); return; }
    var rm = (res.data && res.data.remake) || {};
    openAs(orderId, String(rm.note || '').trim());
  }

  document.addEventListener('click', function (ev) {
    var btn = ev.target.closest && ev.target.closest('[data-remake-cancel]');
    if (!btn) return;
    ev.preventDefault();
    cancelRemake(btn);
  });
})();
