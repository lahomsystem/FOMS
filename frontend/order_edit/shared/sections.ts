/** 휴대폰에서 주문서의 구획으로 옮겨 간다. */
import { ask } from '../../shell/hub';

/** 구획이 이동 단추 줄 바로 아래에 오게 움직인다. 문서 끝에 있어 거기까지 못 올라오면 아래에 빈 자리를 만든다. */
function scrollToSection(target: Element, nav: HTMLElement, isLatest: () => boolean): void {
    const form = target.closest<HTMLElement>('.erp-order-mobile-form');
    const scroller = document.scrollingElement;
    if (!form || !scroller) return;

    form.style.removeProperty('--erp-mobile-secnav-tail');
    requestAnimationFrame(() => {
        if (!isLatest()) return;
        const stickyTop = Number.parseFloat(window.getComputedStyle(nav).top) || 0;
        const wantedTop = stickyTop + nav.getBoundingClientRect().height + 8;
        const top = Math.max(0, window.scrollY + target.getBoundingClientRect().top - wantedTop);
        // scrollHeight 와 style 은 화면 배율을 곱하기 전의 px, 나머지는 눈에 보이는 px 이다.
        const zoom = ask<() => number>('fomsUiZoom')?.() ?? 1;
        const tail = Math.max(0, top - (scroller.scrollHeight * zoom - window.innerHeight));
        if (tail) form.style.setProperty('--erp-mobile-secnav-tail', `${Math.ceil(tail / zoom)}px`);
        requestAnimationFrame(() => {
            if (isLatest()) window.scrollTo({ top, behavior: 'auto' });
        });
    });
}

/** 접힌 구획은 다 펴진 뒤에 자리를 재야 맞는다. */
function openThen(toggle: HTMLElement, scroll: () => void): void {
    const selector = toggle.getAttribute('data-bs-target');
    const body = selector ? document.querySelector(selector) : null;
    body?.addEventListener('shown.bs.collapse', scroll, { once: true });
    toggle.click();
    if (!body) scroll();
}

/** 이동 단추를 누르면 그 구획을 펴고 옮겨 간다. 화면이 다시 붙어도 같은 단추 줄에는 한 번만 건다. */
export function initErpMobileSecNav(): void {
    const nav = document.getElementById('erp-mobile-secnav');
    if (!nav || nav.dataset.erpSecnavBound === '1') return;
    nav.dataset.erpSecnavBound = '1';
    let latest = 0;

    nav.addEventListener('click', (e) => {
        const chip = (e.target as Element).closest<HTMLElement>('.erp-mobile-secnav-chip');
        const target = document.getElementById(chip?.dataset.erpSecnavTarget || '');
        if (!target) return;
        nav.querySelectorAll('.erp-mobile-secnav-chip').forEach((c) => c.classList.toggle('is-active', c === chip));
        const turn = ++latest;
        const isLatest = (): boolean => turn === latest;
        const scroll = (): void => {
            if (isLatest()) scrollToSection(target, nav, isLatest);
        };
        const toggle = target.querySelector<HTMLElement>('.erp-mobile-collapse-toggle[aria-expanded="false"]');
        if (toggle) openThen(toggle, scroll);
        else scroll();
    });
}
