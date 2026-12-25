/** 단계를 옮기기 전에 까닭을 묻고 서버에 보낸다. */
import {
  canOverride,
  currentMutationVersion,
  currentStageFromUi,
  formatFromStages,
  resolveOrderId,
  showError,
  syncModeHint,
} from './rules';
import { noteServerStage } from './wire';
import {
  BLOCK_MSG,
  CLOSE_ITEMS_CONFIRM,
  ERROR_MESSAGES,
  ITEMS_OPEN_CODE,
  RANK,
  REV_CONFLICT_MSG,
  adminTargetKind,
  asOverlayKeptText,
  closeItemsText,
  isAdminRole,
  isRevConflictCode,
  resolveDrawingStatus,
} from './words';

export let _pending = null;

export function settlePendingCancel() {
  const pending = _pending;
  if (!pending) return;
  _pending = null;
  if (pending.opts && typeof pending.opts.onCancel === 'function') {
    try {
      pending.opts.onCancel();
    } catch (e) { /* ignore */ }
  }
  if (typeof pending.reject === 'function') {
    pending.reject(new Error('cancelled'));
  }
}

export function openModal(opts) {
  opts = opts || {};
  if (!canOverride()) {
    window.alert(BLOCK_MSG);
    return Promise.reject(new Error('forbidden'));
  }
  let orderIds = [];
  if (opts.orderIds && opts.orderIds.length) {
    opts.orderIds.forEach(function (raw) {
      const n = Number(raw);
      if (n > 0) orderIds.push(n);
    });
  } else {
    const one = resolveOrderId(opts.orderId);
    if (one) orderIds = [one];
  }
  if (!orderIds.length) {
    window.alert('저장 후 주문번호가 생긴 뒤 단계 강제 변경을 사용할 수 있습니다.');
    return Promise.reject(new Error('no-order'));
  }
  const fromStages = (opts.fromStages && opts.fromStages.length)
    ? opts.fromStages
    : [String(opts.fromStage || currentStageFromUi() || '').trim()];
  const from = String(fromStages[0] || '').trim();
  const to = String(opts.toStage || '').trim();

  const fromEl = document.getElementById('erp-stage-override-from');
  const toEl = document.getElementById('erp-stage-override-to');
  const reasonEl = document.getElementById('erp-stage-override-reason');
  const confirmEl = document.getElementById('erp-stage-override-confirm');
  const bulkHint = document.getElementById('erp-stage-override-bulk-hint');
  const modalEl = document.getElementById('erpStageOverrideModal');
  if (!modalEl || !fromEl || !toEl) {
    window.alert('단계 강제 변경 UI를 찾을 수 없습니다.');
    return Promise.reject(new Error('no-ui'));
  }

  fromEl.textContent = formatFromStages(fromStages);
  fromEl.setAttribute('data-stage-code', from);
  if (to && Object.prototype.hasOwnProperty.call(RANK, to)) {
    toEl.value = to;
  }
  if (reasonEl) reasonEl.value = '';
  if (confirmEl) confirmEl.checked = false;
  if (bulkHint) {
    if (orderIds.length > 1) {
      bulkHint.textContent = '선택한 ' + orderIds.length + '건을 같은 사유로 일괄 변경합니다.';
      bulkHint.classList.remove('d-none');
    } else {
      bulkHint.textContent = '';
      bulkHint.classList.add('d-none');
    }
  }
  // AS 주문 포함 여부는 일괄 변경에서만 고른다.
  const includeAsRow = document.getElementById('erp-stage-override-include-as-row');
  const includeAsEl = document.getElementById('erp-stage-override-include-as');
  const isBulkOpen = !!opts.bulk || orderIds.length > 1;
  if (includeAsEl) includeAsEl.checked = false;
  if (includeAsRow) includeAsRow.classList.toggle('d-none', !isBulkOpen);
  const drawingStatus = isBulkOpen ? null : resolveDrawingStatus(opts, orderIds);
  modalEl.setAttribute('data-drawing-known', drawingStatus === null ? '0' : '1');
  modalEl.setAttribute('data-drawing-status', drawingStatus === null ? '' : drawingStatus);
  showError('');
  syncModeHint();

  return new Promise(function (resolve, reject) {
    // 앞서 열어 둔 창이 있으면 취소로 치고 고르는 칸을 되돌린다
    settlePendingCancel();
    _pending = {
      orderId: orderIds[0],
      orderIds: orderIds,
      bulk: !!opts.bulk || orderIds.length > 1,
      resolve: resolve,
      reject: reject,
      opts: opts,
      fromStage: from,
      toStage: to
    };
    if (window.bootstrap && window.bootstrap.Modal) {
      window.bootstrap.Modal.getOrCreateInstance(modalEl).show();
    } else {
      modalEl.classList.add('show');
      modalEl.style.display = 'block';
    }
  });
}

