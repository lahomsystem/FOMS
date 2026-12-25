/** 단계 고르는 칸을 바꾸면 옮기기 창을 띄운다. */
import { offer } from '../../shell/hub';
import { _pending, openModal, settlePendingCancel, submitOverride } from './move';
import {
  canOverride,
  classifyMove,
  confirmForceMove,
  confirmForceMoveBulk,
  forceMoveNotice,
  needsOverride,
  syncModeHint,
} from './rules';
import { BLOCK_MSG, LABELS, RANK, asOverlayKeptText, closeItemsText, drawingWarningText } from './words';

let _guardLastOk = '';
// 서버에 저장된 본 단계. 서버는 저장된 값과 견준다. 발주사 · 실측일을 고치면 단계 칸이 저장 전에
// 먼저 바뀌어 보이는데, 그 값을 기준으로 삼으면 서버가 '지금과 같은 단계'라며 400 으로 거절한다.
// 그래서 저장하거나 다시 읽을 때만 고친다.
let _serverStage = '';

function noteCurrentStage(code) {
  const next = String(code || '').trim();
  if (next) _guardLastOk = next;
}

/**
 * 서버에 저장된 단계를 적어 둔다. 주문을 읽거나 저장하거나 단계를 옮긴 뒤에 부른다.
 * @param {string} code 저장된 단계 코드. 새로 쓰는 주문처럼 비어 있으면 그냥 넘어간다.
 */
export function noteServerStage(code) {
  const next = String(code || '').trim();
  if (!next) return;
  _serverStage = next;
  _guardLastOk = next;
}

let _modalHideWired = false;

function wireUi() {
  const openBtns = document.querySelectorAll('[data-erp-stage-override-open]');
  openBtns.forEach(function (btn) {
    if (btn.getAttribute('data-bound') === '1') return;
    btn.setAttribute('data-bound', '1');
    if (!canOverride()) {
      btn.classList.add('d-none');
      return;
    }
    btn.classList.remove('d-none');
    btn.addEventListener('click', function () {
      openModal({
        orderId: btn.getAttribute('data-order-id') || null,
        drawingStatus: btn.getAttribute('data-drawing-status')
      });
    });
  });

  const toEl = document.getElementById('erp-stage-override-to');
  if (toEl && toEl.getAttribute('data-bound') !== '1') {
    toEl.setAttribute('data-bound', '1');
    toEl.addEventListener('change', syncModeHint);
  }
  const includeAsBox = document.getElementById('erp-stage-override-include-as');
  if (includeAsBox && includeAsBox.getAttribute('data-bound') !== '1') {
    includeAsBox.setAttribute('data-bound', '1');
    includeAsBox.addEventListener('change', syncModeHint);
  }
  const submit = document.getElementById('erp-stage-override-submit');
  if (submit && submit.getAttribute('data-bound') !== '1') {
    submit.setAttribute('data-bound', '1');
    submit.addEventListener('click', submitOverride);
  }

  const modalEl = document.getElementById('erpStageOverrideModal');
  if (modalEl && !_modalHideWired) {
    _modalHideWired = true;
    // 취소 · ESC · 바깥 누르기로 닫으면 기다리던 일을 지우고 고르는 칸을 되돌린다
    modalEl.addEventListener('hide.bs.modal', function () {
      if (_pending) settlePendingCancel();
    });
  }

  const stageEl = document.getElementById('erp-workflow-stage');
  if (stageEl && stageEl.getAttribute('data-override-guard') !== '1') {
    stageEl.setAttribute('data-override-guard', '1');
    _guardLastOk = stageEl.value;
    stageEl.addEventListener('focus', function () {
      _guardLastOk = stageEl.value;
    });
    stageEl.addEventListener('change', function () {
      const saved = String(_serverStage || '').trim();
      const from = saved || _guardLastOk || stageEl.value;
      const next = stageEl.value;
      // AS 접수는 asReceiveModal 창이 맡는다
      if (next === 'AS_RECEIVED' || next === 'AS_COMPLETED' || next === 'AS') {
        _guardLastOk = next;
        return;
      }
      // 저장된 단계를 다시 고른 것은 바꾼 것이 아니다. 저장 전에 바뀌어 보이던 칸만 되돌린다.
      // 서버에 보내면 같은 단계라며 400 으로 거절한다.
      if (saved && next === saved) {
        _guardLastOk = next;
        return;
      }
      if (needsOverride(from, next)) {
        stageEl.value = from;
        if (!canOverride()) {
          window.alert(forceMoveNotice(from, next) + '\n관리자만 강제 변경할 수 있습니다.');
          return;
        }
        if (!confirmForceMove(from, next)) {
          return;
        }
        openModal({ fromStage: from, toStage: next, skipReload: false });
        return;
      }
      _guardLastOk = next;
    });
  }
}

