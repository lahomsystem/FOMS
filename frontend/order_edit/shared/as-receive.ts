/** AS 접수 창을 열고 새 접수인지 이어 받기인지 맞춘다. */
import {
  erpAsReceiveWorkersKept,
  erpLoadAsReceiveWorkerOptions,
  erpRenderAsReceivePrevCycle,
} from './as-receive-workers';
import { erpResolveCurrentOrderId } from './order-id';

/**
 * AS 접수 창의 '도면팀에 정확한 도면 부탁' 줄(완료 주문 AS 도면 흐름 1)을 맞춘다.
 * 시공이 끝난 주문(CS·완료)에서만 보이고, 이미 열린 AS 도면이 있으면 체크 대신 안내만 보인다.
 * 설계서 docs/specs/2026-11-11-as-drawing-after-completion_SPEC.md §4.1.
 */
function erpRefreshAsDrawingRequest() {
    const wrap = document.getElementById('as-receive-drawing-wrap');
    if (!wrap) return;
    const sd = window.__erpLastStructuredData || {};
    const stage = String((sd.workflow && sd.workflow.stage) || '').trim().toUpperCase();
    const asStage = stage === 'CS' || stage === 'COMPLETED' || stage === '완료';
    const openStatuses = ['WAITING', 'IN_PROGRESS', 'TRANSFERRED', 'RETURNED'];
    const alreadyOpen = openStatuses.indexOf(String(sd.as_drawing_status || '')) >= 0;
    wrap.classList.toggle('d-none', !asStage);
    const box = document.getElementById('as-receive-drawing-request');
    const memoWrap = document.getElementById('as-receive-drawing-memo-wrap');
    const openNote = document.getElementById('as-receive-drawing-open-note');
    if (box) {
        box.checked = false;
        box.disabled = alreadyOpen;
        box.closest('.form-check')?.classList.toggle('d-none', alreadyOpen);
    }
    if (memoWrap) memoWrap.classList.add('d-none');
    if (openNote) openNote.classList.toggle('d-none', !alreadyOpen);
    const memo = document.getElementById('as-receive-drawing-memo');
    if (memo) memo.value = '';
    if (box && box.dataset.erpAsDrawingBound !== '1') {
        box.dataset.erpAsDrawingBound = '1';
        box.addEventListener('change', function () {
            if (memoWrap) memoWrap.classList.toggle('d-none', !box.checked);
        });
    }
}

/**
 * AS 접수 모달이 열릴 세 모드 중 하나를 고른다.
 *
 * 판정은 서버 payload(``as_cycle.cycle_status``)로만 한다. 화면이 ``order.status`` 같은
 * 상태 문자열을 따로 해석하면 서버 분기(as_orders.py:565-573 — 열린 건이면 기록 갱신,
 * 아니면 새 건 발급)와 어긋나 "새 건인 줄 알았는데 갱신됐다"가 난다.
 *
 * @param {{reregister: boolean}} options - 호출자가 준 힌트(payload 가 건을 못 찾을 때만 쓰인다).
 * @returns {{mode: string, cycleNo: number, lastClosed: (Object|null)}}
 *   mode 는 'new'(최초 접수) · 'edit'(열린 건 접수 수정) · 'reintake'(완료 뒤 새 건),
 *   cycleNo 는 이번 모달이 다루는 건의 순번, lastClosed 는 지난 종결 건 요약.
 */
function erpResolveAsReceiveMode(options = {}) {
    const cycle = window.__erpAsCycle || null;
    const status = String((cycle && cycle.cycle_status) || 'NONE');
    const lastClosed = (cycle && cycle.last_closed_cycle && typeof cycle.last_closed_cycle === 'object')
        ? cycle.last_closed_cycle
        : null;
    if (status === 'RECEIVED' || status === 'IN_PROGRESS') {
        return { mode: 'edit', cycleNo: Number((cycle && cycle.cycle_no) || 0), lastClosed: lastClosed };
    }
    if (status === 'COMPLETED' || lastClosed) {
        return { mode: 'reintake', cycleNo: Number((lastClosed && lastClosed.ordinal) || 0) + 1, lastClosed: lastClosed };
    }
    // as_lifecycle 이 없는 레거시 AS 주문: payload 로는 못 가른다 — 버튼이 준 힌트로 간다.
    return options.reregister === true
        ? { mode: 'edit', cycleNo: 0, lastClosed: null }
        : { mode: 'new', cycleNo: 1, lastClosed: null };
}

