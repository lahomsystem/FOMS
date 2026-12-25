/** 긴 화면에서 묶음으로 바로 건너뛰는 줄. 위에 붙어 있으면서 지금 보는 묶음을 표시한다. */

import { listen } from '../shell/listen';

/** 전역 메뉴 높이와 점프바 높이를 CSS 변수로 적는다. */
function syncOffsets(bar: HTMLElement): void {
    const nav = document.querySelector('nav.layout-global-nav');
    let offset = 0;
    if (nav) {
        const navStyle = window.getComputedStyle(nav);
        if (navStyle.position === 'sticky' && navStyle.display !== 'none') {
            offset = nav.getBoundingClientRect().height || 0;
        }
    }
    const root = document.documentElement;
    root.style.setProperty('--regional-sticky-top', Math.round(offset) + 'px');
    root.style.setProperty('--regional-jumpbar-height', Math.round(bar.getBoundingClientRect().height || 56) + 'px');
}

/** 창이나 전역 메뉴의 크기가 바뀔 때마다 높이를 다시 적는다. */
function watchOffsets(bar: HTMLElement, leaving: AbortSignal): void {
    const sync = () => syncOffsets(bar);
    sync();
    listen(leaving, window, 'resize', sync, { passive: true });
    if (!window.ResizeObserver) return;
    const sizes = new ResizeObserver(sync);
    const nav = document.querySelector('nav.layout-global-nav');
    if (nav) sizes.observe(nav);
    leaving.addEventListener('abort', () => sizes.disconnect());
}

/** 점프바 바로 위의 표시가 화면 밖으로 나가면 점프바가 붙은 것이다. */
function watchStuck(bar: HTMLElement): void {
    const sentinel = document.getElementById('regional-jumpbar-sentinel');
    if (!sentinel || !window.IntersectionObserver) return;
    new IntersectionObserver((entries) => {
        entries.forEach((entry) => bar.classList.toggle('is-stuck', !entry.isIntersecting));
    }, { threshold: 0, rootMargin: '0px 0px -100% 0px' }).observe(sentinel);
}

/** 그 묶음의 단추만 켠다. */
function setActive(links: HTMLElement[], sectionId: string | null): void {
    links.forEach(function (link) {
        const on = link.dataset.jumpTarget === sectionId;
        link.classList.toggle('is-active', on);
        if (on) {
            link.setAttribute('aria-current', 'true');
        } else {
            link.removeAttribute('aria-current');
        }
    });
}

/** 보이는 묶음 가운데 화면 위쪽에 가장 가까운 것. */
function nearestSection(sections: HTMLElement[], visible: Record<string, number>): string | null {
    let best: string | null = null;
    let bestTop = Infinity;
    for (const section of sections) {
        if (!visible[section.id]) continue;
        const top = Math.abs(section.getBoundingClientRect().top);
        if (top < bestTop) {
            bestTop = top;
            best = section.id;
        }
    }
    return best;
}

/** 굴릴 때마다 지금 보는 묶음의 단추를 켠다. */
function watchSections(links: HTMLElement[]): void {
    const sections = links
        .map((link) => document.getElementById(link.dataset.jumpTarget as string))
        .filter((section) => section !== null);
    if (!sections.length || !window.IntersectionObserver) return;
    const visible: Record<string, number> = {};
    const spy = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
            visible[entry.target.id] = entry.isIntersecting ? entry.intersectionRatio : 0;
        });
        setActive(links, nearestSection(sections, visible));
    }, { threshold: [0, 0.01, 0.5], rootMargin: '-25% 0px -60% 0px' });
    sections.forEach((section) => spy.observe(section));
}

/** 단추를 누르면 그 묶음으로 굴리고 주소에 적는다. */
function bindLink(link: HTMLElement, links: HTMLElement[], bar: HTMLElement, reduceMotion: boolean): void {
    link.addEventListener('click', (event) => {
        const id = link.dataset.jumpTarget as string;
        const target = document.getElementById(id);
        if (!target) return;
        event.preventDefault();
        syncOffsets(bar);
        target.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
        setActive(links, id);
        window.history.replaceState(null, '', '#' + id);
    });
}

/** 점프바를 움직이게 한다. `leaving` 은 화면을 떠날 때 창에 단 것을 거둔다. */
export function initJumpbar(leaving: AbortSignal): void {
    const bar = document.getElementById('regional-jumpbar');
    if (!bar) return;
    const links = Array.from(bar.querySelectorAll<HTMLElement>('[data-jump-target]'));
    watchOffsets(bar, leaving);
    watchStuck(bar);
    watchSections(links);
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    links.forEach((link) => bindLink(link, links, bar, reduceMotion));
}
