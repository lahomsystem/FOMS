/** 저장된 값에서 예약금 · 할인 · 직접 입력 금액을 읽고 합계를 만든다. */
import { ask } from '../../shell/hub';
import { erpParseFreeInputAmountFromField } from './amount-text';
import type { AmountValue, ExtraItems, OrderDocument, OrderTotals } from './types';

export function erpCoerceAmount(value: AmountValue): number {
    if (value == null) return 0;
    if (typeof value === "object") {
        return erpCoerceAmount(value.amount || value.raw || 0);
    }
    if (typeof value === "number") {
        return Number.isFinite(value) && value > 0 ? Math.round(value) : 0;
    }
    const digits = String(value || "").replace(/[^0-9]/g, "");
    return digits ? parseInt(digits, 10) : 0;
}

export function erpResolveDepositAmount(sd?: OrderDocument | null): number {
    sd = sd || {};
    const modernPayment = sd.payment || {};
    const legacyPayments = sd.payments || {};
    const modernDeposit = erpCoerceAmount(modernPayment.deposit);
    if (modernDeposit > 0) return modernDeposit;
    return erpCoerceAmount(legacyPayments.deposit);
}

export function erpResolveDiscountAmount(sd?: OrderDocument | null): number {
    sd = sd || {};
    const modernPayment = sd.payment || {};
    const totals = sd.totals || {};
    const modernDiscount = erpCoerceAmount(modernPayment.discount);
    if (modernDiscount > 0) return modernDiscount;
    return erpCoerceAmount(totals.discount_amount);
}

export function erpResolveCashReceipt(sd?: OrderDocument | null): string {
    sd = sd || {};
    const modernPayment = sd.payment || {};
    if (Object.prototype.hasOwnProperty.call(modernPayment, 'cash_receipt')) {
        return String(modernPayment.cash_receipt || '').trim();
    }
    const legacyPayments = sd.payments || {};
    const legacyEntry = legacyPayments.cash_receipt;
    if (legacyEntry && typeof legacyEntry === 'object') {
        return String(legacyEntry.value || legacyEntry.raw || '').trim();
    }
    return String(legacyEntry || '').trim();
}

export function erpResolveBalanceNote(sd?: OrderDocument | null): string {
    sd = sd || {};
    const modernPayment = sd.payment || {};
    if (Object.prototype.hasOwnProperty.call(modernPayment, 'balance_note')) {
        return String(modernPayment.balance_note || '').trim();
    }
    return '';
}

export function erpResolveFreeInputText(sd?: OrderDocument | null): string {
    sd = sd || {};
    const modernPayment = sd.payment || {};
    if (Object.prototype.hasOwnProperty.call(modernPayment, 'free_input')) {
        return String(modernPayment.free_input || '').trim();
    }
    const legacyPayments = sd.payments || {};
    const legacyEntry = legacyPayments.free_input;
    if (legacyEntry && typeof legacyEntry === 'object') {
        return String(legacyEntry.value || legacyEntry.raw || '').trim();
    }
    return String(legacyEntry || '').trim();
}

export function erpSumFreeInputAmountFromText(text: string | null | undefined): number {
    const raw = String(text || "").trim();
    if (!raw) return 0;
    let sum = 0;
    const lines = raw.replace(/\r\n/g, "\n").replace(/\r/g, "\n").split("\n");
    for (let i = 0; i < lines.length; i += 1) {
        const trimmed = String(lines[i] || "").trim();
        if (!trimmed) continue;
        let amountPart = trimmed;
        const afterColon = trimmed.match(/^[^:：]+[:：]\s*(.+)$/)?.[1];
        if (afterColon) amountPart = afterColon.trim();
        const n = erpCoerceAmount(amountPart);
        if (n > 0) sum += n;
    }
    return sum;
}

export function erpParseFreeInputAmount(): number {
    return erpParseFreeInputAmountFromField() + (ask<ExtraItems>('erpExtraItems')?.total() ?? 0);
}

export function erpBuildTotals(
    itemsTotal: AmountValue,
    depositAmount: AmountValue,
    discountAmount: AmountValue,
    freeInputAmount: AmountValue,
): OrderTotals {
    const itemsSubtotal = erpCoerceAmount(itemsTotal);
    const freeInput = erpCoerceAmount(freeInputAmount);
    const total = itemsSubtotal + freeInput;
    const deposit = erpCoerceAmount(depositAmount);
    const discount = erpCoerceAmount(discountAmount);
    const balance = Math.max(0, total - deposit - discount);
    const shippingPrice = Math.max(0, total - discount);
    return {
        items_total: itemsSubtotal,
        free_input_amount: freeInput,
        contract_total: total,
        deposit_amount: deposit,
        discount_amount: discount,
        balance_amount: balance,
        final_amount: balance,
        shipping_price: shippingPrice,
    };
}
