/** 품목 줄 하나를 만들어 누르고 적는 일을 붙인다. */
import { setHtml } from '../../shell/html';
import { ask } from '../../shell/hub';
import { erpBindPriceInput, erpRecalcItemsTotal } from './amount-fields';
import { erpRenderAttachments } from './attachment-list';
import { erpReindexItemLinkedAttachmentsAfterItemRemoval } from './attachments';
import { erpRenderItemAttachmentPanels } from './item-attachments';
import { erpApplyNoDrawingLock, erpIsMobileFormContext } from './item-row-parts';
import {
  erpBindAutosizeTextareas,
  erpGetItemIndexFromRow,
  erpRefreshItemRowIndices,
  erpToggleItemRow,
  erpUpdateItemSummary,
  itemsDesk,
} from './item-rows';
import { newItemHtml } from './new-item-html';
import { bindSpecRows } from './new-item-specs';
import type { OrderItem } from './types';

/** 모바일에서 날짜를 둘 이상 고르면 반 칸에서 뒤가 잘리므로 두 칸을 위아래로 쌓는다. */
function bindDatePair(row: HTMLElement): void {
    const pair = row.querySelector('.erp-item-date-pair');
    if (!pair) return;
    const layOut = (): void => {
        const many = Array.from(pair.querySelectorAll<HTMLInputElement>('.erp-item-date-multiple'))
            .some((el) => el.value.includes(','));
        pair.classList.toggle('field-grid-2', !many);
        pair.classList.toggle('erp-mobile-keep-2col', !many);
        pair.classList.toggle('d-grid', many);
        pair.classList.toggle('gap-2', many);
    };
    pair.addEventListener('change', layOut);
    pair.addEventListener('input', layOut);
    layOut();
}

/** 채널톡에서 복사한 글은 줄바꿈이 모두 두 번씩 들어 있다. 그런 글만 한 번으로 줄여 넣는다. */
function pasteExtraInput(e: ClipboardEvent, field: HTMLTextAreaElement): void {
    const raw = e.clipboardData?.getData('text/plain') || '';
    const text = raw.replace(/\r\n/g, '\n').replace(/\r/g, '\n').replace(/[\ufeff\u200b\u200c\u200d]/g, '');
    const lineBreaks = text.match(/\n+/g) || [];
    // 글자를 다듬어도 그대로면 브라우저가 넣게 둔다.
    if (lineBreaks.length === 0 || lineBreaks.some((run) => run.length !== 2) || raw === text) return;
    const cleaned = text.replace(/\n\n/g, '\n');
    e.preventDefault();
    const start = field.selectionStart;
    field.value = field.value.slice(0, start) + cleaned + field.value.slice(field.selectionEnd);
    field.selectionStart = field.selectionEnd = start + cleaned.length;
    field.dispatchEvent(new Event('input', { bubbles: true }));
}

/** 품목을 지운다. 도면이 확정된 뒤 저장된 품목이면 지우지 않고 제품 취소 창이 대신 열린다. */
async function removeItem(row: HTMLElement, button: Element): Promise<void> {
    if (ask<(row: HTMLElement, opener: Element) => boolean>('fomsConfirmedItemRemoveIntercept')?.(row, button)) return;
    const removedIndex = erpGetItemIndexFromRow(row);
    if (removedIndex >= 0) await erpReindexItemLinkedAttachmentsAfterItemRemoval(removedIndex);
    row.remove();
    erpRefreshItemRowIndices();
    erpRecalcItemsTotal();
    itemsDesk()?.afterRemove?.(removedIndex);
    erpRenderAttachments();
}

function followTyping(row: HTMLElement, target: EventTarget | null): void {
    erpRecalcItemsTotal();
    erpUpdateItemSummary(row);
    if (target instanceof HTMLElement && target.dataset.erp === 'product_name') {
        erpRefreshItemRowIndices();
        erpRenderAttachments();
        return;
    }
    const desk = itemsDesk();
    if (desk?.isActive?.()) desk.refresh();
}

function bindItemRow(row: HTMLElement): void {
    const extraInput = row.querySelector<HTMLTextAreaElement>('[data-erp="extra_input"]');
    extraInput?.addEventListener('paste', (e: ClipboardEvent) => pasteExtraInput(e, extraInput));
    const removeButton = row.querySelector('.erp-remove-item-btn');
    removeButton?.addEventListener('click', () => removeItem(row, removeButton));
    row.querySelector('.erp-item-head-toggle')?.addEventListener('click', () => erpToggleItemRow(row));
    row.addEventListener('input', (e) => followTyping(row, e.target));
}

/** 현장 규격 고르기를 켠 곳에서만 고르는 단추를 붙인다. */
function addSpecPicker(row: HTMLElement, item: OrderItem): void {
    const picker = ask<{ enhanceItemRow: (row: HTMLElement, item: OrderItem) => void }>('ErpSpecCalc');
    if (!ask<boolean>('ERP_SPEC_PICKER_ENABLED') || !picker) return;
    try { picker.enhanceItemRow(row, item); } catch (e) { console.warn('[erp-spec-calc] enhance 실패', e); }
}

export function erpNewItemRow(item: OrderItem = {}): HTMLElement {
    const isMobileForm = erpIsMobileFormContext();
    const row = document.createElement('div');
    row.className = 'border rounded p-2 mb-2 erp-item-row';
    row.dataset.itemIndex = '-1';
    // 서버가 준 품목 번호를 저장할 때 돌려보낸다. 없으면 서버가 자리로만 짐작해, 가운데 끼워 넣은 것도 여러 품목을 고친 것으로 적는다.
    if (item.uid) row.dataset.itemUid = String(item.uid);
    setHtml(row, newItemHtml(isMobileForm, item));
    erpApplyNoDrawingLock(row, window.__erpLastStructuredData);
    erpBindAutosizeTextareas(row);
    bindDatePair(row);
    bindSpecRows(row, isMobileForm);
    erpBindPriceInput(row.querySelector<HTMLInputElement>('[data-erp="price"]'));
    bindItemRow(row);
    setTimeout(() => {
        erpRefreshItemRowIndices();
        erpRenderItemAttachmentPanels();
    }, 0);
    setTimeout(erpRecalcItemsTotal, 0);
    ask<(row: HTMLElement) => void>('erpInitFlatpickrForItemRow')?.(row);
    addSpecPicker(row, item);
    return row;
}
