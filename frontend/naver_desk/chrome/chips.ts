/** 휴대폰의 거르는 칩 줄과 메뉴 자리, 맨 위로 가는 단추. */
import { isPhone } from '../lib/dom';

/** 부트스트랩의 접고 펴는 기능. 셸의 이름표에는 창만 적혀 있어 여기서 더한다. */
interface CollapseApi {
    getOrCreateInstance?: (element: Element, options: { toggle: boolean }) => { hide(): void };
}

/** 칩 줄이 끝까지 밀렸는지 적어 둔다. 끝이 아니면 CSS 가 오른쪽을 흐리게 그려 칩이 더 있다고 알린다. */
export function syncChipsEnd(chips: HTMLElement | null) {
    if (!chips || !chips.classList) {
        return;
    }
    chips.classList.toggle('wb-chips--end', chipsAtEnd(chips.scrollLeft, chips.clientWidth, chips.scrollWidth));
}

/** 소수점 너비 때문에 2px 까지는 끝으로 본다. */
function chipsAtEnd(left: number, width: number, full: number) {
    return (Number(left) || 0) + (Number(width) || 0) >= (Number(full) || 0) - 2;
}

export function onChipsScroll(event: Event) {
    const target = event.target as HTMLElement | null;
    if (target && target.classList && target.classList.contains('wb-chips')) {
        syncChipsEnd(target);
    }
}

/** 폰에서 메뉴를 펼치면 화면을 덮는다. 머리줄 바로 밑에 붙도록 머리줄 높이를 재어 CSS 에 넘긴다. */
export function syncMenuTop() {
    const header = document.querySelector<HTMLElement>('.layout-header');
    const height = header ? Math.round(header.getBoundingClientRect().height) : 0;
    if (height > 0) {
        document.documentElement.style.setProperty('--wb-menu-top', height + 'px');
    }
}

/** 펼친 메뉴의 바깥을 누르면 접는다. */
export function closeMenuFromBackdrop(target: HTMLElement) {
    const nav = document.getElementById('navbarNav');
    if (!isPhone() || !nav || !nav.classList.contains('show') || !document.querySelector<HTMLElement>('.naver-workbench')) {
        return false;
    }
    if (target.closest<HTMLElement>('.layout-header, .layout-global-nav, .dropdown-menu')) {
        return false;
    }
    const api = window.bootstrap && (window.bootstrap as { Collapse?: CollapseApi }).Collapse;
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

/** 폰에서 한 화면 반을 넘게 내렸을 때만 `맨 위로` 를 보인다. */
function toTopVisible(phone: boolean, scrollY: number, viewH: number) {
    return !!phone && viewH > 0 && scrollY > viewH * 1.5;
}
