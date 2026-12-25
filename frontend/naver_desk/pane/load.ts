/** 옆 창과 이력의 원본을 받아 갈아 끼운다. */
import { applyPhonePlaceholders, foldMemberNos } from '../chrome/look';
import { safeId } from '../lib/dom';
import { teardownModals } from '../lib/modals';
import { syncRowFromPane } from '../list/rows';
import { applyOfflistFlag } from './offlist';
import { setLayerBusy, syncLayer } from '../phone/layer';
import { fillMoreSheet } from '../phone/more';

/** 상세 pane 조각 라우트(읽기 전용 GET). */
const PANE_URL = '/admin/naver-ingest/triage/pane';
// 이력 행의 **읽기 전용** 원본 조각. pane 과 다른 경로다 — 조각에 처리 버튼이
// 없어야 이력에서 되돌릴 수 없는 호출이 나가지 않는다(이력 절대 규칙 3).
const DETAIL_URL = '/admin/naver-ingest/triage/detail';

/**
 * 부분 갱신 경합 토큰.
 * 행을 빠르게 두 번 누르면 응답 순서가 뒤집힐 수 있다. 늦게 온 응답이 새 선택을
 * 덮으면 목록의 하이라이트와 오른쪽 상세가 서로 다른 집을 가리킨다 — 그 상태에서
 * 취소를 누르면 보고 있지 않은 집으로 호출이 나간다.
 */
export let paneToken = 0;
let detailToken = 0;

/** 열린 pane 의 집 id(목록 줄의 data-link-id 와 같은 축) — 없으면 빈 문자열. */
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
 * pane 조각을 받아 갈아 끼운다.
 *
 * 실패하면(네트워크·비200·조각이 아닌 응답) 전체 페이지 왕복으로 되돌린다 —
 * 부분 갱신이 막혔다고 일이 멈추면 안 된다.
 */
/**
 * 이력 행의 네이버 원본을 **읽기 전용 모달**로 연다.
 *
 * 큐에서 빠진 집은 처리 목록에 없어서, 지금까지 원본을 보려면 ERP 편집기를 새 탭으로
 * 열어야 했다 — 그런데 옵션 원문·배송메모·클레임 사유·발송 결과는 거기 없다.
 *
 * 조각을 그대로 넣는다. 실패해도 페이지를 갈아엎지 않는다 — 이력은 읽는 화면이라
 * 모달 안에서 사실대로 말하고 끝낸다(전체 왕복 폴백은 여기서 오히려 맥락을 잃는다).
 */
export async function openHistoryDetail(link: HTMLElement) {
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
    window.bootstrap.Modal.getOrCreateInstance(modal).show();
    const token = ++detailToken;
    try {
        const response = await fetch(DETAIL_URL + '?link_id=' + id, {
            credentials: 'same-origin',
            headers: { 'X-Requested-With': 'XMLHttpRequest' }
        });
        if (!response.ok) {
            throw new Error('HTTP ' + response.status);
        }
        const html = await response.text();
        if (token !== detailToken) {
            return;   // 늦게 온 응답 — 새로 연 집을 덮지 않는다.
        }
        body.innerHTML = html;
    } catch (error) {
        if (token !== detailToken) {
            return;
        }
        // 조용히 비우지 않는다 — 빈 모달은 "원본이 없다"로 읽힌다.
        body.innerHTML = '<p class="text-danger mb-0">원본을 불러오지 못했습니다. '
            + '잠시 뒤 다시 시도하세요.</p>';
    } finally {
        if (token === detailToken) {
            body.setAttribute('aria-busy', 'false');
        }
    }
}

export async function loadPane(linkId: string, fallbackHref: string) {
    const id = safeId(linkId);
    const pane = document.getElementById('wb-pane');
    if (!id || !pane) {
        return false;
    }
    const token = ++paneToken;
    pane.setAttribute('aria-busy', 'true');
    // 폰 층: 새 pane 이 올 때까지 주 버튼·더보기 잠금 + 열린 시트 닫기(N-02).
    setLayerBusy(true);
    try {
        const response = await fetch(PANE_URL + '?link_id=' + id, {
            credentials: 'same-origin',
            headers: { 'X-Requested-With': 'XMLHttpRequest' }
        });
        if (!response.ok) {
            throw new Error('HTTP ' + response.status);
        }
        const html = await response.text();
        if (token !== paneToken) {
            return false;   // 늦게 온 응답 — 새 선택을 덮지 않는다.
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
    // 폰 층의 위·아래 막대는 pane 바깥이다 — 새 pane 의 이름·상태·주 버튼으로 다시 채운다.
    syncLayer();
    // 더 할 일 시트가 그래도 열려 있으면 새 pane 으로 다시 채운다 — 제목·줄은 늘 지금 주문(N-02).
    const more = document.getElementById('wb-more') as HTMLDetailsElement | null;
    if (more && more.open) {
        fillMoreSheet();
    }
}
