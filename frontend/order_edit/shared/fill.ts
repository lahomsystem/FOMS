/** 받아 온 값을 주문서에 채운다. */
import { erpRecalcItemsTotal, erpSetBalanceNoteSectionOpen } from './amount-fields';
import { erpFormatDepositDisplay, erpSplitFreeInputForForm } from './amount-text';
import { erpApplyNoDrawingLock } from './item-row-parts';
import { erpOpenFirstItemRow, erpRefreshItemRowIndices } from './item-rows';
import { erpFormatConstructionWorkers, erpJoinSiteAddress, erpManagerNamesFromSd } from './names';
import { erpNewItemRow } from './new-item-row';
import { erpApplyAsStageDisplay, erpSyncRegionalConstructionTypeVisibility, toggleOrdererUI } from './orderer';
import { _erpNormalizePaymentData } from './payment-marks';
import { erpSetReceivedTimeControlValue, erpSetScheduleTimeControlValue, erpSyncUrgentReasonVisibility } from './times';
import { erpPhoneHasMemo, formatPhoneAuto } from './words';
import { erpLockSplitWorkers } from './workers';

/**
 * 여러 날짜 칸 하나를 채운다. 달력이 기억하는 날짜도 함께 바꾼다 — 안 바꾸면 빈 칸인데 달력에는 옛 날짜가 골라져 있다.
 */
function erpFillDatesField(inputId, picker, value) {
    const input = document.getElementById(inputId);
    const text = value || '';
    input.value = text;
    if (!picker) return;
    const dates = text.split(',').map(s => s.trim()).filter(s => /^\d{4}-\d{2}-\d{2}$/.test(s));
    if (dates.length) {
        picker.setDate(dates);
    } else if (picker.selectedDates.length) {
        picker.clear(false);  // 칸의 글까지 지우니 다시 넣는다
        input.value = text;
    }
}

/**
 * 주문 폼의 칸을 모두 채운다. 서버에서 불러올 때(erpLoadStructured)와 작성하던 내용을 이어쓸 때(erp-order-autosave.js)가
 * 같이 쓴다 — 칸이 늘면 여기만 고친다. 화면 사본 · 저장 번호 같은 전역은 부른 쪽이 정한다.
 *
 * @param {Object} data GET /structured 응답과 같은 모양(structured_data · received_date · notes …).
 */
