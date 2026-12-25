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
 * 목록 안 찾기 낱말을 상세 주소에 남긴다(N-11) — 찾기는 화면이 하므로 새로고침하면 낱말이 사라져
 * N / M·이전/다음이 전체 목록 기준으로 바뀌었다. 낱말이 없으면 `q` 를 뺀다. 이력 탭(서버 찾기)은 안 건드린다.
 *
 * @param {string} href 줄 주소.
 * @returns {string}
 */
export function withFindParam(href) {
    const el = document.getElementById('wb-find');
    if (!href || !el || isHistoryTab()) {
        return href;
    }
    return findParamHref(href, el.value);
}

/** 순수 함수 — 주소에 `q` 를 넣거나 뺀다. 읽을 수 없는 주소는 그대로. Node 로 돌려 본다. */
function findParamHref(href, value) {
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

/** 폰 층 기록이면 wbLayer 를 단다(layerPopAction 이 이 표식으로 층을 열고 닫는다). */
function paneState(id, layer) {
    const state = { wbLinkId: id };
    if (layer) {
        state.wbLayer = true;
    }
    return state;
}

export function pushPaneState(id, href, layer) {
    try {
        window.history.pushState(paneState(id, layer), '', href);
    } catch (error) {
        /* 주소만 못 바꾼다 — 화면은 이미 갱신됐다. */
    }
}

/**
 * 열려 있는 집을 history 상태에 다시 심는다.
 *
 * @param {?string} id 열린 집의 링크 id. 없으면 null(선택 해제).
 * @param {string} [href] 주소도 함께 바꿀 때만 준다(기본은 지금 주소 유지).
 *   선택을 놓는 자리는 **새 기록을 쌓지 않는다** — pushState 로 하면 뒤로가기가
 *   방금 큐에서 뺀 집으로 되돌아간다. 그래서 push 가 아니라 replace 다.
 * @param {boolean} [layer] 폰 층 기록(이전/다음)이면 true — 층 표식을 지킨다.
 */
export function replacePaneState(id, href, layer) {
    try {
        window.history.replaceState(paneState(id, layer), '', href || window.location.href);
    } catch (error) {
        /* 같음. */
    }
}

/** 지금 주소에서 선택(link_id)만 뺀 주소 — 탭·필터는 그대로 지킨다. */
export function urlWithoutSelection() {
    try {
        const url = new URL(window.location.href);
        url.searchParams.delete('link_id');
        return url.toString();
    } catch (error) {
        return window.location.pathname + window.location.search;
    }
}
