/**
 * 확정 뒤 제품 취소 창(#dwItemCancelModal) — DRAWING-PARTIAL-CONFIRM 6단계.
 * 설계서 docs/specs/2026-10-12-drawing-confirm-partial-cancel_SPEC.md §10.
 *
 * - POST /api/orders/<id>/items/<uid>/cancel {reason, note} + If-Match(mutation_version) + Idempotency-Key.
 * - 성공하면 도면 탭에 머문 채 새로 읽는다. 실패면 아무것도 안 바뀌었고 사유만 보인다.
 */
(function () {
  'use strict';
  if (window.__FOMS_DRAWING_ITEM_CANCEL_BOUND) return;
  window.__FOMS_DRAWING_ITEM_CANCEL_BOUND = true;

  var MODAL_ID = 'dwItemCancelModal';
  var target = { uid: '', name: '' };
  var busy = false;

  function q(root, sel) { return root ? root.querySelector(sel) : null; }
  function showError(root, text) {
    var el = q(root, '[data-item-cancel-error]');
    if (!el) return;
    el.textContent = text || '';
    el.classList.toggle('d-none', !text);
  }
  function key() {
    try { if (window.crypto && window.crypto.randomUUID) return window.crypto.randomUUID(); } catch (_) { /* 아래 대체 */ }
    return 'dwic-' + Date.now() + '-' + Math.random().toString(36).slice(2, 12);
  }

  /** 사유·메모 + 같이 뺄 도면(체크칸이 있을 때만 보낸다 — 없으면 서버가 연결된 도면만 자동 제외). */
  function payloadBody(root, reason, note) {
    var body = { reason: reason, note: note || null };
    var boxes = root.querySelectorAll('[data-item-cancel-dw]');
    if (boxes.length) {
      body.exclude_drawing_keys = Array.prototype.filter.call(boxes, function (b) { return b.checked; })
        .map(function (b) { return b.value; });
    }
    return body;
  }

  async function submit(root) {
    if (busy || !target.uid) return;
    var reasonEl = q(root, 'input[name="dw-item-cancel-reason"]:checked');
    var reason = reasonEl ? reasonEl.value : '';
    var note = String((q(root, '#dw-item-cancel-note') || {}).value || '').trim();
    if (reason === 'other' && !note) { showError(root, "'기타' 사유는 메모를 적어 주세요."); return; }
    var orderId = root.getAttribute('data-order-id') || '';
    var version = root.getAttribute('data-mutation-version') || '';
    var btn = q(root, '[data-item-cancel-submit]');
    busy = true;
    if (btn) btn.disabled = true;
    showError(root, '');
    var data = {};
    try {
      var headers = { 'Content-Type': 'application/json', Accept: 'application/json', 'Idempotency-Key': key() };
      if (version) headers['If-Match'] = version;
      var res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/items/' + encodeURIComponent(target.uid) + '/cancel', {
        method: 'POST', credentials: 'same-origin', headers: headers,
        body: JSON.stringify(payloadBody(root, reason, note)),
      });
      try { data = await res.json(); } catch (_) { data = {}; }
      if (!data.success) throw new Error(data.error || ('HTTP ' + res.status));
    } catch (err) {
      showError(root, '취소하지 못했어요 — ' + (err && err.message ? err.message : '네트워크 오류'));
      busy = false;
      if (btn) btn.disabled = false;
      return;
    }
    if (typeof window.fomsShowToast === 'function') window.fomsShowToast(target.name + ' 취소했어요');
    window.location.reload();
  }

  document.addEventListener('show.bs.modal', function (e) {
    var root = e.target;
    if (!root || root.id !== MODAL_ID) return;
    var opener = e.relatedTarget;
    target.uid = opener ? (opener.getAttribute('data-item-cancel-uid') || '') : '';
    target.name = opener ? (opener.getAttribute('data-item-cancel-name') || '') : '';
    var title = q(root, '[data-item-cancel-title]');
    if (title) title.textContent = (target.name || '제품') + '을(를) 취소할까요?';
    var note = q(root, '#dw-item-cancel-note');
    if (note) note.value = '';
    // 이 제품에 연결된 도면은 미리 체크(직접 올린 도면은 연결이 없어 사람이 고른다).
    Array.prototype.forEach.call(root.querySelectorAll('[data-item-cancel-dw]'), function (box) {
      var linked = String(box.getAttribute('data-item-uids') || '').split(',');
      box.checked = !!target.uid && linked.indexOf(target.uid) !== -1;
    });
    var first = q(root, '#dw-item-cancel-customer');
    if (first) first.checked = true;
    var btn = q(root, '[data-item-cancel-submit]');
    if (btn) btn.disabled = false;
    busy = false;
    showError(root, '');
  });
  /**
   * 주문 화면 제품 줄 × (2026-12-04) — 도면 확정 뒤 저장된 제품이면 지우지 않고 이 창을 연다.
   * 서버도 같은 판정으로 폼 저장을 거부한다(confirmed_item_removal_guard.py). 가로챘으면 true.
   */
  window.fomsConfirmedItemRemoveIntercept = function (row, opener) {
    var sd = window.__erpLastStructuredData;
    if (!sd || sd.drawing_status !== 'CONFIRMED' || !row) return false;
    var uid = row.dataset ? (row.dataset.itemUid || '') : '';
    var alive = (Array.isArray(sd.items) ? sd.items : []).filter(function (it) {
      return it && typeof it === 'object' && !(it.cancel && typeof it.cancel === 'object');
    });
    var mine = alive.filter(function (it) { return uid && it.uid === uid; })[0];
    if (!mine) return false; // 이번에 새로 넣은 줄 · 이미 취소된 줄은 그냥 지운다
    if (alive.length < 2) {
      window.alert('도면이 확정된 주문의 마지막 제품이에요. 제품을 지우지 말고 주문 취소로 처리해 주세요.');
      return true;
    }
    // 한 화면에 도면 작업실 탭이 같이 떠 있으면 창이 둘일 수 있다 — 이 주문의 창만 쓴다.
    var oid = typeof window.erpResolveCurrentOrderId === 'function' ? String(window.erpResolveCurrentOrderId() || '') : '';
    var modal = oid ? document.querySelector('#' + MODAL_ID + '[data-order-id="' + oid + '"]') : null;
    if (!modal || !window.bootstrap || !window.bootstrap.Modal) {
      window.alert('도면이 확정된 주문이라 제품을 바로 지울 수 없어요. 제품 취소 권한이 있는 분(CS · 영업 · 도면팀)에게 부탁해 주세요.');
      return true;
    }
    if (typeof window.__erpLastMutationVersion === 'number') {
      modal.setAttribute('data-mutation-version', String(window.__erpLastMutationVersion));
    }
    opener.setAttribute('data-item-cancel-uid', uid);
    opener.setAttribute('data-item-cancel-name', String(mine.product_name || mine.name || '제품').trim());
    window.bootstrap.Modal.getOrCreateInstance(modal).show(opener);
    return true;
  };

  document.addEventListener('click', function (e) {
    var btn = e.target && e.target.closest ? e.target.closest('[data-item-cancel-submit]') : null;
    if (!btn) return;
    e.preventDefault();
    submit(document.getElementById(MODAL_ID));
  });
})();
