/** 예약금과 잔금의 확인 표시를 그린다. */
import { ask } from '../../shell/hub';
import {
  erpCoerceAmount,
  erpResolveBalanceNote,
  erpResolveCashReceipt,
  erpResolveDepositAmount,
  erpResolveDiscountAmount,
  erpResolveFreeInputText,
} from './amounts';
import { getOrdererValue } from './orderer';
import type { AmountValue, OrderDocument, OrderPayment, PaymentKind, SavedPayment } from './types';
import { _erpBoolConfirmed, _erpToKstMinute } from './words';

/** 확인 표시를 그릴 때 읽는 결제 칸. */
type ConfirmMarks = Omit<SavedPayment, 'deposit' | 'discount' | 'discounts'>;

export function _erpPaymentIconSrc(type: PaymentKind, isConfirmed: boolean): string {
    const urls = window.__ERP_PAYMENT_ICON_URLS;
    if (
        urls &&
        urls.depositConfirmed &&
        urls.depositUnconfirmed &&
        urls.balanceConfirmed &&
        urls.balanceUnconfirmed
    ) {
        if (type === "deposit") {
            return isConfirmed ? urls.depositConfirmed : urls.depositUnconfirmed;
        }
        return isConfirmed ? urls.balanceConfirmed : urls.balanceUnconfirmed;
    }
    const base = "/static/images/";
    if (type === "deposit") {
        return isConfirmed ? base + "pay-coin.png" : base + "pay-coin-gray.png";
    }
    return isConfirmed ? base + "pay-bill.png" : base + "pay-bill-gray.png";
}

/** 라홈 표준 예약금(이 금액들은 미확인 시 회색 동전 유지). */
export const ERP_LAHOM_STANDARD_DEPOSIT_AMOUNTS: readonly number[] = Object.freeze([50000, 100000, 200000, 300000, 400000]);

/**
 * 발주사 라홈 + 표준 제외 양의 예약금 → 황금 동전을 보일지 정한다. 보이는 그림만 바꾸고 입금 확인과는 상관없다.
 */
export function _erpShouldShowLahomDepositGold(amount: AmountValue): boolean {
    if (getOrdererValue() !== "라홈") return false;
    const n = erpCoerceAmount(amount);
    if (n <= 0) return false;
    return ERP_LAHOM_STANDARD_DEPOSIT_AMOUNTS.indexOf(n) === -1;
}

export function _erpNormalizePaymentData(sd?: OrderDocument | null): OrderPayment {
    if (!sd) sd = {};
    const pay = sd.payment || {};
    const depositAmount = erpResolveDepositAmount(sd);
    const discountAmount = erpResolveDiscountAmount(sd);

    return {
        deposit: Math.max(0, depositAmount),
        discount: Math.max(0, discountAmount),
        // 할인 항목 줄. 없는 옛 주문은 null — 화면이 discount 숫자를 한 줄로 보여 준다.
        discounts: Array.isArray(pay.discounts) ? pay.discounts : null,
        free_input: erpResolveFreeInputText(sd),
        cash_receipt: erpResolveCashReceipt(sd),
        balance_note: erpResolveBalanceNote(sd),
        deposit_confirmed: _erpBoolConfirmed(pay.deposit_confirmed),
        deposit_confirmed_at: pay.deposit_confirmed_at || null,
        deposit_confirmed_by: pay.deposit_confirmed_by || null,
        deposit_confirmed_by_user_id: pay.deposit_confirmed_by_user_id || null,
        balance_confirmed: _erpBoolConfirmed(pay.balance_confirmed),
        balance_confirmed_at: pay.balance_confirmed_at || null,
        balance_confirmed_by: pay.balance_confirmed_by || null,
        balance_confirmed_by_user_id: pay.balance_confirmed_by_user_id || null,
        balance_method: pay.balance_method || null,
        balance_method_text: pay.balance_method_text || null,
    };
}

function showConfirmed(type: PaymentKind, btn: HTMLElement, icon: HTMLImageElement, paymentData: ConfirmMarks): void {
    icon.classList.add("erp-custom-payment-confirmed");
    icon.classList.remove("erp-custom-payment-unconfirmed");
    icon.classList.remove("erp-custom-payment-lahom-hint");
    icon.src = _erpPaymentIconSrc(type, true);
    const byName = type === "deposit" ? paymentData.deposit_confirmed_by : paymentData.balance_confirmed_by;
    const at = type === "deposit" ? paymentData.deposit_confirmed_at : paymentData.balance_confirmed_at;
    btn.title = "확인됨 (" + byName + " / " + (at ? _erpToKstMinute(at) : "-") + ") - 클릭하여 취소";
}

/** 확인 전이라도 라홈의 예약금이 표준 금액이 아니면 황금 동전을 보인다. */
function showWaiting(type: PaymentKind, btn: HTMLElement, icon: HTMLImageElement): void {
    icon.classList.add("erp-custom-payment-unconfirmed");
    icon.classList.remove("erp-custom-payment-confirmed");
    const amount = document.querySelector<HTMLInputElement>("#erp-deposit-amount")?.value ?? 0;
    const useGoldSrc = type === "deposit" && _erpShouldShowLahomDepositGold(amount);
    icon.classList.toggle("erp-custom-payment-lahom-hint", useGoldSrc);
    icon.src = _erpPaymentIconSrc(type, useGoldSrc);
    btn.title = useGoldSrc
        ? "라홈 비표준 예약금 - 미확인 (클릭하여 확인 완료 처리)"
        : "미확인 - 클릭하여 확인 완료 처리";
}

export function _erpUpdatePaymentConfirmUI(type: PaymentKind, paymentData: ConfirmMarks): void {
    if (type === "balance") {
        ask<(paymentData: ConfirmMarks) => void>("erpRenderBalanceMethodUI")?.(paymentData);
    }
    const btn = document.querySelector<HTMLElement>(
        '.erp-payment-confirm-btn[data-payment-type="' + type + '"]'
    );
    if (!btn) return;
    const icon = btn.querySelector<HTMLImageElement>("img.erp-custom-payment-icon");
    if (!icon) return;

    const isConfirmed = _erpBoolConfirmed(
        type === "deposit" ? paymentData.deposit_confirmed : paymentData.balance_confirmed
    );
    btn.dataset.confirmed = isConfirmed ? "1" : "0";
    if (isConfirmed) showConfirmed(type, btn, icon, paymentData);
    else showWaiting(type, btn, icon);
}

/** 화면에 적힌 예약금과 발주사에 맞춰 예약금 동전 그림만 다시 그린다. 서버에는 보내지 않는다. */
export function _erpRefreshDepositCoinVisual(): void {
    const btn = document.querySelector<HTMLElement>(
        '.erp-payment-confirm-btn[data-payment-type="deposit"]'
    );
    if (!btn) return;
    const pay =
        (window.__erpLastStructuredData &&
            window.__erpLastStructuredData.payment) ||
        {};
    _erpUpdatePaymentConfirmUI("deposit", {
        deposit_confirmed: btn.dataset.confirmed === "1",
        deposit_confirmed_by: pay.deposit_confirmed_by,
        deposit_confirmed_at: pay.deposit_confirmed_at,
    });
}
