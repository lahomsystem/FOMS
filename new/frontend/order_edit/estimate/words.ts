/** 견적서에 쓰는 글과 값을 다듬는다. */
import { ask } from '../../shell/hub';
import { ERP_ORDER_ENABLED, ORDER_ID } from '../shared/order-id';
import { MOBILE_ESTIMATE_MQ } from './capture';

/** 견적서에 직접 넣거나 고친 품목 한 줄. */
export interface ManualRow {
    id: string;
    after_index: number;
    product_name: string;
    spec: string;
    color: string;
    quantity: string;
    amount: string;
    affects_total: boolean;
}

/** 손으로 고칠 수 있는 칸. */
export type ManualField = 'product_name' | 'spec' | 'color' | 'quantity' | 'amount';

/** 저장된 줄. 어떤 값이 들어 있을지 몰라 읽을 때 다듬는다. */
export type StoredRow = { [key in keyof ManualRow]?: unknown };

/** 견적서 품목 가운데 직접 넣은 줄을 가려 읽을 때 보는 칸. */
export interface EstimateItem extends StoredRow {
    source?: string;
    manual_row_id?: unknown;
    amount_raw?: unknown;
}

/** 주문에 저장된 견적서 칸. */
export interface EstimatePreview {
    manual_rows?: ManualRow[];
}

type ResetZoom = (modal: HTMLElement, bodyId: string, hooks: object) => void;

export function getOrderId() {
    if (typeof ORDER_ID !== 'undefined') return ORDER_ID;
    if (typeof window.ORDER_ID !== 'undefined') return window.ORDER_ID;
    const el = document.querySelector<HTMLElement>('[data-erp-order-id]');
    // 선택자가 이 속성이 있는 요소만 고른다.
    return el ? parseInt(el.dataset.erpOrderId!, 10) || 0 : 0;
}

export function isErpEnabled() {
    if (typeof ERP_ORDER_ENABLED !== 'undefined') return !!ERP_ORDER_ENABLED;
    if (typeof window.ERP_ORDER_ENABLED !== 'undefined') return !!window.ERP_ORDER_ENABLED;
    const el = document.getElementById('erp-order-config') || document.querySelector('[data-erp-order-enabled]');
    if (el) return String(el.getAttribute('data-erp-order-enabled') || '') === 'true';
    return false;
}

export function fmtMoney(num: unknown) {
    const n = Number(num);
    if (!Number.isFinite(n) || n === 0) return '₩0';
    return '₩' + Math.round(n).toLocaleString('ko-KR');
}

function _asText(value: unknown) {
    return value === null || value === undefined ? '' : String(value);
}

export function cloneManualRows(rows: StoredRow[] | null | undefined): ManualRow[] {
    return (rows || []).map(function (row) {
        return {
            id: _asText(row.id),
            after_index: Number.isInteger(Number(row.after_index)) ? Number(row.after_index) : -1,
            product_name: _asText(row.product_name),
            spec: _asText(row.spec),
            color: _asText(row.color),
            quantity: _asText(row.quantity),
            amount: _asText(row.amount),
            affects_total: row.affects_total === true
        };
    });
}

export function makeManualRowId() {
    return 'mr_' + Date.now().toString(36) + '_' + Math.random().toString(36).slice(2, 8);
}

export function fmtDate(dateStr: string | null | undefined) {
    if (!dateStr) return '-';
    const parts = String(dateStr).split('-');
    if (parts.length === 3) {
        // 세 토막일 때만 오는 자리라 둘째, 셋째 토막이 있다.
        return parts[0] + '년 ' + parseInt(parts[1]!, 10) + '월 ' + parseInt(parts[2]!, 10) + '일';
    }
    return dateStr;
}

export function todayStr() {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const dd = String(d.getDate()).padStart(2, '0');
    return y + '-' + m + '-' + dd;
}

export function setText(id: string, text: string | null | undefined) {
    const el = document.getElementById(id);
    if (el) el.textContent = text || '-';
}

export function showSection(id: string) {
    const el = document.getElementById(id);
    if (el) el.classList.remove('erp-est-hidden');
}

export function hideSection(id: string) {
    const el = document.getElementById(id);
    if (el) el.classList.add('erp-est-hidden');
}

export function isEmbeddedEstimate() {
    try {
        if (document.body && document.body.classList.contains('foms-edit-embedded')) {
            return true;
        }
        const qs = new URLSearchParams(window.location.search || '');
        return qs.get('embedded') === '1';
    } catch (_e) {
        return false;
    }
}

export function isMobileEstimateView() {
    // 태블릿 실측에서 틀 안에 띄운 화면(?embedded=1)은 폭이 992px 보다 좁아도 PC 견적서(700px)를 보인다.
    if (isEmbeddedEstimate()) {
        return false;
    }
    return typeof window.matchMedia === 'function'
        && window.matchMedia(MOBILE_ESTIMATE_MQ).matches;
}