/**
 * 현황 화면의 상태 고르는 칸에서 쓴다. 단계를 되돌리거나 건너뛰면 사유를 묻는 창을 띄운다.
 * @returns {boolean} 창을 띄웠으면 true. 그때 부르는 쪽은 상태를 따로 저장하지 않는다.
 */
function interceptStatusChange(orderId, fromStatus, toStatus, onDone) {
  if (!needsOverride(fromStatus, toStatus)) return false;
  if (!canOverride()) {
    window.alert(forceMoveNotice(fromStatus, toStatus) + '\n관리자만 강제 변경할 수 있습니다.');
    if (typeof onDone === 'function') onDone(false);
    return true;
  }
  if (!confirmForceMove(fromStatus, toStatus)) {
    if (typeof onDone === 'function') onDone(false);
    return true;
  }
  openModal({
    orderId: orderId,
    fromStage: fromStatus,
    toStage: toStatus,
    skipReload: true,
    onSuccess: function () {
      if (typeof onDone === 'function') onDone(true);
      else window.location.reload();
    },
    onCancel: function () {
      if (typeof onDone === 'function') onDone(false);
    }
  }).catch(function (err) {
    // 창을 닫은 취소는 onCancel 이 이미 치웠다. 여기서는 창을 열기도 전에 거절된 것만 다룬다.
    if (err && String(err.message || '') === 'cancelled') return;
    if (typeof onDone === 'function') onDone(false);
  });
  return true;
}

/**
 * 여러 건을 한꺼번에 바꿀 때 쓴다. 되돌리거나 건너뛰는 주문이 있으면 사유를 묻는 창을 띄운다.
 * @returns {boolean} 창을 띄웠으면 true. 그때 부르는 쪽은 상태를 따로 저장하지 않는다.
 */
function interceptBulkStatusChange(items, toStatus, handlers) {
  handlers = handlers || {};
  const to = String(toStatus || '').trim();
  if (!to || !Object.prototype.hasOwnProperty.call(RANK, to)) return false;
  const list = Array.isArray(items) ? items : [];
  const overrideItems = [];
  const normalIds = [];
  list.forEach(function (it) {
    const id = it && it.orderId != null ? String(it.orderId) : '';
    if (!id) return;
    const from = String((it && it.fromStage) || '').trim();
    if (!from || needsOverride(from, to)) overrideItems.push(it);
    else normalIds.push(id);
  });
  if (!overrideItems.length) return false;

  function done(ok) {
    if (typeof handlers.onDone === 'function') handlers.onDone(ok);
  }

  if (!canOverride()) {
    window.alert(forceMoveNotice(overrideItems[0].fromStage, to) + '\n관리자만 강제 변경할 수 있습니다.');
    done(false);
    return true;
  }
  if (!confirmForceMoveBulk(overrideItems.length, to)) {
    done(false);
    return true;
  }
  const overrideIds = overrideItems.map(function (it) { return it.orderId; });
  const fromStages = overrideItems.map(function (it) { return it.fromStage; });
  openModal({
    orderIds: overrideIds,
    fromStages: fromStages,
    toStage: to,
    bulk: true,
    skipReload: true,
    onSuccess: function () {
      if (normalIds.length && typeof handlers.applyNormal === 'function') {
        handlers.applyNormal(normalIds);
      } else {
        done(true);
        window.location.reload();
      }
    },
    onCancel: function () {
      done(false);
    }
  }).catch(function (err) {
    if (err && String(err.message || '') === 'cancelled') return;
    done(false);
  });
  return true;
}

function boot() {
  wireUi();
}

export function startStageOverride(): void {
  offer('FOMS_STAGE_OVERRIDE', {
    RANK: RANK,
    LABELS: LABELS,
    BLOCK_MSG: BLOCK_MSG,
    classifyMove: classifyMove,
    needsOverride: needsOverride,
    canOverride: canOverride,
    openModal: openModal,
    interceptStatusChange: interceptStatusChange,
    interceptBulkStatusChange: interceptBulkStatusChange,
    noteCurrentStage: noteCurrentStage,
    noteServerStage: noteServerStage,
    confirmForceMove: confirmForceMove,
    drawingWarningText: drawingWarningText,
    asOverlayKeptText: asOverlayKeptText,
    closeItemsText: closeItemsText,
    wireUi: wireUi
  }, { forOldScripts: true });

  if (!window.__FOMS_STAGE_OVERRIDE_BOUND) {
    window.__FOMS_STAGE_OVERRIDE_BOUND = true;
    document.addEventListener('DOMContentLoaded', boot);
    document.addEventListener('foms:main-content-swapped', boot);
    document.addEventListener('foms:erp-shell-fragment-swapped', boot);
  }
  boot();
}
