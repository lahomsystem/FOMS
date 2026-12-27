/** 품목 줄 안의 고르는 칸을 만들고 도면 없음 칸을 잠근다. */
import { html, type Html } from '../../shell/html';
import { htmlAsWritten } from './html-as-written';
import type { OrderDocument } from './types';

/** 저장된 주문의 도면 상태. 바깥 칸이 비어 있으면 안쪽 칸을 본다. */
interface OrderWithDrawing extends OrderDocument {
    drawing_status?: string | null;
    drawing?: { status?: string | null } | null;
}

export function erpIsMobileFormContext(): boolean {
    return !!document.querySelector('.erp-order-mobile-form');
}

export function erpItemAttachmentHintText(productName: string, itemIndex: number): string {
    if (erpIsMobileFormContext()) {
        return productName ? `${productName} 사진/동영상` : `항목 ${itemIndex + 1} 사진/동영상`;
    }
    return productName ? `${productName} 실측 이미지` : `항목 ${itemIndex + 1} 실측 이미지`;
}

export function erpItemAttachmentEmptyText(): string {
    return erpIsMobileFormContext() ? '연결된 사진/동영상이 없습니다.' : '연결된 실측 이미지가 없습니다.';
}

/** 모바일 품목 카드에서 적는 만큼 늘어나는 칸. */
export function erpMobileFlexibleControl(name: string, value: string): Html {
    return html`<textarea class="foms-textarea erp-autosize-textarea erp-flex-textarea" data-erp="${name}" rows="1" data-erp-min-height="40" placeholder="상담" lang="ko">${value}</textarea>`;
}

/** PC 의 제품 속성 표에서 한 줄. */
function erpDesktopPresetSheetRow(label: string, field: string, value: string, textareaClass: string): Html {
    return htmlAsWritten`<div class="erp-preset-row">
<span class="erp-preset-row__label">${label}</span>
<div class="erp-preset-row__value">
<textarea class="${textareaClass} erp-autosize-textarea erp-flex-textarea" data-erp="${field}" rows="1" data-erp-min-height="32" lang="ko">${value}</textarea>
</div>
</div>`;
}

export function erpBuildDesktopPresetSheet(internal: string, color: string, optionDetail: string, handle: string, misc: string, textareaClass: string): Html {
    return htmlAsWritten`<div class="col-12">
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

/** 품목의 '도면 없음'을 잠갔을 때 보이는 글. 서버도 도면이 확정된 뒤에는 옛 값을 지킨다. */
const ERP_NO_DRAWING_LOCKED_TITLE = "도면이 확정된 주문이라 '도면 없음'은 바꿀 수 없어요.";

/** 도면이 확정됐는지 본다. 서버와 같은 차례로 본다. */
function erpIsDrawingConfirmed(sd: OrderWithDrawing | null | undefined): boolean {
    if (!sd || typeof sd !== 'object') return false;
    const top = String(sd.drawing_status || '').trim().toUpperCase();
    if (top) return top === 'CONFIRMED';
    const nested = sd.drawing && typeof sd.drawing === 'object' ? sd.drawing.status : '';
    return String(nested || '').trim().toUpperCase() === 'CONFIRMED';
}

/** root 안의 '도면 없음' 칸을 도면이 확정됐으면 잠그고, 아니면 푼다. */
export function erpApplyNoDrawingLock(root: ParentNode | null, sd: OrderWithDrawing | null | undefined): void {
    if (!root) return;
    const locked = erpIsDrawingConfirmed(sd);
    root.querySelectorAll<HTMLInputElement>('[data-erp="no_drawing"]').forEach((box) => {
        box.disabled = locked;
        const label = box.closest<HTMLElement>('[data-erp-no-drawing-label]');
        if (!label) return;
        if (locked) label.title = ERP_NO_DRAWING_LOCKED_TITLE;
        else label.removeAttribute('title');
    });
}
