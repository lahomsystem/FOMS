/** 예약금과 잔금의 확인 표시를 그린다. */
import {
  erpCoerceAmount,
  erpResolveBalanceNote,
  erpResolveCashReceipt,
  erpResolveDepositAmount,
  erpResolveDiscountAmount,
  erpResolveFreeInputText,
} from './amounts';
import { getOrdererValue } from './orderer';
import { _erpBoolConfirmed, _erpToKstMinute } from './words';

export const _erpPaymentIconSrc =
    window._erpPaymentIconSrc ||
    function _erpPaymentIconSrc(type, isConfirmed) {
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
    };

/** 라홈 표준 예약금(이 금액들은 미확인 시 회색 동전 유지). */
export const ERP_LAHOM_STANDARD_DEPOSIT_AMOUNTS =
    window.ERP_LAHOM_STANDARD_DEPOSIT_AMOUNTS ||
    Object.freeze([50000, 100000, 200000, 300000, 400000]);

/**
 * 발주사 라홈 + 표준 제외 양의 예약금 → 황금 동전 표시 여부.
 * 확정(deposit_confirmed)과 무관한 시각 힌트만 담당.
 */
export const _erpShouldShowLahomDepositGold =
    window._erpShouldShowLahomDepositGold ||
    function _erpShouldShowLahomDepositGold(amount) {
        const orderer =
            typeof getOrdererValue === "function" ? getOrdererValue() : "";
        if (orderer !== "라홈") return false;
        const n = erpCoerceAmount(amount);
        if (n <= 0) return false;
        return ERP_LAHOM_STANDARD_DEPOSIT_AMOUNTS.indexOf(n) === -1;
    };

export const _erpNormalizePaymentData =
    window._erpNormalizePaymentData ||
    function _erpNormalizePaymentData(sd) {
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
    };

export const _erpUpdatePaymentConfirmUI =
    window._erpUpdatePaymentConfirmUI ||
    function _erpUpdatePaymentConfirmUI(type, paymentData) {
        if (type === "balance" && typeof window.erpRenderBalanceMethodUI === "function") {
            window.erpRenderBalanceMethodUI(paymentData);
        }
        const btn = document.querySelector(
            '.erp-payment-confirm-btn[data-payment-type="' + type + '"]'
        );
        if (!btn) return;
        const icon = btn.querySelector("img.erp-custom-payment-icon");
        if (!icon) return;

        const raw = type === "deposit" ? paymentData.deposit_confirmed : paymentData.balance_confirmed;
        const isConfirmed = _erpBoolConfirmed(raw);
        btn.dataset.confirmed = isConfirmed ? "1" : "0";

        if (isConfirmed) {
            icon.classList.add("erp-custom-payment-confirmed");
            icon.classList.remove("erp-custom-payment-unconfirmed");
            icon.classList.remove("erp-custom-payment-lahom-hint");
            icon.src = _erpPaymentIconSrc(type, true);
            const byName =
                type === "deposit"
                    ? paymentData.deposit_confirmed_by
                    : paymentData.balance_confirmed_by;
            const at =
                type === "deposit"
                    ? paymentData.deposit_confirmed_at
                    : paymentData.balance_confirmed_at;
            btn.title =
                "확인됨 (" +
                byName +
                " / " +
                (at ? _erpToKstMinute(at) : "-") +
                ") - 클릭하여 취소";
            return;
        }

        icon.classList.add("erp-custom-payment-unconfirmed");
        icon.classList.remove("erp-custom-payment-confirmed");
        // 라홈 비표준 예약금: 미확인이어도 황금 동전(pay-coin.png) 표시. 확정 상태는 그대로.
        let useGoldSrc = false;
        if (type === "deposit") {
            const depositEl = document.getElementById("erp-deposit-amount");
            useGoldSrc = _erpShouldShowLahomDepositGold(
                depositEl ? depositEl.value : 0
            );
        }
        if (useGoldSrc) {
            icon.classList.add("erp-custom-payment-lahom-hint");
        } else {
            icon.classList.remove("erp-custom-payment-lahom-hint");
        }
        icon.src = _erpPaymentIconSrc(type, useGoldSrc);
        btn.title = useGoldSrc
            ? "라홈 비표준 예약금 - 미확인 (클릭하여 확인 완료 처리)"
            : "미확인 - 클릭하여 확인 완료 처리";
    };

/** DOM 예약금/발주사 기준 예약금 동전 아이콘만 재동기화(확정 API 무호출). */
export const _erpRefreshDepositCoinVisual =
    window._erpRefreshDepositCoinVisual ||
    function _erpRefreshDepositCoinVisual() {
        const btn = document.querySelector(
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
    };
