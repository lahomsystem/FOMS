/** 예약금과 잔금의 확인 단추를 누르면 상태를 바꾼다. */
import { erpSetStatus } from './notice';
import { erpIsDraftBackedOrder, erpResolveCurrentOrderId } from './order-id';
import { erpNormalizePaymentData, erpUpdatePaymentConfirmUI } from './payment-marks';
import type { PaymentKind, SavedPayment } from './types';

export interface PaymentAnswer {
    success?: boolean;
    payment?: SavedPayment | null;
    message?: string | null;
}

interface PaymentRequest {
    type: PaymentKind;
    confirmed: boolean;
    balance_method?: string | null;
    balance_method_text?: string | null;
}

/** 결제 확인이나 잔금 결제수단을 서버에 저장한다. */
export async function sendPaymentConfirm(orderId: number, body: PaymentRequest): Promise<PaymentAnswer> {
    const res = await fetch(`/api/orders/${orderId}/payment-confirm`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
    });
    return res.json();
}

/** 보내기 전에 만들어 둔 주문 값에 결제 칸을 넣는다. */
export function putAnsweredPayment(payment: SavedPayment): void {
    // 보내기 전에 꼭 만들어 둔다. 기다리는 사이에 누가 비웠으면 조용히 넘어가지 않고 여기서 터져야 한다.
    window.__erpLastStructuredData!.payment = payment;
}

export function erpToggleLocalPaymentState(pType: PaymentKind, targetConfirmed: boolean): void {
    const previousPayment = window.__erpLastStructuredData && window.__erpLastStructuredData.payment
        ? window.__erpLastStructuredData.payment
        : {};
    const nextPayment = erpNormalizePaymentData({ payment: previousPayment });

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
        window.__erpLastStructuredData = {}; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    }
    window.__erpLastStructuredData.payment = nextPayment;
    erpUpdatePaymentConfirmUI(pType, nextPayment);
    erpSetStatus('결제 확인 상태가 저장 전 임시 반영되었습니다. 최종 저장 버튼을 누르면 저장됩니다.');
}

/** 서버 답을 기다리는 동안 보여 줄 결제 값을 만든다. */
function waitingPayment(original: SavedPayment, pType: PaymentKind, targetConfirmed: boolean): SavedPayment {
    const waiting = { ...original };
    if (pType === 'deposit') {
        waiting.deposit_confirmed = targetConfirmed;
        waiting.deposit_confirmed_by = '처리 중...';
        waiting.deposit_confirmed_at = new Date().toISOString();
    } else {
        waiting.balance_confirmed = targetConfirmed;
        waiting.balance_confirmed_by = '처리 중...';
        waiting.balance_confirmed_at = new Date().toISOString();
        if (!targetConfirmed) {
            waiting.balance_method = null;
            waiting.balance_method_text = null;
        }
    }
    return waiting;
}

/** 결제 확인을 보내고 답을 기다리는 중인지. 주문 저장은 이것이 끝나기를 기다린다. */
export let paymentTogglePending = false;

export async function erpTogglePayment(btn: HTMLElement, pType: PaymentKind): Promise<void> {
    if (paymentTogglePending) return;

    const targetId = erpResolveCurrentOrderId();
    const targetConfirmed = btn.dataset.confirmed !== '1';

    if (targetId <= 0 || erpIsDraftBackedOrder()) {
        erpToggleLocalPaymentState(pType, targetConfirmed);
        return;
    }

    paymentTogglePending = true;

    // 답을 기다리지 않고 화면부터 바꾼다. 실패하면 아래에서 되돌린다.
    const originalPaymentData: SavedPayment = window.__erpLastStructuredData && window.__erpLastStructuredData.payment
        ? { ...window.__erpLastStructuredData.payment }
        : erpNormalizePaymentData({});
    const waiting = waitingPayment(originalPaymentData, pType, targetConfirmed);
    if (!window.__erpLastStructuredData) window.__erpLastStructuredData = {}; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    window.__erpLastStructuredData.payment = waiting;
    erpUpdatePaymentConfirmUI(pType, waiting);

    try {
        const data = await sendPaymentConfirm(targetId, { type: pType, confirmed: targetConfirmed });
        if (data.success && data.payment) {
            const p = erpNormalizePaymentData({
                payment: Object.assign({}, originalPaymentData, data.payment),
            });
            putAnsweredPayment(p);
            erpUpdatePaymentConfirmUI(pType, p);
        } else {
            alert(data.message || '상태 변경에 실패했습니다.');
            throw new Error(data.message || '상태 변경 처리 실패');
        }
    } catch (err) {
        console.error(err);
        putAnsweredPayment(originalPaymentData);
        erpUpdatePaymentConfirmUI(pType, originalPaymentData);
    } finally {
        paymentTogglePending = false;
    }
}
