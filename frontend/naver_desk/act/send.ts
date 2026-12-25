/** 한 집의 발주 확인 · 발송 · 주문 만들기 · 다시 읽기를 보낸다. */
import { BULK_REFRESH_MS } from './bulk';
import { replacePaneState, urlWithoutSelection } from '../lib/address';
import { safeId } from '../lib/dom';
import { hideModal } from '../lib/modals';
import { BASE, postJson } from '../lib/net';
import { softRefresh } from '../pane/refresh';
import { watchFulfillment } from '../pane/watch';

/**
 * 발주확인 단건(v3 신설).
 *
 * 예전에는 이걸 하려고 '발주확인 전' 탭으로 건너가 같은 집을 다시 찾아야 했다 —
 * 사용자가 지목한 통증 ①. 성공하면 전체 리로드 없이 pane 만 다시 받는다.
 */
export async function submitConfirm(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    btn.disabled = true;
    const result = await postJson(BASE + id + '/fulfillment', { action: 'confirm' });
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    // 갱신을 여기서 바로 하면 아직 워커 전이라 화면이 그대로다 — 결과가 나올 때까지
    // 기다렸다가 그린다. **모달을 닫기 전에** 시작한다: 닫는 애니메이션(최대 0.6초)
    // 동안 pane 의 불가역 버튼이 열려 있으면 그 틈에 한 번 더 눌린다.
    watchFulfillment(id, result.data && result.data.rev, '발주확인',
                     result.data && result.data.err_at,
                     result.data && result.data.sync_at);
    await hideModal(document.getElementById('wb-modal-confirm'));
}

/**
 * 다시 읽기 — 이 주문을 네이버에서 최신 상태로 **조회만** 한다(T4).
 *
 * 네이버에 쓰는 것이 없어 확인 모달이 없다. 되돌릴 게 없으므로 두 번 눌러도 조회가
 * 한 번 더 나갈 뿐이다(그래도 응답 전까지는 버튼을 잠가 헛요청을 줄인다).
 * 결과는 워커가 반영하므로 화면은 발주확인·발송처리와 **같은 폴링**을 쓴다 —
 * `_fulfillment_state.rev` 가 `claim_sync.refreshed_at` 까지 지문에 넣는다.
 *
 * @param {HTMLElement} btn 눌린 버튼.
 */
export async function submitRefresh(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    btn.disabled = true;
    const result = await postJson(BASE + id + '/refresh', {});
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    watchFulfillment(id, result.data && result.data.rev, '다시 읽기',
                     result.data && result.data.err_at,
                     result.data && result.data.sync_at);
}

/**
 * 발송처리 — 네이버에 "물건이 나갔다"를 알린다. 되돌릴 수 없다.
 * 두 번 눌러 두 번 나가는 걸 화면에서 먼저 막는다(멱등은 워커도 지킨다).
 */
export async function submitDispatch(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    btn.disabled = true;
    const result = await postJson(BASE + id + '/fulfillment', { action: 'dispatch' });
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    watchFulfillment(id, result.data && result.data.rev, '발송처리',
                     result.data && result.data.err_at,
                     result.data && result.data.sync_at);
    await hideModal(document.getElementById('wb-modal-dispatch'));
}

/**
 * 주문 만들기 — 편집기는 새 탭으로 연다(워크벤치 자리를 잃지 않아야 다음 집으로 간다).
 */
export async function submitCreateOrder(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    btn.disabled = true;
    const result = await postJson(BASE + id + '/create-order', {});
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    if (result.data && result.data.edit_url) {
        window.open(result.data.edit_url, '_blank', 'noopener');
    }
    window.location.reload();
}

/**
 * 확인 완료 — 큐에서 빼기. 네이버에는 아무것도 보내지 않는다(우리 큐에서만 사라진다).
 * 묶음 전체를 처리한다 — 형제 한 건이 남으면 같은 집이 큐에 다시 뜬다.
 */