function closeModal() {
  const modalEl = document.getElementById('erpStageOverrideModal');
  if (!modalEl) return;
  if (window.bootstrap && window.bootstrap.Modal) {
    const inst = window.bootstrap.Modal.getInstance(modalEl);
    if (inst) inst.hide();
  } else {
    modalEl.classList.remove('show');
    modalEl.style.display = 'none';
    // bootstrap 이 없으면 닫힘 신호도 없다. 성공했을 때 _pending 을 이미 비워 두어 따로 치울 것은 없다
  }
}

export function submitOverride() {
  if (!_pending) return;
  const toEl = document.getElementById('erp-stage-override-to');
  const reasonEl = document.getElementById('erp-stage-override-reason');
  const confirmEl = document.getElementById('erp-stage-override-confirm');
  const to = toEl ? toEl.value : '';
  const reason = reasonEl ? String(reasonEl.value || '').trim() : '';
  const confirm = confirmEl ? confirmEl.checked : false;
  if (!to) {
    showError('목표 단계를 선택하세요.');
    return;
  }
  if (!reason) {
    showError('사유를 입력하세요.');
    return;
  }
  if (!confirm) {
    showError('확인 체크가 필요합니다.');
    return;
  }
  const orderIds = (_pending.orderIds && _pending.orderIds.length)
    ? _pending.orderIds
    : [_pending.orderId];
  const isBulk = !!_pending.bulk;
  const btn = document.getElementById('erp-stage-override-submit');
  if (btn) btn.disabled = true;
  showError('');

  const headers = {
    'Content-Type': 'application/json',
    'X-Requested-With': 'XMLHttpRequest'
  };
  if (!isBulk) {
    const ifMatch = currentMutationVersion();
    if (ifMatch !== null) headers['If-Match'] = String(ifMatch);
  }

  const url = isBulk
    ? '/api/orders/workflow/stage-override/bulk'
    : '/api/orders/' + orderIds[0] + '/workflow/stage-override';
  const body = isBulk
    ? { order_ids: orderIds, to_stage: to, reason: reason, confirm: true }
    : { to_stage: to, reason: reason, confirm: true };
  if (isBulk) {
    const includeAsBox = document.getElementById('erp-stage-override-include-as');
    body.include_as = !!(includeAsBox && includeAsBox.checked);
  }
  // AS · 삭제로 옮기는 요청에는 admin_override 를 켜야 서버가 받는다.
  // 완료도 CS 확인을 지나야 해서 관리자일 때만 켠다. 매니저가 보내면 409 로 막힌다.
  // 사유는 위 사유 칸의 글을 그대로 쓴다. 두 번 적게 하지 않는다.
  if (adminTargetKind(to) || (to === 'COMPLETED' && isAdminRole())) {
    body.admin_override = true;
    body.override_reason = reason;
  }

  // 거절된 까닭을 사람 말로 띄운다. 409 는 코드를 보고 가른다. 다른 탭에서 먼저 고친 경우만
  // '다른 탭' 글을 쓰고, INVALID_STAGE 같은 나머지는 서버가 준 글을 그대로 보여 준다.
  function showFailure(res) {
    const failCode = String((res.data && res.data.code) || '').trim();
    if (ERROR_MESSAGES[failCode]) {
      showError(ERROR_MESSAGES[failCode]);
      return;
    }
    if (res.status === 409 && isRevConflictCode(failCode)) {
      showError(REV_CONFLICT_MSG);
      return;
    }
    showError((res.data && (res.data.error || res.data.message)) || '변경 실패');
  }

  function applySuccess(payload) {
    // 새 판 번호를 적어 둔다. 그래야 다음 저장이 옛 번호로 나가 거절되지 않는다.
    if (payload.data && typeof payload.data.mutation_version === 'number') {
      window.__erpLastMutationVersion = payload.data.mutation_version;
    }
    // AS · 삭제는 본 단계를 옮기지 않는다. 단계 칸을 바꾸면 화면이 실제와 달라진다.
    if (!adminTargetKind(to)) {
      const stageEl = document.getElementById('erp-workflow-stage');
      if (stageEl) stageEl.value = to;
      noteServerStage(to);
      if (window.__erpLastStructuredData && typeof window.__erpLastStructuredData === 'object') {
        window.__erpLastStructuredData.workflow =
          window.__erpLastStructuredData.workflow || {};
        window.__erpLastStructuredData.workflow.stage = to;
      }
    }
    // AS 접수 · 완료 주문은 한꺼번에 바꿀 때 뺀다. 바꾸면 AS 화면에서 사라진다.
    const skippedAs = (payload.data && payload.data.skipped_as) || [];
    if (skippedAs.length) {
      alert('AS 상태라 제외한 주문 ' + skippedAs.length + '건: '
        + skippedAs.map(function (it) { return '#' + it.order_id; }).join(', ')
        + '\n' + (payload.data.warning || ''));
    }
    // 단계는 옮겼지만 AS 표시는 남았다 — 지워진 줄 알고 넘어가지 않게 알린다.
    const keptText = asOverlayKeptText(payload.data);
    if (keptText) alert(keptText);
    const pending = _pending;
    _pending = null; // 창이 닫힐 때 취소로 치지 않게 먼저 비운다
    closeModal();
    if (pending && pending.resolve) pending.resolve(payload);
    if (pending && pending.opts && typeof pending.opts.onSuccess === 'function') {
      pending.opts.onSuccess(payload);
    } else if (!pending || !pending.opts || !pending.opts.skipReload) {
      window.location.reload();
    }
  }

  function postOnce() {
    return fetch(url, {
      method: 'POST',
      headers: headers,
      body: JSON.stringify(body)
    }).then(function (r) {
      return r.json().then(function (data) {
        return { ok: r.ok, status: r.status, data: data };
      });
    });
  }

  // 남은 제품이 있어 막혔다 — 막힌 주문 목록(일괄)이나 서버 글(단건)을 보여 주고, 확인을 받으면
  // 남은 제품을 찍고 다시 보낸다. 동의한 사람이 어느 주문의 무엇을 찍는지 다 보게 한다.
  function resendClosingItems(res) {
    const msg = closeItemsText(res.data);
    if (!window.confirm((msg ? msg + '\n\n' : '') + CLOSE_ITEMS_CONFIRM)) {
      showFailure(res);
      return null;
    }
    body.close_remaining_items = true;
    return postOnce().then(function (again) {
      if (again.data && again.data.success) {
        applySuccess(again.data);
        return;
      }
      showFailure(again);
    });
  }

  postOnce()
    .then(function (res) {
      if (res.data && res.data.success) {
        applySuccess(res.data);
        return null;
      }
      const failCode = String((res.data && res.data.code) || '').trim();
      if (res.status === 409 && failCode === ITEMS_OPEN_CODE && !body.close_remaining_items) {
        return resendClosingItems(res);
      }
      // 막힌 사람이 관리자면 사유를 물어 딱 한 번 다시 보낸다.
      const ctl = window.FomsAdminOverride;
      if (!ctl || typeof ctl.retry !== 'function') {
        // 사유를 묻는 창이 없는 화면에서는 처음 받은 오류를 그대로 띄운다.
        showFailure(res);
        return null;
      }
      return ctl.retry({
        url: url,
        method: 'POST',
        headers: headers,
        body: body,
        code: String((res.data && res.data.code) || '').trim(),
        message: (res.data && (res.data.message || res.data.error)) || ''
      }).then(function (out) {
        if (!out || !out.retried) {
          showFailure(res);
          return;
        }
        if (out.ok) {
          applySuccess(out.data);
          return;
        }
        showFailure({ status: out.status, data: out.data });
      });
    })
    .catch(function () {
      showError('서버 통신 오류');
    })
    .finally(function () {
      if (btn) btn.disabled = false;
    });
}
