/** 받아 온 값을 주문서에 채운다. */
import { ask } from '../../shell/hub';
import { erpRecalcItemsTotal, erpSetBalanceNoteSectionOpen } from './amount-fields';
import { erpFormatDepositDisplay, erpSplitFreeInputForForm } from './amount-text';
import { erpApplyNoDrawingLock } from './item-row-parts';
import { erpOpenFirstItemRow, erpRefreshItemRowIndices } from './item-rows';
import { erpFormatConstructionWorkers, erpJoinSiteAddress, erpManagerNamesFromSd } from './names';
import { erpNewItemRow } from './new-item-row';
import { erpApplyAsStageDisplay, erpSyncRegionalConstructionTypeVisibility, toggleOrdererUI } from './orderer';
import { erpNormalizePaymentData } from './payment-marks';
import { erpSetReceivedTimeControlValue, erpSetScheduleTimeControlValue, erpSyncUrgentReasonVisibility } from './times';
import { erpPhoneHasMemo, formatPhoneAuto } from './words';
import type { AmountValue, DiscountLine, ExtraItems, FlagValue, OrderDocument } from './types';
import { erpLockSplitWorkers } from './workers';

/** 주문서의 칸을 채우는 데 쓰는 값. 서버의 답과 작성하던 내용(자동 저장)이 같은 모양이다. */
export interface OrderFormData {
    structured_data?: OrderDocument | null;
    received_date?: string | null;
    received_time?: string | null;
    notes?: string | null;
    is_self_measurement?: FlagValue;
    is_regional?: FlagValue;
    construction_type?: string | null;
    shipping_scheduled_date?: string | null;
}

/** 실측일 · 시공일 칸에 붙은 달력(flatpickr)에서 쓰는 것만. */
interface DatesPicker {
    selectedDates: Date[];
    setDate(dates: string[]): void;
    clear(tellListeners: boolean): void;
}

/** 옛 스크립트가 달력을 붙이면서 window 에 적어 두는 값. */
type PickerPage = Window & {
    _erpMeasurementDatePicker?: DatesPicker | null;
    _erpConstructionDatePicker?: DatesPicker | null;
};

type FormCell = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;

/** 주문서에 늘 있는 칸. 없으면 채우다 만 화면을 저장하지 못하게 여기서 멈춘다. */
function erpCell(id: string): FormCell {
    return document.querySelector<FormCell>(`#${id}`)!;
}

/** 화면에 따라 없을 수 있는 칸을 채운다. */
function erpFillCell(id: string, value: string): void {
    const el = document.querySelector<FormCell>(`#${id}`);
    if (el) el.value = value;
}

/** 화면에 따라 없을 수 있는 표시를 켜고 끈다. */
function erpFillCheck(id: string, on: boolean): void {
    const el = document.querySelector<HTMLInputElement>(`#${id}`);
    if (el) el.checked = on;
}

/**
 * 여러 날짜 칸 하나를 채운다. 달력이 기억하는 날짜도 함께 바꾼다. 안 바꾸면 빈 칸인데 달력에는 옛 날짜가 골라져 있다.
 */
