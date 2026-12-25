/** 주소의 물음표 뒤에 고른 줄과 찾는 말을 적고 읽는다. */
import { safeId } from './dom';
import { isHistoryTab } from '../list/find';

export function urlHasSelection() {
    try {
        return !!safeId(new URL(window.location.href).searchParams.get('link_id'));
    } catch (error) {
        return false;
    }
}

/**
 * 목록에서 찾던 낱말을 상세 주소에도 남긴다. 그래야 새로고침해도 몇 번째 집인지와 이전 · 다음이 찾은 목록을 따른다.
 * 이력 탭은 서버가 찾으므로 건드리지 않는다.
 */
export function withFindParam(href: string): string {
    const el = document.getElementById('wb-find') as HTMLInputElement | null;
    if (!href || !el || isHistoryTab()) {
        return href;
    }
    return findParamHref(href, el.value);
}

/** 주소에 찾는 말을 넣거나 뺀다. 읽을 수 없는 주소는 그대로 돌려준다. */
function findParamHref(href: string, value: string): string {
    try {
        const url = new URL(href, 'http://x.invalid');
        const word = String(value || '').trim();
        if (word) {
            url.searchParams.set('q', word);
        } else {
            url.searchParams.delete('q');
        }
        return url.origin === 'http://x.invalid' ? url.pathname + url.search + url.hash : url.href;
    } catch (error) {
        return href;
    }
}

/** 뒤로가기 기록에 심는 것. `wbLayer` 는 폰에서 상세가 목록 위에 덮여 있던 기록이라는 뜻이다. */
export interface PaneState {
    wbLinkId: string | null;
    wbLayer?: boolean;
}

function paneState(id: string | null, layer?: boolean): PaneState {
    const state: PaneState = { wbLinkId: id };
    if (layer) {
        state.wbLayer = true;
    }
    return state;
}

export function pushPaneState(id: string | null, href: string, layer?: boolean) {
    try {
        window.history.pushState(paneState(id, layer), '', href);
    } catch (error) {
        /* 주소만 못 바꿨다. 화면은 이미 바뀌었다. */
    }
}

/**
 * 열려 있는 집을 지금 기록에 다시 심는다. 주소는 줄 때만 바꾼다.
 *
 * 새 기록을 쌓지 않는다. 쌓으면 뒤로가기가 방금 목록에서 뺀 집으로 되돌아간다.
 */
export function replacePaneState(id: string | null, href?: string, layer?: boolean) {
    try {
        window.history.replaceState(paneState(id, layer), '', href || window.location.href);
    } catch (error) {
        /* 주소만 못 바꿨다. 화면은 이미 바뀌었다. */
    }
}

/** 지금 주소에서 고른 집만 뺀다. 탭과 거르기는 그대로 둔다. */
export function urlWithoutSelection() {
    try {
        const url = new URL(window.location.href);
        url.searchParams.delete('link_id');
        return url.toString();
    } catch (error) {
        return window.location.pathname + window.location.search;
    }
}
