/** 있던 주문에 붙일지 정하는 카드. */
import { showPlanResult, type PlanDone } from './plan_result';
import { safeId } from '../lib/dom';
import { BASE, postJson } from '../lib/net';

/** 재결제인지 추가결제인지 고르면 그 주문의 정리 카드를 연다. */
export function openReconcilePlan(btn: HTMLButtonElement) {
    const orderId = safeId(btn.dataset.orderId);
    const relation = btn.dataset.relation === 'ADDON' ? 'ADDON' : 'REPAY';
    const card = orderId
        ? document.querySelector<HTMLElement>('.wb-plan[data-plan-for="' + orderId + '"]')
        : null;
    if (!card) {
        return;
    }
    // 둘이 함께 열려 있으면 어느 것을 실행하는지 헷갈린다.
    closeAllPlans();
    card.dataset.relation = relation;
    applyPlanRelation(card);
    applyPlanFork(card);
    card.hidden = false;
    card.scrollIntoView({ block: 'nearest' });
}

/** 고른 관계에 맞는 안내만 남긴다. 예약금 안내가 서로 다르다. */
function applyPlanRelation(card: HTMLElement) {
    if (!card) {
        return;
    }
    const relation = card.dataset.relation === 'ADDON' ? 'ADDON' : 'REPAY';
    card.querySelectorAll<HTMLElement>('[data-plan-rel]').forEach(function (el) {
        el.hidden = el.getAttribute('data-plan-rel') !== relation;
    });
}

/** 옛 주문을 그대로 쓸지 휴지통으로 보낼지. 따로 고르지 않았으면 그대로 쓴다. */
function planFork(card: HTMLElement) {
    const picked = card ? card.querySelector<HTMLInputElement>('input.wb-fork__pick:checked') : null;
    return picked && picked.value === 'DISCARD' ? 'DISCARD' : 'SUCCEED';
}

/** 고른 쪽에 맞는 안내만 남긴다. */
export function applyPlanFork(card: HTMLElement | null) {
    if (!card) {
        return;
    }
    const fork = planFork(card);
    card.querySelectorAll<HTMLElement>('[data-plan-when]').forEach(function (el) {
        el.hidden = el.getAttribute('data-plan-when') !== fork;
    });
}

function closeAllPlans() {
    document.querySelectorAll<HTMLElement>('.wb-plan').forEach(function (card) { closePlan(card); });
}

/** 카드를 접는다. 정리를 마친 카드면 목록이 옛 모습으로 남지 않게 화면을 새로 받는다. */
export function closePlan(card: HTMLElement | null) {
    if (!card) {
        return;
    }
    if (card.dataset.done === '1') {
        window.location.reload();
        return;
    }
    card.hidden = true;
}

/** 저장하기 전에 묻는 말. 관계를 잘못 고르면 받을 돈이 틀어지므로 그것부터 다시 보여 준다. */
function reconcileQuestion(orderId: string, fork: string, label: string) {
    const head = fork === 'DISCARD'
        ? '주문 #' + orderId + ' 을 휴지통으로 보냅니다(복구할 수 있습니다).'
            + '\n새 주문은 붙이지 않습니다 — 처리 목록에 그대로 남습니다.'
        : '이 건을 [' + label + '] 로 정리합니다.'
            + '\n새 결제를 주문 #' + orderId + ' 에 붙이고, 주문은 그대로 둡니다.'
            + '\n예약금은 안내만 합니다 — 정리한 뒤 주문 화면에서 직접 적어야 합니다.';
    return head + '\n\n두 동작은 한 번에 저장됩니다 — 하나만 되는 일은 없습니다.';
}

/** 정리를 실행한다. 붙이기와 주문 처리가 함께 저장된다. */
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
    // 접수를 지난 주문을 휴지통으로 보낼 때만 나오는 칸이다.
    const reasonInput = card.querySelector<HTMLInputElement>('.wb-plan-reason');
    const reason = reasonInput ? String(reasonInput.value || '').trim() : '';
    if (fork === 'DISCARD' && reasonInput && !reason) {
        window.alert('왜 접는지 한 줄 적어 주세요 — 접수 이후 단계라 실측·도면 기록이 '
            + '함께 화면에서 사라집니다.');
        reasonInput.focus();
        return;
    }
    if (!window.confirm(reconcileQuestion(orderId, fork, label))) {
        return;
    }
    btn.disabled = true;
    const result = await postJson<PlanDone>(BASE + linkId + '/reconcile', {
        order_id: Number(orderId),
        relation: relation,
        fork: fork,
        reason: reason
    });
    if (!result.ok) {
        // 붙이기와 주문 처리는 함께 저장되므로, 실패했으면 아무것도 바뀌지 않았다.
        window.alert(result.error + '\n\n붙이기도 ERP 처리도 되지 않았습니다.');
        btn.disabled = false;
        return;
    }
    showPlanResult(card, result.data || {});
}
