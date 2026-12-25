/** 취소와 반품을 보내고, 들어온 것을 승인한다. */
import { scopeSelection } from './claim_plan';
import { watchOriginAct } from './origin';
import { safeId } from '../lib/dom';
import { hideModal } from '../lib/modals';
import { BASE, postJson } from '../lib/net';
import { markOriginActQueued, watchFulfillment } from '../pane/watch';

/**
 * 판매자 직접취소 — 사유는 네이버 코드 그대로 보내고 서버가 다시 검사한다.
 */
export async function submitCancel(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    const reasonEl = document.getElementById('wb-cancel-reason') as HTMLInputElement | null;
    const detailEl = document.getElementById('wb-cancel-detail') as HTMLInputElement | null;
    if (!reasonEl || !reasonEl.value) {
        window.alert('취소 사유를 고르세요.');
        return;
    }
    const body = {
        reason: reasonEl.value,
        detail: detailEl ? detailEl.value : ''
    };
    // 부분 선택(NVCLAIM-PARTIAL-01): 체크 목록이 있으면(게이트 ON) 사람이 고른 상품주문만
    // `product_order_ids` 로 싣는다. 비어 있으면 요청 자체를 보내지 않는다 — "선택 없으면
    // 전체" 패턴은 쓰지 않는다(`submitBulk` 주석, 2026-08-14 일괄 완료처리 AS 증발 사고).
    // 목록이 없으면(게이트 OFF) 키를 넣지 않는다 = 서버가 오늘처럼 집 전체를 잡는다.
    const scope = document.getElementById('wb-cancel-scope');
    if (scope) {
        const ids = scopeSelection('cancel');
        if (!ids.length) {
            window.alert('대상 상품주문을 고르세요.');
            return;
        }
        body.product_order_ids = ids;
    }
    btn.disabled = true;
    const result = await postJson(BASE + id + '/cancel', body);
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    watchFulfillment(id, result.data && result.data.rev, '취소',
                     result.data && result.data.err_at,
                     result.data && result.data.sync_at);
    await hideModal(document.getElementById('wb-modal-cancel'));
}

/**
 * 판매자 반품 접수 — 취소의 거울이다. 사유 목록이 다르고(RETURN_REASONS), 회수 방법은
 * 화면이 고르지 않는다(서버 상수 한 값). 서버가 사유를 다시 검사한다.
 */
export async function submitReturn(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    const reasonEl = document.getElementById('wb-return-reason') as HTMLInputElement | null;
    const detailEl = document.getElementById('wb-return-detail') as HTMLInputElement | null;
    if (!reasonEl || !reasonEl.value) {
        window.alert('반품 사유를 고르세요.');
        return;
    }
    // 승인까지 한 번에 (T8-S2). 체크박스가 없으면 **끈 것으로 본다** — 환불이 나가는
    // 갈래라 "모르면 안 켠다"가 안전한 기본값이다.
    const approveEl = document.getElementById('wb-return-approve') as HTMLInputElement | null;
    const approve = !!(approveEl && approveEl.checked);
    const body = {
        reason: reasonEl.value,
        detail: detailEl ? detailEl.value : '',
        approve: approve
    };
    // 부분 선택(NVCLAIM-PARTIAL-01) — 취소와 같은 규율. 체크 목록이 있으면 고른 것만 싣고,
    // 비면 보내지 않는다("선택 없으면 전체" 금지, 2026-08-14 사고). 목록이 없으면 키 부재.
    const scope = document.getElementById('wb-return-scope');
    if (scope) {
        const ids = scopeSelection('return');
        if (!ids.length) {
            window.alert('대상 상품주문을 고르세요.');
            return;
        }
        body.product_order_ids = ids;
    }
    btn.disabled = true;
    const result = await postJson(BASE + id + '/return', body);
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    watchFulfillment(id, result.data && result.data.rev,
                     approve ? '반품 접수+승인' : '반품 접수',
                     result.data && result.data.err_at,
                     result.data && result.data.sync_at);
    await hideModal(document.getElementById('wb-modal-return'));
}

/**
 * 구매자가 낸 취소 요청을 **승인**한다 (T9-G1).
 *
 * 거부와 같은 모양이되 보낼 본문이 없다 — 네이버 규격이 path 파라미터만 받는다.
 * 그래서 입력 검증도 없고, 확인은 모달의 목록 재진술과 경고가 맡는다.
 *
 * **되돌릴 수 없다.** 승인 시점에 환불이 확정되고, 취소를 거절하는 API 는 없다.
 *
 * @param {HTMLElement} btn 확인 버튼(`data-link-id`).
 */
export async function submitCancelApprove(btn: HTMLButtonElement) {
    await submitClaimApprove(btn, 'cancel');
}

