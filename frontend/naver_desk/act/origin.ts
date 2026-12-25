/** 다시 결제한 옛 주문의 원본을 열어 취소하거나 반품한다. */
import { safeId } from '../lib/dom';
import { hideModal, modalInstance } from '../lib/modals';
import { BASE, postJson } from '../lib/net';
import { softRefresh } from '../pane/refresh';
import { POLL_INTERVAL_MS, POLL_TIMEOUT_MS, markOriginActQueued, readFulfillmentState } from '../pane/watch';

/**
 * 옛 주문을 **다시 읽고** 그 집 화면으로 간다 (NVREPAY-01).
 *
 * 새 결제를 받은 뒤로 그 옛 주문을 한 번도 안 읽은 경우에만 이 버튼이 나온다. 그
 * 구간이 "고객이 스스로 취소했는데 우리가 또 취소를 거는" 위험이 사는 자리라, 사람이
 * 불가역 버튼 앞에 서기 전에 최신 값을 한 번 가져온다. `다시 읽기` 는 읽기 전용이라
 * 되돌릴 것이 없다.
 *
 * 큐가 막혀 있어도 **이동은 막지 않는다** — 옛 주문 화면 자체는 봐야 하고, 그 화면이
 * 마지막으로 읽은 시각을 그대로 말해 준다. 대신 왜 못 읽었는지는 알린다.
 *
 * @param {HTMLElement} btn 링크 id 와 이동 주소를 물고 있는 버튼.
 * @returns {Promise<void>}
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
 * 재결제 옛 주문 — 띠에서 바로 쏘기 전 단계 (2026-09-01 사용자 결정).
 *
 * **낡은 줄은 모달을 열지 않는다.** `stale` 은 "새 결제를 받은 뒤로 이 옛 주문을 한
 * 번도 안 읽었다"는 뜻이라, 그 사이 고객이 스스로 취소했을 수 있다. 낡은 값 위에서
 * 되돌릴 수 없는 호출을 쏘는 것이 이 띠가 원래 막던 사고다 — 대신 다시 읽기를 큐에
 * 넣고 무엇을 기다리는지 말한다(즉시 반영이 아니라 워커가 읽는다).
 *
 * 모달 문장은 **눌린 줄에서 그대로 옮겨 적는다**. 재진술이지 대상 지정이 아니다 —
 * 처리할 집은 서버가 `link_id` 로 다시 계산한다.
 *
 * @param {HTMLElement} btn 눌린 줄의 실행 버튼.
 * @returns {Promise<void>}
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
    let who = (btn.dataset.orderNo || '')
        + ' · 상품주문 ' + (btn.dataset.count || '0') + '건'
        + ' · ' + (btn.dataset.amount || '0') + '원';
    if (btn.dataset.customer) {
        who += ' (' + btn.dataset.customer + ')';
    }
    const whoBox = document.getElementById(isReturn
        ? 'wb-origin-return-who' : 'wb-origin-cancel-who');
    if (whoBox) {
        whoBox.textContent = who;
    }
    // 분할 발송 집은 **나간 건만** 나간다(서버 `is_return_pending`). 위 줄의 '상품주문
    // N건' 만 두면 그 수가 그대로 약속으로 읽히는데, 서버는 그보다 적게 보낸다 —
    // 되돌릴 수 없는 경로의 과대 진술이다. 전부 나간 집에서는 이 줄을 숨긴다.
    if (isReturn) {
        const scope = document.getElementById('wb-origin-return-scope');
        if (scope) {
            const total = parseInt(btn.dataset.count, 10) || 0;
            const sendable = parseInt(btn.dataset.returnCount, 10) || 0;
            scope.hidden = !(total && sendable < total);
            scope.textContent = scope.hidden ? '' : ('이 집은 상품주문 ' + total
                + '건인데 발송된 ' + sendable + '건만 나갑니다 — 아직 안 나간 물건은 '
                + '반품이 아니라 취소입니다.');
        }
    }
    const confirmBtn = document.getElementById(isReturn
        ? 'wb-origin-return-confirm' : 'wb-origin-cancel-confirm');
    if (confirmBtn) {
        confirmBtn.dataset.linkId = String(id);
        confirmBtn.disabled = false;
    }
    // **입력을 비운다.** 모달 하나를 여러 줄이 돌려 쓰므로, 안 비우면 앞 줄에서 고른
    // 사유가 다음 줄에 그대로 실린다 — 되돌릴 수 없는 호출에 남의 사유가 붙는다.
    resetOriginActForm(isReturn);
    const modal = document.getElementById(isReturn
        ? 'wb-modal-origin-return' : 'wb-modal-origin-cancel');
    const instance = modalInstance(modal, true);
    if (instance) {
        instance.show();
    }
}

/**
 * 띠 모달의 입력을 처음 상태로 되돌린다.
 *
 * 모달은 문서에 하나뿐인데 띠 줄은 여럿이다 — 비우지 않으면 앞 줄에서 고른 사유·상세·
 * 승인 체크가 다음 줄로 따라간다. 승인 체크가 따라가는 것이 특히 나쁘다(환불이 확정되고
 * 무를 API 가 없다). 그래서 **열 때마다** 비운다.
 *
 * @param {boolean} isReturn 반품 모달이면 참.
 */
