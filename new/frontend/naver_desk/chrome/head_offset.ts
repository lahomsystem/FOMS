/** 위쪽 메뉴의 높이를 재어 붙박이 머리가 가리지 않게 한다. */
import { isPhone } from '../lib/dom';

/** 너비가 바뀌는 동안 자꾸 재지 않게 기다리는 시계. */
let navOffsetTimer: number | null = null;

/**
 * 위쪽 메뉴의 높이를 재어 CSS 에 넘긴다. 메뉴가 먼저 화면 위에 붙어 있어서, 비켜 주지 않으면 머리줄이 그 밑에 깔린다.
 * 메뉴 높이는 화면 너비마다 달라 재는 수밖에 없다. 메뉴가 없으면 0 이다.
 */
export function syncNavOffset() {
    const root = document.querySelector<HTMLElement>('.naver-workbench');
    if (!root) {
        return;
    }
    const nav = document.querySelector<HTMLElement>('.layout-global-nav');
    const height = nav ? Math.round(nav.getBoundingClientRect().height) : 0;
    root.style.setProperty('--wb-nav-h', height + 'px');
    syncStickyHead(root);
}

/**
 * 폰에서 아래로 내려도 탭 · 칩 · 정렬 · 찾기가 화면에 남게 한다.
 *
 * 머리줄에서 탭 위쪽만큼은 화면 밖으로 올라가게 두고, 도구줄은 남은 탭 바로 밑에 붙인다.
 */
export function syncStickyHead(root: HTMLElement) {
    if (!root.style) {
        return;
    }
    const head = root.querySelector<HTMLElement>('.wb-bar--head');
    const tabs = head ? head.querySelector<HTMLElement>('.wb-tabs') : null;
    if (!head || !tabs || !isPhone()) {
        root.style.removeProperty('--wb-head-stick');
        root.style.removeProperty('--wb-tools-top');
        return;
    }
    const headBox = head.getBoundingClientRect();
    // 탭 상자가 화면 끝에 붙지 않게 4px 을 남긴다.
    const above = Math.max(0, Math.round(tabs.getBoundingClientRect().top - headBox.top) - 4);
    root.style.setProperty('--wb-head-stick', (-above) + 'px');
    root.style.setProperty('--wb-tools-top', Math.max(0, Math.round(headBox.height) - above) + 'px');
}

/** 메뉴를 펼치면 너비는 그대로인데 높이만 바뀐다. 그래서 메뉴를 직접 지켜본다. */
export function observeNav() {
    const nav = document.querySelector<HTMLElement>('.layout-global-nav');
    if (!nav) {
        return;
    }
    new window.ResizeObserver(scheduleNavOffset).observe(nav);
}

/** 너비가 바뀌면 메뉴 높이도 바뀌니 다시 잰다. */
export function scheduleNavOffset() {
    if (navOffsetTimer) {
        window.clearTimeout(navOffsetTimer);
    }
    navOffsetTimer = window.setTimeout(function () {
        navOffsetTimer = null;
        syncNavOffset();
    }, 120);
}
