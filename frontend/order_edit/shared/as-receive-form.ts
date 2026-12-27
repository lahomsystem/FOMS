/** AS 접수 창의 칸과 단추를 묶는다. */
import { applyExistingBillingLock, startBilling, syncBillingUi } from './as-receive-billing';
import type { BillingParts } from './as-receive-billing';
import { savedAsContent } from './as-receive';
import { erpRenderAsReceiveFilePreview } from './as-receive-files';
import { bindOpenButtons } from './as-receive-open';
import { sendAsReceive } from './as-receive-send';
import type { SendParts } from './as-receive-send';
import { erpFocusWithoutScroll } from './save';

const MONTH_MS = 1000 * 60 * 60 * 24 * 30.44;

/** 한 번 묶은 창. 같은 창에 두 번 묶으면 접수가 두 번 간다. */
const boundModals = new WeakSet<Element>();

function monthsSinceInstall(): number | null {
    // 시공일 칸에는 날짜가 여러 개 들어갈 수 있다. 가장 늦은 날부터 센다.
    const raw = document.querySelector<HTMLInputElement>('#erp-construction-date')?.value || '';
    const last = raw.match(/\d{4}-\d{2}-\d{2}/g)?.sort().pop();
    const since = new Date(`${last}T00:00:00`).getTime();
    return Number.isNaN(since) ? null : Math.max(0, Math.floor((Date.now() - since) / MONTH_MS));
}

function refreshSinceBadge(badge: HTMLElement | null): void {
    if (!badge) return;
    const months = monthsSinceInstall();
    if (months !== null) badge.textContent = `시공 후 ${months}개월 경과`;
    badge.classList.toggle('d-none', months === null);
}

function bindFiles(filesEl: HTMLInputElement | null): void {
    if (!filesEl || !document.getElementById('as-receive-preview')) return;
    filesEl.addEventListener('change', function () {
        window.__erpAsReceiveClipboardFiles = []; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
        erpRenderAsReceiveFilePreview(Array.from(filesEl.files || []));
    });
}

/** 재접수 창은 빈 칸으로 열리고, 지난 증상은 단추를 눌러야 들어온다. */
function bindPreviousContent(contentEl: HTMLTextAreaElement | null): void {
    if (!contentEl) return;
    const clearBtn = document.getElementById('as-receive-clear-content');
    const hint = document.getElementById('as-receive-load-hint');
    const put = (text: string, loaded: boolean): void => {
        contentEl.value = text;
        clearBtn?.classList.toggle('d-none', !loaded);
        hint?.classList.toggle('d-none', !loaded);
        erpFocusWithoutScroll(contentEl);
    };
    document.getElementById('as-receive-load-prev')?.addEventListener('click', () => put(savedAsContent(), true));
    clearBtn?.addEventListener('click', () => put('', false));
}

/** 접수하지 않고 닫으면 단계 칸을 열기 전 값으로 돌린다. */
function restoreStage(): void {
    if (window.__erpAsReceiveSubmitted !== true) {
        const stageEl = document.querySelector<HTMLSelectElement>('#erp-workflow-stage');
        const prev = (window.__erpAsReceivePreviousStage || '').trim();
        if (stageEl && prev) stageEl.value = prev;
    }
    window.__erpAsReceiveSubmitted = false; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
}

function bindModal(modalEl: HTMLElement | null, billing: BillingParts): void {
    if (!modalEl) return;
    const badge = document.getElementById('as-receive-since-badge');
    modalEl.addEventListener('shown.bs.modal', function () {
        applyExistingBillingLock(billing);
        syncBillingUi(billing);
        refreshSinceBadge(badge);
    });
    modalEl.addEventListener('hidden.bs.modal', restoreStage);
}

/** 화면이 뜰 때마다 부른다. 새로 그려진 창과 단추만 묶는다. */
export function initAsReceiveModal(): void {
    bindOpenButtons();
    const modal = document.getElementById('asReceiveModal');
    if (modal) {
        if (boundModals.has(modal)) return;
        boundModals.add(modal);
    }
    const parts: SendParts = {
        modal,
        content: document.querySelector<HTMLTextAreaElement>('#as-receive-content'),
        files: document.querySelector<HTMLInputElement>('#as-receive-files'),
        amount: document.querySelector<HTMLInputElement>('#as-receive-amount'),
    };
    const billing: BillingParts = {
        amountWrap: document.getElementById('as-receive-amount-wrap'),
        amount: parts.amount,
        lockedNote: document.getElementById('as-receive-billing-locked-note'),
    };
    startBilling(billing);
    bindFiles(parts.files);
    bindPreviousContent(parts.content);
    bindModal(modal, billing);
    const submitBtn = document.querySelector<HTMLButtonElement>('#as-receive-submit-btn');
    submitBtn?.addEventListener('click', () => void sendAsReceive(parts, submitBtn));
}
