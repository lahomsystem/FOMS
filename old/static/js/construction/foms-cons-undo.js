/**
 * 시공 탭 처리 취소 단추(사장님 2026-12-22 "모든 단계에 되돌아갈수 있는 취소 버튼").
 * [data-cons-undo="<주문 id>"][data-undo-id][data-undo-action] — 폰 카드 · 폰 상세 · 태블릿 · PC 표가 함께 쓰는 문서 위임 하나.
 * 확인 창 → POST /api/orders/<id>/construction/undo → 화면을 다시 읽는다. 되는지 · 막는 까닭은 서버가 정한다.
 */
(function () {
  'use strict';
  if (window.__FOMS_CONS_UNDO_BOUND) return;
  window.__FOMS_CONS_UNDO_BOUND = true;
  var ASK = {
    start: '시공 시작을 취소할까요?\n시작하기 전으로 돌아갑니다. 올린 사진은 그대로 남습니다.',
    visit: '오늘 시공 끝을 취소할까요?\n시공중으로 돌아갑니다. 올린 사진과 서명은 그대로 남습니다.',
    complete: '시공 완료를 취소할까요?\n시공중으로 돌아가고, 완료 알림을 받은 곳에도 취소했다고 알립니다. 올린 사진과 서명은 그대로 남습니다.',
    fail: '시공 불가를 취소할까요?\n시공중으로 돌아가고, 바꾼 시공일도 원래대로 돌아옵니다.',
    as: 'AS 접수를 취소할까요?\nAS를 접수하기 전으로 돌아갑니다.',
    as_again: '추가AS 접수를 취소할까요?\n추가AS를 접수하기 전으로 돌아갑니다.'
  };
  var FAIL = '취소하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';
  var NET_ERR = '인터넷 연결을 확인해 주세요.';
  var busy = false;

  async function post(orderId, undoId) {
    var key = 'cons-undo-' + orderId + '-' + undoId;
    try {
      var res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/construction/undo', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'Idempotency-Key': key },
        body: JSON.stringify({ undo_id: undoId, idempotency_key: key })
      });
      var data = null;
      try { data = await res.json(); } catch (err) { data = null; }
      if (data && typeof data.success === 'boolean') return data;
      return { success: false, error: FAIL };
    } catch (err) {
      return { success: false, error: NET_ERR };
    }
  }

  async function undo(btn) {
    var orderId = btn.getAttribute('data-cons-undo');
    var undoId = btn.getAttribute('data-undo-id');
    if (!orderId || !undoId || busy) return;
    if (!window.confirm(ASK[btn.getAttribute('data-undo-action')] || '취소할까요?')) return;
    busy = true;
    btn.disabled = true;
    var res = await post(orderId, undoId);
    if (res.success) { window.location.reload(); return; }
    busy = false;
    btn.disabled = false;
    window.alert(res.message || res.error || FAIL);
  }

  document.addEventListener('click', function (ev) {
    var btn = ev.target.closest && ev.target.closest('[data-cons-undo]');
    if (!btn) return;
    ev.preventDefault();
    ev.stopPropagation();
    undo(btn);
  });
})();