function erpFillDatesField(inputId: string, picker: DatesPicker | null | undefined, value: string | null | undefined): void {
    const input = erpCell(inputId);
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

function erpFillCustomer(sd: OrderDocument): void {
    erpCell('erp-customer-name').value = sd.parties?.customer?.name || '';
    // 휴대폰 칸은 여러 줄이고 PC 칸은 한 줄이다. 한 줄 칸은 줄바꿈을 그냥 버려 두 번호가 붙으므로 ' / ' 로 잇는다.
    const phoneCell = erpCell('erp-customer-phone');
    const phoneText = String(sd.parties?.customer?.phone || '');
    phoneCell.value = phoneCell.tagName === 'TEXTAREA' ? phoneText : phoneText.trim().replace(/\s*\n\s*/g, ' / ');
    const manual = document.querySelector<HTMLInputElement>('#erp-manual-phone-input');
    // 번호 뒤에 메모를 적어 둔 전화는 [수동입력]을 켜 둔다. 안 켜면 번호 모양을 맞추면서 메모가 지워진다.
    if (manual && erpPhoneHasMemo(phoneCell.value)) manual.checked = true;
    if (!manual?.checked && !/\n/.test(phoneCell.value)) phoneCell.value = formatPhoneAuto(phoneCell.value);
    erpCell('erp-phone-note').value = sd.notes?.phone_note || '';
}

/** 발주사를 채운다. 고를 수 있는 이름이면 고르고, 아니면 직접 입력 칸에 적는다. */
function erpFillOrderer(sd: OrderDocument): void {
    const ordererName = (sd.parties?.orderer?.name || '').trim();
    const selectEl = document.querySelector<HTMLSelectElement>('#erp-orderer-select');
    if (ordererName && selectEl && Array.from(selectEl.options).some(o => o.value === ordererName)) {
        selectEl.value = ordererName;
        erpFillCheck('erp-orderer-direct', false);
        erpFillCell('erp-orderer', '');
    } else {
        erpFillCell('erp-orderer', ordererName);
        erpFillCheck('erp-orderer-direct', true);
    }
    toggleOrdererUI();
}

function erpFillPeopleAndStage(sd: OrderDocument): void {
    // 늦게 붙은 주문서도 이름표 칸으로 바꾼 뒤 채운다. 이미 바꾼 칸은 건너뛴다.
    ask<{ enhanceAll(root: Document): void }>('FomsNameChips')?.enhanceAll(document);
    erpCell('erp-manager').value = erpManagerNamesFromSd(sd).join(', ');
    const workers = document.querySelector<FormCell>('#erp-construction-workers');
    if (workers) {
        workers.value = erpFormatConstructionWorkers(sd.shipment?.construction_workers || []);
        erpLockSplitWorkers(sd);
    }
    erpCell('erp-workflow-stage').value = sd.workflow?.stage || '';
    erpApplyAsStageDisplay();
}

function erpFillMarks(data: OrderFormData, sd: OrderDocument): void {
    erpFillCell('erp-notes', data.notes || '');
    erpFillCell('erp-happy-call', sd.flags?.happy_call || '');
    // 긴급 표시는 주문서에 늘 있다.
    document.querySelector<HTMLInputElement>('#erp-urgent-flag')!.checked = !!sd.flags?.urgent;
    erpCell('erp-urgent-reason').value = sd.flags?.urgent_reason || '';
    erpFillCheck('erp-factory2', !!sd.flags?.factory2);
    erpSyncUrgentReasonVisibility({ clear: !sd.flags?.urgent });
    erpFillCheck('erp-self-measurement', !!data.is_self_measurement);
    erpFillCheck('erp-regional-order', !!data.is_regional);
    erpFillCell('erp-partner-load-date', data.shipping_scheduled_date || '');
    erpFillCell('erp-regional-construction-type', data.construction_type || '');
    erpSyncRegionalConstructionTypeVisibility({ clear: !data.is_regional });
}

function erpFillSiteAndSchedule(sd: OrderDocument): void {
    // 주소와 상세주소는 한 칸에 함께 보여 준다.
    const site = sd.site || {};
    erpCell('erp-address').value = erpJoinSiteAddress(site.address_full || site.address_main || '', site.address_detail || '');
    erpCell('erp-address-note').value = sd.notes?.address_note || '';

    const measurement = sd.schedule?.measurement;
    erpFillDatesField('erp-measurement-date', (window as PickerPage)._erpMeasurementDatePicker, measurement?.date);
    erpSetScheduleTimeControlValue('erp-measurement-time-select', 'erp-measurement-time', measurement?.time || '');
    erpCell('erp-measurement-note').value = sd.notes?.measurement_note || '';

    const construction = sd.schedule?.construction;
    erpFillDatesField('erp-construction-date', (window as PickerPage)._erpConstructionDatePicker, construction?.date);
    erpSetScheduleTimeControlValue('erp-construction-time-select', 'erp-construction-time', construction?.time || sd.shipment?.construction_time || '');
    erpCell('erp-construction-note').value = sd.notes?.construction_note || '';
}

function erpFillItems(sd: OrderDocument): void {
    // 품목 자리는 주문서에 늘 있다.
    const itemsWrap = document.getElementById('erp-items')!;
    itemsWrap.innerHTML = '';
    const items = Array.isArray(sd.items) ? sd.items : [];
    if (items.length === 0) {
        itemsWrap.appendChild(erpNewItemRow({}));
    } else {
        items.forEach(it => itemsWrap.appendChild(erpNewItemRow(it)));
    }
    // 줄을 그릴 때는 화면 사본이 아직 앞 주문 것이라, 이번 주문 값으로 잠금을 다시 맞춘다.
    erpApplyNoDrawingLock(itemsWrap, sd);
    erpRefreshItemRowIndices();
    erpOpenFirstItemRow();
}

function erpFillPayment(sd: OrderDocument): void {
    const paymentData = erpNormalizePaymentData(sd);
    erpFillCell('erp-deposit-amount', erpFormatDepositDisplay(paymentData.deposit));
    erpFillCell('erp-discount-amount', erpFormatDepositDisplay(paymentData.discount));
    // 할인 줄이 없는 옛 주문은 할인 금액을 "할인" 한 줄로 보여 준다.
    ask<(lines: DiscountLine[] | null, amount: AmountValue) => void>('erpSetDiscountItems')?.(paymentData.discounts, paymentData.discount);
    const freeInput = erpSplitFreeInputForForm(paymentData.free_input);
    erpFillCell('erp-free-input-text', freeInput.text);
    erpFillCell('erp-free-input-amount', freeInput.amount > 0 ? erpFormatDepositDisplay(freeInput.amount) : '');
    ask<ExtraItems>('erpExtraItems')?.fill(paymentData.free_input);
    erpFillCell('erp-cash-receipt', paymentData.cash_receipt || '');
    if (document.getElementById('erp-balance-note')) {
        erpFillCell('erp-balance-note', paymentData.balance_note || '');
        erpSetBalanceNoteSectionOpen(!!paymentData.balance_note, { clearValue: false });
    }
    erpRecalcItemsTotal();
}

/**
 * 주문서의 칸을 모두 채운다. 서버에서 불러올 때와 작성하던 내용을 이어 쓸 때(자동 저장)가 함께 쓰니, 칸이 늘면 여기만
 * 고친다. 화면 사본과 저장 번호는 부른 쪽이 정한다.
 */
export function erpFillOrderForm(data: OrderFormData): void {
    const sd = data.structured_data || {};
    erpFillCell('erp-received-date', data.received_date || '');
    erpFillCell('erp-received-time', data.received_time || '');
    erpSetReceivedTimeControlValue(data.received_time || '');
    erpFillCustomer(sd);
    erpFillOrderer(sd);
    erpFillPeopleAndStage(sd);
    erpFillMarks(data, sd);
    erpFillSiteAndSchedule(sd);
    erpFillItems(sd);
    erpFillPayment(sd);
}
