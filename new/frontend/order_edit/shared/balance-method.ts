/** 잔금을 받은 방법을 고르고 저장한다. */
import { erpSetStatus } from './notice';
import { erpIsDraftBackedOrder, erpResolveCurrentOrderId } from './order-id';
import { erpNormalizePaymentData, erpUpdatePaymentConfirmUI } from './payment-marks';
import { putAnsweredPayment, sendPaymentConfirm } from './payment-toggle';
import type { SavedPayment } from './types';
import { erpBoolConfirmed } from './words';

/** 고를 수 있는 결제수단. 서버가 받는 목록과 같아야 한다. */
const ERP_BALANCE_METHOD_PRESETS: readonly string[] = ['네이버', '카드', '계좌입금'];
const ERP_BALANCE_METHOD_TEXT_MAX = 20;

type BalanceMarks = Pick<SavedPayment, 'balance_confirmed' | 'balance_method' | 'balance_method_text'>;

function erpNormalizeBalanceMethod(method: string | null | undefined, text: string | null | undefined): { method: string | null; text: string | null } {
    const m = String(method || '').trim();
    if (ERP_BALANCE_METHOD_PRESETS.indexOf(m) >= 0) return { method: m, text: null };
    if (m === 'custom') {
        const t = String(text || '').trim().slice(0, ERP_BALANCE_METHOD_TEXT_MAX);
        if (t) return { method: 'custom', text: t };
    }
    return { method: null, text: null };
}

export function erpBalanceConfirmedSuffix(payment?: BalanceMarks | null): string {
    if (!payment || !erpBoolConfirmed(payment.balance_confirmed)) return '';
    const n = erpNormalizeBalanceMethod(payment.balance_method, payment.balance_method_text);
    const label = n.method === 'custom' ? n.text : n.method;
    return label ? `(결제 완-${label})` : '(결제 완)';
}

/** '직접입력'을 골랐지만 아직 글을 쓰지 않았는지. 이때 저장된 값은 없다. */
let _erpBalanceMethodCustomPending = false;

export function erpRenderBalanceMethodUI(paymentData?: BalanceMarks | null): void {
    const root = document.getElementById('erp-balance-method-section');
    if (!root) return;
    const pay = paymentData || {};
    const confirmed = erpBoolConfirmed(pay.balance_confirmed);
    const n = erpNormalizeBalanceMethod(pay.balance_method, pay.balance_method_text);
    if (!confirmed) _erpBalanceMethodCustomPending = false;
    const current = n.method || (confirmed && _erpBalanceMethodCustomPending ? 'custom' : '');
    const editable = root.dataset.editable === '1';
    root.hidden = !confirmed;

    const select = document.querySelector<HTMLSelectElement>('#erp-balance-method');
    if (select) {
        select.value = current;
        select.disabled = !editable;
    }
    root.querySelectorAll<HTMLButtonElement>('[data-balance-method]').forEach(function (b) {
        b.setAttribute('aria-pressed', b.dataset.balanceMethod === current ? 'true' : 'false');
        b.disabled = !editable;
    });
    const textRow = document.getElementById('erp-balance-method-text-row');
    if (textRow) textRow.hidden = current !== 'custom';
    const textEl = document.querySelector<HTMLInputElement>('#erp-balance-method-text');
    if (textEl) {
        textEl.disabled = !editable;
        if (document.activeElement !== textEl) textEl.value = n.text || '';
    }
}

/** 결제수단을 보내고 답을 기다리는 중인지. 그동안 또 고른 것은 받지 않는다. */
let _erpBalanceMethodSaving = false;

export async function erpSaveBalanceMethod(method?: string | null, text?: string | null): Promise<void> {
    const prev: SavedPayment = window.__erpLastStructuredData?.payment || {};
    if (!erpBoolConfirmed(prev.balance_confirmed)) return;
    if (_erpBalanceMethodSaving) return;
    _erpBalanceMethodCustomPending = method === 'custom';
    const n = erpNormalizeBalanceMethod(method, text);
    const prevN = erpNormalizeBalanceMethod(prev.balance_method, prev.balance_method_text);
    const next = Object.assign({}, prev, { balance_method: n.method, balance_method_text: n.text });
    if (!window.__erpLastStructuredData) window.__erpLastStructuredData = {}; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    window.__erpLastStructuredData.payment = next;
    erpRenderBalanceMethodUI(next);
    if (n.method === prevN.method && n.text === prevN.text) return;

    const targetId = erpResolveCurrentOrderId();
    if (targetId <= 0 || erpIsDraftBackedOrder()) {
        erpSetStatus('잔금 결제수단이 저장 전 임시 반영되었습니다. 최종 저장 버튼을 누르면 저장됩니다.');
        return;
    }
    _erpBalanceMethodSaving = true;
    try {
        const data = await sendPaymentConfirm(targetId, {
            type: 'balance',
            confirmed: true,
            balance_method: n.method,
            balance_method_text: n.text
        });
        if (!data.success || !data.payment) {
            throw new Error(data.message || '결제수단 저장에 실패했습니다.');
        }
        const p = erpNormalizePaymentData({ payment: Object.assign({}, next, data.payment) });
        putAnsweredPayment(p);
        erpUpdatePaymentConfirmUI('balance', p);
        erpSetStatus('잔금 결제수단을 저장했습니다.');
    } catch (err) {
        console.error(err);
        putAnsweredPayment(prev);
        erpUpdatePaymentConfirmUI('balance', prev);
        erpSetStatus((err as Error).message || '결제수단 저장에 실패했습니다.', true);
    } finally {
        _erpBalanceMethodSaving = false;
    }
}

export function erpBindBalanceMethodControls(): void {
    const root = document.getElementById('erp-balance-method-section');
    if (!root || root.dataset.erpBound === '1') return;
    root.dataset.erpBound = '1';
    const textEl = document.querySelector<HTMLInputElement>('#erp-balance-method-text');
    const currentText = function () { return textEl ? textEl.value : ''; };
    const select = document.querySelector<HTMLSelectElement>('#erp-balance-method');
    if (select) {
        select.addEventListener('change', function () {
            erpSaveBalanceMethod(select.value, currentText());
            if (select.value === 'custom' && textEl) textEl.focus();
        });
    }
    root.querySelectorAll<HTMLButtonElement>('[data-balance-method]').forEach(function (b) {
        b.addEventListener('click', function () {
            const prev: SavedPayment = window.__erpLastStructuredData?.payment || {};
            const cur = erpNormalizeBalanceMethod(prev.balance_method, prev.balance_method_text).method
                || (_erpBalanceMethodCustomPending ? 'custom' : '');
            const picked = b.dataset.balanceMethod === cur ? '' : b.dataset.balanceMethod;
            erpSaveBalanceMethod(picked, currentText());
            if (picked === 'custom' && textEl) textEl.focus();
        });
    });
    if (textEl) {
        textEl.addEventListener('change', function () {
            erpSaveBalanceMethod('custom', textEl.value);
        });
    }
}
