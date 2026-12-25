/** 휴대폰의 거르는 칩 줄과 메뉴 자리, 맨 위로 가는 단추. */
import { isPhone } from '../lib/dom';

/**
 * 칩 줄이 끝까지 밀렸는지(N-32) — 끝이 아니면 오른쪽 끝을 흐리게 그려(CSS) 칩이 더 있다는 것을
 * 보인다. 넘치지 않으면 처음부터 끝이다. 순수 판정은 chipsAtEnd.
 */
export function syncChipsEnd(chips) {
    if (!chips || !chips.classList) {
        return;
    }
    chips.classList.toggle('wb-chips--end', chipsAtEnd(chips.scrollLeft, chips.clientWidth, chips.scrollWidth));
}

/** 순수 함수 — 2px 여유(소수점 폭) 안이면 끝이다. Node 로 돌려 본다. */
function chipsAtEnd(left, width, full) {
    return (Number(left) || 0) + (Number(width) || 0) >= (Number(full) || 0) - 2;
}

export function onChipsScroll(event) {
    const target = event.target;
    if (target && target.classList && target.classList.contains('wb-chips')) {
        syncChipsEnd(target);
    }
}

/**
 * 폰 전체 메뉴(N-23) — 메뉴를 펼치면 전역 머리줄과 메뉴가 **위에 덮는 층**이 된다(CSS). 메뉴 층은
 * 머리줄 바로 밑에 붙어야 하므로 머리줄 높이를 재서 `--wb-menu-top` 에 싣는다.
 */
export function syncMenuTop() {
    const header = document.querySelector('.layout-header');
    const height = header ? Math.round(header.getBoundingClientRect().height) : 0;
    if (height > 0) {
        document.documentElement.style.setProperty('--wb-menu-top', height + 'px');
    }
}

/** 메뉴 층이 열린 채 바탕(층 밖)을 누르면 닫는다 — Bootstrap collapse 로 접는다(N-23). */
export function closeMenuFromBackdrop(target) {
    const nav = document.getElementById('navbarNav');
    if (!isPhone() || !nav || !nav.classList.contains('show') || !document.querySelector('.naver-workbench')) {
        return false;
    }
    if (target.closest('.layout-header, .layout-global-nav, .dropdown-menu')) {
        return false;
    }
    const api = window.bootstrap && window.bootstrap.Collapse;
    if (api && typeof api.getOrCreateInstance === 'function') {
        api.getOrCreateInstance(nav, { toggle: false }).hide();
    } else {
        nav.classList.remove('show');
    }
    return true;
}

let toTopQueued = false;

export function onToTopScroll() {
    if (toTopQueued) {
        return;
    }
    toTopQueued = true;
    window.requestAnimationFrame(function () {
        toTopQueued = false;
        const btn = document.getElementById('wb-totop');
        if (btn) {
            btn.hidden = !toTopVisible(isPhone(), window.scrollY || 0, window.innerHeight || 0);
        }
    });
}

/**
 * `맨 위로` 를 보일까(N-06) — 폰이고, 한 화면 반(1.5 × 화면 높이)을 넘게 내렸을 때만. 순수 함수 — Node 로 돌려 본다.
 *
 * @param {boolean} phone 폰 폭인가.
 * @param {number} scrollY 내린 거리(px).
 * @param {number} viewH 화면 높이(px).
 * @returns {boolean}
 */
function toTopVisible(phone, scrollY, viewH) {
    return !!phone && viewH > 0 && scrollY > viewH * 1.5;
}
