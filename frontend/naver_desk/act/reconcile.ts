/** 있던 주문에 붙일지 정하는 카드. */
import { showPlanResult } from './plan_result';
import { safeId } from '../lib/dom';
import { BASE, postJson } from '../lib/net';

/** 관계를 골라 그 후보의 정리 계획 카드를 연다. */
export function openReconcilePlan(btn: HTMLButtonElement) {
    const orderId = safeId(btn.dataset.orderId);
    const relation = btn.dataset.relation === 'ADDON' ? 'ADDON' : 'REPAY';
    const card = orderId
        ? document.querySelector<HTMLElement>('.wb-plan[data-plan-for="' + orderId + '"]')
        : null;
    if (!card) {
        return;
    }
    // 카드는 후보마다 하나다 — 둘이 동시에 열려 있으면 어느 계획을 실행하는지 흐려진다.
    closeAllPlans();
    card.dataset.relation = relation;
    applyPlanRelation(card);
    applyPlanFork(card);
    card.hidden = false;
    card.scrollIntoView({ block: 'nearest' });
}

/** 관계(재결제/추가결제)에 해당하는 조각만 남긴다 — 예약금 안내가 관계마다 다르다. */
function applyPlanRelation(card: HTMLElement) {
    if (!card) {
        return;
    }
    const relation = card.dataset.relation === 'ADDON' ? 'ADDON' : 'REPAY';
    Array.prototype.forEach.call(card.querySelectorAll<HTMLElement>('[data-plan-rel]'), function (el) {
        el.hidden = el.getAttribute('data-plan-rel') !== relation;
    });
}

/** 지금 고른 갈래를 돌려준다(기본은 승계). */
function planFork(card: HTMLElement) {
    const picked = card ? card.querySelector<HTMLInputElement>('input.wb-fork__pick:checked') : null;
    return picked && picked.value === 'DISCARD' ? 'DISCARD' : 'SUCCEED';
}

/** 갈래에 매인 안내만 남긴다(취소 처리는 붙이지 않는다는 사실을 1번 칸이 말한다). */
export function applyPlanFork(card: HTMLElement) {
    if (!card) {
        return;
    }
    const fork = planFork(card);
    Array.prototype.forEach.call(card.querySelectorAll<HTMLElement>('[data-plan-when]'), function (el) {
        el.hidden = el.getAttribute('data-plan-when') !== fork;
    });
}

function closeAllPlans() {
    Array.prototype.forEach.call(document.querySelectorAll<HTMLElement>('.wb-plan'), closePlan);
}

/**
 * 계획 카드를 접는다. **실행이 끝난 카드는 접지 않고 새로고침한다** —
 * 붙이기·취소 처리 결과가 목록·상세에 반영돼야 화면이 거짓말을 안 한다.
 */
export function closePlan(card: HTMLElement) {
    if (!card) {
        return;
    }
    if (card.dataset.done === '1') {
        window.location.reload();
        return;
    }
    card.hidden = true;
}

/** 정리 실행 — 붙이기와 ERP 처리가 서버에서 한 트랜잭션으로 커밋된다. */
export async function submitReconcile(btn: HTMLButtonElement) {
    const card = btn.closest<HTMLElement>('.wb-plan');
    const linkId = safeId(btn.dataset.linkId);
    const orderId = safeId(btn.dataset.orderId);
    if (!card || !linkId || !orderId) {
        return;
    }
    const relation = card.dataset.relation === 'ADDON' ? 'ADDON' : 'REPAY';
    const fork = planFork(card);
    const label = relation === 'ADDON' ? '추가결제' : '재결제';
    // 접수 이후 단계를 접을 때만 나오는 칸이다(서버도 같은 조건으로 요구한다).
    const reasonInput = card.querySelector<HTMLInputElement>('.wb-plan-reason');
    const reason = reasonInput ? String(reasonInput.value || '').trim() : '';
    if (fork === 'DISCARD' && reasonInput && !reason) {
        window.alert('왜 접는지 한 줄 적어 주세요 — 접수 이후 단계라 실측·도면 기록이 '
            + '함께 화면에서 사라집니다.');
        reasonInput.focus();
        return;
    }
    // 관계를 잘못 고르면 예약금 안내가 '바꾸기'/'더하기' 로 갈려 고객 청구액이
    // 틀어진다 — 저장 직전에 **어느 관계인지**를 가장 먼저 다시 말한다(2026-09-04).
    const head = fork === 'DISCARD'
        ? '주문 #' + orderId + ' 을 휴지통으로 보냅니다(복구할 수 있습니다).'
            + '\n새 주문은 붙이지 않습니다 — 처리 목록에 그대로 남습니다.'
        : '이 건을 [' + label + '] 로 정리합니다.'
            + '\n새 결제를 주문 #' + orderId + ' 에 붙이고, 주문은 그대로 둡니다.'
            + '\n예약금은 안내만 합니다 — 정리한 뒤 주문 화면에서 직접 적어야 합니다.';
    if (!window.confirm(head + '\n\n두 동작은 한 번에 저장됩니다 — 하나만 되는 일은 없습니다.')) {
        return;
    }
    btn.disabled = true;
    const result = await postJson(BASE + linkId + '/reconcile', {
        order_id: Number(orderId),
        relation: relation,
        fork: fork,
        reason: reason
    });
    if (!result.ok) {
        // 한 트랜잭션이라 실패는 곧 '아무것도 안 바뀜' 이다 — 그 사실까지 말한다.
        window.alert(result.error + '\n\n붙이기도 ERP 처리도 되지 않았습니다.');
        btn.disabled = false;
        return;
    }
    showPlanResult(card, result.data || {});
}
