/** AS 접수 창을 열고 새 접수인지, 고치는 접수인지, 재접수인지에 맞춰 칸을 보이고 숨긴다. */
import { html, setHtml } from '../../shell/html';
import { ask } from '../../shell/hub';
import { showModal } from '../../shell/shared-scripts';
import { asReceivePreviewBox } from './as-receive-files';
import {
  erpAsReceiveWorkersKept,
  erpLoadAsReceiveWorkerOptions,
  erpRenderAsReceivePrevCycle,
} from './as-receive-workers';
import type { ClosedAsCycle } from './as-receive-workers';
import { erpResolveCurrentOrderId } from './order-id';

/** 처음 접수 · 열린 접수 고치기 · 끝난 뒤 다시 접수. */
type ReceiveMode = 'new' | 'edit' | 'reintake';

interface AsCycle {
    cycle_status?: string | null;
    cycle_no?: number | string | null;
    last_closed_cycle?: ClosedAsCycle | null;
}

interface ModeInfo {
    mode: ReceiveMode;
    /** 이 창이 다루는 AS 가 몇 번째인지. */
    cycleNo: number;
    lastClosed: ClosedAsCycle | null;
}

interface OpenOptions {
    /** 'AS 접수 수정' 단추로 열었다. */
    reregister?: boolean;
}

declare global {
    interface Window {
        __erpAsCycle?: AsCycle | null;
        __erpAsReceiveClipboardFiles?: File[];
        __erpAsReceiveDraftKey?: string;
        __erpAsReceiveMode?: string;
        __erpAsReceivePreviousStage?: string;
        __erpAsReceiveSubmitted?: boolean;
        __erpAsReceiveTargetId?: number;
        __erpShippingScheduledDate?: string | null;
        __erpStructuredLoadSucceeded?: boolean;
    }
}

const inputById = (id: string) => document.querySelector<HTMLInputElement>(`#${id}`);

/** 화면이 들고 있는 지금 단계. */
export function savedStage(): string {
    return (window.__erpLastStructuredData?.workflow?.stage || '').trim();
}

/** 화면이 들고 있는 지난 접수 내용. */
export function savedAsContent(): string {
    return (window.__erpLastStructuredData?.shipment?.as_content || '').trim();
}

/** 부탁 체크를 켤 때만 메모 칸을 보인다. 체크 칸마다 한 번만 묶는다. */
function bindDrawingMemo(box: HTMLInputElement, memoWrap: HTMLElement | null): void {
    if (box.dataset.erpAsDrawingBound === '1') return;
    box.dataset.erpAsDrawingBound = '1';
    box.addEventListener('change', function () {
        memoWrap?.classList.toggle('d-none', !box.checked);
    });
}

/**
 * '도면팀에 정확한 도면 부탁' 줄을 맞춘다.
 * 시공이 끝난 주문에서만 보이고, 이미 열린 AS 도면이 있으면 체크 대신 안내만 보인다.
 */
function erpRefreshAsDrawingRequest(): void {
    const wrap = document.getElementById('as-receive-drawing-wrap');
    if (!wrap) return;
    const drawingStatus = String(window.__erpLastStructuredData?.as_drawing_status || '');
    const alreadyOpen = ['WAITING', 'IN_PROGRESS', 'TRANSFERRED', 'RETURNED'].includes(drawingStatus);
    wrap.classList.toggle('d-none', !['CS', 'COMPLETED', '완료'].includes(savedStage().toUpperCase()));
    const box = inputById('as-receive-drawing-request');
    const memoWrap = document.getElementById('as-receive-drawing-memo-wrap');
    if (box) {
        box.checked = false;
        box.disabled = alreadyOpen;
        box.closest('.form-check')?.classList.toggle('d-none', alreadyOpen);
        bindDrawingMemo(box, memoWrap);
    }
    memoWrap?.classList.add('d-none');
    erpToggleAsReceiveBlock('as-receive-drawing-open-note', alreadyOpen);
    const memo = inputById('as-receive-drawing-memo');
    if (memo) memo.value = '';
}

/**
 * 창을 어떤 모드로 열지 고른다. 주문 상태 글자가 아니라 서버가 준 AS 상태만 본다.
 * 화면이 따로 판단하면 새 접수인 줄 알고 눌렀는데 열린 접수가 고쳐지는 일이 생긴다.
 */