/**
 * 이번 접수에서 비용 판정을 다시 시드할 수 있는가(= 세그먼트를 열어도 되는가).
 *
 * 서버는 ``reseed_billing = new_cycle and _prior_cycle_billing_sealed(sd)`` 로만 재시드한다
 * (as_orders.py). 봉인이 없는 레거시 주문에서 화면만 열면 사용자가 고른 값이 조용히 버려져
 * "골랐는데 저장 안 됨"이 된다 — 그래서 봉인 여부(billing_text)까지 같이 본다.
 *
 * @returns {boolean} 세그먼트를 열어도 되면 true.
 */
export function erpAsReceiveCanReseedBilling() {
    if (window.__erpAsReceiveMode !== 'reintake') return false;
    const lastClosed = window.__erpAsCycle && window.__erpAsCycle.last_closed_cycle;
    return !!(lastClosed && lastClosed.billing_text);
}

/**
 * 접수 모달 안의 조건부 블록 하나를 켜고 끈다.
 *
 * @param {string} id - 대상 엘리먼트 id.
 * @param {boolean} show - 보일지 여부.
 * @returns {void}
 */
function erpToggleAsReceiveBlock(id, show) {
    const el = document.getElementById(id);
    if (el) el.classList.toggle('d-none', !show);
}

function erpApplyAsReceiveMode(mode, lastClosed, keepDraft) {
    const isReintake = mode === 'reintake';
    erpToggleAsReceiveBlock('as-receive-same-cycle-note', mode === 'edit');
    erpToggleAsReceiveBlock('as-receive-hard-warn', isReintake);
    erpToggleAsReceiveBlock('as-receive-prefill-tools', isReintake);
    erpToggleAsReceiveBlock('as-receive-recurrence-wrap', isReintake && !!lastClosed);
    // 시공 잘못 표시는 새 건에만 붙는다 — 열린 건을 고쳐 쓰는 모드에서는 숨긴다.
    erpToggleAsReceiveBlock('as-receive-fault-wrap', mode !== 'edit');
    // AS 기사 고르기는 새 접수에만 — 열린 건을 고치는 창에서는 기사를 여기서 바꾸지 않는다(시공 담당자 칸).
    // 시공이 남은 단계도 숨긴다 — 골라도 서버가 적지 않으니 고른 척만 하게 된다.
    erpToggleAsReceiveBlock('as-receive-worker-wrap', mode !== 'edit' && !erpAsReceiveWorkersKept());
    erpToggleAsReceiveBlock('as-receive-clear-content', false);
    erpToggleAsReceiveBlock('as-receive-load-hint', false);
    erpRenderAsReceivePrevCycle(isReintake ? lastClosed : null);
    if (keepDraft) return;
    const recurEl = document.getElementById('as-receive-recurrence');
    if (recurEl) recurEl.checked = false;
    const faultEl = document.getElementById('as-receive-installer-fault');
    if (faultEl) faultEl.checked = false;
    if (!isReintake) return;
    // 새 건은 지난 건 판정·금액을 물려받지 않는다 — 기본값(무상 추정)에서 다시 고른다.
    document.querySelectorAll('input[name="as-receive-billing"]').forEach(function (r) {
        r.checked = (r.value === 'free');
    });
    const amountEl = document.getElementById('as-receive-amount');
    if (amountEl) amountEl.value = '';
}

/**
 * URL 의 ``as_reintake=1`` 딥링크를 1회 소비해 AS 재접수 모달을 자동으로 연다.
 *
 * AS 대시보드 완료 탭의 '재접수' 버튼이 이 링크로 들어온다. 모드는 URL 이 아니라
 * ``as_cycle`` payload 가 정한다 — 링크를 눌러 오는 사이 다른 사람이 그 건을 다시 열었다면
 * 화면이 "새 건"이라고 거짓말하면 안 된다. 파라미터는 연 직후 지워 새로고침 재오픈을 막는다.
 *
 * @returns {boolean} 모달을 열었으면 true.
 */
export function erpMaybeOpenAsReintakeFromUrl() {
    let params;
    try {
        params = new URLSearchParams(window.location.search || '');
    } catch (e) {
        return false;
    }
    if (params.get('as_reintake') !== '1') return false;
    params.delete('as_reintake');
    const qs = params.toString();
    try {
        window.history.replaceState(
            null, '', `${window.location.pathname}${qs ? `?${qs}` : ''}${window.location.hash || ''}`);
    } catch (e) {
        // history 접근이 막힌 브라우저 모드에서도 모달 자체는 열어야 한다.
    }
    const previousStage = (window.__erpLastStructuredData?.workflow?.stage || '').trim();
    return erpOpenAsReceiveModal(erpResolveCurrentOrderId(), previousStage);
}

/**
 * Open the shared AS reception modal without mutating the main workflow stage.
 * Active AS corrections reuse the same endpoint, which preserves the cycle and history.
 */
