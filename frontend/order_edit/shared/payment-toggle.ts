/** 예약금과 잔금의 확인 단추를 누르면 상태를 바꾼다. */
import { erpSetStatus } from './notice';
import { erpIsDraftBackedOrder, erpResolveCurrentOrderId } from './order-id';
import { _erpNormalizePaymentData, _erpUpdatePaymentConfirmUI } from './payment-marks';

export function erpToggleLocalPaymentState(pType, targetConfirmed) {
    const previousPayment = window.__erpLastStructuredData && window.__erpLastStructuredData.payment
        ? window.__erpLastStructuredData.payment
        : {};
    const nextPayment = _erpNormalizePaymentData({ payment: previousPayment });

    if (pType === 'deposit') {
        nextPayment.deposit_confirmed = targetConfirmed;
        nextPayment.deposit_confirmed_at = targetConfirmed ? new Date().toISOString() : null;
        nextPayment.deposit_confirmed_by = targetConfirmed ? '저장 전' : null;
        nextPayment.deposit_confirmed_by_user_id = null;
    } else {
        nextPayment.balance_confirmed = targetConfirmed;
        nextPayment.balance_confirmed_at = targetConfirmed ? new Date().toISOString() : null;
        nextPayment.balance_confirmed_by = targetConfirmed ? '저장 전' : null;
        nextPayment.balance_confirmed_by_user_id = null;
        if (!targetConfirmed) {
            nextPayment.balance_method = null;
            nextPayment.balance_method_text = null;
        }
    }

    if (!window.__erpLastStructuredData || typeof window.__erpLastStructuredData !== 'object') {
        window.__erpLastStructuredData = {};
    }
    window.__erpLastStructuredData.payment = nextPayment;
    _erpUpdatePaymentConfirmUI(pType, nextPayment);
    erpSetStatus('결제 확인 상태가 저장 전 임시 반영되었습니다. 최종 저장 버튼을 누르면 저장됩니다.');
}

// Shared-form island logic (runs after helper block above in this file).
export let _paymentTogglePending = false;

export async function erpTogglePayment(btn, pType) {
    if (_paymentTogglePending) return;
    
    let targetId = erpResolveCurrentOrderId();
    const isConfirmedNow = btn.dataset.confirmed === '1';
    const targetConfirmed = !isConfirmedNow;

    if (targetId <= 0 || erpIsDraftBackedOrder()) {
        erpToggleLocalPaymentState(pType, targetConfirmed);
        return;
    }

    _paymentTogglePending = true;
    
    // ================= Optimistic UI Update ================= //
    const originalPaymentData = window.__erpLastStructuredData && window.__erpLastStructuredData.payment 
        ? { ...window.__erpLastStructuredData.payment } 
        : _erpNormalizePaymentData({});
    
    const optimisticPaymentData = { ...originalPaymentData };
    if (pType === 'deposit') {
        optimisticPaymentData.deposit_confirmed = targetConfirmed;
        optimisticPaymentData.deposit_confirmed_by = '처리 중...';
        optimisticPaymentData.deposit_confirmed_at = new Date().toISOString();
    } else {
        optimisticPaymentData.balance_confirmed = targetConfirmed;
        optimisticPaymentData.balance_confirmed_by = '처리 중...';
        optimisticPaymentData.balance_confirmed_at = new Date().toISOString();
        if (!targetConfirmed) {
            optimisticPaymentData.balance_method = null;
            optimisticPaymentData.balance_method_text = null;
        }
    }
    
    if (!window.__erpLastStructuredData) window.__erpLastStructuredData = {};
    window.__erpLastStructuredData.payment = optimisticPaymentData;
    _erpUpdatePaymentConfirmUI(pType, optimisticPaymentData);
    // ======================================================= //
    
    try {
        const res = await fetch(`/api/orders/${targetId}/payment-confirm`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                type: pType,
                confirmed: targetConfirmed
            })
        });
        const data = await res.json();
        if (data.success && data.payment) {
            const p = _erpNormalizePaymentData({
                payment: Object.assign({}, originalPaymentData, data.payment),
            });
            window.__erpLastStructuredData.payment = p;
            _erpUpdatePaymentConfirmUI(pType, p);
        } else {
            alert(data.message || '상태 변경에 실패했습니다.');
            throw new Error(data.message || '상태 변경 처리 실패');
        }
    } catch (err) {
        console.error(err);
        // Rollback on error
        window.__erpLastStructuredData.payment = originalPaymentData;
        _erpUpdatePaymentConfirmUI(pType, originalPaymentData);
    } finally {
        _paymentTogglePending = false;
    }
}