function erpResolveAsReceiveMode(options: OpenOptions): ModeInfo {
    const cycle = window.__erpAsCycle;
    const status = String(cycle?.cycle_status || 'NONE');
    const closed = cycle?.last_closed_cycle;
    const lastClosed = closed && typeof closed === 'object' ? closed : null;
    if (status === 'RECEIVED' || status === 'IN_PROGRESS') {
        return { mode: 'edit', cycleNo: Number(cycle?.cycle_no || 0), lastClosed };
    }
    if (status === 'COMPLETED' || lastClosed) {
        return { mode: 'reintake', cycleNo: Number(lastClosed?.ordinal || 0) + 1, lastClosed };
    }
    // AS 상태가 적히지 않은 옛 주문은 누른 단추로 가른다.
    return options.reregister === true
        ? { mode: 'edit', cycleNo: 0, lastClosed: null }
        : { mode: 'new', cycleNo: 1, lastClosed: null };
}

/**
 * 무상 · 유상을 다시 고를 수 있는지 본다. 끝난 AS 에 비용이 적혀 있을 때만 서버가 새로 고른 값을 받는다.
 * 그 밖에 칸을 열어 두면 골라도 저장되지 않는다.
 */
export function erpAsReceiveCanReseedBilling(): boolean {
    if (window.__erpAsReceiveMode !== 'reintake') return false;
    return !!window.__erpAsCycle?.last_closed_cycle?.billing_text;
}

function erpToggleAsReceiveBlock(id: string, show: boolean): void {
    document.getElementById(id)?.classList.toggle('d-none', !show);
}

function uncheck(id: string): void {
    const box = inputById(id);
    if (box) box.checked = false;
}

/** 모드에 맞는 칸만 보인다. 창을 열 때마다 다시 맞춘다. */
function erpApplyAsReceiveMode(mode: ReceiveMode, lastClosed: ClosedAsCycle | null, keepDraft: boolean): void {
    const isReintake = mode === 'reintake';
    erpToggleAsReceiveBlock('as-receive-same-cycle-note', mode === 'edit');
    erpToggleAsReceiveBlock('as-receive-hard-warn', isReintake);
    erpToggleAsReceiveBlock('as-receive-prefill-tools', isReintake);
    erpToggleAsReceiveBlock('as-receive-recurrence-wrap', isReintake && !!lastClosed);
    // 시공 잘못 표시와 AS 기사는 새 접수에만 붙는다.
    erpToggleAsReceiveBlock('as-receive-fault-wrap', mode !== 'edit');
    erpToggleAsReceiveBlock('as-receive-worker-wrap', mode !== 'edit' && !erpAsReceiveWorkersKept());
    erpToggleAsReceiveBlock('as-receive-clear-content', false);
    erpToggleAsReceiveBlock('as-receive-load-hint', false);
    erpRenderAsReceivePrevCycle(isReintake ? lastClosed : null);
    if (keepDraft) return;
    uncheck('as-receive-recurrence');
    uncheck('as-receive-installer-fault');
    if (!isReintake) return;
    // 재접수는 지난 비용을 물려받지 않고 무상에서 다시 고른다.
    document.querySelectorAll<HTMLInputElement>('input[name="as-receive-billing"]').forEach(function (r) {
        r.checked = (r.value === 'free');
    });
    const amountEl = inputById('as-receive-amount');
    if (amountEl) amountEl.value = '';
}

/**
 * AS 화면의 '재접수' 단추는 주소에 `as_reintake=1` 을 달고 이 화면으로 온다. 그때 창을 바로 연다.
 * 새로고침할 때 또 열리지 않게 주소에서 지운다. 모드는 주소가 아니라 서버가 준 AS 상태로 고른다.
 */
export function erpMaybeOpenAsReintakeFromUrl(): boolean {
    const params = new URLSearchParams(window.location.search);
    if (params.get('as_reintake') !== '1') return false;
    params.delete('as_reintake');
    const qs = params.toString();
    try {
        window.history.replaceState(
            null, '', `${window.location.pathname}${qs ? `?${qs}` : ''}${window.location.hash || ''}`);
    } catch {
        // 주소를 못 고치게 막은 브라우저에서도 창은 열어야 한다.
    }
    return erpOpenAsReceiveModal(erpResolveCurrentOrderId(), savedStage());
}