export async function submitReviewDone(btn: HTMLButtonElement) {
    const ids = String(btn.dataset.linkIds || '').split(',').map(safeId).filter(Boolean);
    if (!ids.length) {
        return;
    }
    btn.disabled = true;
    for (const id of ids) {
        const result = await postJson(BASE + id + '/review', {});
        if (!result.ok) {
            window.alert(result.error);
            btn.disabled = false;
            return;
        }
    }
    // 이 집은 목록에서 사라진다 — 지금 탭·필터는 지키고 선택만 놓는다.
    // (옛 코드가 가던 `?tab=claim` 은 v3 에서 없어진 탭이다.)
    //
    // 예전에는 여기서 `location.href` 로 페이지를 통째로 다시 받았다. 큐를 위에서부터
    // 훑는 손이 한 집을 뺄 때마다 맨 위로 튕기고 찾기 낱말·글자 배율까지 잃었다 —
    // "페이지를 다시 받지 않는다"는 v3 규율 밖에 남아 있던 마지막 자리다.
    // 주소에서 선택만 지우고(기록은 쌓지 않는다) 화면 루트만 갈아 끼운다.
    const next = urlWithoutSelection();
    replacePaneState(null, next);
    const refreshed = await softRefresh();
    if (!refreshed) {
        // 부분 갱신이 안 되는 응답(로그인 리다이렉트·오류 페이지)이면 예전 경로로
        // 되돌린다 — 뺀 집이 큐에 남은 것처럼 보이는 채로 끝내지 않는다.
        window.location.href = next;
    }
}

export async function submitDetach(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    // 주문 만들기 되돌리기(2026-11-12) — 같은 /detach 가 NEW 를 받으면 만든 주문을 휴지통으로 보낸다.
    const undo = btn.dataset.undoCreate === '1';
    const body = {};
    const ask = undo
        ? '주문 #' + safeId(btn.dataset.orderId) + ' 을(를) 휴지통으로 보내고, 이 결제를 수집 직후 상태로 돌립니다.\n'
          + '그다음 기존 주문에 추가결제·재결제로 붙이세요. (휴지통에서 되살릴 수 있습니다)'
        : '붙이기를 되돌립니다. 수집 직후 상태로 돌아갑니다.';
    if (!window.confirm(ask)) {
        return;
    }
    if (undo && btn.dataset.needsReason === '1') {
        const reason = window.prompt('접수 이후 단계 주문입니다. 왜 되돌리는지 한 줄 적어 주세요 (관리자만).', '');
        if (!reason || !reason.trim()) {
            return;
        }
        body.reason = reason.trim();
    }
    btn.disabled = true;
    const result = await postJson(BASE + id + '/detach', body);
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    window.location.reload();
}

/**
 * 실패 기록 닫기 — 네이버에는 아무 영향이 없다(우리 기록만 지운다).
 * 불가역이 아닌 일에 모달을 달면 진짜 불가역 경고가 값을 잃는다.
 */
export async function submitAck(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    btn.disabled = true;
    const result = await postJson(BASE + id + '/fulfillment-clear', {});
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    window.location.reload();
}

/**
 * 실패한 집만 다시 시도.
 *
 * `<링크 id>:<작업>` 쌍이다 — 실패한 **그 작업**으로 다시 보낸다. 전부 발주확인으로
 * 보내면 발송처리 실패는 멱등 규칙에 걸려 조용히 넘어가고 띠만 영원히 남는다.
 * 모르는 작업을 confirm 으로 강등하지 않는다(취소 실패 집에 발주확인이 나가던 자리 —
 * 2026-08-23 리뷰 F9). 템플릿이 이미 거르지만 방어선을 둔다.
 */
export async function submitRetry(btn: HTMLButtonElement) {
    const pairs = String(btn.dataset.linkIds || '').split(',').filter(Boolean)
        .map(function (chunk) {
            const parts = chunk.split(':');
            if (parts[1] !== 'dispatch' && parts[1] !== 'confirm') {
                return null;
            }
            const id = safeId(parts[0]);
            return id ? { id: id, action: parts[1] } : null;
        }).filter(Boolean);
    if (!pairs.length) {
        return;
    }
    btn.disabled = true;
    const stillFailing = [];
    for (const pair of pairs) {
        const result = await postJson(BASE + pair.id + '/fulfillment', { action: pair.action });
        if (!result.ok) {
            stillFailing.push(result.error);
        }
    }
    if (stillFailing.length) {
        window.alert('다시 시도했지만 ' + stillFailing.length + '주문이 또 실패했습니다.'
            + String.fromCharCode(10) + stillFailing.join(String.fromCharCode(10)));
    }
    // 재시도도 큐에 들어간다 — 바로 갱신하면 옛 실패 띠를 다시 그린다. 벌크와 같은
    // 규칙으로 한 번만 늦게 받는다(집마다 폴링하지 않는다).
    const note = document.getElementById('wb-retry-note');
    if (note) {
        note.textContent = pairs.length + '주문을 다시 보냈습니다. 결과를 기다리는 중…';
    }
    window.setTimeout(function () { softRefresh(); }, BULK_REFRESH_MS);
}
