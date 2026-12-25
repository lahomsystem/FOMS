/** 품목 줄 하나를 만든다. */
import { erpBindPriceInput, erpRecalcItemsTotal } from './amount-fields';
import { erpFormatDepositDisplay } from './amount-text';
import { erpCoerceAmount } from './amounts';
import { erpRenderAttachments } from './attachment-list';
import { erpReindexItemLinkedAttachmentsAfterItemRemoval } from './attachments';
import { erpRenderItemAttachmentPanels } from './item-attachments';
import {
  erpApplyNoDrawingLock,
  erpBuildDesktopPresetSheet,
  erpIsMobileFormContext,
  erpItemAttachmentEmptyText,
  erpItemAttachmentHintText,
  erpMobileFlexibleControl,
} from './item-row-parts';
import {
  erpBindAutosizeTextareas,
  erpGetItemIndexFromRow,
  erpRefreshItemRowIndices,
  erpToggleItemRow,
  erpUpdateItemSummary,
} from './item-rows';
import { escapeHtml } from './words';

export function erpNewItemRow(item = {}) {
    const row = document.createElement('div');
    row.className = 'border rounded p-2 mb-2 erp-item-row';
    row.dataset.itemIndex = '-1';
    // ORDER-ITEM-UID: 서버가 발급한 품목 식별자를 행에 실어 저장 때 되돌려 보낸다.
    // 이게 없으면 서버는 위치로 추측할 수밖에 없어 중간 삽입이 "여러 품목 변경"으로 기록된다.
    if (item && item.uid) row.dataset.itemUid = String(item.uid);

    const defaultConsult = (v) => {
        const s = String(v ?? '').trim();
        return s ? s : '상담';
    };
    const isMobileForm = erpIsMobileFormContext();
    const inputClass = isMobileForm ? 'foms-input' : 'form-control form-control-sm';
    const tabularInputClass = isMobileForm ? 'foms-input foms-tabular' : 'form-control form-control-sm';
    const textareaClass = isMobileForm ? 'foms-textarea' : 'form-control form-control-sm';
    const productName = String(item.product_name ?? '');
    const itemAttachmentAccept = isMobileForm ? 'image/*,video/*' : 'image/*';
    const itemAttachmentAriaLabel = isMobileForm
        ? '제품 항목 사진 및 동영상 업로드 영역. 이미지를 붙여넣으면 이 항목에 바로 업로드됩니다.'
        : '제품 항목 실측 이미지 업로드 영역. 이미지를 붙여넣으면 이 항목에 바로 업로드됩니다.';
    const itemAttachmentHint = erpItemAttachmentHintText(productName, 0).replace('항목 1', '항목');
    const itemAttachmentEmpty = erpItemAttachmentEmptyText();
    const itemAttachmentPasteHint = isMobileForm
        ? ''
        : '<div class="small text-muted mt-1">이 박스를 클릭 후 Ctrl+V로 캡처 이미지를 항목에 바로 업로드할 수 있습니다.</div>';
    // 규격 행 목록: spec_rows 우선, 없으면 단일 spec_width/spec_depth/spec_height 또는 spec 파싱
    let specRows = Array.isArray(item.spec_rows) ? item.spec_rows : [];
    if (specRows.length === 0) {
        let specWidth = String(item.spec_width || '').trim();
        let specDepth = String(item.spec_depth || '').trim();
        let specHeight = String(item.spec_height || '').trim();
        if (!specWidth && !specDepth && !specHeight && item.spec) {
            const specStr = String(item.spec || '').trim();
            const parts = specStr.split(/[xX*×]/).map(s => s.trim());
            if (parts.length >= 3) {
                specWidth = parts[0];
                specDepth = parts[1];
                specHeight = parts[2];
            } else if (parts.length === 2) {
                specWidth = parts[0];
                specDepth = parts[1];
            } else if (parts.length === 1) {
                specWidth = parts[0];
            }
        }
        specRows = [{ spec_width: specWidth, spec_depth: specDepth, spec_height: specHeight }];
    }
    // 규격 입력은 구조화 W/D/H 행이 SSOT. W(가로)는 복합 표기(총합·괄호·가산)를 그대로 받고
    // 저장 시 spec(원문)으로 파생 보존된다(출고 W/300은 백엔드 eval_spec_width_mm 기준).
    const buildSpecRowHtml = (sr, showDel) => {
        const w = escapeHtml(String((sr.spec_width ?? sr.w ?? '')).trim());
        const d = escapeHtml(String((sr.spec_depth ?? sr.d ?? '')).trim());
        const h = escapeHtml(String((sr.spec_height ?? sr.h ?? '')).trim());
        const delStyle = showDel ? '' : ' style="display:none;"';
        const wPlaceholder = isMobileForm
            ? '예: 5700(2402+…) 또는 2352+…'
            : '예: 5700(2402+1864+1638) 또는 2352+2100+2860';
        const specMinH = isMobileForm ? 40 : 28;
        const specWField = isMobileForm
            ? `<textarea class="${tabularInputClass} erp-autosize-textarea erp-flex-textarea" data-erp="spec_width" data-spec-row rows="1" data-erp-min-height="${specMinH}" placeholder="${wPlaceholder}" lang="ko">${w}</textarea>`
            : `<input class="${tabularInputClass}" data-erp="spec_width" data-spec-row placeholder="${wPlaceholder}" value="${w}" lang="ko">`;
        const specDField = isMobileForm
            ? `<textarea class="${tabularInputClass} erp-autosize-textarea erp-flex-textarea" data-erp="spec_depth" data-spec-row rows="1" data-erp-min-height="${specMinH}" placeholder="깊이" lang="ko">${d}</textarea>`
            : `<input class="${tabularInputClass}" data-erp="spec_depth" data-spec-row placeholder="깊이" value="${d}" lang="ko">`;
        const specHField = isMobileForm
            ? `<textarea class="${tabularInputClass} erp-autosize-textarea erp-flex-textarea" data-erp="spec_height" data-spec-row rows="1" data-erp-min-height="${specMinH}" placeholder="높이" lang="ko">${h}</textarea>`
            : `<input class="${tabularInputClass}" data-erp="spec_height" data-spec-row placeholder="높이" value="${h}" lang="ko">`;
        return `<div class="erp-spec-row d-flex flex-wrap gap-2 align-items-end mb-1">
<div class="col-12 erp-spec-w-col"><label class="form-label mb-0 small text-muted">W(가로·총폭)</label>${specWField}</div>
<div class="col erp-spec-d-col"><label class="form-label mb-0 small text-muted">D(깊이)</label>${specDField}</div>
<div class="col erp-spec-h-col"><label class="form-label mb-0 small text-muted">H(높이)</label>${specHField}</div>
<button type="button" class="btn btn-sm btn-outline-secondary erp-remove-spec-row-btn"${delStyle}><i class="fas fa-minus"></i></button>
</div>`;
    };
    const specRowsHtml = specRows.map((sr) => buildSpecRowHtml(sr, specRows.length > 1)).join('');
    // 복합 규격 안내(간단) — W*D*H 붙여넣기 자동 분해 + W 복합 폭은 콤마 합산.
    const specExamplesHintHtml = isMobileForm ? `
    <div class="field__hint erp-mobile-spec-hint">W*D*H 붙여넣으면 자동 분해 · 복합 폭은 콤마로 (예: 5700,4512,2300)</div>` : '';
    const internal = defaultConsult(item.internal);
    // 색상: 신규(빈 값)은 '상담' 기본. 저장된 값이 있으면 그대로 로드.
    // 이전 버그로 ' (SK)' suffix가 중복 저장된 레거시 데이터 자동 정리
    let _colorRaw = String(item.color ?? '').trim();
    _colorRaw = _colorRaw.replace(/(\s+\(SK\))+$/g, '').trim();
    const color = _colorRaw || '상담';
    const optionDetail = defaultConsult(item.option_detail);
    const handle = defaultConsult(item.handle);
    const misc = defaultConsult(item.misc);
    const priceAmount = erpCoerceAmount(item.price);
    const price = priceAmount > 0 ? erpFormatDepositDisplay(priceAmount) : '';
    const extraInput = String(item.extra_input ?? '');
    const colorFieldHtml = `
<div class="col-md-6 erp-mobile-full-row">
    <label class="form-label mb-1 small text-primary">색상</label>
    ${erpMobileFlexibleControl('color', '색상', color, { isMobileForm, inputClass, placeholder: '상담' })}
</div>`;
    const optionFieldHtml = `
<div class="col-md-6 erp-mobile-full-row">
    <label class="form-label mb-1 small text-primary">옵션</label>
    ${erpMobileFlexibleControl('option_detail', '옵션', optionDetail, { isMobileForm, inputClass, placeholder: '상담' })}
</div>`;
    const handleFieldHtml = `
<div class="col-md-6 erp-mobile-full-row">
    <label class="form-label mb-1 small text-primary">손잡이</label>
    ${erpMobileFlexibleControl('handle', '손잡이', handle, { isMobileForm, inputClass, placeholder: '상담' })}
</div>`;
    const attributeFieldsHtml = isMobileForm
        ? `${colorFieldHtml}${handleFieldHtml}${optionFieldHtml}`
        : `${colorFieldHtml}${optionFieldHtml}${handleFieldHtml}`;
    const presetFieldsHtml = isMobileForm
        ? `<div class="col-md-6 erp-mobile-full-row">
    <label class="form-label mb-1 small text-primary">내부</label>
    ${erpMobileFlexibleControl('internal', '내부', internal, { isMobileForm, inputClass, placeholder: '상담' })}
</div>
${attributeFieldsHtml}
<div class="col-md-6 erp-mobile-full-row">
    <label class="form-label mb-1 small text-primary">기타 / 설치위치</label>
    ${erpMobileFlexibleControl('misc', '기타 / 설치위치', misc, { isMobileForm, inputClass, placeholder: '상담' })}
</div>`
        : erpBuildDesktopPresetSheet(internal, color, optionDetail, handle, misc, textareaClass);
    const fieldLabelClass = isMobileForm ? 'form-label mb-1 small text-primary' : 'form-label mb-1 small erp-field-label';
    const priceFieldClass = isMobileForm ? 'col-md-6 erp-mobile-full-row' : 'col-12 erp-mobile-full-row';
    // 데스크톱: 기존 항상-펼침 헤더 유지.
    const itemHeadHtml = isMobileForm
        ? `<div class="erp-item-head">
<button type="button" class="erp-item-head-toggle" aria-expanded="false">
    <span class="erp-item-head-chevron" aria-hidden="true"><i class="fas fa-chevron-right"></i></span>
    <span class="fw-bold small erp-item-title">항목</span>
    <span class="erp-item-summary" aria-hidden="true"><span class="erp-item-summary-spec"></span><span class="erp-item-summary-amount"></span></span>
</button>
<button type="button" class="btn btn-sm btn-outline-danger erp-remove-item-btn">
    <i class="fas fa-times"></i>
</button>
</div>`
        : `<div class="d-flex justify-content-between align-items-center mb-2">
<div class="fw-bold small erp-item-title">항목</div>
<button type="button" class="btn btn-sm btn-outline-danger erp-remove-item-btn">
    <i class="fas fa-times"></i>
</button>
</div>`;
    // 항목 실측일 · 시공일(여러 날짜). 모바일은 주문 일정 칸처럼 한 줄 두 칸으로 나란히 둔다.
    const itemMeasureDate = escapeHtml(String(item.measurement_date || '').trim());
    const itemConstructionDate = escapeHtml(String(item.construction_date || '').trim());
    const itemDateInput = (key, val) => `<input type="text" class="${tabularInputClass} erp-item-date-multiple" data-erp="${key}" placeholder="여러 날짜 가능" value="${val}" autocomplete="off" lang="ko">`;
    const itemScheduleFieldsHtml = isMobileForm
        ? `<div class="col-12">
    <div class="field-grid-2 erp-mobile-keep-2col mb-0 erp-item-date-pair">
        <div><label class="form-label mb-1 small text-primary">항목 실측일</label>${itemDateInput('measurement_date', itemMeasureDate)}</div>
        <div><label class="form-label mb-1 small text-primary">항목 시공일</label>${itemDateInput('construction_date', itemConstructionDate)}</div>
    </div>
</div>`
        : `<div class="col-md-6">
    <label class="form-label mb-1 small text-primary">항목 실측일</label>
    ${itemDateInput('measurement_date', itemMeasureDate)}
</div>
<div class="col-md-6">
    <label class="form-label mb-1 small text-primary">항목 시공일</label>
    ${itemDateInput('construction_date', itemConstructionDate)}
</div>`;
    const productMinH = isMobileForm ? 40 : 28;
    const extraInputRows = isMobileForm ? 1 : 2;
    const extraInputMinH = isMobileForm ? 40 : 72;
    const extraInputLargeClass = isMobileForm ? '' : ' erp-flex-textarea--large';
    const productNameFieldHtml = isMobileForm
        ? `<textarea class="${textareaClass} erp-autosize-textarea erp-flex-textarea" data-erp="product_name" rows="1" data-erp-min-height="${productMinH}" lang="ko">${escapeHtml(productName)}</textarea>`
        : `<input class="${inputClass}" data-erp="product_name" value="${escapeHtml(productName)}" lang="ko">`;
    // 도면 없음(운임 · 철거비 · 외부 시공처럼 도면이 필요 없는 품목). 잠금은 erpApplyNoDrawingLock 이 건다.
    const noDrawingBox = `<input type="checkbox" class="form-check-input" data-erp="no_drawing" autocomplete="off"${item.no_drawing === true ? ' checked' : ''}>`;
    const productNameHeadHtml = isMobileForm
        ? `<div class="erp-mobile-section-head">
    <label class="form-label mb-0 small text-primary">제품명</label>
    <label class="erp-mobile-check" data-erp-no-drawing-label>${noDrawingBox}<span>도면 없음</span></label>
</div>`
        : `<div class="d-flex align-items-center gap-2 mb-1 flex-wrap">
    <label class="${fieldLabelClass.replace('mb-1', 'mb-0')}">제품명</label>
    <label class="form-check form-check-inline mb-0 small" data-erp-no-drawing-label>${noDrawingBox}<span class="form-check-label">도면 없음</span></label>
</div>`;
    const itemFieldsHtml = `
<div class="row g-2">
<div class="col-12">
    ${productNameHeadHtml}
    ${productNameFieldHtml}
</div>
<div class="col-12">
    <label class="${fieldLabelClass}">규격 (W × D × H)</label>
    ${specExamplesHintHtml}
    <div class="erp-spec-rows">${specRowsHtml}</div>
    <button type="button" class="btn btn-sm btn-outline-primary mt-1 erp-add-spec-row-btn"><i class="fas fa-plus"></i> 규격 1행 추가</button>
</div>
${presetFieldsHtml}
<div class="${priceFieldClass}">
    <label class="form-label mb-1 small text-primary">항목 금액(원)</label>
    <input class="${tabularInputClass}" data-erp="price" inputmode="numeric" value="${escapeHtml(price)}" lang="ko">
</div>
${itemScheduleFieldsHtml}
<div class="col-12">
    <label class="form-label mb-1 small text-primary">추가 입력</label>
    <textarea class="${textareaClass} erp-autosize-textarea erp-flex-textarea${extraInputLargeClass}" data-erp="extra_input" rows="${extraInputRows}" data-erp-min-height="${extraInputMinH}"
        placeholder="추가 내용을 입력하세요 (여러 줄 가능)" lang="ko">${escapeHtml(extraInput)}</textarea>
</div>
<div class="col-12">
    <div class="border rounded p-2 bg-light" data-erp-attachment-paste-zone="item" tabindex="0"
        aria-label="${itemAttachmentAriaLabel}">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
            <div class="small fw-semibold text-muted erp-item-attachment-hint">${itemAttachmentHint}</div>
            <div class="d-flex gap-1">
                <input type="file" class="d-none erp-item-attachments-input" accept="${itemAttachmentAccept}" multiple data-foms-no-capture onchange="erpUploadItemAttachmentsPromptless(this)">
                <button type="button" class="btn btn-sm btn-outline-primary" onclick="this.previousElementSibling.click()">
                    <i class="fas fa-image"></i> 즉시 추가
                </button>
            </div>
        </div>
        ${itemAttachmentPasteHint}
        <div class="d-flex flex-wrap gap-1 mt-2 erp-item-attachments-gallery">
            <div class="small text-muted">${itemAttachmentEmpty}</div>
        </div>
    </div>
</div>
</div>
`;
    row.innerHTML = isMobileForm
        ? `${itemHeadHtml}<div class="erp-item-collapse">${itemFieldsHtml}</div>`
        : `${itemHeadHtml}${itemFieldsHtml}`;
    erpApplyNoDrawingLock(row, window.__erpLastStructuredData);
    erpBindAutosizeTextareas(row);
    // 모바일: 날짜를 2개 이상 고르면 반 칸에서 뒤가 잘리므로 두 칸을 위아래(한 줄 전체 폭)로 쌓는다.
    const itemDatePair = row.querySelector('.erp-item-date-pair');
    if (itemDatePair) {
        const syncItemDatePairLayout = () => {
            const hasMany = Array.from(itemDatePair.querySelectorAll('.erp-item-date-multiple'))
                .some((el) => String(el.value || '').includes(','));
            itemDatePair.classList.toggle('field-grid-2', !hasMany);
            itemDatePair.classList.toggle('erp-mobile-keep-2col', !hasMany);
            itemDatePair.classList.toggle('d-grid', hasMany);
            itemDatePair.classList.toggle('gap-2', hasMany);
        };
        itemDatePair.addEventListener('change', syncItemDatePairLayout);
        itemDatePair.addEventListener('input', syncItemDatePairLayout);
        syncItemDatePairLayout();
    }

    // W(가로) 칸에 'W*D*H' 복합 규격을 붙여넣으면 곱(*,×) 기준으로 W/D/H에 자동 분해한다.
    function bindSpecWidthPasteSplit(scope) {
        if (!scope) return;
        scope.querySelectorAll('[data-erp="spec_width"]').forEach((wInput) => {
            if (wInput.dataset.erpSpecPasteBound === '1') return;
            wInput.dataset.erpSpecPasteBound = '1';
            wInput.addEventListener('paste', function (e) {
                const raw = (e.clipboardData?.getData('text/plain') || '').trim();
                if (!/[*×]/.test(raw)) return;
                const parts = raw.split(/[*×]/).map((s) => s.trim());
                if (parts.length < 2 || !parts[0]) return;
                e.preventDefault();
                const specRow = this.closest('.erp-spec-row');
                const setVal = (sel, v) => {
                    const el = specRow?.querySelector(sel);
                    if (el && v != null && v !== '') el.value = v;
                };
                setVal('[data-erp="spec_width"]', parts[0]);
                setVal('[data-erp="spec_depth"]', parts[1]);
                if (parts.length >= 3) setVal('[data-erp="spec_height"]', parts[2]);
                this.dispatchEvent(new Event('input', { bubbles: true }));
            });
        });
    }

    function updateSpecRowRemoveVisibility() {
        const container = row.querySelector('.erp-spec-rows');
        if (!container) return;
        const rows = container.querySelectorAll('.erp-spec-row');
        container.querySelectorAll('.erp-remove-spec-row-btn').forEach((btn, i) => {
            btn.style.display = rows.length > 1 ? '' : 'none';
        });
    }
    row.querySelector('.erp-add-spec-row-btn')?.addEventListener('click', () => {
        const container = row.querySelector('.erp-spec-rows');
        if (!container) return;
        const template = document.createElement('div');
        template.innerHTML = buildSpecRowHtml({}, true);
        const div = template.firstElementChild;
        if (!div) return;
        div.querySelector('.erp-remove-spec-row-btn').addEventListener('click', () => {
            div.remove();
            updateSpecRowRemoveVisibility();
        });
        bindSpecWidthPasteSplit(div);
        container.appendChild(div);
        updateSpecRowRemoveVisibility();
    });
    row.querySelectorAll('.erp-remove-spec-row-btn').forEach(btn => {
        btn.addEventListener('click', function () {
            this.closest('.erp-spec-row')?.remove();
            updateSpecRowRemoveVisibility();
        });
    });
    bindSpecWidthPasteSplit(row);
    erpBindPriceInput(row.querySelector('[data-erp="price"]'));

    row.querySelector('[data-erp="extra_input"]')?.addEventListener('paste', (e) => {
        const raw = e.clipboardData?.getData('text/plain') || '';
        let cleaned = raw.replace(/\r\n/g, '\n').replace(/\r/g, '\n');
        cleaned = cleaned.replace(/[\ufeff\u200b\u200c\u200d]/g, '');

        const newlineRuns = cleaned.match(/\n+/g) || [];
        const isChannelTalkPlainText =
            newlineRuns.length > 0 &&
            newlineRuns.every((run) => run.length === 2);

        if (!isChannelTalkPlainText || raw === cleaned) {
            return;
        }

        cleaned = cleaned.replace(/\n\n/g, '\n');

        e.preventDefault();
        const ta = e.currentTarget;
        const start = ta.selectionStart ?? ta.value.length;
        const end = ta.selectionEnd ?? ta.value.length;
        ta.value = ta.value.slice(0, start) + cleaned + ta.value.slice(end);
        ta.selectionStart = ta.selectionEnd = start + cleaned.length;
        ta.dispatchEvent(new Event('input', { bubbles: true }));
    });

    row.querySelector('.erp-remove-item-btn')?.addEventListener('click', async (ev) => {
        // 도면 확정 뒤 저장된 제품은 지우지 않고 '확정 뒤 제품 취소' 창으로(drawing-item-cancel.js).
        if (window.fomsConfirmedItemRemoveIntercept?.(row, ev.currentTarget)) return;
        const removedIndex = erpGetItemIndexFromRow(row);
        if (removedIndex >= 0 && typeof erpReindexItemLinkedAttachmentsAfterItemRemoval === 'function') {
            await erpReindexItemLinkedAttachmentsAfterItemRemoval(removedIndex);
        }
        row.remove();
        erpRefreshItemRowIndices();
        erpRecalcItemsTotal();
        if (window.ErpItemsMasterDetail?.afterRemove) {
            window.ErpItemsMasterDetail.afterRemove(removedIndex);
        }
        if (typeof erpRenderAttachments === 'function') {
            erpRenderAttachments();
        }
    });
    // 모바일 아코디언 헤더 토글
    row.querySelector('.erp-item-head-toggle')?.addEventListener('click', () => {
        erpToggleItemRow(row);
    });
    row.addEventListener('input', (e) => {
        erpRecalcItemsTotal();
        erpUpdateItemSummary(row);
        if (e.target && e.target.dataset && e.target.dataset.erp === 'product_name') {
            erpRefreshItemRowIndices();
            if (typeof erpRenderAttachments === 'function') {
                erpRenderAttachments();
            }
        } else if (window.ErpItemsMasterDetail?.isActive?.()) {
            window.ErpItemsMasterDetail.refresh();
        }
    });
    // Event listener removed as it's now handled by inline onchange="erpUploadItemAttachmentsPromptless(this)"

    setTimeout(() => {
        erpRefreshItemRowIndices();
        if (typeof erpRenderItemAttachmentPanels === 'function') {
            erpRenderItemAttachmentPanels();
        }
    }, 0);
    setTimeout(erpRecalcItemsTotal, 0);
    if (typeof window.erpInitFlatpickrForItemRow === 'function') {
        window.erpInitFlatpickrForItemRow(row);
    }
    // 현장 스펙 즉시견적(플래그 게이트): 드롭다운 부착·라이브 계산. off면 no-op.
    if (window.ERP_SPEC_PICKER_ENABLED && window.ErpSpecCalc) {
        try { window.ErpSpecCalc.enhanceItemRow(row, item); } catch (e) { console.warn('[erp-spec-calc] enhance 실패', e); }
    }
    return row;
}
