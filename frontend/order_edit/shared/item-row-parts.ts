/** 품목 줄 안의 고르는 칸을 만들고 도면 없음 칸을 잠근다. */
import { escapeHtml } from './words';

export function erpIsMobileFormContext() {
    return !!document.querySelector('.erp-order-mobile-form');
}

export function erpItemAttachmentHintText(productName, itemIndex) {
    if (erpIsMobileFormContext()) {
        return productName ? `${productName} 사진/동영상` : `항목 ${itemIndex + 1} 사진/동영상`;
    }
    return productName ? `${productName} 실측 이미지` : `항목 ${itemIndex + 1} 실측 이미지`;
}

export function erpItemAttachmentEmptyText() {
    return erpIsMobileFormContext() ? '연결된 사진/동영상이 없습니다.' : '연결된 실측 이미지가 없습니다.';
}

export function erpMobileFlexibleControl(name, label, value, options = {}) {
    const escapedValue = escapeHtml(value);
    const rows = options.rows || 1;
    const minHeight = options.minHeight || (options.isMobileForm ? 40 : 28);
    const placeholder = options.placeholder || '';
    const inputClass = options.isMobileForm
        ? 'foms-textarea erp-autosize-textarea erp-flex-textarea'
        : `${options.inputClass || 'form-control form-control-sm'} erp-autosize-textarea erp-flex-textarea`;
    const placeholderAttr = placeholder ? ` placeholder="${escapeHtml(placeholder)}"` : '';
    return `<textarea class="${inputClass}" data-erp="${name}" rows="${rows}" data-erp-min-height="${minHeight}"${placeholderAttr} lang="ko">${escapedValue}</textarea>`;
}

/** PC Master-Detail: Fiori compact 제품 속성 property sheet (목업 1:1). */
function erpDesktopPresetSheetRow(label, field, value, textareaClass) {
    const v = escapeHtml(value);
    return `<div class="erp-preset-row">
<span class="erp-preset-row__label">${label}</span>
<div class="erp-preset-row__value">
<textarea class="${textareaClass} erp-autosize-textarea erp-flex-textarea" data-erp="${field}" rows="1" data-erp-min-height="32" lang="ko">${v}</textarea>
</div>
</div>`;
}

export function erpBuildDesktopPresetSheet(internal, color, optionDetail, handle, misc, textareaClass) {
    return `<div class="col-12">
<div class="erp-preset-sheet" aria-label="제품 속성">
<div class="erp-preset-sheet__head">제품 속성</div>
<div class="erp-preset-sheet__body">
${erpDesktopPresetSheetRow('내부', 'internal', internal, textareaClass)}
${erpDesktopPresetSheetRow('색상', 'color', color, textareaClass)}
${erpDesktopPresetSheetRow('옵션', 'option_detail', optionDetail, textareaClass)}
${erpDesktopPresetSheetRow('손잡이', 'handle', handle, textareaClass)}
${erpDesktopPresetSheetRow('기타·설치', 'misc', misc, textareaClass)}
</div>
</div>
</div>`;
}

/** 품목 "도면 없음"을 잠그는 문구 — 서버(foms/services/orders/item_no_drawing.py)도 확정 뒤 옛 값을 지킨다. */
const ERP_NO_DRAWING_LOCKED_TITLE = "도면이 확정된 주문이라 '도면 없음'은 바꿀 수 없어요.";

/** 도면 확정 판정 — 서버 effective_drawing_status 와 같다(최상위 drawing_status, 없으면 drawing.status). */
function erpIsDrawingConfirmed(sd) {
    if (!sd || typeof sd !== 'object') return false;
    const top = String(sd.drawing_status || '').trim().toUpperCase();
    if (top) return top === 'CONFIRMED';
    const nested = sd.drawing && typeof sd.drawing === 'object' ? sd.drawing.status : '';
    return String(nested || '').trim().toUpperCase() === 'CONFIRMED';
}

/** root 안의 "도면 없음" 체크를 도면 확정이면 잠그고, 아니면 푼다. */
export function erpApplyNoDrawingLock(root, sd) {
    if (!root) return;
    const locked = erpIsDrawingConfirmed(sd);
    root.querySelectorAll('[data-erp="no_drawing"]').forEach((box) => {
        box.disabled = locked;
        const label = box.closest('[data-erp-no-drawing-label]');
        if (!label) return;
        if (locked) label.title = ERP_NO_DRAWING_LOCKED_TITLE;
        else label.removeAttribute('title');
    });
}
