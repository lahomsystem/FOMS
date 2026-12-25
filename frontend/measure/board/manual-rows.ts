/** 손으로 넣은 줄을 표에 끼우고 브라우저에 남긴다. */

import { createManualRowElement, scrapeManualRow } from './manual-row-element';
import type { ManualFields } from './manual-row-element';

/** 브라우저에 남긴 손 줄 하나. */
type StoredRow = { id?: string; manualSeq?: number; afterAnchorOrderId?: string; fields?: ManualFields };

let manualSeqCounter = 0;
let tbodyRef: HTMLElement | null = null;
let selectedDateRef = '';

const BOUNDARY_TOL_PX = 6;

function storageKey(date: string): string {
    return 'erpMeasurementManualRows_v1_' + (date || 'nodate');
}

function removeGapRows(tbody: HTMLElement): void {
    tbody.querySelectorAll('tr.measurement-gap-row').forEach(function (r) {
        r.remove();
    });
}

/** el 바로 아래에서 belongs 인 줄이 이어지는 데까지 내려간 마지막 줄. */
function lastOfRun(el: HTMLElement, belongs: (tr: HTMLElement) => boolean): HTMLElement {
    let last = el;
    let next = el.nextElementSibling as HTMLElement | null;
    while (next && belongs(next)) {
        last = next;
        next = next.nextElementSibling as HTMLElement | null;
    }
    return last;
}

function findBlockEndForAnchor(tbody: HTMLElement, afterOrderId: string | undefined): Element | null {
    const oid = afterOrderId || '';
    const main = Array.from(tbody.querySelectorAll<HTMLElement>('tr.measurement-row:not(.measurement-row-manual)'))
        .filter((tr) => tr.dataset.orderId === oid)
        .pop();
    if (!main) return tbody.lastElementChild;
    const next = main.nextElementSibling as HTMLElement | null;
    const detail = next?.classList.contains('measurement-detail-row') && next.dataset.orderId === oid ? next : null;
    // 동행 전달 줄(같은 기준 실측)은 실측 블록의 일부 — 수기 행은 그 아래에 붙인다.
    const deliveryEnd = lastOfRun(detail ?? main,
        (tr) => tr.classList.contains('meas-sd-row') && tr.dataset.refOrderId === oid);
    return lastOfRun(deliveryEnd,
        (tr) => tr.classList.contains('measurement-row-manual') && tr.dataset.afterAnchorOrderId === oid);
}

function insertAfter(anchor: Element | null, node: Element): void {
    if (!anchor || !anchor.parentNode) return;
    if (anchor.nextSibling) {
        anchor.parentNode.insertBefore(node, anchor.nextSibling);
    } else {
        anchor.parentNode.appendChild(node);
    }
}

/** 지금 표의 손 줄을 브라우저에 남긴다. 표를 아직 잇지 않았으면 아무것도 하지 않는다. */
export function persistManualRows(): void {
    if (!tbodyRef) return;
    const rows: StoredRow[] = [];
    tbodyRef.querySelectorAll<HTMLElement>('tr.measurement-row-manual').forEach(function (tr) {
        rows.push({
            id: tr.dataset.manualId,
            manualSeq: parseInt(tr.dataset.manualSeq ?? '', 10) || 0,
            afterAnchorOrderId: tr.dataset.afterAnchorOrderId || '',
            fields: scrapeManualRow(tr)
        });
    });
    try {
        localStorage.setItem(storageKey(selectedDateRef), JSON.stringify(rows));
    } catch (e) {
        console.warn('수동 행 로컬 저장 실패:', e);
    }
}

/** 손 줄마다 바로 위 주문이 무엇인지 다시 적는다. */
export function recomputeManualAnchors(): void {
    if (!tbodyRef) return;
    let lastReal = '';
    (Array.from(tbodyRef.children) as HTMLElement[]).forEach(function (tr) {
        if (tr.classList.contains('measurement-row') && !tr.classList.contains('measurement-row-manual')) {
            lastReal = tr.dataset.orderId || '';
        }
        if (tr.classList.contains('measurement-row-manual')) {
            tr.dataset.afterAnchorOrderId = lastReal;
        }
    });
}

/** 메인 행 바로 아래 상세 행(같은 주문) — 이 둘 사이는 삽입 금지(정렬 페어 유지). */
function isMainDetailPair(prev: HTMLElement, next: HTMLElement): boolean {
    if (!prev.classList.contains('measurement-row') || prev.classList.contains('measurement-row-manual')) {
        return false;
    }
    if (!next.classList.contains('measurement-detail-row')) return false;
    return (prev.dataset.orderId || '') === (next.dataset.orderId || '');
}

