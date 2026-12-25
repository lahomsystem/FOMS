/** 줄을 눌러 옆 창을 열고, 창에서 바뀐 것을 줄에도 옮긴다. */
import { type PaneState, pushPaneState, withFindParam } from '../lib/address';
import { isPhone, safeId } from '../lib/dom';
import { syncBulk } from './picks';
import { loadPane } from '../pane/load';
import { setPaneOfflist } from '../pane/offlist';
import { layerOpen, layerPopAction, leaveLayer, openLayer, paneSelected, revealPaneOnPhone } from '../phone/layer';

/**
 * 고르는 칸을 누르면 줄은 열지 않고 고르기만 한다.
 *
 * 줄이 열리는 것을 막으면 브라우저에 따라 고른 것까지 되돌아간다. 그래서 바라는 값을 기억했다가 다음 차례에 맞춘다.
 */
export function onPickClick(event: Event, box: HTMLInputElement) {
    const want = box.checked;
    event.preventDefault();
    window.setTimeout(function () {
        if (box.checked !== want) {
            box.checked = want;
        }
        syncBulk();
    }, 0);
}

/** 새 탭이나 새 창으로 열려는 누름인지. 그때는 브라우저에 맡긴다. */
function opensElsewhere(event: MouseEvent): boolean {
    return event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey;
}

export function onRowClick(event: MouseEvent, row: HTMLAnchorElement) {
    const id = safeId(row.dataset.linkId);
    // 번호가 없는 줄은 이력 표의 보통 링크다.
    if (!id || event.defaultPrevented) {
        return;
    }
    if (opensElsewhere(event)) {
        return;
    }
    if (!document.getElementById('wb-pane')) {
        return;
    }
    event.preventDefault();
    if (row.getAttribute('aria-current') === 'true') {
        // 폰에서 닫아 둔 그 집을 다시 눌렀다. 이미 받아 둔 것을 다시 보인다.
        if (isPhone() && !layerOpen() && paneSelected()) {
            pushPaneState(id, row.href, true);
            openLayer();
        }
        return;
    }
    markCurrent(row);
    const href = withFindParam(row.href);
    setPaneOfflist(false);
    loadPane(id, href).then(function (ok) {
        if (ok) {
            // 폰에서는 뒤로가기가 상세를 닫게 기록을 쌓는다.
            pushPaneState(id, href, isPhone());
            revealPaneOnPhone();
        }
    });
}

export function onPopState(event: PopStateEvent) {
    const state = event.state as PaneState | null;
    const id = state ? safeId(state.wbLinkId) : '';
    if (isPhone() && popOnPhone(state, id)) {
        return;
    }
    if (!id) {
        // 이 화면이 만든 기록이 아니다. 바뀐 주소를 그대로 다시 받는다.
        window.location.reload();
        return;
    }
    markRowOf(id);
    loadPane(id, window.location.href);
}

function markRowOf(id: string): void {
    const row = document.querySelector<HTMLElement>('a.wb-row[data-link-id="' + id + '"]');
    if (row) {
        markCurrent(row);
    }
}

/** 폰에서는 상세를 열고 닫기만 한다. 목록으로 돌아올 때 화면을 다시 받지 않는다. 할 일을 했으면 참이다. */
function popOnPhone(state: PaneState | null, id: string): boolean {
    const action = layerPopAction(state);
    if (action === 'close') {
        if (layerOpen()) {
            leaveLayer();
        }
        return true;
    }
    if (action === 'open') {
        markRowOf(id);
        loadPane(id, window.location.href).then(function (ok) {
            if (ok) {
                openLayer();
            }
        });
        return true;
    }
    return false;
}

/** 줄에 보일 것. 서버가 정해 옆 창에 실어 보낸다. */
interface RowView {
    kind: string;
    can: string;
    badges: RowBadge[] | null;
    linkIds: string[];
}

interface RowBadge {
    cls?: unknown;
    text?: unknown;
}

function readRowView(pane: HTMLElement): RowView {
    return {
        kind: pane.getAttribute('data-row-kind') || '',
        can: pane.getAttribute('data-row-can') || '',
        badges: safeBadgeList(pane.getAttribute('data-row-badges')),
        linkIds: String(pane.getAttribute('data-row-link-ids') || '').split(',').filter(Boolean)
    };
}

/** 배지 목록을 읽는다. 없음(null)은 배지를 그대로 두라는 뜻이고, 빈 목록은 모두 지우라는 뜻이다. */
function safeBadgeList(raw: string | null): RowBadge[] | null {
    const text = String(raw || '').trim();
    if (!text) {
        return null;
    }
    try {
        const parsed = JSON.parse(text);
        return Array.isArray(parsed) ? parsed : null;
    } catch (err) {
        return null;
    }
}

/** 옆 창에 연 집과 같은 줄을 찾는다. 줄에 적힌 번호가 그 집의 다른 연결일 수 있어 집에 든 번호를 모두 본다. */
function pickRowForView(rows: HTMLElement[], linkIds: string[]): HTMLElement | null {
    for (let index = 0; index < rows.length; index += 1) {
        const row = rows[index] as HTMLElement;
        const id = row.getAttribute('data-link-id') || '';
        if (id && linkIds.indexOf(id) !== -1) {
            return row;
        }
    }
    return null;
}

/** 서버가 준 글과 색을 줄에 입힌다. 고른 칸은 건드리지 않는다. */
function applyRowView(row: HTMLElement, view: RowView) {
    if (!view.kind) {
        return;
    }
    const can = row.querySelector<HTMLElement>('.wb-can');
    const old = row.getAttribute('data-row-kind') || '';
    if (old) {
        row.classList.remove('wb-row--' + old);
        if (can) {
            can.classList.remove('wb-can--' + old);
        }
    }
    row.classList.add('wb-row--' + view.kind);
    row.setAttribute('data-row-kind', view.kind);
    if (can) {
        can.classList.add('wb-can--' + view.kind);
        can.textContent = view.can;
    }
    applyRowBadges(row, view.badges);
}

/** 배지를 서버가 준 차례대로 다시 그린다. 줄 끝의 글 앞에 놓는다. */
function applyRowBadges(row: HTMLElement, badges: RowBadge[] | null) {
    if (!badges) {
        return;
    }
    const strip = row.querySelector<HTMLElement>('.wb-row__line3');
    if (!strip) {
        return;
    }
    strip.querySelectorAll('.badge').forEach(function (old) {
        old.remove();
    });
    const anchor = strip.querySelector<HTMLElement>('.wb-can');
    badges.forEach(function (badge) {
        const span = document.createElement('span');
        span.className = 'badge ' + String(badge.cls || '');
        span.textContent = String(badge.text || '');
        strip.insertBefore(span, anchor);
    });
}

/** 옆 창만 다시 받았을 때 왼쪽 줄도 맞춘다. 목록에 없는 집이면 할 일이 없다. */
export function syncRowFromPane(pane: HTMLElement) {
    const view = readRowView(pane);
    if (!view.kind) {
        return;
    }
    const rows = Array.prototype.slice.call(document.querySelectorAll<HTMLElement>('a.wb-row'));
    const row = pickRowForView(rows, view.linkIds);
    if (row) {
        applyRowView(row, view);
    }
}

export function markCurrent(row: HTMLElement | null) {
    document.querySelectorAll<HTMLElement>('.wb-row[aria-current]').forEach(function (el) {
        if (el !== row) {
            el.removeAttribute('aria-current');
        }
    });
    if (row) {
        row.setAttribute('aria-current', 'true');
    }
}
