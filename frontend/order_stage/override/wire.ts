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
// 서버에 **저장된** 본공정 단계. override API 는 DB 값과 비교하므로, 폼 select 의
// 미저장 미리보기(발주사·실측일 동기화가 앞당겨 표시)를 base 로 쓰면 서버가
// "현재와 동일한 단계" 로 판정해 400 이 난다. 저장/재조회 때만 갱신한다.
let _serverStage = '';

function noteCurrentStage(code) {
  const next = String(code || '').trim();
  if (next) _guardLastOk = next;
}

/**
 * 서버에 저장된 단계를 기록한다(GET /structured · 저장 성공 · override 성공).
 * @param {string} code 저장된 단계 코드. 빈 값이면 무시(신규 draft 등).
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
    // 취소/ESC/배경 클릭 → pending 정리 + 드롭다운 원복(onCancel/onDone false)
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
      // AS 경로는 기존 asReceiveModal 이 담당
      if (next === 'AS_RECEIVED' || next === 'AS_COMPLETED' || next === 'AS') {
        _guardLastOk = next;
        return;
      }
      // 저장된 단계로 되돌리는 선택은 서버 상태 변경이 아니다(미저장 미리보기 취소).
      // 여기서 override API 를 부르면 서버가 same 으로 400 을 던진다.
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
 * 대시보드 status-dropdown 용: 역행/스킵이면 override 모달, 아니면 false.
 * @returns {boolean} true면 호출측이 일반 update_order_status 를 건너뛴다.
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
    // hide.bs.modal 취소는 onCancel 으로 이미 처리. 그 외 early reject 만.
    if (err && String(err.message || '') === 'cancelled') return;
    if (typeof onDone === 'function') onDone(false);
  });
  return true;
}

/**
 * 그리드 일괄 적용: 역행/스킵 대상은 강제 변경 모달, 인접 전진은 호출측 bulk_update.
 * @returns {boolean} true면 호출측이 일반 bulk_update 를 건너뛴다.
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
