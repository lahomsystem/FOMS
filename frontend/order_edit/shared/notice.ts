/** 저장 상태와 AS 접수 결과를 알린다. */

export const erpSetStatus =
    window.erpSetStatus ||
    function erpSetStatus(text, isError) {
        const el = document.getElementById("erp-status-text");
        if (!el) return;
        el.textContent = text || "";
        el.style.color = isError ? "#b02a37" : "#6c757d";
    };

/**
 * 공용 토스트가 이 화면에서 **실제로 그려지는가**.
 * 호스트(#foms-alpine-toast-root)와 Alpine 스토어가 있어도 PC 주문 화면에서는 호스트가
 * 모바일 셸 영역(display:none) 안에 있어 토스트가 안 보인다(2026-09-23 스테이징 실측) —
 * 그래서 존재가 아니라 렌더 여부(getClientRects)로 판정한다.
 * @returns {boolean}
 */
export function erpToastVisibleHere() {
    const root = document.getElementById('foms-alpine-toast-root');
    return !!(root && root.getClientRects().length
        && window.Alpine && window.Alpine.store && window.Alpine.store('fomsToast')
        && typeof window.fomsShowToast === 'function');
}

/**
 * AS 접수 결과를 눈에 띄게 알린다.
 * 토스트가 이 화면에서 보이지 않으면(PC 주문 화면, 토스트 호스트 없는 화면) alert 으로 간다 —
 * 보이지 않는 곳에 띄운 알림은 안 띄운 것과 같다(draft_resume.js 참고).
 * @param {string} message 보여 줄 문구.
 * @returns {void}
 */
export function erpNotifyAsReceiveResult(message) {
    if (erpToastVisibleHere()) {
        window.fomsShowToast(message);
        return;
    }
    alert(message);
}
