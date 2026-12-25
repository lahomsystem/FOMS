/** 휴대폰에서 고른 집을 화면 가득 여는 겹. */
import { pushPaneState, replacePaneState, urlHasSelection, urlWithoutSelection } from '../lib/address';
import { focusQuietly, isPhone, safeId, setText } from '../lib/dom';
import { paneLeadId } from '../pane/load';
import { askPending, dropAsk } from './ask';
import { paintPrimary } from './primary';
import { closeSheet } from './sheets';
import { syncLayerNav } from './steps';

/**
 * 폰으로 **상세가 고른 채** 들어온 경우(주소에 link_id · 새로고침 · 이력의 `워크벤치` 링크)
 * 전체 화면 층을 연다. 뒤로 가기는 늘 목록으로 가야 하므로(아래 층 기록 규칙), 층 기록이
 * 아직 없으면 선택을 뺀 목록 기록을 **밑에 깔고** 그 위에 층 기록을 쌓는다.
 *
 * @returns {boolean} 층을 열었으면 true(기록을 이미 세웠다).
 */
export function initLayerOnPhone() {
    // 주소에 link_id 가 **있을 때만** — 서버는 목록 첫 화면에서도 첫 집을 골라 pane 을 채워 둔다
    // (데스크톱 옆 칸). 그걸 폰에서 층으로 열면 목록을 보러 온 사람이 곧장 상세에 갇힌다.
    if (!isPhone() || !paneSelected() || !urlHasSelection()) {
        return false;
    }
    const id = paneLeadId();
    const here = window.location.href;
    const state = window.history.state;
    if (!(state && state.wbLayer)) {
        replacePaneState(null, urlWithoutSelection());
        pushPaneState(id || null, here, true);
    }
    openLayer();
    return true;
}

/** 폰에서 행을 열었을 때. 예전(2026-09-28)에는 목록 아래 상세로 스크롤했다 — 이제 층을 연다. */
export function revealPaneOnPhone() {
    if (!isPhone()) {
        return;   // 데스크톱은 상세가 옆 칸에 붙어 있다 — 스크롤을 건드리지 않는다.
    }
    openLayer();
}

/**
 * 폰 `‹ 목록` — 층을 닫고 방금 연 행으로 돌아간다(leaveLayer).
 *
 * 층을 연 기록(wbLayer)이 맨 위에 있으면 **브라우저 뒤로 가기와 같은 길**로 닫는다
 * (history.back → onPopState → leaveLayer). 버튼과 뒤로 가기가 따로 닫으면 층 기록이 한 칸
 * 남아, 다음 뒤로 가기가 닫힌 층을 다시 여는 헛걸음이 된다.
 */
export function backToList() {
    const state = window.history.state;
    if (layerOpen() && state && state.wbLayer) {
        window.history.back();
        return;
    }
    leaveLayer();
}

export function layerOpen() {
    return document.body.classList.contains('wb-detail-open');
}

/** pane 에 고른 집이 있는가(빈 pane 은 머리 줄이 없다). */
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

/** 층을 닫고 방금 연 행으로 초점을 돌려준다. 행이 화면 밖일 때만(이전/다음으로 넘겨 봤다) 가운데로 부른다. */
export function leaveLayer() {
    const sheet = document.getElementById('wb-more') as HTMLDetailsElement | null;
    if (sheet && sheet.open && typeof sheet.close === 'function') {
        sheet.close();
    }
    // 주문에 대해 묻던 확인 시트도 층과 함께 닫는다(뒤로 가기 몸짓은 모달 시트 위에서도 온다).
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
    // 뒤로 가기로 닫히면 브라우저가 popstate **뒤에** 그 기록의 스크롤을 되돌린다 — 그 전에 옮기면
    // 도로 덮인다. 한 프레임 뒤에 재고 옮긴다(목록에 있던 자리면 움직이지 않는다).
    const settle = window.requestAnimationFrame || function (fn) { return window.setTimeout(fn, 16); };
    settle(function () {
        const rect = row.getBoundingClientRect();
        const viewH = window.innerHeight || document.documentElement.clientHeight;
        if ((rect.top < 0 || rect.bottom > viewH) && typeof row.scrollIntoView === 'function') {
            // 전역 CSS 가 scroll-behavior: smooth 라 'auto' 는 미끄러진다 — 'instant' 로 못박는다.
            try { row.scrollIntoView({ block: 'center', behavior: 'instant' }); } catch (e) { row.scrollIntoView(); }
        }
    });
}

