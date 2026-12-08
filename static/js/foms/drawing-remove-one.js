/**
 * 도면 한 장 빼기 창(컨펌 전) — 설계서 docs/plans/2026-12-08-drawing-remove-one-before-confirm-spec.md.
 *
 * - 단추: 주문 화면 첨부 '도면' 칸 카드(erp-order-shared.js) · 도면 작업실 현재 도면 목록(workbench_detail_body.html).
 *   둘 다 `data-dw-remove-one` + data-order-id / data-key / data-filename 만 단다. 누르면 이 파일이 창을 연다.
 * - POST /api/orders/<id>/drawing/files/remove {key, reason} (+ If-Match). 이유는 꼭 적어야 한다.
 * - 성공하면 안내를 띄우고 화면을 새로 읽는다. 실패하면 서버 문구를 창 안에 그대로 보인다.
 */
(function () {
  'use strict';
  if (window.__FOMS_DRAWING_REMOVE_ONE_BOUND) return;
  window.__FOMS_DRAWING_REMOVE_ONE_BOUND = true;

  var MODAL_ID = 'dwRemoveOneModal';
  var target = { orderId: '', key: '', filename: '', version: '' };
  var busy = false;

  var MODAL_HTML =
    '<div class="modal-dialog modal-dialog-centered modal-fullscreen-sm-down">' +
    '<div class="modal-content">' +
    '<div class="modal-header">' +
    '<h5 class="modal-title" id="dwRemoveOneTitle">도면 빼기</h5>' +
    '<button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="닫기"></button>' +
    '</div>' +
    '<div class="modal-body">' +
    '<p class="mb-1"><strong data-dw-remove-name></strong> 도면을 뺄까요?</p>' +
    '<p class="small text-muted">뺀 도면은 지금 도면 목록에서 빠지고 \'뺀 도면\'에 남습니다. ' +
    '마법사로 그린 도면이면 그 시트도 함께 지워집니다.</p>' +
    '<label class="form-label small fw-semibold text-muted mb-1" for="dwRemoveOneReason">뺀 이유 (꼭 적어 주세요)</label>' +
    '<textarea class="form-control form-control-sm" id="dwRemoveOneReason" rows="3" maxlength="300" ' +
    'placeholder="예) 4단 서랍장이 취소되어 그 도면을 뺍니다"></textarea>' +
    '<div class="alert alert-danger py-2 small mt-2 mb-0 d-none" role="alert" data-dw-remove-error data-foms-no-autodismiss></div>' +
    '</div>' +
    '<div class="modal-footer">' +
    '<button type="button" class="btn btn-secondary" data-bs-dismiss="modal">취소</button>' +
    '<button type="button" class="btn btn-danger" data-dw-remove-submit disabled>빼기</button>' +
    '</div></div></div>';

  function q(root, sel) { return root ? root.querySelector(sel) : null; }

  function ensureModal() {
    var root = document.getElementById(MODAL_ID);
    if (root) return root;
    root = document.createElement('div');
    root.className = 'modal fade';
    root.id = MODAL_ID;
    root.tabIndex = -1;
    root.setAttribute('aria-hidden', 'true');
    root.setAttribute('aria-labelledby', 'dwRemoveOneTitle');
    root.innerHTML = MODAL_HTML;
    document.body.appendChild(root);
    var reason = q(root, '#dwRemoveOneReason');
    if (reason) reason.addEventListener('input', function () { syncSubmit(root); });
    return root;
  }

  function showError(root, text) {
    var el = q(root, '[data-dw-remove-error]');
    if (!el) return;
    el.textContent = text || '';
    el.classList.toggle('d-none', !text);
  }

  function syncSubmit(root) {
    var btn = q(root, '[data-dw-remove-submit]');
    var reason = String((q(root, '#dwRemoveOneReason') || {}).value || '').trim();
    if (btn) btn.disabled = busy || !reason;
  }

  function idemKey() {
    try { if (window.crypto && window.crypto.randomUUID) return window.crypto.randomUUID(); } catch (_) { /* 아래 대체 */ }
    return 'dwro-' + Date.now() + '-' + Math.random().toString(36).slice(2, 12);
  }

  async function submit(root) {
    var reason = String((q(root, '#dwRemoveOneReason') || {}).value || '').trim();
    if (busy || !target.key) return;
    if (!reason) { showError(root, '뺀 이유를 적어 주세요.'); return; }
    busy = true;
    syncSubmit(root);
    showError(root, '');
    var data = {};
    try {
      var headers = { 'Content-Type': 'application/json', Accept: 'application/json', 'Idempotency-Key': idemKey() };
      var version = target.version || (typeof window.__erpLastMutationVersion === 'number' ? String(window.__erpLastMutationVersion) : '');
      if (version) headers['If-Match'] = version;
      var res = await fetch('/api/orders/' + encodeURIComponent(target.orderId) + '/drawing/files/remove', {
        method: 'POST', credentials: 'same-origin', headers: headers,
        body: JSON.stringify({ key: target.key, reason: reason }),
      });
      try { data = await res.json(); } catch (_) { data = {}; }
      if (!data.success) throw new Error(data.error || ('HTTP ' + res.status));
    } catch (err) {
      showError(root, '도면을 빼지 못했습니다. ' + (err && err.message ? err.message : '네트워크 오류'));
      busy = false;
      syncSubmit(root);
      return;
    }
    if (typeof window.fomsShowToast === 'function') window.fomsShowToast((target.filename || '도면') + ' 도면을 뺐습니다');
    window.location.reload();
  }

  function open(info) {
    var root = ensureModal();
    target.orderId = String(info.orderId || '');
    target.key = String(info.key || '');
    target.filename = String(info.filename || '');
    target.version = String(info.version || '');
    busy = false;
    var name = q(root, '[data-dw-remove-name]');
    if (name) name.textContent = target.filename || '이';
    var reason = q(root, '#dwRemoveOneReason');
    if (reason) reason.value = '';
    showError(root, '');
    syncSubmit(root);
    if (window.bootstrap && window.bootstrap.Modal) {
      window.bootstrap.Modal.getOrCreateInstance(root).show();
    } else {
      window.alert('창을 열지 못했습니다. 화면을 새로 읽은 뒤 다시 눌러 주세요.');
    }
  }
  window.fomsDrawingRemoveOne = { open: open };

  document.addEventListener('click', function (e) {
    var opener = e.target && e.target.closest ? e.target.closest('[data-dw-remove-one]') : null;
    if (opener) {
      e.preventDefault();
      e.stopPropagation();
      open({
        orderId: opener.getAttribute('data-order-id'),
        key: opener.getAttribute('data-key'),
        filename: opener.getAttribute('data-filename'),
        version: opener.getAttribute('data-mutation-version'),
      });
      return;
    }
    var submitBtn = e.target && e.target.closest ? e.target.closest('[data-dw-remove-submit]') : null;
    if (submitBtn) {
      e.preventDefault();
      submit(document.getElementById(MODAL_ID));
    }
  });
})();