export function erpOpenAsReceiveModal(targetId, previousStage, options = {}) {
    const modalEl = document.getElementById('asReceiveModal');
    if (!modalEl || !targetId || targetId <= 0) return false;

    window.__erpAsReceivePreviousStage = (previousStage || '').trim();
    window.__erpAsReceiveTargetId = targetId;
    window.__erpAsReceiveSubmitted = false;

    const contentEl = document.getElementById('as-receive-content');
    const filesEl = document.getElementById('as-receive-files');
    const previewEl = document.getElementById('as-receive-preview');
    const titleEl = document.getElementById('asReceiveModalLabel');
    const submitBtn = document.getElementById('as-receive-submit-btn');
    const isReregister = options.reregister === true;
    // 모드 정본은 서버 payload 다(erpResolveAsReceiveMode). isReregister 는 payload 가
    // 건을 못 찾는 레거시 주문에서만 갈림길이 된다.
    const modeInfo = erpResolveAsReceiveMode({ reregister: isReregister });
    const mode = modeInfo.mode;
    const isReintake = mode === 'reintake';
    const isEdit = mode === 'edit';
    window.__erpAsReceiveMode = mode;
    erpRefreshAsDrawingRequest();
    erpLoadAsReceiveWorkerOptions();
    // 접수 전 닫힌 창(빈 곳 클릭·취소·X)은 쓰던 글·사진·동영상·비용 선택을 그대로 둔다.
    // 같은 주문·같은 모드로 다시 열면 이어 쓰고, 접수에 성공해야만 비운다(사용자 11-09).
    const draftKey = `${targetId}:${mode}`;
    const keepDraft = window.__erpAsReceiveDraftKey === draftKey;
    window.__erpAsReceiveDraftKey = draftKey;

    if (contentEl && !keepDraft) {
        // D4: 새 건은 지난 증상을 절대 미리 채우지 않는다 — 채워 두면 그게 이번 건의
        // 접수 원문으로 굳어 "저번 증상으로 새 AS 가 열린" 기록이 남는다.
        if (contentEl.dataset.defaultPlaceholder === undefined) {
            contentEl.dataset.defaultPlaceholder = contentEl.placeholder || '';
        }
        contentEl.value = isReintake
            ? ''
            : (window.__erpLastStructuredData?.shipment?.as_content || '').trim();
        contentEl.placeholder = isReintake
            ? '이번에 생긴 문제를 적어주세요'
            : contentEl.dataset.defaultPlaceholder;
    }
    if (!keepDraft) {
        const workerEl = document.getElementById('as-receive-worker-names');
        if (workerEl) workerEl.value = ''; // 창을 열 때는 비워 둔다 — 본 시공자를 미리 넣으면 그냥 누른 접수가 전부 본 시공자 몫이 된다
        if (filesEl) filesEl.value = '';
        window.__erpAsReceiveClipboardFiles = [];
        if (previewEl && previewEl._asOrder) previewEl._asOrder.clear();
        else if (previewEl) previewEl.innerHTML = '';
    }
    if (titleEl) {
        // 건 배지는 2번째부터만 붙인다(1번째 AS 는 소음 — as_cycle_view 표시 규약).
        const badge = modeInfo.cycleNo >= 2
            ? ` <span class="foms-as-cycle-badge">${modeInfo.cycleNo}번째 AS</span>`
            : '';
        titleEl.innerHTML = isReintake
            ? `<i class="fas fa-redo text-primary"></i> ${modeInfo.cycleNo}번째 AS 접수${badge}`
            : '<i class="fas fa-exclamation-circle text-warning"></i> '
                + (isEdit ? `AS 접수 수정${badge}` : 'AS 접수');
    }
    if (submitBtn) {
        submitBtn.innerHTML = isReintake
            ? `<i class="fas fa-redo"></i> ${modeInfo.cycleNo}번째 AS 접수하기`
            : '<i class="fas fa-check"></i> '
                + (isEdit ? '수정 내용 저장' : 'AS 접수 확인');
    }
    erpApplyAsReceiveMode(mode, modeInfo.lastClosed, keepDraft);
    // 새로고침 뒤 처음 여는 창이면 브라우저에 남긴 초안을 되살린다(as-receive-draft.js).
    if (!keepDraft && window.fomsAsReceiveDraft) window.fomsAsReceiveDraft.restore(targetId, mode);

    const shipWrapEl = document.getElementById('as-receive-shipping-wrap');
    const shipDateEl = document.getElementById('as-receive-shipping-date');
    const isRegionalNow = document.getElementById('erp-regional-order')?.checked === true;
    if (shipWrapEl) shipWrapEl.classList.toggle('d-none', !isRegionalNow);
    if (shipDateEl) {
        shipDateEl.value = isRegionalNow ? (window.__erpShippingScheduledDate || '') : '';
    }

    bootstrap.Modal.getOrCreateInstance(modalEl).show();
    return true;
}
