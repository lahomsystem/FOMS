/** 품목 줄을 세고 접고 편다. */
import { erpFormatMoneyKRW } from './amount-text';
import { erpIsMobileFormContext, erpItemAttachmentHintText } from './item-row-parts';

export function erpGetItemRows() {
    const wrap = document.getElementById('erp-items');
    if (!wrap) return [];
    return Array.from(wrap.querySelectorAll('.erp-item-row'));
}

export function erpGetItemIndexFromRow(rowEl) {
    if (!rowEl) return -1;
    const n = Number(rowEl.dataset.itemIndex);
    return Number.isInteger(n) && n >= 0 ? n : -1;
}

export function erpRefreshItemRowIndices() {
    const rows = erpGetItemRows();
    rows.forEach((row, idx) => {
        row.dataset.itemIndex = String(idx);
        const titleEl = row.querySelector('.erp-item-title');
        if (titleEl) {
            titleEl.textContent = `항목 ${idx + 1}`;
        }
        const hintEl = row.querySelector('.erp-item-attachment-hint');
        if (hintEl) {
            const name = String(row.querySelector('[data-erp="product_name"]')?.value || '').trim();
            hintEl.textContent = erpItemAttachmentHintText(name, idx);
        }
        erpUpdateItemSummary(row);
    });
    if (window.ErpItemsMasterDetail?.isActive?.()) {
        window.ErpItemsMasterDetail.refresh();
    }
}

// 모바일 항목 카드 접힘 시 한 줄 요약(제품명 · W×D×H · 금액)을 헤더에 반영.
// 데스크톱 행에는 요약 span이 없으므로 no-op.
export function erpUpdateItemSummary(row) {
    if (!row) return;
    const specEl = row.querySelector('.erp-item-summary-spec');
    const amtEl = row.querySelector('.erp-item-summary-amount');
    if (!specEl && !amtEl) return;
    const name = String(row.querySelector('[data-erp="product_name"]')?.value || '').trim();
    const firstSpec = row.querySelector('.erp-spec-row');
    let specText = '';
    if (firstSpec) {
        const w = String(firstSpec.querySelector('[data-erp="spec_width"]')?.value || '').trim();
        const d = String(firstSpec.querySelector('[data-erp="spec_depth"]')?.value || '').trim();
        const h = String(firstSpec.querySelector('[data-erp="spec_height"]')?.value || '').trim();
        specText = [w, d, h].filter(Boolean).join('×');
    }
    if (specEl) {
        specEl.textContent = [name, specText].filter(Boolean).join(' · ') || '내용 없음';
    }
    if (amtEl) {
        const digits = String(row.querySelector('[data-erp="price"]')?.value || '').replace(/[^0-9]/g, '');
        amtEl.textContent = digits ? erpFormatMoneyKRW(parseInt(digits, 10)) : '';
    }
}

// 모바일 항목 아코디언: 한 번에 한 항목만 펼친다.
export function erpToggleItemRow(row, forceOpen) {
    if (!row) return;
    const wrap = document.getElementById('erp-items');
    const open = typeof forceOpen === 'boolean' ? forceOpen : !row.classList.contains('is-open');
    if (open && wrap) {
        wrap.querySelectorAll('.erp-item-row.is-open').forEach((other) => {
            if (other !== row) {
                other.classList.remove('is-open');
                other.querySelector('.erp-item-head-toggle')?.setAttribute('aria-expanded', 'false');
            }
        });
    }
    row.classList.toggle('is-open', open);
    row.querySelector('.erp-item-head-toggle')?.setAttribute('aria-expanded', String(open));
    if (open) erpUpdateItemSummary(row);
}

// 렌더 직후 첫 항목만 펼친다(모바일). 데스크톱은 토글이 없어 no-op.
export function erpOpenFirstItemRow() {
    const rows = erpGetItemRows();
    if (!rows.length) return;
    if (window.ErpItemsMasterDetail?.isActive?.()) {
        window.ErpItemsMasterDetail.selectItem(0);
        return;
    }
    rows.forEach((r, i) => {
        if (r.querySelector('.erp-item-head-toggle')) erpToggleItemRow(r, i === 0);
    });
}

function erpResolveAutosizeMinHeight(el) {
    const fromDataset = el.dataset.erpMinHeight ? Number(el.dataset.erpMinHeight) : 0;
    if (typeof erpIsMobileFormContext === 'function' && erpIsMobileFormContext() && el.classList.contains('erp-flex-textarea')) {
        return Math.max(fromDataset, 40);
    }
    return fromDataset;
}

export function erpAutosizeTextarea(el) {
    if (!el || el.tagName !== 'TEXTAREA') return;
    const isMobile = typeof erpIsMobileFormContext === 'function' && erpIsMobileFormContext();
    if (isMobile && el.classList.contains('erp-flex-textarea')) {
        const minH = erpResolveAutosizeMinHeight(el);
        const value = String(el.value ?? '');
        const isBlank = value.length === 0 || (value.trim().length === 0 && !value.includes('\n'));
        if (isBlank) {
            el.style.height = minH > 0 ? `${minH}px` : 'auto';
            return;
        }
        el.style.height = '0';
        el.style.height = `${Math.max(el.scrollHeight, minH || 0)}px`;
        return;
    }
    const minH = el.dataset.erpMinHeight ? Number(el.dataset.erpMinHeight) : 0;
    el.style.height = '0';
    el.style.height = `${Math.max(el.scrollHeight, minH)}px`;
}

export function erpBindAutosizeTextareas(root) {
    const scope = root || document;
    scope.querySelectorAll('textarea.erp-autosize-textarea').forEach((el) => {
        if (el.dataset.erpAutosizeBound !== '1') {
            el.dataset.erpAutosizeBound = '1';
            el.addEventListener('input', () => erpAutosizeTextarea(el));
            el.addEventListener('change', () => erpAutosizeTextarea(el));
        }
        window.requestAnimationFrame
            ? window.requestAnimationFrame(() => erpAutosizeTextarea(el))
            : erpAutosizeTextarea(el);
    });
}