export function erpFillOrderForm(data) {
    const sd = data.structured_data || {};
    const receivedDateEl = document.getElementById('erp-received-date');
    const receivedTimeEl = document.getElementById('erp-received-time');
    if (receivedDateEl) receivedDateEl.value = data.received_date || '';
    if (receivedTimeEl) receivedTimeEl.value = data.received_time || '';
    erpSetReceivedTimeControlValue(data.received_time || '');
    document.getElementById('erp-customer-name').value = sd?.parties?.customer?.name || '';
    // 휴대폰 칸은 여러 줄이고 PC 칸은 한 줄이다. 한 줄 칸은 줄바꿈을 그냥 버려 두 번호가 붙으므로 ' / ' 로 잇는다.
    const phoneCell = document.getElementById('erp-customer-phone');
    const phoneText = String(sd?.parties?.customer?.phone || '');
    phoneCell.value = phoneCell.tagName === 'TEXTAREA' ? phoneText : phoneText.trim().replace(/\s*\n\s*/g, ' / ');
    try {
        const erpManualPhone = document.getElementById('erp-manual-phone-input');
        const erpPhoneEl = document.getElementById('erp-customer-phone');
        // 번호 뒤에 메모를 적어 둔 전화는 [수동입력]을 켜 둔다. 안 켜면 번호 모양을 맞추면서 메모가 지워진다.
        if (erpManualPhone && erpPhoneEl && erpPhoneHasMemo(erpPhoneEl.value)) erpManualPhone.checked = true;
        if ((!erpManualPhone || !erpManualPhone.checked) && erpPhoneEl && !/\n/.test(erpPhoneEl.value || '')) {
            erpPhoneEl.value = formatPhoneAuto(erpPhoneEl.value);
        }
    } catch (e) { }
    document.getElementById('erp-phone-note').value = sd?.notes?.phone_note || '';
    (function () {
        const ordererName = (sd?.parties?.orderer?.name || '').trim();
        const selectEl = document.getElementById('erp-orderer-select');
        const inputEl = document.getElementById('erp-orderer');
        const directCb = document.getElementById('erp-orderer-direct');
        // 선택지에 있는 이름이면(출고 설정 발주사 목록 · 켜진 프리랜서 맞출 이름 — FCOMM-01 D3) 고르고, 아니면 직접 입력.
        const inSelect = !!(ordererName && selectEl && Array.prototype.some.call(selectEl.options, function (o) { return o.value === ordererName; }));
        if (inSelect) {
            if (selectEl) selectEl.value = ordererName;
            if (directCb) directCb.checked = false;
            if (inputEl) inputEl.value = '';
        } else {
            if (inputEl) inputEl.value = ordererName;
            if (directCb) directCb.checked = true;
        }
        toggleOrdererUI();
    })();
    // 조각(fragment)으로 늦게 붙은 폼도 뱃지 칸으로 바꾼 뒤 채운다(이미 바꾼 칸은 건너뛴다).
    if (window.FomsNameChips) window.FomsNameChips.enhanceAll(document);
    document.getElementById('erp-manager').value = erpManagerNamesFromSd(sd).join(', ');
    const erpConstructionWorkersEl = document.getElementById('erp-construction-workers');
    if (erpConstructionWorkersEl) {
        erpConstructionWorkersEl.value = erpFormatConstructionWorkers(sd?.shipment?.construction_workers || []);
        erpLockSplitWorkers(sd);
    }
    document.getElementById('erp-workflow-stage').value = sd?.workflow?.stage || '';
    erpApplyAsStageDisplay();
    const erpNotesEl = document.getElementById('erp-notes');
    if (erpNotesEl) erpNotesEl.value = data.notes || '';
    const erpHappyCallEl = document.getElementById('erp-happy-call');
    if (erpHappyCallEl) erpHappyCallEl.value = sd?.flags?.happy_call || '';
    document.getElementById('erp-urgent-flag').checked = !!sd?.flags?.urgent;
    document.getElementById('erp-urgent-reason').value = sd?.flags?.urgent_reason || '';
    const factory2El = document.getElementById('erp-factory2');
    if (factory2El) factory2El.checked = !!sd?.flags?.factory2;
    erpSyncUrgentReasonVisibility({ clear: !sd?.flags?.urgent });
    const selfMeasEl = document.getElementById('erp-self-measurement');
    if (selfMeasEl) selfMeasEl.checked = !!data.is_self_measurement;
    const regionalEl = document.getElementById('erp-regional-order');
    if (regionalEl) regionalEl.checked = !!data.is_regional;
    const partnerLoadDateEl = document.getElementById('erp-partner-load-date');
    if (partnerLoadDateEl) partnerLoadDateEl.value = data.shipping_scheduled_date || '';
    const regionalConstructionTypeEl = document.getElementById('erp-regional-construction-type');
    if (regionalConstructionTypeEl) {
        regionalConstructionTypeEl.value = data.construction_type || '';
    }
    erpSyncRegionalConstructionTypeVisibility({ clear: !data.is_regional });
    // 주소 로드: 주소+상세주소는 한 필드(erp-address)에 함께 표기
    const site = sd?.site || {};
    const addressFull = site.address_full || site.address_main || '';
    const addressDetail = site.address_detail || '';
    document.getElementById('erp-address').value = erpJoinSiteAddress(addressFull, addressDetail);
    document.getElementById('erp-address-note').value = sd?.notes?.address_note || '';
    erpFillDatesField('erp-measurement-date', window._erpMeasurementDatePicker, sd?.schedule?.measurement?.date);
    const measurementTime = sd?.schedule?.measurement?.time || '';
    erpSetScheduleTimeControlValue('erp-measurement-time-select', 'erp-measurement-time', measurementTime);
    document.getElementById('erp-measurement-note').value = sd?.notes?.measurement_note || '';
    erpFillDatesField('erp-construction-date', window._erpConstructionDatePicker, sd?.schedule?.construction?.date);
    const constructionTime = sd?.schedule?.construction?.time || sd?.shipment?.construction_time || '';
    erpSetScheduleTimeControlValue('erp-construction-time-select', 'erp-construction-time', constructionTime);
    document.getElementById('erp-construction-note').value = sd?.notes?.construction_note || '';

    const itemsWrap = document.getElementById('erp-items');
    itemsWrap.innerHTML = '';
    const items = Array.isArray(sd.items) ? sd.items : [];
    if (items.length === 0) {
        itemsWrap.appendChild(erpNewItemRow({}));
    } else {
        items.forEach(it => itemsWrap.appendChild(erpNewItemRow(it)));
    }
    // 행을 그릴 때는 화면 사본이 아직 직전 주문 것이라, 이번 주문 값으로 잠금을 다시 맞춘다.
    erpApplyNoDrawingLock(itemsWrap, sd);
    erpRefreshItemRowIndices();
    erpOpenFirstItemRow();

    const paymentData = _erpNormalizePaymentData(sd);
    const depositEl = document.getElementById('erp-deposit-amount');
    if (depositEl) {
        depositEl.value = erpFormatDepositDisplay(paymentData.deposit);
    }
    const discountEl = document.getElementById('erp-discount-amount');
    if (discountEl) {
        discountEl.value = erpFormatDepositDisplay(paymentData.discount);
    }
    // 할인 항목 줄(payment.discounts). 없으면 옛 discount 숫자를 "할인" 한 줄로 보여 준다.
    if (typeof window.erpSetDiscountItems === 'function') {
        window.erpSetDiscountItems(paymentData.discounts, paymentData.discount);
    }
    const freeInputParts = erpSplitFreeInputForForm(paymentData.free_input);
    const freeInputTextEl = document.getElementById('erp-free-input-text');
    if (freeInputTextEl) {
        freeInputTextEl.value = freeInputParts.text;
    }
    const freeInputEl = document.getElementById('erp-free-input-amount');
    if (freeInputEl) {
        freeInputEl.value = freeInputParts.amount > 0
            ? erpFormatDepositDisplay(freeInputParts.amount)
            : '';
    }
    const cashReceiptEl = document.getElementById('erp-cash-receipt');
    if (cashReceiptEl) {
        cashReceiptEl.value = paymentData.cash_receipt || '';
    }
    const balanceNoteEl = document.getElementById('erp-balance-note');
    if (balanceNoteEl) {
        balanceNoteEl.value = paymentData.balance_note || '';
        erpSetBalanceNoteSectionOpen(!!paymentData.balance_note, { clearValue: false });
    }
    erpRecalcItemsTotal();
}
