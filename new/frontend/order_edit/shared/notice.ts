/** 저장 상태와 AS 접수 결과를 알린다. */
import { ask } from '../../shell/hub';

export function erpSetStatus(text?: string | null, isError?: boolean): void {
    const el = document.getElementById("erp-status-text");
    if (!el) return;
    el.textContent = text || "";
    el.style.color = isError ? "#b02a37" : "#6c757d";
}

/**
 * 짧은 알림이 이 화면에서 정말 보이는지 답한다.
 * PC 주문 화면에서는 알림을 띄우는 자리가 숨겨 둔 모바일 영역 안에 있어, 자리가 있어도 알림은 보이지 않는다.
 * 그래서 자리가 있는지가 아니라 화면에 그려지는지를 본다.
 */
export function erpToastVisibleHere(): boolean {
    const root = document.getElementById('foms-alpine-toast-root');
    const alpine = ask<{ store?: (name: string) => unknown }>('Alpine');
    return !!(root && root.getClientRects().length
        && alpine?.store?.('fomsToast')
        && typeof window.fomsShowToast === 'function');
}

/** AS 접수 결과를 눈에 띄게 알린다. 짧은 알림이 보이지 않는 화면에서는 알림 창을 띄운다. */
export function erpNotifyAsReceiveResult(message: string): void {
    if (erpToastVisibleHere() && window.fomsShowToast) {
        window.fomsShowToast(message);
        return;
    }
    alert(message);
}