function resetOriginActForm(isReturn: boolean) {
    const reason = document.getElementById(isReturn
        ? 'wb-origin-return-reason' : 'wb-origin-cancel-reason');
    if (reason) {
        reason.value = '';
    }
    const detail = document.getElementById(isReturn
        ? 'wb-origin-return-detail' : 'wb-origin-cancel-detail');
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

/**
 * 띠에서 옛 주문 **취소**를 큐에 넣는다.
 *
 * pane 의 `submitCancel` 과 같은 라우트·같은 payload 다. 다른 것은 결과를 말하는
 * 자리뿐이다 — 띠에는 pane 이 없어 `watchFulfillment` 를 걸 자리가 없다. 그래서
 * 무엇을 기다리는지 버튼이 직접 말하고, 확인은 새로고침으로 한다
 * (`전부 다시 읽기` 와 같은 규율).
 *
 * @param {HTMLElement} btn 모달의 확인 버튼.
 * @returns {Promise<void>}
 */
export async function submitOriginCancel(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    const reasonEl = document.getElementById('wb-origin-cancel-reason') as HTMLInputElement | null;
    if (!reasonEl || !reasonEl.value) {
        window.alert('취소 사유를 고르세요.');
        return;
    }
    const detailEl = document.getElementById('wb-origin-cancel-detail') as HTMLInputElement | null;
    btn.disabled = true;
    const result = await postJson(BASE + id + '/cancel', {
        reason: reasonEl.value,
        detail: detailEl ? detailEl.value : ''
    });
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    await hideModal(document.getElementById('wb-modal-origin-cancel'));
    markOriginActQueued(id, '취소');
    watchOriginAct(id, result.data && result.data.rev, '취소',
                   { errAt: result.data && result.data.err_at });
}

/**
 * 띠에서 옛 주문 **반품 접수**를 큐에 넣는다. 승인 체크는 pane 과 같은 뜻이다 —
 * 켜면 환불이 확정되고 되돌리는 엔드포인트가 없다. 화면 값을 믿지 않는 것은 라우트
 * 몫이고(문자열 "false" 정규화), 여기서는 불리언으로만 보낸다.
 *
 * @param {HTMLElement} btn 모달의 확인 버튼.
 * @returns {Promise<void>}
 */
export async function submitOriginReturn(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    const reasonEl = document.getElementById('wb-origin-return-reason') as HTMLInputElement | null;
    if (!reasonEl || !reasonEl.value) {
        window.alert('반품 사유를 고르세요.');
        return;
    }
    const detailEl = document.getElementById('wb-origin-return-detail') as HTMLInputElement | null;
    const approveEl = document.getElementById('wb-origin-return-approve') as HTMLInputElement | null;
    const approve = !!(approveEl && approveEl.checked);
    btn.disabled = true;
    const result = await postJson(BASE + id + '/return', {
        reason: reasonEl.value,
        detail: detailEl ? detailEl.value : '',
        approve: approve
    });
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    await hideModal(document.getElementById('wb-modal-origin-return'));
    const label = approve ? '반품 접수+승인' : '반품 접수';
    markOriginActQueued(id, label);
    watchOriginAct(id, result.data && result.data.rev, label,
                   { errAt: result.data && result.data.err_at });
}

/**
 * 띠에서 쏜 불가역의 **결과**를 그 줄이 말하게 한다 (2026-09-01).
 *
 * pane 의 :func:`watchFulfillment` 를 재사용하지 않는다 — 그것은 pane 에 묶여 있어
 * (`lockPaneActions`·`setPaneAck`·`softRefresh`) 띠에서 부르면 **지금 열려 있는 다른
 * 집**의 화면을 잠그고 남의 자리에 결과를 쓴다.
 *
 * 이게 없으면 워커가 거절해도 줄은 "보냄"으로 남는다 — 안 나간 것을 나갔다고 말하는
 * 자리다. 지문(`rev`)이 바뀌면 실패 여부를 그 자리에서 말하고, 오래 걸리면 무한히
 * 돌지 않고 접으면서 **새로고침으로 확인하라**고 말한다(거짓 완료를 만들지 않는다).
 *
 * 2026-09-07: 정리 계획 카드의 **옛 결제 승인** 버튼도 같은 방식으로 말해야 해서
 * 선택자와 완료 문장을 받도록 넓혔다. 복사본을 하나 더 두면 지문 비교나 시한 처리가
 * 한쪽에서만 조용히 낡는다.
 *
 * **누르기 직전의 실패 시각(`errAt`)을 반드시 넘긴다** (CEO FIX 2026-09-07).
 * `_clear_settled_failures` 는 **같은 축의** 실패만 지운다(`fulfillment.py`) — 그래서
 * 발송처리 같은 **다른 축**의 옛 실패가 `last_error` 에 남아 있으면, 이번 승인이
 * **성공했는데도** 이 줄이 "취소 승인 실패"라고 말한다. pane 쪽
 * :func:`watchFulfillment` 가 2026-09-04 에 같은 결함으로 고쳐진 자리이고, 여기만
 * 남아 있었다. 값을 안 넘기면 옛 동작(실패 시각을 안 보는 판정)으로 돌아가므로
 * 호출부 셋 모두가 라우트의 `err_at` 을 그대로 옮긴다.
 *
 * @param {number} linkId 처리한 링크 id.
 * @param {string} baseRev enqueue 직전 지문(라우트가 준 값).
 * @param {string} label 사람이 읽는 동작 이름.
 * @param {Object} [opts] 선택 — `selector`(글자를 바꿀 버튼의 선택자 앞부분,
 *     기본 `.wb-origin-act`) · `doneText`(완료 문장) ·
 *     `errAt`(enqueue 직전 실패 시각, 라우트의 `err_at`).
 */
export function watchOriginAct(linkId: string, baseRev, label: string, opts: boolean) {
    const id = safeId(linkId);
    if (!id) {
        return;
    }
    const options = opts || {};
    const selector = (options.selector || '.wb-origin-act')
                   + '[data-link-id="' + id + '"]';
    // 성공이면 바로 softRefresh 가 돈다 — 눈으로 보이는 사실.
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
            // 이번 동작의 실패만 실패라고 말한다 — 축 밖의 옛 실패는 그대로 남아 있다.
            const freshError = state.last_error
                && state.last_error_at !== baseErrAt;
            btn.textContent = freshError
                ? label + ' 실패 — ' + state.last_error
                : doneText;
            btn.classList.toggle('wb-origin-act--err', !!freshError);
            // 성공이면 **화면이 스스로 최신 상태를 받아온다**(2026-09-07 사용자 요구).
            // 예전에는 여기서 멈추고 사람에게 "새로고침해서 확인하세요"라고 했다.
            // 그런데 담당자가 보고 싶은 것은 버튼 글자가 아니라 **취소·반품이 지금
            // 어디까지 갔는가**다 — 그 사실은 카드·띠·집계가 들고 있다.
            // 워커가 조작 뒤 다시 읽기까지 끝낸 시점이라(rev 가 움직였다) 지금 다시
            // 그리면 옛 값이 아니라 새 값이 온다. 실패했을 때는 다시 그리지 않는다 —
            // 실패 문장이 화면에 남아 있어야 사람이 무엇이 안 됐는지 읽는다.
            if (!freshError) {
                softRefresh();
            }
            return;
        }
        if (Date.now() >= deadline) {
            // 버튼 글자는 라벨로만 둔다 — 훈수는 pane 문장이 든다.
            btn.textContent = label + ' 결과가 아직 안 왔습니다';
            return;
        }
        window.setTimeout(tick, POLL_INTERVAL_MS);
    }
}
