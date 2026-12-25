/** 잔금을 받은 방법을 고르고 저장한다. */
import { erpSetStatus } from './notice';
import { erpIsDraftBackedOrder, erpResolveCurrentOrderId } from './order-id';
import { _erpNormalizePaymentData, _erpUpdatePaymentConfirmUI } from './payment-marks';
import { _erpBoolConfirmed } from './words';

// 잔금 결제수단(서버 foms/services/orders/balance_payment_method.py 미러).
const ERP_BALANCE_METHOD_PRESETS = ['네이버', '카드', '계좌입금'];
const ERP_BALANCE_METHOD_TEXT_MAX = 20;

function erpNormalizeBalanceMethod(method, text) {
    const m = String(method || '').trim();
    if (ERP_BALANCE_METHOD_PRESETS.indexOf(m) >= 0) return { method: m, text: null };
    if (m === 'custom') {
        const t = String(text || '').trim().slice(0, ERP_BALANCE_METHOD_TEXT_MAX);
        if (t) return { method: 'custom', text: t };
    }
    return { method: null, text: null };
}

export function erpBalanceConfirmedSuffix(payment) {
    if (!payment || !_erpBoolConfirmed(payment.balance_confirmed)) return '';
    const n = erpNormalizeBalanceMethod(payment.balance_method, payment.balance_method_text);
    const label = n.method === 'custom' ? n.text : n.method;
    return label ? `(결제 완-${label})` : '(결제 완)';
}

// "직접입력"을 골랐지만 아직 글을 안 쓴 상태(저장값은 없음).
let _erpBalanceMethodCustomPending = false;

export function erpRenderBalanceMethodUI(paymentData) {
    const root = document.getElementById('erp-balance-method-section');
    if (!root) return;
    const pay = paymentData || {};
    const confirmed = _erpBoolConfirmed(pay.balance_confirmed);
    const n = erpNormalizeBalanceMethod(pay.balance_method, pay.balance_method_text);
    if (!confirmed) _erpBalanceMethodCustomPending = false;
    const current = n.method || (confirmed && _erpBalanceMethodCustomPending ? 'custom' : '');
    const editable = root.dataset.editable === '1';
    root.hidden = !confirmed;

    const select = document.getElementById('erp-balance-method');
    if (select) {
        select.value = current;
        select.disabled = !editable;
    }
    root.querySelectorAll('[data-balance-method]').forEach(function (b) {
        b.setAttribute('aria-pressed', b.dataset.balanceMethod === current ? 'true' : 'false');
        b.disabled = !editable;
    });
    const textRow = document.getElementById('erp-balance-method-text-row');
    if (textRow) textRow.hidden = current !== 'custom';
    const textEl = document.getElementById('erp-balance-method-text');
    if (textEl) {
        textEl.disabled = !editable;
        if (document.activeElement !== textEl) textEl.value = n.text || '';
    }
}

let _erpBalanceMethodSaving = false;

export async function erpSaveBalanceMethod(method, text) {
    const prev = window.__erpLastStructuredData && window.__erpLastStructuredData.payment
        ? window.__erpLastStructuredData.payment
        : {};
    if (!_erpBoolConfirmed(prev.balance_confirmed)) return;
    if (_erpBalanceMethodSaving) return;
    _erpBalanceMethodCustomPending = method === 'custom';
    const n = erpNormalizeBalanceMethod(method, text);
    const prevN = erpNormalizeBalanceMethod(prev.balance_method, prev.balance_method_text);
    const next = Object.assign({}, prev, { balance_method: n.method, balance_method_text: n.text });
    if (!window.__erpLastStructuredData) window.__erpLastStructuredData = {};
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
        const res = await fetch(`/api/orders/${targetId}/payment-confirm`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                type: 'balance',
                confirmed: true,
                balance_method: n.method,
                balance_method_text: n.text
            })
        });
        const data = await res.json();
        if (!data.success || !data.payment) {
            throw new Error(data.message || '결제수단 저장에 실패했습니다.');
        }
        const p = _erpNormalizePaymentData({ payment: Object.assign({}, next, data.payment) });
        window.__erpLastStructuredData.payment = p;
        _erpUpdatePaymentConfirmUI('balance', p);
        erpSetStatus('잔금 결제수단을 저장했습니다.');
    } catch (err) {
        console.error(err);
        window.__erpLastStructuredData.payment = prev;
        _erpUpdatePaymentConfirmUI('balance', prev);
        erpSetStatus(err.message || '결제수단 저장에 실패했습니다.', true);
    } finally {
        _erpBalanceMethodSaving = false;
    }
}

export function erpBindBalanceMethodControls() {
    const root = document.getElementById('erp-balance-method-section');
    if (!root || root.dataset.erpBound === '1') return;
    root.dataset.erpBound = '1';
    const textEl = document.getElementById('erp-balance-method-text');
    const currentText = function () { return textEl ? textEl.value : ''; };
    const select = document.getElementById('erp-balance-method');
    if (select) {
        select.addEventListener('change', function () {
            erpSaveBalanceMethod(select.value, currentText());
            if (select.value === 'custom' && textEl) textEl.focus();
        });
    }
    root.querySelectorAll('[data-balance-method]').forEach(function (b) {
        b.addEventListener('click', function () {
            const prev = (window.__erpLastStructuredData && window.__erpLastStructuredData.payment) || {};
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
