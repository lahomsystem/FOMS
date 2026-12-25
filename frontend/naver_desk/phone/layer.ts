/** 휴대폰에서 고른 집을 화면 가득 여는 겹. */
import { type PaneState, pushPaneState, replacePaneState, urlHasSelection, urlWithoutSelection } from '../lib/address';
import { focusQuietly, isPhone, safeId, setText } from '../lib/dom';
import { paneLeadId } from '../pane/load';
import { askPending, dropAsk } from './ask';
import { paintPrimary } from './primary';
import { closeSheet } from './sheets';
import { syncLayerNav } from './steps';

/**
 * 폰에서 상세 주소로 바로 들어왔으면 상세를 연다. 뒤로가기가 목록으로 가도록 목록 기록을 밑에 하나 깐다. 열었으면 참이다.
 *
 * 주소에 고른 집이 있을 때만 연다. 서버는 목록만 열어도 첫 집을 골라 두기 때문이다.
 */
export function initLayerOnPhone() {
    if (!isPhone() || !paneSelected() || !urlHasSelection()) {
        return false;
    }
    const id = paneLeadId();
    const here = window.location.href;
    const state = window.history.state as PaneState | null;
    if (!(state && state.wbLayer)) {
        replacePaneState(null, urlWithoutSelection());
        pushPaneState(id || null, here, true);
    }
    openLayer();
    return true;
}

export function revealPaneOnPhone() {
    if (!isPhone()) {
        return;
    }
    openLayer();
}

/** `‹ 목록` 을 눌렀다. 기록이 하나 남지 않게 브라우저의 뒤로가기와 같은 길로 닫는다. */
export function backToList() {
    const state = window.history.state as PaneState | null;
    if (layerOpen() && state && state.wbLayer) {
        window.history.back();
        return;
    }
    leaveLayer();
}

export function layerOpen() {
    return document.body.classList.contains('wb-detail-open');
}

/** 옆 창에 고른 집이 있는지. */
export function paneSelected() {
    const pane = document.getElementById('wb-pane');
    return !!(pane && pane.querySelector<HTMLElement>('.wb-detail__head'));
}

export function openLayer() {
    const layer = document.getElementById('wb-layer');
    if (!isPhone() || !layer || !paneSelected()) {
        return false;
    }
    syncLayer();
    layer.scrollTop = 0;
    if (!layerOpen()) {
        document.body.classList.add('wb-detail-open');
        setBackgroundInert(true);
        focusQuietly(document.getElementById('wb-layer-name'));
    }
    return true;
}

/** 상세를 닫고 연 줄로 돌아간다. 그 줄이 화면 밖이면 가운데로 부른다. */
export function leaveLayer() {
    const sheet = document.getElementById('wb-more') as HTMLDialogElement | null;
    if (sheet && sheet.open && typeof sheet.close === 'function') {
        sheet.close();
    }
    if (askPending && askPending.linkId) {
        closeSheet('wb-ask');
    }
    document.body.classList.remove('wb-detail-open');
    setBackgroundInert(false);
    const row = document.querySelector<HTMLElement>('a.wb-row[aria-current="true"]')
        || document.querySelector<HTMLElement>('a.wb-row');
    if (!row) {
        return;
    }
    focusQuietly(row);
    // 뒤로가기로 닫으면 브라우저가 조금 뒤에 옛 자리로 되돌린다. 그다음에 옮겨야 덮이지 않는다.
    window.requestAnimationFrame(function () {
        const rect = row.getBoundingClientRect();
        const viewH = window.innerHeight || document.documentElement.clientHeight;
        if ((rect.top < 0 || rect.bottom > viewH) && typeof row.scrollIntoView === 'function') {
            // 공용 CSS 가 미끄러지게 해 두어서 바로 옮기라고 적는다.
            try { row.scrollIntoView({ block: 'center', behavior: 'instant' }); } catch (e) { row.scrollIntoView(); }
        }
    });
}

/**
 * 상세가 열린 동안 뒤의 화면을 누르거나 읽지 못하게 막는다. 조상에 걸면 상세까지 막히므로 형제에만 건다.
 * 여기서 막은 것만 표시해 두었다가 푼다.
 */
