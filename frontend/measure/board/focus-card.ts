/** 휴대폰에서 찾은 주문의 카드로 화면을 옮기고 잠깐 돋보이게 한다. */

export function initMeasurementMobile(): void {
    const root = document.querySelector('.erp-measurement-dashboard[data-erp-mobile-v2="true"]');
    if (!root) return;

    const focusOrder = new URLSearchParams(window.location.search).get('focus_order');
    if (!focusOrder) return;
    // 담당자별로 묶은 목록이 있으면 그 목록이 묶음을 펼치고 줄로 옮긴다. 여기서는 손대지 않는다.
    if (root.querySelector('[data-meas-glance]')) return;

    const focusCard = root.querySelector('[data-measurement-mobile-order-id="' + focusOrder + '"]');
    if (!focusCard) return;

    window.requestAnimationFrame(function () {
        focusCard.scrollIntoView({ behavior: 'smooth', block: 'center' });
        focusCard.classList.add('is-focused');
        window.setTimeout(function () {
            focusCard.classList.remove('is-focused');
        }, 2400);
    });
}