/**
 * 아이폰 · 아이패드의 사파리 계열인지 본다.
 * 이 브라우저는 링크의 download 속성을 무시해 같은 탭에 그림을 열고, 그림을 뜨느라 기다린 뒤에
 * 코드로 누른 링크는 손으로 누른 것으로 치지 않아 내려받기가 되지 않는다.
 * 그래서 뜬 그림을 창에 띄우고 "길게 눌러 사진에 저장"하도록 안내한다.
 * 아이패드OS 13부터는 브라우저가 자신을 맥이라고 알려, 손가락이 몇 개까지 닿는지로 가려낸다.
 */
export function isIosLike() {
    const ua = navigator.userAgent || '';
    if (/iPad|iPhone|iPod/.test(ua)) return true;
    return navigator.platform === 'MacIntel'
        && typeof navigator.maxTouchPoints === 'number'
        && navigator.maxTouchPoints > 1;
}

export function ensureEstimatePreviewModalZoomReset() {
    const modalEl = document.getElementById('erpEstimatePreviewModal');
    if (!modalEl) return;
    ask<ResetZoom>('fomsBindAttachmentPreviewModalZoomReset')?.(modalEl, 'erp-estimate-preview-body', {});
}

/**
 * 뜬 그림의 주소(data: · blob:)를 PNG 파일로 바꾼다.
 *
 * 아이폰은 data: 주소의 그림을 길게 눌러도 사진 앱에 저장하지 못한다(메뉴에 '사진에 저장'이
 * 없거나 눌러도 저장이 안 된다). 공유 창을 거쳐야 사진 보관함에 들어가므로 파일로 바꿔 공유에 넘긴다.
 */
export function estimateImageToFile(imageUrl: string, filename?: string) {
    return fetch(imageUrl)
        .then(function (res) { return res.blob(); })
        .then(function (blob) {
            return new File([blob], filename || '견적서.png', {
                type: blob.type || 'image/png'
            });
        });
}

/** 이 브라우저가 파일 공유를 할 수 있는지 본다. 아이폰에서는 이 길로 사진 보관함에 저장한다. */
export function canShareEstimateFile() {
    return typeof navigator !== 'undefined'
        && typeof navigator.share === 'function'
        && typeof navigator.canShare === 'function'
        && typeof File === 'function';
}

export function getEstimatePreviewState(): EstimatePreview {
    if (!window.__erpLastStructuredData || typeof window.__erpLastStructuredData !== 'object') {
        window.__erpLastStructuredData = {}; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    }
    const saved = window.__erpLastStructuredData as { estimate_preview?: EstimatePreview };
    if (
        !saved.estimate_preview
        || typeof saved.estimate_preview !== 'object'
        || Array.isArray(saved.estimate_preview)
    ) {
        saved.estimate_preview = {};
    }
    return saved.estimate_preview;
}

export function manualRowsFromResponse(
    items: EstimateItem[] | null | undefined,
    estimatePreview: EstimatePreview | null | undefined,
): ManualRow[] {
    if (
        estimatePreview
        && Array.isArray(estimatePreview.manual_rows)
        && estimatePreview.manual_rows.length > 0
    ) {
        return cloneManualRows(estimatePreview.manual_rows);
    }

    return (items || [])
        .filter(function (item) { return item && item.source === 'manual'; })
        .map(function (item) {
            return {
                id: _asText(item.manual_row_id || item.id || makeManualRowId()),
                after_index: Number.isInteger(Number(item.after_index)) ? Number(item.after_index) : -1,
                product_name: _asText(item.product_name),
                spec: _asText(item.spec),
                color: _asText(item.color),
                quantity: _asText(item.quantity),
                amount: _asText(item.amount_raw || item.amount),
                affects_total: item.affects_total === true
            };
        });
}

export function makeCellInput(row: ManualRow, field: ManualField, multiline: boolean) {
    const el = document.createElement(multiline ? 'textarea' : 'input');
    if (el instanceof HTMLInputElement) {
        el.type = 'text';
    } else {
        el.rows = 1;
    }
    el.className = 'erp-est-manual-input';
    el.value = row[field] || '';
    el.setAttribute('data-est-manual-field', field);
    el.setAttribute('data-est-manual-id', row.id);
    return el;
}

export function appendManualCell(tr: HTMLElement, row: ManualRow, field: ManualField, className: string, multiline: boolean) {
    const td = document.createElement('td');
    if (className) td.className = className;
    td.appendChild(makeCellInput(row, field, multiline));
    tr.appendChild(td);
    return td;
}
