/** 취소와 반품을 보내고, 들어온 것을 승인한다. */
import { scopeSelection } from './claim_plan';
import { watchOriginAct } from './origin';
import { safeId } from '../lib/dom';
import { hideModal } from '../lib/modals';
import { BASE, postJson } from '../lib/net';
import { markOriginActQueued, watchFulfillment, type Queued } from '../pane/watch';

/** 보낼 까닭. 상품을 고르는 목록이 있으면 고른 상품주문도 함께 보낸다. */
interface ClaimBody {
    reason: string;
    detail: string;
    approve?: boolean;
    product_order_ids?: string[];
}

/** 창에서 고른 까닭과 자세한 말을 읽는다. 까닭을 안 골랐으면 알리고 null. */
function readClaim(prefix: string, emptyText: string): ClaimBody | null {
    const reasonEl = document.getElementById(prefix + '-reason') as HTMLInputElement | null;
    const detailEl = document.getElementById(prefix + '-detail') as HTMLInputElement | null;
    if (!reasonEl || !reasonEl.value) {
        window.alert(emptyText);
        return null;
    }
    return {
        reason: reasonEl.value,
        detail: detailEl ? detailEl.value : ''
    };
}

/**
 * 고른 상품주문을 보낼 글에 넣는다. 아무것도 안 골랐으면 알리고 false 다.
 * 고르는 목록이 아예 없는 화면이면 넣지 않고, 그때는 서버가 주문 전체를 잡는다.
 */
function addPicked(kind: string, body: ClaimBody) {
    if (!document.getElementById('wb-' + kind + '-scope')) {
        return true;
    }
    const ids = scopeSelection(kind);
    if (!ids.length) {
        window.alert('대상 상품주문을 고르세요.');
        return false;
    }
    body.product_order_ids = ids;
    return true;
}

/** 보내고 옆 창에서 끝나기를 기다린다. 거절당하면 까닭을 알리고 단추를 다시 연다. */
async function sendAndWatch(btn: HTMLButtonElement, id: string, path: string, body: object,
                            label: string, modalId: string) {
    btn.disabled = true;
    const result = await postJson<Queued>(BASE + id + path, body);
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    watchFulfillment(id, result.data && result.data.rev, label,
                     result.data && result.data.err_at,
                     result.data && result.data.sync_at);
    await hideModal(document.getElementById(modalId));
}

/** 우리가 먼저 취소한다. */
export async function submitCancel(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    const body = readClaim('wb-cancel', '취소 사유를 고르세요.');
    if (!body || !addPicked('cancel', body)) {
        return;
    }
    await sendAndWatch(btn, id, '/cancel', body, '취소', 'wb-modal-cancel');
}

/** 우리가 반품을 접수한다. '승인까지'를 켰을 때만 환불까지 간다. */
export async function submitReturn(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    const body = readClaim('wb-return', '반품 사유를 고르세요.');
    if (!body) {
        return;
    }
    const approveEl = document.getElementById('wb-return-approve') as HTMLInputElement | null;
    const approve = !!(approveEl && approveEl.checked);
    body.approve = approve;
    if (!addPicked('return', body)) {
        return;
    }
    await sendAndWatch(btn, id, '/return', body,
                       approve ? '반품 접수+승인' : '반품 접수', 'wb-modal-return');
}

/** 손님이 낸 취소를 받아들인다. 환불이 확정되고 되돌릴 수 없다. */
export async function submitCancelApprove(btn: HTMLButtonElement) {
    await submitClaimApprove(btn, 'cancel');
}

/** 손님이 낸 반품을 받아들인다. */
export async function submitReturnApprove(btn: HTMLButtonElement) {
    await submitClaimApprove(btn, 'return');
}

/** 취소와 반품 승인이 함께 쓰는 길. 주소와 부르는 이름, 창만 다르다. */
async function submitClaimApprove(btn: HTMLButtonElement, kind: string) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    const isCancel = kind === 'cancel';
    const path = isCancel ? '/cancel-approve' : '/return-approve';
    const label = isCancel ? '취소 승인' : '반품 승인';
    const modalId = isCancel ? 'wb-modal-cancel-approve' : 'wb-modal-return-approve';
    await sendAndWatch(btn, id, path, {}, label, modalId);
}

/**
 * 정리 카드에서 옛 결제의 취소나 반품을 받아들인다. 되돌릴 수 없다.
 * 옆 창에는 새 결제가 열려 있으므로 옆 창을 잠그지 않고, 결과는 누른 단추에 적는다.
 */
export async function submitPlanClaimApprove(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    const kind = btn.dataset.kind === 'return' ? 'return' : 'cancel';
    const isCancel = kind === 'cancel';
    const path = isCancel ? '/cancel-approve' : '/return-approve';
    const label = isCancel ? '취소 승인' : '반품 승인';
    // 같은 카드에 취소와 반품 단추가 나란히 있을 수 있어 어느 쪽인지까지 가린다.
    const selector = '.wb-plan-approve[data-kind="' + kind + '"]';
    btn.disabled = true;
    const result = await postJson<Queued>(BASE + id + path, {});
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    await hideModal(btn.closest<HTMLElement>('.modal'));
    markOriginActQueued(id, label, selector,
                        label + ' 보냄 — 워커가 처리합니다(끝나면 화면이 스스로 갱신됩니다)');
    watchOriginAct(id, result.data && result.data.rev, label, {
        selector: selector,
        errAt: result.data && result.data.err_at,
        // 환불은 네이버가 확정해야 끝나므로 '끝났다'고 하지 않는다.
        doneText: label + ' 보냄 — 네이버가 확정하면 화면 상태가 바뀝니다'
    });
}
