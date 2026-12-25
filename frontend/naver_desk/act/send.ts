/** 한 집의 발주 확인 · 발송 · 주문 만들기 · 다시 읽기를 보낸다. */
import { BULK_REFRESH_MS } from './bulk';
import { replacePaneState, urlWithoutSelection } from '../lib/address';
import { safeId } from '../lib/dom';
import { hideModal } from '../lib/modals';
import { BASE, postJson } from '../lib/net';
import { softRefresh } from '../pane/refresh';
import { watchFulfillment, type Queued } from '../pane/watch';

/** 한 주문에 발주확인을 보내고, 끝나면 옆 창만 새로 받는다. */
export async function submitConfirm(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    btn.disabled = true;
    const result = await postJson<Queued>(BASE + id + '/fulfillment', { action: 'confirm' });
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    // 창이 닫히는 동안 옆 창 단추가 한 번 더 눌리지 않게, 닫기 전에 기다리기부터 시작한다.
    watchFulfillment(id, result.data && result.data.rev, '발주확인',
                     result.data && result.data.err_at,
                     result.data && result.data.sync_at);
    await hideModal(document.getElementById('wb-modal-confirm'));
}

/** 이 주문을 네이버에서 다시 읽는다. 네이버에 보내는 것이 없어 되묻지 않는다. */
export async function submitRefresh(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    btn.disabled = true;
    const result = await postJson<Queued>(BASE + id + '/refresh', {});
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    watchFulfillment(id, result.data && result.data.rev, '다시 읽기',
                     result.data && result.data.err_at,
                     result.data && result.data.sync_at);
}

/** 네이버에 물건이 나갔다고 알린다. 되돌릴 수 없어 두 번 눌리지 않게 단추부터 잠근다. */
export async function submitDispatch(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    btn.disabled = true;
    const result = await postJson<Queued>(BASE + id + '/fulfillment', { action: 'dispatch' });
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

/** 이 결제로 주문을 만들고, 고치는 화면은 새 탭에 연다. */
export async function submitCreateOrder(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    btn.disabled = true;
    const result = await postJson<{ edit_url?: string }>(BASE + id + '/create-order', {});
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

/** 확인을 마쳐 처리 목록에서 뺀다. 함께 결제한 것을 모두 빼야 다시 뜨지 않는다. */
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
    // 보던 탭과 찾던 말은 그대로 두고, 고른 주문만 놓은 채 화면을 새로 받는다.
    const next = urlWithoutSelection();
    replacePaneState(null, next);
    const refreshed = await softRefresh();
    if (!refreshed) {
        // 로그인 화면이나 오류 화면이 왔으면 페이지를 통째로 다시 연다.
        window.location.href = next;
    }
}

/** 붙인 것을 되돌린다. 주문을 만든 것이었으면 그 주문을 휴지통으로 보낸다. */
export async function submitDetach(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    const undo = btn.dataset.undoCreate === '1';
    const body: { reason?: string } = {};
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

/** 실패 알림을 닫는다. 우리 기록만 지우므로 되묻지 않는다. */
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

/** 실패한 주문만, 실패했던 바로 그 작업으로 다시 보낸다. 모르는 작업이면 보내지 않는다. */
export async function submitRetry(btn: HTMLButtonElement) {
    const pairs = String(btn.dataset.linkIds || '').split(',').filter(Boolean)
        .map(function (chunk) {
            const parts = chunk.split(':');
            if (parts[1] !== 'dispatch' && parts[1] !== 'confirm') {
                return null;
            }
            const id = safeId(parts[0]);
            return id ? { id: id, action: parts[1] } : null;
        }).filter(function (pair) { return pair !== null; });
    if (!pairs.length) {
        return;
    }
    btn.disabled = true;
    const stillFailing: string[] = [];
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
    // 바로 새로 받으면 옛 실패 알림이 다시 나온다. 조금 있다가 한 번만 받는다.
    const note = document.getElementById('wb-retry-note');
    if (note) {
        note.textContent = pairs.length + '주문을 다시 보냈습니다. 결과를 기다리는 중…';
    }
    window.setTimeout(function () { softRefresh(); }, BULK_REFRESH_MS);
}
