/** 휴대폰에서 주문서의 구획으로 옮겨 간다. */

// 모바일 섹션 이동 칩: 탭하면 해당 섹션으로 스크롤 + 접힌 섹션 펼침.
// fragment 재실행 대비 singleton guard(중복 바인딩 차단).
export function initErpMobileSecNav() {
    const nav = document.getElementById('erp-mobile-secnav');
    if (!nav || nav.dataset.erpSecnavBound === '1') return;
    nav.dataset.erpSecnavBound = '1';
    let scrollGen = 0;

    function scrollSecToView(target, gen) {
        const form = target.closest('.erp-order-mobile-form');
        const scroller = document.scrollingElement;
        if (!form || !scroller) return;

        form.style.removeProperty('--erp-mobile-secnav-tail');
        requestAnimationFrame(() => {
            if (gen !== scrollGen) return;
            const stickyTop = Number.parseFloat(window.getComputedStyle(nav).top) || 0;
            const viewportTargetTop = stickyTop + nav.getBoundingClientRect().height + 8;
            const targetTop = window.scrollY + target.getBoundingClientRect().top;
            const top = Math.max(0, targetTop - viewportTargetTop);
            const uz = window.fomsUiZoom ? window.fomsUiZoom() : 1;  // scrollHeight · style 은 배율 전 px, 나머지는 보이는 px
            const tail = Math.max(0, top - (scroller.scrollHeight * uz - window.innerHeight));
            if (tail) form.style.setProperty('--erp-mobile-secnav-tail', `${Math.ceil(tail / uz)}px`);

            requestAnimationFrame(() => {
                if (gen === scrollGen) window.scrollTo({ top, behavior: 'auto' });
            });
        });
    }

    function expandThenScroll(target, toggle, gen) {
        const bodySel = toggle.getAttribute('data-bs-target');
        const body = bodySel ? document.querySelector(bodySel) : null;
        if (!body) {
            toggle.click();
            if (gen === scrollGen) scrollSecToView(target, gen);
            return;
        }
        // Expand first, then measure after Bootstrap finishes its height transition.
        body.addEventListener('shown.bs.collapse', () => {
            if (gen === scrollGen) scrollSecToView(target, gen);
        }, { once: true });
        toggle.click();
    }

    nav.addEventListener('click', (e) => {
        const chip = e.target.closest('.erp-mobile-secnav-chip');
        if (!chip) return;
        const target = chip.dataset.erpSecnavTarget && document.getElementById(chip.dataset.erpSecnavTarget);
        if (!target) return;
        nav.querySelectorAll('.erp-mobile-secnav-chip').forEach((c) => c.classList.toggle('is-active', c === chip));
        const gen = ++scrollGen;
        const collapsedToggle = target.querySelector('.erp-mobile-collapse-toggle[aria-expanded="false"]');
        if (collapsedToggle) expandThenScroll(target, collapsedToggle, gen);
        else scrollSecToView(target, gen);
    });
}
