/** 다시 결제한 옛 주문의 원본을 열어 취소하거나 반품한다. */
import { safeId } from '../lib/dom';
import { hideModal, modalInstance } from '../lib/modals';
import { BASE, postJson } from '../lib/net';
import { softRefresh } from '../pane/refresh';
import { POLL_INTERVAL_MS, POLL_TIMEOUT_MS, markOriginActQueued, readFulfillmentState, type Queued } from '../pane/watch';

/**
 * 옛 주문을 다시 읽게 하고 그 화면으로 간다. 손님이 그사이 스스로 취소했을 수 있어서다.
 * 다시 읽지 못해도 화면은 연다. 대신 못 읽었다고 알린다.
 */
export async function openOrigin(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    const url = btn.dataset.paneUrl;
    if (!id || !url) {
        return;
    }
    btn.disabled = true;
    const result = await postJson(BASE + id + '/refresh', {});
    if (!result.ok) {
        window.alert('다시 읽기를 넣지 못했습니다: ' + result.error
                     + '\n옛 주문 화면은 그대로 엽니다 — 화면이 말하는 조회 시각을 보세요.');
    }
    window.location.href = url;
}

/**
 * 띠에서 옛 주문을 취소하거나 반품하는 창을 연다.
 * 새 결제 뒤로 다시 읽지 않은 주문이면 창 대신 다시 읽기부터 한다. 되돌릴 수 없는 일이라 옛 값으로 보내지 않는다.
 */
export async function openOriginAct(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    const isReturn = btn.dataset.kind === 'return';
    if (btn.dataset.stale === '1') {
        btn.disabled = true;
        const refreshed = await postJson(BASE + id + '/refresh', {});
        btn.textContent = refreshed.ok
            ? '다시 읽는 중 — 끝나면 새로고침하고 누르세요'
            : '다시 읽기 실패 — ' + refreshed.error;
        return;
    }
    const whoBox = document.getElementById(isReturn
        ? 'wb-origin-return-who' : 'wb-origin-cancel-who');
    if (whoBox) {
        whoBox.textContent = originWho(btn);
    }
    if (isReturn) {
        showSendable(btn);
    }
    const confirmBtn = document.getElementById(isReturn
        ? 'wb-origin-return-confirm' : 'wb-origin-cancel-confirm') as HTMLButtonElement | null;
    if (confirmBtn) {
        confirmBtn.dataset.linkId = String(id);
        confirmBtn.disabled = false;
    }
    resetOriginActForm(isReturn);
    const modal = document.getElementById(isReturn
        ? 'wb-modal-origin-return' : 'wb-modal-origin-cancel');
    const instance = modalInstance(modal, true);
    if (instance) {
        instance.show();
    }
}

/** 창에 다시 보여 줄 옛 주문 한 줄. */
function originWho(btn: HTMLButtonElement) {
    let who = (btn.dataset.orderNo || '')
        + ' · 상품주문 ' + (btn.dataset.count || '0') + '건'
        + ' · ' + (btn.dataset.amount || '0') + '원';
    if (btn.dataset.customer) {
        who += ' (' + btn.dataset.customer + ')';
    }
    return who;
}

/** 나눠 보낸 주문이면 이미 나간 것만 반품된다고 알린다. 모두 나갔으면 숨긴다. */
function showSendable(btn: HTMLButtonElement) {
    const scope = document.getElementById('wb-origin-return-scope');
    if (scope) {
        const total = parseInt(btn.dataset.count || '', 10) || 0;
        const sendable = parseInt(btn.dataset.returnCount || '', 10) || 0;
        scope.hidden = !(total && sendable < total);
        scope.textContent = scope.hidden ? '' : ('이 집은 상품주문 ' + total
            + '건인데 발송된 ' + sendable + '건만 나갑니다 — 아직 안 나간 물건은 '
            + '반품이 아니라 취소입니다.');
    }
}

/** 창 하나를 여러 줄이 함께 쓰므로 열 때마다 비운다. 앞 줄에서 고른 까닭이나 승인이 따라오면 안 된다. */
function resetOriginActForm(isReturn: boolean) {
    const reason = document.getElementById(isReturn
        ? 'wb-origin-return-reason' : 'wb-origin-cancel-reason') as HTMLInputElement | null;
    if (reason) {
        reason.value = '';
    }
    const detail = document.getElementById(isReturn
        ? 'wb-origin-return-detail' : 'wb-origin-cancel-detail') as HTMLInputElement | null;
    if (detail) {
        detail.value = '';
    }
    if (!isReturn) {
        return;
    }
    const approve = document.getElementById('wb-origin-return-approve') as HTMLInputElement | null;
    if (approve) {
        approve.checked = false;
    }
    const warn = document.getElementById('wb-origin-return-approve-warn');
    if (warn) {
        warn.hidden = true;
    }
}