function startContent(isReintake: boolean): void {
    const contentEl = document.querySelector<HTMLTextAreaElement>('#as-receive-content');
    if (!contentEl) return;
    contentEl.dataset.defaultPlaceholder ??= contentEl.placeholder || '';
    // 재접수에 지난 증상을 미리 채우면 그 글이 이번 접수 내용으로 남는다.
    contentEl.value = isReintake ? '' : savedAsContent();
    contentEl.placeholder = isReintake ? '이번에 생긴 문제를 적어주세요' : contentEl.dataset.defaultPlaceholder;
}

function startEmpty(isReintake: boolean): void {
    startContent(isReintake);
    // 원래 시공자를 미리 넣어 두면 그냥 누른 접수가 모두 그 사람 몫이 된다.
    const workerEl = inputById('as-receive-worker-names');
    if (workerEl) workerEl.value = '';
    const filesEl = inputById('as-receive-files');
    if (filesEl) filesEl.value = '';
    window.__erpAsReceiveClipboardFiles = []; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    const previewEl = asReceivePreviewBox();
    if (previewEl?._asOrder) previewEl._asOrder.clear();
    else if (previewEl) previewEl.innerHTML = '';
}

/** 창 제목과 보내기 단추의 글. 몇 번째인지는 두 번째 AS 부터 붙인다. */
function showModeWords({ mode, cycleNo }: ModeInfo): void {
    const badge = cycleNo >= 2 ? html` <span class="foms-as-cycle-badge">${cycleNo}번째 AS</span>` : '';
    const words = {
        reintake: {
            title: html`<i class="fas fa-redo text-primary"></i> ${cycleNo}번째 AS 접수${badge}`,
            button: html`<i class="fas fa-redo"></i> ${cycleNo}번째 AS 접수하기`,
        },
        edit: {
            title: html`<i class="fas fa-exclamation-circle text-warning"></i> AS 접수 수정${badge}`,
            button: html`<i class="fas fa-check"></i> 수정 내용 저장`,
        },
        new: {
            title: html`<i class="fas fa-exclamation-circle text-warning"></i> AS 접수`,
            button: html`<i class="fas fa-check"></i> AS 접수 확인`,
        },
    }[mode];
    const titleEl = document.getElementById('asReceiveModalLabel');
    if (titleEl) setHtml(titleEl, words.title);
    const submitBtn = document.getElementById('as-receive-submit-btn');
    if (submitBtn) setHtml(submitBtn, words.button);
}

/** 상차일 칸은 지방 주문에서만 보인다. */
function showShippingDate(): void {
    const isRegionalNow = inputById('erp-regional-order')?.checked === true;
    erpToggleAsReceiveBlock('as-receive-shipping-wrap', isRegionalNow);
    const shipDateEl = inputById('as-receive-shipping-date');
    if (shipDateEl) shipDateEl.value = isRegionalNow ? (window.__erpShippingScheduledDate || '') : '';
}

/**
 * AS 접수 창을 연다. 주문의 단계는 바꾸지 않는다.
 * 접수하지 않고 닫은 창을 같은 주문 · 같은 모드로 다시 열면 쓰던 글과 사진이 그대로 있다.
 */
export function erpOpenAsReceiveModal(
    targetId: number, previousStage?: string | null, options: OpenOptions = {},
): boolean {
    const modalEl = document.getElementById('asReceiveModal');
    if (!modalEl || !targetId || targetId <= 0) return false;

    window.__erpAsReceivePreviousStage = (previousStage || '').trim(); // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    window.__erpAsReceiveTargetId = targetId; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    window.__erpAsReceiveSubmitted = false; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다

    const modeInfo = erpResolveAsReceiveMode(options);
    const { mode } = modeInfo;
    window.__erpAsReceiveMode = mode; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    erpRefreshAsDrawingRequest();
    void erpLoadAsReceiveWorkerOptions();
    const draftKey = `${targetId}:${mode}`;
    const keepDraft = window.__erpAsReceiveDraftKey === draftKey;
    window.__erpAsReceiveDraftKey = draftKey; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다

    if (!keepDraft) startEmpty(mode === 'reintake');
    showModeWords(modeInfo);
    erpApplyAsReceiveMode(mode, modeInfo.lastClosed, keepDraft);
    // 새로고침한 뒤 처음 여는 창이면 브라우저에 남겨 둔 글을 되살린다.
    if (!keepDraft) {
        ask<{ restore: (id: number, mode: string) => void }>('fomsAsReceiveDraft')?.restore(targetId, mode);
    }
    showShippingDate();
    showModal(modalEl);
    return true;
}