function setBackgroundInert(on: boolean) {
    document.querySelectorAll<HTMLElement>('[data-wb-inert]').forEach(function (el) {
        el.removeAttribute('inert');
        el.removeAttribute('data-wb-inert');
    });
    let node = on ? document.getElementById('wb-layer') : null;
    while (node && node.parentElement && node !== document.body) {
        Array.prototype.forEach.call(node.parentElement.children, function (sib: HTMLElement) {
            if (sib === node || sib.hasAttribute('inert')
                || /^(SCRIPT|STYLE|LINK|TEMPLATE)$/.test(sib.tagName)
                || sib.matches('.modal, .modal-backdrop, .toast-container, .wb-ask')) {
                return;
            }
            sib.setAttribute('inert', '');
            sib.setAttribute('data-wb-inert', '1');
        });
        node = node.parentElement;
    }
}

/** 화면을 새로 그린 뒤 뒤를 다시 막고 보던 자리로 돌려놓는다. */
export function afterRefreshLayer(scrollTop: number) {
    if (!layerOpen()) {
        return;
    }
    // 고른 집을 놓았으면 서버가 첫 집을 골라 준다. 방금 끝낸 집 자리에 다른 집이 뜨지 않게 목록으로 돌아간다.
    if (!isPhone() || !paneSelected() || !urlHasSelection()) {
        leaveLayer();
        return;
    }
    setBackgroundInert(true);
    syncLayer();
    const layer = document.getElementById('wb-layer');
    if (layer) {
        layer.scrollTop = scrollTop || 0;
    }
    if (!document.activeElement || document.activeElement === document.body) {
        focusQuietly(document.getElementById('wb-layer-name'));
    }
}

/** 상세의 이름 · 상태 · 자리 · 아래 단추를 지금 집으로 다시 채운다. */
export function syncLayer() {
    if (!document.getElementById('wb-layer')) {
        return;
    }
    const pane = document.getElementById('wb-pane');
    const who = pane ? pane.querySelector<HTMLElement>('.wb-detail__title .fw-semibold') : null;
    setText('wb-layer-name', who ? (who.textContent as string).trim() : '');
    setText('wb-layer-state', pane ? (pane.getAttribute('data-row-can') || '') : '');
    setText('wb-layer-meta', pane ? layerMeta(pane.getAttribute('data-amount-total'),
                                               pane.getAttribute('data-row-badges')) : '');
    syncLayerNav();
    paintPrimary();
}

/** 합계 금액과 발송 기한을 한 줄로 적는다. 서버가 정한 글을 그대로 옮긴다. */
function layerMeta(total: string | null, badgesJson: string | null): string {
    const parts: string[] = [];
    if (total && /^\d+$/.test(total)) {
        parts.push(Number(total).toLocaleString('ko-KR') + '원');
    }
    let badges: ({ text?: unknown } | null)[] = [];
    try {
        badges = JSON.parse(badgesJson || '[]') || [];
    } catch (err) {
        badges = [];
    }
    const due = badges.filter(function (badge) {
        return badge && typeof badge.text === 'string' && badge.text.indexOf('발송기한 ') === 0;
    })[0];
    if (due) {
        parts.push(due.text as string);
    }
    return parts.join(' · ');
}

/** 옆 창을 바꾸는 동안 단추를 잠그고 그 집에 대해 묻던 창을 닫는다. 이름과 다른 집에 일을 보낼 수 있기 때문이다. */
export function setLayerBusy(on: boolean) {
    const layer = document.getElementById('wb-layer');
    if (!layer) {
        return;
    }
    if (on) {
        layer.setAttribute('aria-busy', 'true');
    } else {
        layer.removeAttribute('aria-busy');
    }
    ['wb-layer-primary', 'wb-more-open'].forEach(function (id) {
        const el = document.getElementById(id);
        if (!el) {
            return;
        }
        if (on) {
            el.setAttribute('aria-disabled', 'true');
        } else {
            el.removeAttribute('aria-disabled');
        }
    });
    if (on) {
        closeSheet('wb-more');
        if (askPending && askPending.linkId) {
            dropAsk();
            closeSheet('wb-ask');
        }
    }
}

/** 뒤로 · 앞으로 갔을 때 할 일. 이 화면이 만든 기록이 아니면 `legacy` 다. */
export function layerPopAction(state: PaneState | null): 'legacy' | 'open' | 'close' {
    if (!state || typeof state !== 'object'
        || !Object.prototype.hasOwnProperty.call(state, 'wbLinkId')) {
        return 'legacy';
    }
    if (state.wbLayer && safeId(state.wbLinkId)) {
        return 'open';
    }
    return 'close';
}
