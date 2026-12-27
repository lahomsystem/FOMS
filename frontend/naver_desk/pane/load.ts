/** 옆 창과 이력의 원본을 받아 갈아 끼운다. */
import { applyPhonePlaceholders, foldMemberNos } from '../chrome/look';
import { safeId } from '../lib/dom';
import { modalInstance, teardownModals } from '../lib/modals';
import { syncRowFromPane } from '../list/rows';
import { applyOfflistFlag } from './offlist';
import { setLayerBusy, syncLayer } from '../phone/layer';
import { fillMoreSheet } from '../phone/more';

const PANE_URL = '/admin/naver-ingest/triage/pane';
/** 이력에서 보는 원본. 처리 단추가 없는 주소라 이력에서 되돌릴 수 없는 일이 나가지 않는다. */
const DETAIL_URL = '/admin/naver-ingest/triage/detail';

/**
 * 받을 때마다 하나씩 커지는 번호. 줄을 빠르게 두 번 누르면 먼저 부탁한 답이 늦게 올 수 있다.
 * 그 답으로 바꾸면 목록에서 고른 집과 옆 창의 집이 달라져, 보고 있지 않은 집을 취소할 수 있다.
 */
export let paneToken = 0;
let detailToken = 0;

/** 옆 창에 열린 집의 번호. 연 집이 없으면 빈 글이다. */
export function paneLeadId() {
    const row = document.querySelector<HTMLElement>('#wb-queue a.wb-row[aria-current="true"]');
    if (row) {
        return safeId(row.dataset.linkId);
    }
    try {
        return safeId(new URL(window.location.href).searchParams.get('link_id'));
    } catch (error) {
        return '';
    }
}

/**
 * 이력에서 네이버 원본을 읽기만 하는 창으로 연다.
 * 받지 못해도 화면을 옮기지 않고 창 안에 그렇게 적는다.
 */
export function openHistoryDetail(link: HTMLElement): Promise<void> | undefined {
    const id = safeId(link.getAttribute('data-detail-id'));
    const body = document.getElementById('wb-detail-body');
    const who = document.getElementById('wb-detail-who');
    const modal = document.getElementById('wb-modal-detail');
    if (!id || !body || !modal || !window.bootstrap) {
        return;
    }
    if (who) {
        who.textContent = link.getAttribute('data-customer') || '';
    }
    body.setAttribute('aria-busy', 'true');
    body.innerHTML = '<p class="text-muted mb-0">불러오는 중…</p>';
    modalInstance(modal, true)?.show();
    return fillDetail(body, id);
}

async function fillDetail(body: HTMLElement, id: string) {
    const token = ++detailToken;
    try {
        const html = await fetchPiece(DETAIL_URL + '?link_id=' + id);
        if (token !== detailToken) {
            return; // 그 사이 다른 집을 열었다
        }
        body.innerHTML = html;
    } catch (error) {
        if (token !== detailToken) {
            return;
        }
        body.innerHTML = '<p class="text-danger mb-0">원본을 불러오지 못했습니다. '
            + '잠시 뒤 다시 시도하세요.</p>';
    } finally {
        if (token === detailToken) {
            body.setAttribute('aria-busy', 'false');
        }
    }
}

/** 화면 조각을 글로 받는다. 거절당하면 오류를 던진다. */
async function fetchPiece(url: string): Promise<string> {
    const response = await fetch(url, {
        credentials: 'same-origin',
        headers: { 'X-Requested-With': 'XMLHttpRequest' }
    });
    if (!response.ok) {
        throw new Error('HTTP ' + response.status);
    }
    return response.text();
}

/** 옆 창을 새로 받아 바꾼다. 받지 못하면 그 집의 주소로 옮겨 가 일이 멈추지 않게 한다. 바꿨으면 참이다. */
export async function loadPane(linkId: string, fallbackHref: string): Promise<boolean> {
    const id = safeId(linkId);
    const pane = document.getElementById('wb-pane');
    if (!id || !pane) {
        return false;
    }
    const token = ++paneToken;
    pane.setAttribute('aria-busy', 'true');
    setLayerBusy(true);
    try {
        const html = await fetchPiece(PANE_URL + '?link_id=' + id);
        if (token !== paneToken) {
            return false; // 그 사이 다른 집을 골랐다
        }
        swapPane(html);
        applyPhonePlaceholders(document.getElementById('wb-pane'));
        return true;
    } catch (error) {
        if (token !== paneToken) {
            return false;
        }
        window.location.href = fallbackHref || window.location.href;
        return false;
    } finally {
        if (token === paneToken) {
            const current = document.getElementById('wb-pane');
            if (current) {
                current.removeAttribute('aria-busy');
            }
            setLayerBusy(false);
        }
    }
}

function swapPane(html: string) {
    const holder = document.createElement('div');
    holder.innerHTML = html;
    const next = holder.querySelector<HTMLElement>('#wb-pane');
    const current = document.getElementById('wb-pane');
    if (!next || !current) {
        throw new Error('pane fragment missing');
    }
    teardownModals(current);
    current.replaceWith(next);
    applyOfflistFlag();
    syncRowFromPane(next);
    foldMemberNos(next);
    syncLayer();
    const more = document.getElementById('wb-more') as HTMLDialogElement | null;
    if (more && more.open) {
        fillMoreSheet();
    }
}
