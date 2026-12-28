/** 새 품목 줄의 화면 글을 만든다. */
import { html, type Html, NOTHING } from '../../shell/html';
import { erpFormatDepositDisplay } from './amount-text';
import { erpCoerceAmount } from './amounts';
import { htmlAsWritten } from './html-as-written';
import {
  erpBuildDesktopPresetSheet,
  erpItemAttachmentEmptyText,
  erpItemAttachmentHintText,
  erpMobileFlexibleControl,
} from './item-row-parts';
import { specRowsHtml } from './new-item-specs';
import type { OrderItem } from './types';

const orConsult = (value: string | null | undefined): string => String(value ?? '').trim() || '상담';

/** 저장된 색상. 예전에 끝에 여러 번 붙어 저장된 ' (SK)' 는 떼고 보여 준다. */
const savedColor = (value: string | null | undefined): string =>
    orConsult(String(value ?? '').trim().replace(/(\s+\(SK\))+$/g, ''));

function headHtml(isMobileForm: boolean): Html {
    return isMobileForm
        ? htmlAsWritten`<div class="erp-item-head">
<button type="button" class="erp-item-head-toggle" aria-expanded="false">
    <span class="erp-item-head-chevron" aria-hidden="true"><i class="fas fa-chevron-right"></i></span>
    <span class="fw-bold small erp-item-title">항목</span>
    <span class="erp-item-summary" aria-hidden="true"><span class="erp-item-summary-spec"></span><span class="erp-item-summary-amount"></span></span>
</button>
<button type="button" class="btn btn-sm btn-outline-danger erp-remove-item-btn">
    <i class="fas fa-times"></i>
</button>
</div>`
        : htmlAsWritten`<div class="d-flex justify-content-between align-items-center mb-2">
<div class="fw-bold small erp-item-title">항목</div>
<button type="button" class="btn btn-sm btn-outline-danger erp-remove-item-btn">
    <i class="fas fa-times"></i>
</button>
</div>`;
}

/** 제품명 칸과 '도면 없음' 칸. 운임 · 철거비처럼 도면이 필요 없는 품목에 표시한다. */
function productNameHtml(isMobileForm: boolean, item: OrderItem): Html {
    const name = String(item.product_name ?? '');
    const noDrawingBox = html`<input type="checkbox" class="form-check-input" data-erp="no_drawing" autocomplete="off"${item.no_drawing === true ? ' checked' : ''}>`;
    return isMobileForm
        ? htmlAsWritten`<div class="erp-mobile-section-head">
    <label class="form-label mb-0 small text-primary">제품명</label>
    <label class="erp-mobile-check" data-erp-no-drawing-label>${noDrawingBox}<span>도면 없음</span></label>
</div>
    <textarea class="foms-textarea erp-autosize-textarea erp-flex-textarea" data-erp="product_name" rows="1" data-erp-min-height="40" lang="ko">${name}</textarea>`
        : htmlAsWritten`<div class="d-flex align-items-center gap-2 mb-1 flex-wrap">
    <label class="form-label mb-0 small erp-field-label">제품명</label>
    <label class="form-check form-check-inline mb-0 small" data-erp-no-drawing-label>${noDrawingBox}<span class="form-check-label">도면 없음</span></label>
</div>
    <input class="form-control form-control-sm" data-erp="product_name" value="${name}" lang="ko">`;
}

const mobileFieldHtml = (label: string, name: string, value: string): Html => htmlAsWritten`<div class="col-md-6 erp-mobile-full-row">
    <label class="form-label mb-1 small text-primary">${label}</label>
    ${erpMobileFlexibleControl(name, value)}
</div>`;

/** 내부 · 색상 · 옵션 · 손잡이 · 기타 칸. */
function presetFieldsHtml(isMobileForm: boolean, item: OrderItem): Html {
    const internal = orConsult(item.internal);
    const color = savedColor(item.color);
    const optionDetail = orConsult(item.option_detail);
    const handle = orConsult(item.handle);
    const misc = orConsult(item.misc);
    if (!isMobileForm) {
        return erpBuildDesktopPresetSheet(internal, color, optionDetail, handle, misc, 'form-control form-control-sm');
    }
    return htmlAsWritten`${mobileFieldHtml('내부', 'internal', internal)}

${mobileFieldHtml('색상', 'color', color)}
${mobileFieldHtml('손잡이', 'handle', handle)}
${mobileFieldHtml('옵션', 'option_detail', optionDetail)}
${mobileFieldHtml('기타 / 설치위치', 'misc', misc)}`;
}

/** 품목마다 여러 날을 적는 실측일 · 시공일 칸. 모바일은 한 줄에 나란히 둔다. */
function scheduleFieldsHtml(isMobileForm: boolean, item: OrderItem): Html {
    const inputClass = isMobileForm ? 'foms-input foms-tabular' : 'form-control form-control-sm';
    const dateInput = (name: string, saved: string | null | undefined): Html => html`<input type="text" class="${inputClass} erp-item-date-multiple" data-erp="${name}" placeholder="여러 날짜 가능" value="${String(saved || '').trim()}" autocomplete="off" lang="ko">`;
    const measurement = dateInput('measurement_date', item.measurement_date);
    const construction = dateInput('construction_date', item.construction_date);
    return isMobileForm
        ? htmlAsWritten`<div class="col-12">
    <div class="field-grid-2 erp-mobile-keep-2col mb-0 erp-item-date-pair">
        <div><label class="form-label mb-1 small text-primary">항목 실측일</label>${measurement}</div>
        <div><label class="form-label mb-1 small text-primary">항목 시공일</label>${construction}</div>
    </div>
</div>`
        : htmlAsWritten`<div class="col-md-6">
    <label class="form-label mb-1 small text-primary">항목 실측일</label>
    ${measurement}
</div>
<div class="col-md-6">
    <label class="form-label mb-1 small text-primary">항목 시공일</label>
    ${construction}
</div>`;
}