/**
 * 층이 열린 동안 층 바깥(목록·머리줄·전역 메뉴)을 inert 로 둔다 — Tab 이 보이지 않는 목록으로
 * 새지 않고 읽기 프로그램도 층만 읽는다. 층에서 body 까지 올라가며 **형제**에만 건다(조상에 걸면
 * 층도 같이 죽는다). 우리가 건 것만 표식(data-wb-inert)으로 푼다. 모달·백드롭·토스트는 그대로 둔다.
 */
function setBackgroundInert(on: boolean) {
    document.querySelectorAll<HTMLElement>('[data-wb-inert]').forEach(function (el) {
        el.removeAttribute('inert');
        el.removeAttribute('data-wb-inert');
    });
    let node = on ? document.getElementById('wb-layer') : null;
    while (node && node.parentElement && node !== document.body) {
        Array.prototype.forEach.call(node.parentElement.children, function (sib) {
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

/** 전체 다시 그리기(softRefresh) 뒤 — 새 루트에 inert·막대를 다시 걸고 층 안 스크롤을 돌려준다. */
export function afterRefreshLayer(scrollTop: number) {
    if (!layerOpen()) {
        return;
    }
    // 확인 완료처럼 선택을 놓고(주소에서 link_id 를 뺐다) 다시 그리면 서버가 목록 첫 집을 골라
    // pane 을 채운다 — 층에 남겨 두면 방금 끝낸 집 자리에 **다른 집**이 뜬다. 목록으로 돌아간다.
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

/** 위 막대(이름·상태·N / M·이전/다음)와 아래 막대(주 버튼)를 지금 pane·목록으로 다시 채운다. */
export function syncLayer() {
    if (!document.getElementById('wb-layer')) {
        return;
    }
    const pane = document.getElementById('wb-pane');
    const who = pane ? pane.querySelector<HTMLElement>('.wb-detail__title .fw-semibold') : null;
    setText('wb-layer-name', who ? who.textContent.trim() : '');
    setText('wb-layer-state', pane ? (pane.getAttribute('data-row-can') || '') : '');
    setText('wb-layer-meta', pane ? layerMeta(pane.getAttribute('data-amount-total'),
                                               pane.getAttribute('data-row-badges')) : '');
    syncLayerNav();
    paintPrimary();
}

/**
 * 층 머리 셋째 줄(감사 원장 N-43) — `합계 금액 · 발송기한 MM-DD`. 금액은 pane 의 합계(모든 줄 금액을 읽었을
 * 때만 서버가 싣는다), 기한은 서버가 정한 목록 배지 글자를 그대로 옮긴다(잠김·발송 끝남이면 배지가 없다).
 * 순수 함수 — Node 로 돌려 본다.
 *
 * @param {?string} total data-amount-total(빈 값이면 모름).
 * @param {?string} badgesJson data-row-badges.
 * @returns {string}
 */
function layerMeta(total: number, badgesJson: string) {
    const parts = [];
    if (total && /^\d+$/.test(total)) {
        parts.push(Number(total).toLocaleString('ko-KR') + '원');
    }
    let badges = [];
    try {
        badges = JSON.parse(badgesJson || '[]') || [];
    } catch (err) {
        badges = [];
    }
    const due = badges.filter(function (badge: HTMLElement) {
        return badge && typeof badge.text === 'string' && badge.text.indexOf('발송기한 ') === 0;
    })[0];
    if (due) {
        parts.push(due.text);
    }
    return parts.join(' · ');
}

/**
 * pane 을 갈아 끼우는 동안(이전/다음·행·뒤로 가기) 층의 주 버튼·더보기를 잠근다(N-02). 누르는 순간의
 * pane 이 막대가 말하는 주문과 다를 수 있는 창이다. 열린 더보기 시트와 그 주문에 대한 확인 시트는 닫는다.
 *
 * @param {boolean} on
 */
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

/**
 * 폰 뒤로/앞으로가 층에 할 일 — 기록의 모양만 본다(순수 함수 · Node 로 돌려 본다).
 *   · 'legacy' : 우리가 만들지 않은 기록 — 예전 길(데스크톱과 같은 처리)로 넘긴다.
 *   · 'open'   : 층 기록(wbLayer + 집 id) — 그 집을 받아 층을 연다(앞으로 가기).
 *   · 'close'  : 우리 목록 기록 — 층을 닫는다. 상세에서 뒤로 가기 = 목록.
 */
export function layerPopAction(state: string) {
    if (!state || typeof state !== 'object'
        || !Object.prototype.hasOwnProperty.call(state, 'wbLinkId')) {
        return 'legacy';
    }
    if (state.wbLayer && safeId(state.wbLinkId)) {
        return 'open';
    }
    return 'close';
}