function visibleDataRows(tbody: HTMLElement): HTMLElement[] {
    return (Array.from(tbody.children) as HTMLElement[]).filter(function (tr) {
        if (tr.tagName !== 'TR') return false;
        if (tr.classList.contains('measurement-gap-row')) return false;
        if (tr.offsetParent === null) return false;
        return true;
    });
}

function anchorOrderIdAfterPrev(prevTr: HTMLElement): string {
    if (prevTr.classList.contains('measurement-row-manual')) {
        return prevTr.dataset.afterAnchorOrderId || '';
    }
    return prevTr.dataset.orderId || '';
}

/** 두 줄이 맞닿은 자리(또는 벌어진 틈)를 눌렀나. */
function isOnBoundary(prev: HTMLElement, next: HTMLElement, clientY: number): boolean {
    const lo = prev.getBoundingClientRect().bottom;
    const hi = next.getBoundingClientRect().top;
    const mid = hi < lo ? lo : (lo + hi) / 2;
    return Math.abs(clientY - mid) <= BOUNDARY_TOL_PX
        || (clientY >= lo - BOUNDARY_TOL_PX && clientY <= hi + BOUNDARY_TOL_PX);
}

function tryInsertAtRowBoundaryClick(tbody: HTMLElement, clientX: number, clientY: number): boolean {
    const table = tbody.closest('table');
    if (!table) return false;
    const tRect = table.getBoundingClientRect();
    if (clientX < tRect.left || clientX > tRect.right) return false;

    const rows = visibleDataRows(tbody);
    const above = rows.find((prev, i) => {
        const next = rows[i + 1];
        return next && !isMainDetailPair(prev, next) && isOnBoundary(prev, next, clientY);
    });
    if (!above) return false;

    manualSeqCounter += 1;
    insertAfter(above, createManualRowElement({}, { seq: manualSeqCounter, afterOrderId: anchorOrderIdAfterPrev(above) }));
    return true;
}

function loadStored(): StoredRow[] {
    try {
        const raw = localStorage.getItem(storageKey(selectedDateRef));
        return raw ? JSON.parse(raw) as StoredRow[] : [];
    } catch {
        return [];
    }
}

function restoreFromStorage(tbody: HTMLElement): void {
    const list = loadStored();
    if (!list.length) return;
    manualSeqCounter = Math.max(manualSeqCounter, ...list.map((r) => r.manualSeq || 0));

    list.sort(function (a, b) {
        const ao = a.afterAnchorOrderId || '';
        const bo = b.afterAnchorOrderId || '';
        if (ao !== bo) return ao.localeCompare(bo);
        return (a.manualSeq || 0) - (b.manualSeq || 0);
    });

    list.forEach(function (rec) {
        const tr = createManualRowElement(rec.fields || {},
            { id: rec.id, seq: rec.manualSeq || 0, afterOrderId: rec.afterAnchorOrderId });
        insertAfter(findBlockEndForAnchor(tbody, rec.afterAnchorOrderId), tr);
    });
}

function deleteManualRow(tr: Element | null): boolean {
    if (!tr || !window.confirm('이 수동 행을 삭제할까요?')) return false;
    tr.remove();
    return true;
}

/** 손 줄을 되살리고, 줄 사이를 눌러 넣기 · 지우기를 잇는다. resort 는 담당자 차례로 다시 세우는 일이다. */
export function startManualRows(tbody: HTMLElement, selectedDate: string, resort: () => void): void {
    tbodyRef = tbody;
    selectedDateRef = selectedDate;

    /* 캡처 단계: 행 경계 클릭이 표 안 글 고치기(버블)보다 먼저 처리되도록 */
    tbody.addEventListener('click', function (e) {
        const target = e.target as Element;
        const del = target.closest('.measurement-manual-delete');
        if (del) {
            e.preventDefault();
            if (!deleteManualRow(del.closest('tr.measurement-row-manual'))) return;
        } else {
            if (target.closest('a, button, input, textarea, select, .measurement-chevron')) return;
            if (!tryInsertAtRowBoundaryClick(tbody, e.clientX, e.clientY)) return;
            e.preventDefault();
            e.stopPropagation();
        }
        persistManualRows();
        resort();
    }, true);

    removeGapRows(tbody);
    restoreFromStorage(tbody);
    resort();
}