function extraInputHtml(isMobileForm: boolean, item: OrderItem): Html {
    const fieldClass = isMobileForm
        ? 'foms-textarea erp-autosize-textarea erp-flex-textarea'
        : 'form-control form-control-sm erp-autosize-textarea erp-flex-textarea erp-flex-textarea--large';
    return htmlAsWritten`<textarea class="${fieldClass}" data-erp="extra_input" rows="${isMobileForm ? 1 : 2}" data-erp-min-height="${isMobileForm ? 40 : 72}"
        placeholder="추가 내용을 입력하세요 (여러 줄 가능)" lang="ko">${String(item.extra_input ?? '')}</textarea>`;
}

/** 품목에 붙이는 사진 칸. */
function attachmentBoxHtml(isMobileForm: boolean, item: OrderItem): Html {
    const hint = erpItemAttachmentHintText(String(item.product_name ?? ''), 0).replace('항목 1', '항목');
    const ariaLabel = isMobileForm
        ? '제품 항목 사진 및 동영상 업로드 영역. 이미지를 붙여넣으면 이 항목에 바로 업로드됩니다.'
        : '제품 항목 실측 이미지 업로드 영역. 이미지를 붙여넣으면 이 항목에 바로 업로드됩니다.';
    const pasteHint = isMobileForm
        ? NOTHING
        : html`<div class="small text-muted mt-1">이 박스를 클릭 후 Ctrl+V로 캡처 이미지를 항목에 바로 업로드할 수 있습니다.</div>`;
    return htmlAsWritten`<div class="border rounded p-2 bg-light" data-erp-attachment-paste-zone="item" tabindex="0"
        aria-label="${ariaLabel}">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
            <div class="small fw-semibold text-muted erp-item-attachment-hint">${hint}</div>
            <div class="d-flex gap-1">
                <input type="file" class="d-none erp-item-attachments-input" accept="${isMobileForm ? 'image/*,video/*' : 'image/*'}" multiple data-foms-no-capture onchange="erpUploadItemAttachmentsPromptless(this)">
                <button type="button" class="btn btn-sm btn-outline-primary" onclick="this.previousElementSibling.click()">
                    <i class="fas fa-image"></i> 즉시 추가
                </button>
            </div>
        </div>
        ${pasteHint}
        <div class="d-flex flex-wrap gap-1 mt-2 erp-item-attachments-gallery">
            <div class="small text-muted">${erpItemAttachmentEmptyText()}</div>
        </div>
    </div>`;
}

function fieldsHtml(isMobileForm: boolean, item: OrderItem): Html {
    const amount = erpCoerceAmount(item.price);
    const price = amount > 0 ? erpFormatDepositDisplay(amount) : '';
    const specHint = isMobileForm ? htmlAsWritten`
    <div class="field__hint erp-mobile-spec-hint">W*D*H 붙여넣으면 자동 분해 · 복합 폭은 콤마로 (예: 5700,4512,2300)</div>` : '';
    return htmlAsWritten`
<div class="row g-2">
<div class="col-12">
    ${productNameHtml(isMobileForm, item)}
</div>
<div class="col-12">
    <label class="form-label mb-1 small ${isMobileForm ? 'text-primary' : 'erp-field-label'}">규격 (W × D × H)</label>
    ${specHint}
    <div class="erp-spec-rows">${specRowsHtml(isMobileForm, item)}</div>
    <button type="button" class="btn btn-sm btn-outline-primary mt-1 erp-add-spec-row-btn"><i class="fas fa-plus"></i> 규격 1행 추가</button>
</div>
${presetFieldsHtml(isMobileForm, item)}
<div class="${isMobileForm ? 'col-md-6' : 'col-12'} erp-mobile-full-row">
    <label class="form-label mb-1 small text-primary">항목 금액(원)</label>
    <input class="${isMobileForm ? 'foms-input foms-tabular' : 'form-control form-control-sm'}" data-erp="price" inputmode="numeric" value="${price}" lang="ko">
</div>
${scheduleFieldsHtml(isMobileForm, item)}
<div class="col-12">
    <label class="form-label mb-1 small text-primary">추가 입력</label>
    ${extraInputHtml(isMobileForm, item)}
</div>
<div class="col-12">
    ${attachmentBoxHtml(isMobileForm, item)}
</div>
</div>
`;
}

export function newItemHtml(isMobileForm: boolean, item: OrderItem): Html {
    const fields = fieldsHtml(isMobileForm, item);
    return html`${headHtml(isMobileForm)}${isMobileForm ? html`<div class="erp-item-collapse">${fields}</div>` : fields}`;
}
