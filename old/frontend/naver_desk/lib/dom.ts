/** 화면 조각을 찾고 글을 넣는 작은 도구. */

/** 폰으로 보는 너비. CSS 의 폰 규칙과 같은 값이다. */
export const PHONE_QUERY = '(max-width: 767.98px)';

export function isPhone() {
    return typeof window.matchMedia === 'function' && window.matchMedia(PHONE_QUERY).matches;
}

export function focusQuietly(el: HTMLElement | null | undefined) {
    if (!el) {
        return;
    }
    try { el.focus({ preventScroll: true }); } catch (e) { el.focus(); }
}

/** 연결 번호에서 숫자만 남긴다. 주소와 선택자에 넣기 전에 거친다. */
export function safeId(value: unknown) {
    return String(value === undefined || value === null ? '' : value).replace(/[^0-9]/g, '');
}

export function setText(id: string, value: unknown) {
    const el = document.getElementById(id);
    if (el) {
        el.textContent = String(value);
    }
}
