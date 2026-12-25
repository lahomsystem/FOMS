/** 화면 조각을 찾고 글을 넣는 작은 도구. */

/** 폰 폭(CSS `@media (max-width: 767.98px)` 의 짝). 폰 전용 동작만 이 값을 문다. */
export const PHONE_QUERY = '(max-width: 767.98px)';

export function isPhone() {
    return typeof window.matchMedia === 'function' && window.matchMedia(PHONE_QUERY).matches;
}

export function focusQuietly(el) {
    if (!el) {
        return;
    }
    try { el.focus({ preventScroll: true }); } catch (e) { el.focus(); }
}

/** 링크 id 는 서버가 심은 정수다. 선택자·주소에 그대로 쓰기 전에 숫자만 남긴다. */
export function safeId(value) {
    return String(value === undefined || value === null ? '' : value).replace(/[^0-9]/g, '');
}

export function setText(id, value) {
    const el = document.getElementById(id);
    if (el) {
        el.textContent = String(value);
    }
}