/** 창에서 고른 까닭과 자세한 말을 읽는다. 까닭을 안 골랐으면 알리고 null. */
function readOriginReason(prefix: string, emptyText: string) {
    const reasonEl = document.getElementById(prefix + '-reason') as HTMLInputElement | null;
    if (!reasonEl || !reasonEl.value) {
        window.alert(emptyText);
        return null;
    }
    const detailEl = document.getElementById(prefix + '-detail') as HTMLInputElement | null;
    return { reason: reasonEl.value, detail: detailEl ? detailEl.value : '' };
}

/** 옛 주문에 보내고, 결과는 띠의 그 줄이 말하게 한다. */
async function sendOrigin(btn: HTMLButtonElement, id: string, path: string, body: object,
                          label: string, modalId: string) {
    btn.disabled = true;
    const result = await postJson<Queued>(BASE + id + path, body);
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    await hideModal(document.getElementById(modalId));
    markOriginActQueued(id, label);
    watchOriginAct(id, result.data && result.data.rev, label,
                   { errAt: result.data && result.data.err_at });
}

/** 띠에서 옛 주문을 취소한다. */
export async function submitOriginCancel(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    const body = readOriginReason('wb-origin-cancel', '취소 사유를 고르세요.');
    if (!body) {
        return;
    }
    await sendOrigin(btn, id, '/cancel', body, '취소', 'wb-modal-origin-cancel');
}

/** 띠에서 옛 주문의 반품을 접수한다. '승인까지'를 켜면 환불이 확정되고 되돌릴 수 없다. */
export async function submitOriginReturn(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    const body = readOriginReason('wb-origin-return', '반품 사유를 고르세요.');
    if (!body) {
        return;
    }
    const approveEl = document.getElementById('wb-origin-return-approve') as HTMLInputElement | null;
    const approve = !!(approveEl && approveEl.checked);
    await sendOrigin(btn, id, '/return', { ...body, approve: approve },
                     approve ? '반품 접수+승인' : '반품 접수', 'wb-modal-origin-return');
}

/** 결과를 어느 단추에 뭐라고 적을지. `errAt` 은 보내기 전에 이미 있던 실패의 시각이다. */
interface OriginActOptions {
    selector?: string;
    doneText?: string;
    errAt?: string | null;
}

/**
 * 보낸 결과를 기다려 띠의 그 줄에 적는다. 잘됐으면 화면을 새로 받는다.
 * 옆 창에는 다른 주문이 열려 있을 수 있어 옆 창은 건드리지 않는다.
 */
export function watchOriginAct(linkId: string, baseRev: string | null | undefined, label: string,
                               opts?: OriginActOptions) {
    const id = safeId(linkId);
    if (!id) {
        return;
    }
    const options = opts || {};
    const selector = (options.selector || '.wb-origin-act')
                   + '[data-link-id="' + id + '"]';
    const doneText = options.doneText || (label + ' 완료');
    const baseErrAt = options.errAt || '';
    const deadline = Date.now() + POLL_TIMEOUT_MS;
    window.setTimeout(tick, POLL_INTERVAL_MS);

    async function tick() {
        const btn = document.querySelector<HTMLElement>(selector);
        if (!btn) {
            return;
        }
        const state = await readFulfillmentState(id);
        if (state && state.rev && state.rev !== baseRev) {
            // 보내기 전부터 있던 실패는 이번 결과가 아니다.
            const freshError = state.last_error
                && state.last_error_at !== baseErrAt;
            btn.textContent = freshError
                ? label + ' 실패 — ' + state.last_error
                : doneText;
            btn.classList.toggle('wb-origin-act--err', !!freshError);
            // 실패했으면 까닭을 읽을 수 있게 화면을 그대로 둔다.
            if (!freshError) {
                softRefresh();
            }
            return;
        }
        if (Date.now() >= deadline) {
            btn.textContent = label + ' 결과가 아직 안 왔습니다';
            return;
        }
        window.setTimeout(tick, POLL_INTERVAL_MS);
    }
}
