/** 품목 줄을 세고 접고 편다. */
import { ask } from '../../shell/hub';
import { erpFormatMoneyKRW } from './amount-text';
import { erpIsMobileFormContext, erpItemAttachmentHintText } from './item-row-parts';

/** PC 에서 품목을 목록과 상세로 나눠 보여 주는 화면. */
interface ItemsDesk {
    isActive?: () => boolean;
    refresh: () => void;
    selectItem: (index: number) => void;
    afterRemove?: (removedIndex: number) => void;
}

export const itemsDesk = () => ask<ItemsDesk>('ErpItemsMasterDetail');

const typed = (scope: ParentNode, name: string): string =>
    String(scope.querySelector<HTMLInputElement>(`[data-erp="${name}"]`)?.value || '');

export function erpGetItemRows(): HTMLElement[] {
    const wrap = document.getElementById('erp-items');
    if (!wrap) return [];
    return Array.from(wrap.querySelectorAll<HTMLElement>('.erp-item-row'));
}

export function erpGetItemIndexFromRow(rowEl: HTMLElement | null): number {
    if (!rowEl) return -1;
    const n = Number(rowEl.dataset.itemIndex);
    return Number.isInteger(n) && n >= 0 ? n : -1;
}

export function erpRefreshItemRowIndices(): void {
    const rows = erpGetItemRows();
    rows.forEach((row, idx) => {
        row.dataset.itemIndex = String(idx);
        const titleEl = row.querySelector('.erp-item-title');
        if (titleEl) {
            titleEl.textContent = `항목 ${idx + 1}`;
        }
        const hintEl = row.querySelector('.erp-item-attachment-hint');
        if (hintEl) {
            const name = typed(row, 'product_name').trim();
            hintEl.textContent = erpItemAttachmentHintText(name, idx);
        }
        erpUpdateItemSummary(row);
    });
    const desk = itemsDesk();
    if (desk?.isActive?.()) desk.refresh();
}

/** 모바일에서 접힌 품목 카드의 머리에 제품명 · 규격 · 금액을 한 줄로 적는다. PC 줄에는 적을 자리가 없어 그냥 돌아온다. */
export function erpUpdateItemSummary(row: HTMLElement | null): void {
    if (!row) return;
    const specEl = row.querySelector('.erp-item-summary-spec');
    const amtEl = row.querySelector('.erp-item-summary-amount');
    if (!specEl && !amtEl) return;
    const name = typed(row, 'product_name').trim();
    const firstSpec = row.querySelector('.erp-spec-row');
    let specText = '';
    if (firstSpec) {
        const w = typed(firstSpec, 'spec_width').trim();
        const d = typed(firstSpec, 'spec_depth').trim();
        const h = typed(firstSpec, 'spec_height').trim();
        specText = [w, d, h].filter(Boolean).join('×');
    }
    if (specEl) {
        specEl.textContent = [name, specText].filter(Boolean).join(' · ') || '내용 없음';
    }
    if (amtEl) {
        const digits = typed(row, 'price').replace(/[^0-9]/g, '');
        amtEl.textContent = digits ? erpFormatMoneyKRW(parseInt(digits, 10)) : '';
    }
}

/** 모바일 품목 카드를 펴거나 접는다. 한 번에 하나만 펴 둔다. */
export function erpToggleItemRow(row: HTMLElement | null, forceOpen?: boolean): void {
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

/** 품목을 그린 바로 뒤에 첫 품목만 편다. PC 줄에는 접는 단추가 없어 그대로 둔다. */
export function erpOpenFirstItemRow(): void {
    const rows = erpGetItemRows();
    if (!rows.length) return;
    const desk = itemsDesk();
    if (desk?.isActive?.()) {
        desk.selectItem(0);
        return;
    }
    rows.forEach((r, i) => {
        if (r.querySelector('.erp-item-head-toggle')) erpToggleItemRow(r, i === 0);
    });
}

function erpResolveAutosizeMinHeight(el: HTMLElement): number {
    const fromDataset = el.dataset.erpMinHeight ? Number(el.dataset.erpMinHeight) : 0;
    if (erpIsMobileFormContext() && el.classList.contains('erp-flex-textarea')) {
        return Math.max(fromDataset, 40);
    }
    return fromDataset;
}

export function erpAutosizeTextarea(el: HTMLInputElement | HTMLTextAreaElement | null): void {
    if (!el || el.tagName !== 'TEXTAREA') return;
    const isMobile = erpIsMobileFormContext();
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

export function erpBindAutosizeTextareas(root: ParentNode | null): void {
    const scope = root || document;
    scope.querySelectorAll<HTMLTextAreaElement>('textarea.erp-autosize-textarea').forEach((el) => {
        if (el.dataset.erpAutosizeBound !== '1') {
            el.dataset.erpAutosizeBound = '1';
            el.addEventListener('input', () => erpAutosizeTextarea(el));
            el.addEventListener('change', () => erpAutosizeTextarea(el));
        }
        requestAnimationFrame(() => erpAutosizeTextarea(el));
    });
}
