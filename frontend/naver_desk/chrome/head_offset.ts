/** 위쪽 메뉴의 높이를 재어 붙박이 머리가 가리지 않게 한다. */
import { isPhone } from '../lib/dom';

/** 전역 nav 높이 재측정 디바운스 타이머(위쪽 고정줄 오프셋). */
let navOffsetTimer = null;

/* ── 위쪽 고정줄 오프셋 (2026-08-25) ─────────────────────────────────
   머리줄·도구줄은 처음부터 `position: sticky` 였는데 **화면에서는 안 붙어 보였다**.
   위에 전역 nav(`.layout-global-nav`)가 `sticky; top: 0; z-index: 1000` 으로 이미
   붙어 있어서, `top: 0` 인 머리줄이 그 **밑에 깔린** 것이다(z-index 3 vs 1000).

   고정 px 로 비켜 세울 수 없다: nav 높이가 폭에 따라 67 -> 97 -> 121 -> 169px 로
   변한다(1920/992/900/768 실측). 그래서 실측해서 CSS 변수 하나로 흘린다 —
   CSS 쪽 세 자리(머리줄·도구줄·상세 pane)가 전부 그 변수를 문다.

   nav 가 없거나 숨겨진 셸(모바일 v2 등)에서는 0 이 들어가 예전 동작(top: 0)이 된다. */
export function syncNavOffset() {
    const root = document.querySelector('.naver-workbench');
    if (!root) {
        return;
    }
    const nav = document.querySelector('.layout-global-nav');
    // getBoundingClientRect 는 sticky 여도 **높이**는 스크롤과 무관하게 같은 값을 준다.
    const height = nav ? Math.round(nav.getBoundingClientRect().height) : 0;
    root.style.setProperty('--wb-nav-h', height + 'px');
    syncStickyHead(root);
}

/**
 * 폰 머리 고정(2026-09-30 P1 · 감사 원장 N-06) — 3,000px 내려가도 탭·보기(칩)·정렬·찾기가 화면에 있다.
 *
 * 폰 머리줄은 [‹ ERP · 제목 · ☰] → 사실 줄 → 탭 순서로 쌓인다(탭이 맨 아래 — CSS order). 머리줄은
 * `top` 을 **음수**로 붙어 위쪽(제목·사실)은 스크롤과 함께 올라가고 탭 줄만 남는다. 도구줄은 그
 * 바로 밑에 붙는다. 두 값은 줄 높이(사실 줄·진행 문구가 있을 때 달라진다)를 재서 CSS 변수로 흘린다.
 * 데스크톱은 두 변수를 쓰지 않는다(전역 nav 높이 규칙 그대로) — 폰이 아니면 지운다.
 *
 * @param {Element} [root] 화면 루트(없으면 찾는다).
 */
export function syncStickyHead(root) {
    root = root || document.querySelector('.naver-workbench');
    if (!root || !root.style) {
        return;
    }
    const head = root.querySelector('.wb-bar--head');
    const tabs = head ? head.querySelector('.wb-tabs') : null;
    if (!head || !tabs || !isPhone()) {
        root.style.removeProperty('--wb-head-stick');
        root.style.removeProperty('--wb-tools-top');
        return;
    }
    const headBox = head.getBoundingClientRect();
    // 탭 위 4px 은 남긴다(탭 회색 상자가 화면 끝에 붙지 않게).
    const above = Math.max(0, Math.round(tabs.getBoundingClientRect().top - headBox.top) - 4);
    root.style.setProperty('--wb-head-stick', (-above) + 'px');
    root.style.setProperty('--wb-tools-top', Math.max(0, Math.round(headBox.height) - above) + 'px');
}

/** nav 자체가 커지는 경우(햄버거 메뉴 펼침 등)는 resize 가 안 온다 — 직접 지켜본다. */
export function observeNav() {
    const nav = document.querySelector('.layout-global-nav');
    if (!nav) {
        return;
    }
    new window.ResizeObserver(scheduleNavOffset).observe(nav);
}

/** 폭이 바뀌면 nav 가 접히며 높이가 변한다 — 다시 잰다(연타 방지 디바운스). */
export function scheduleNavOffset() {
    if (navOffsetTimer) {
        window.clearTimeout(navOffsetTimer);
    }
    navOffsetTimer = window.setTimeout(function () {
        navOffsetTimer = null;
        syncNavOffset();
    }, 120);
}