/**
 * 고객이 낸 반품 요청을 **승인**한다 — 접수와 분리된 독립 경로 (T9-G2).
 *
 * @param {HTMLElement} btn 확인 버튼(`data-link-id`).
 */
export async function submitReturnApprove(btn: HTMLButtonElement) {
    await submitClaimApprove(btn, 'return');
}

/**
 * 승인 2종의 공통 몸통 — 라우트·라벨·모달 id 만 다르다 (T9).
 *
 * 한 벌로 두는 이유는 서버 라우트와 같다: 갈래를 복사하면 `watchFulfillment` 로
 * 결과를 지켜보는 자리나 실패 시 버튼을 되살리는 자리가 한쪽에서만 조용히 낡는다.
 *
 * @param {HTMLElement} btn 확인 버튼(`data-link-id`).
 * @param {string} kind `'cancel'` 또는 `'return'`.
 */
async function submitClaimApprove(btn: HTMLButtonElement, kind: string) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    const isCancel = kind === 'cancel';
    const path = isCancel ? '/cancel-approve' : '/return-approve';
    const label = isCancel ? '취소 승인' : '반품 승인';
    const modalId = isCancel ? 'wb-modal-cancel-approve' : 'wb-modal-return-approve';
    btn.disabled = true;
    const result = await postJson(BASE + id + path, {});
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

/**
 * 정리 계획 카드에서 **옛 결제**의 취소·반품을 승인한다 (2026-09-07).
 *
 * 지금 집 승인(:func:`submitClaimApprove`)과 몸통을 합치지 않는다 — 그쪽은
 * `watchFulfillment` 로 **pane 을 잠그고**(`lockPaneActions`·`setPaneAck`·`softRefresh`)
 * 결과를 pane 에 쓴다. 여기서 그걸 부르면 지금 열려 있는 **새 결제**의 화면이 잠기고
 * 남의 자리에 결과가 찍힌다(:func:`watchOriginAct` 가 같은 이유를 이미 적어 뒀다).
 * 그래서 결과는 **버튼 자신**이 말한다.
 *
 * 보낼 본문이 없다 — 네이버 규격이 path 파라미터만 받는다. 대상은 서버가 그 집에서
 * 다시 고른다(`_links_of_group`) — 화면은 서버가 준 `data-link-id` 를 옮기기만 하고
 * 목록을 다시 세거나 고르지 않는다.
 *
 * **되돌릴 수 없다.** 승인 시점에 환불이 확정된다. 다만 **즉시** 확정되는 것은
 * 아니다(워커가 네이버로 보낸다) — 그래서 `정리 실행` 의 잠금은 여기서 풀지 않는다.
 * 확정된 뒤 서버가 새로 렌더할 때 열린다.
 *
 * @param {HTMLElement} btn 확인 버튼(`data-link-id`·`data-kind`).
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
    // 결과를 말하는 자리는 **모달이 아니라** 카드의 그 버튼이다. 모달은 닫히고,
    // 같은 집에 취소·반품 버튼이 나란히 설 수 있어 `data-kind` 까지 물어야 한다.
    const selector = '.wb-plan-approve[data-kind="' + kind + '"]';
    btn.disabled = true;
    const result = await postJson(BASE + id + path, {});
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    await hideModal(btn.closest<HTMLElement>('.modal'));
    markOriginActQueued(id, label, selector,
                        label + ' 보냄 — 워커가 처리합니다(끝나면 화면이 스스로 갱신됩니다)');
    // 완료 문장은 **사실 그대로**다(CEO FIX 2026-09-07). 여기서 폴링이 보는 것은
    // 승인 표식(`cancel.approved_at`)이 뒤집힌 순간이고, `정리 실행` 을 여는 것은 그
    // 뒤에 따라오는 **스냅샷 재조회**다(`_enqueue_refresh_after` → 집계가 `all_done`
    // → `run_gate`). 그 사이에 "열립니다"라고 단정하면 새로고침한 사람이 여전히
    // 잠긴 버튼을 보고 화면이 거짓말했다고 읽는다.
    watchOriginAct(id, result.data && result.data.rev, label, {
        selector: selector,
        errAt: result.data && result.data.err_at,
        // 2026-09-09 담당자 지적: 계획 카드는 `정리한 뒤 옛 주문을 반품하세요` 라고
        // 말하는데 이 문장은 `정리 실행이 열립니다` 라고 말했다 — 카드 지시대로 정리를
        // 먼저 한 사람에게는 뜻이 없는 말이다(이미 열렸고 이미 눌렀다). 그래서 순서를
        // 전제하지 않는 사실만 말한다: 네이버가 확정하면 상태가 바뀐다.
        doneText: label + ' 보냄 — 네이버가 확정하면 화면 상태가 바뀝니다'
    });
}
