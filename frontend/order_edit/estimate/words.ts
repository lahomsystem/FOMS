/** 견적서에 쓰는 글과 값을 다듬는다. */
import { ERP_ORDER_ENABLED, ORDER_ID } from '../shared/order-id';
import { _MOBILE_ESTIMATE_MQ } from './capture';

export function _getOrderId() {
    if (typeof ORDER_ID !== 'undefined') return ORDER_ID;
    if (typeof window.ORDER_ID !== 'undefined') return window.ORDER_ID;
    const el = document.querySelector('[data-erp-order-id]');
    return el ? parseInt(el.dataset.erpOrderId, 10) || 0 : 0;
}

export function _isErpEnabled() {
    if (typeof ERP_ORDER_ENABLED !== 'undefined') return !!ERP_ORDER_ENABLED;
    if (typeof window.ERP_ORDER_ENABLED !== 'undefined') return !!window.ERP_ORDER_ENABLED;
    const el = document.getElementById('erp-order-config') || document.querySelector('[data-erp-order-enabled]');
    if (el) return String(el.getAttribute('data-erp-order-enabled') || '') === 'true';
    return false;
}

export function _fmtMoney(num) {
    const n = Number(num);
    if (!Number.isFinite(n) || n === 0) return '₩0';
    return '₩' + Math.round(n).toLocaleString('ko-KR');
}

function _asText(value) {
    return value === null || value === undefined ? '' : String(value);
}

export function _cloneManualRows(rows) {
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

export function _makeManualRowId() {
    return 'mr_' + Date.now().toString(36) + '_' + Math.random().toString(36).slice(2, 8);
}

export function _fmtDate(dateStr) {
    if (!dateStr) return '-';
    const parts = String(dateStr).split('-');
    if (parts.length === 3) {
        return parts[0] + '년 ' + parseInt(parts[1], 10) + '월 ' + parseInt(parts[2], 10) + '일';
    }
    return dateStr;
}

export function _todayStr() {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const dd = String(d.getDate()).padStart(2, '0');
    return y + '-' + m + '-' + dd;
}

export function _setText(id, text) {
    const el = document.getElementById(id);
    if (el) el.textContent = text || '-';
}

export function _showSection(id) {
    const el = document.getElementById(id);
    if (el) el.classList.remove('erp-est-hidden');
}

export function _hideSection(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add('erp-est-hidden');
}

export function _isEmbeddedEstimate() {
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

export function _isMobileEstimateView() {
    // 태블릿 실측 iframe(?embedded=1)은 패널 폭 <992 이어도 PC 견적서(700px) 강제.
    if (_isEmbeddedEstimate()) {
        return false;
    }
    return typeof window.matchMedia === 'function'
        && window.matchMedia(_MOBILE_ESTIMATE_MQ).matches;
}

/**
 * iOS(아이폰·아이패드) Safari 계열 여부.
 * iOS Safari는 a[download] 속성을 무시(동일 탭 인라인 표시)하고, 비동기 캡처
 * 이후의 link.click()은 transient activation을 잃어 다운로드가 트리거되지 않는다.
 * → iOS는 캡처 이미지를 모달 <img>로 띄워 "길게 눌러 사진에 저장" 경로로 안내한다.
 * iPadOS 13+는 UA가 Mac으로 위장하므로 maxTouchPoints로 보강 판별한다.
 */
export function _isIosLike() {
    const ua = navigator.userAgent || '';
    if (/iPad|iPhone|iPod/.test(ua)) return true;
    return navigator.platform === 'MacIntel'
        && typeof navigator.maxTouchPoints === 'number'
        && navigator.maxTouchPoints > 1;
}

export function _ensureEstimatePreviewModalZoomReset() {
    const modalEl = document.getElementById('erpEstimatePreviewModal');
    if (!modalEl || typeof window.fomsBindAttachmentPreviewModalZoomReset !== 'function') return;
    window.fomsBindAttachmentPreviewModalZoomReset(modalEl, 'erp-estimate-preview-body', {});
}

/**
 * 캡처 이미지 URL(data:/blob:) → PNG File.
 *
 * iOS 는 data: URL 이미지를 길게 눌러도 사진 앱에 저장하지 못한다(메뉴에 '사진에 저장'이
 * 없거나 눌러도 저장이 안 된다). 공유 시트를 거쳐야 사진 보관함에 들어가므로 File 로
 * 바꿔 Web Share 에 넘긴다.
 */
export function _estimateImageToFile(imageUrl, filename) {
    return fetch(imageUrl)
        .then(function (res) { return res.blob(); })
        .then(function (blob) {
            return new File([blob], filename || '견적서.png', {
                type: blob.type || 'image/png'
            });
        });
}

/** 이 브라우저가 파일 공유(= iOS 사진 보관함 저장 경로)를 지원하는지. */
export function _canShareEstimateFile() {
    return typeof navigator !== 'undefined'
        && typeof navigator.share === 'function'
        && typeof navigator.canShare === 'function'
        && typeof File === 'function';
}

export function _getEstimatePreviewState() {
    if (!window.__erpLastStructuredData || typeof window.__erpLastStructuredData !== 'object') {
        window.__erpLastStructuredData = {};
    }
    if (
        !window.__erpLastStructuredData.estimate_preview
        || typeof window.__erpLastStructuredData.estimate_preview !== 'object'
        || Array.isArray(window.__erpLastStructuredData.estimate_preview)
    ) {
        window.__erpLastStructuredData.estimate_preview = {};
    }
    return window.__erpLastStructuredData.estimate_preview;
}

export function _manualRowsFromResponse(items, estimatePreview) {
    if (
        estimatePreview
        && Array.isArray(estimatePreview.manual_rows)
        && estimatePreview.manual_rows.length > 0
    ) {
        return _cloneManualRows(estimatePreview.manual_rows);
    }

    return (items || [])
        .filter(function (item) { return item && item.source === 'manual'; })
        .map(function (item) {
            return {
                id: _asText(item.manual_row_id || item.id || _makeManualRowId()),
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

export function _makeCellInput(row, field, multiline) {
    const el = document.createElement(multiline ? 'textarea' : 'input');
    if (!multiline) {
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

export function _appendManualCell(tr, row, field, className, multiline) {
    const td = document.createElement('td');
    if (className) td.className = className;
    td.appendChild(_makeCellInput(row, field, multiline));
    tr.appendChild(td);
    return td;
}
