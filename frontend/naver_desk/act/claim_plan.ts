/** 취소 · 반품 창에서 고른 상품에 따라 달라지는 안내를 받아 그린다. */
import { safeId, setText } from '../lib/dom';
import { BASE, getJson } from '../lib/net';

/** 고른 상품으로 보내면 어떻게 되는지 서버가 셈한 것. */
interface ClaimPlan {
    ok?: boolean;
    message?: string;
    todo: (string | number)[];
    auto_added?: (string | number)[];
    rows?: unknown[];
}

/** 몇 번째로 물었는지. 늦게 온 답이 더 새 고르기를 덮지 않게 한다. */
const planToken: Record<'cancel' | 'return', number> = { cancel: 0, return: 0 };

/**
 * 사람이 직접 고른 상품주문 번호. 본품을 따라 저절로 들어간 것과 보낼 수 없는 것은 뺀다.
 * 저절로 들어가는 것은 서버가 다시 붙인다. 아무것도 안 골랐으면 빈 목록이고, '전부'로 보지 않는다.
 */
export function scopeSelection(kind: string) {
    const scope = document.getElementById('wb-' + kind + '-scope');
    if (!scope) {
        return [];
    }
    const ids: string[] = [];
    scope.querySelectorAll<HTMLInputElement>('input.wb-scope-pick:checked').forEach(function (box) {
        if (box.dataset.sendable === '1' && box.dataset.auto !== '1' && box.value) {
            ids.push(String(box.value));
        }
    });
    return ids;
}

/**
 * 고른 것이 바뀌면 서버에 다시 셈하게 하고 안내를 새로 그린다. 네이버에는 묻지 않는다.
 * 묻는 동안에는 확인 단추를 잠가, 옛 안내를 보고 누르지 못하게 한다.
 */
export async function refreshClaimPlan(kind: string) {
    if (kind !== 'cancel' && kind !== 'return') {
        return;
    }
    const scope = document.getElementById('wb-' + kind + '-scope');
    const id = scope ? safeId(scope.dataset.linkId) : '';
    if (!id) {
        return;
    }
    const confirmBtn = document.getElementById('wb-' + kind + '-confirm') as HTMLButtonElement | null;
    if (confirmBtn) {
        confirmBtn.disabled = true;
    }
    const token = ++planToken[kind];
    const ids = scopeSelection(kind);
    const result = await getJson<ClaimPlan>(BASE + id + '/claim-plan?action=' + kind
        + '&po=' + encodeURIComponent(ids.join(',')));
    if (token !== planToken[kind]) {
        return;
    }
    if (!result.ok) {
        // 안내를 못 받았으면 확인 단추를 잠근 채 둔다. 되돌릴 수 없는 일이라 모르고 누르게 하지 않는다.
        const errEl = document.getElementById('wb-' + kind + '-scope-error');
        if (errEl) {
            errEl.textContent = result.error;
            errEl.hidden = false;
        }
        return;
    }
    renderClaimPlan(kind, result.data);
}

/** 서버가 셈한 것을 창에 그린다. 보내도 된다고 할 때만 확인 단추를 연다. */
function renderClaimPlan(kind: string, plan: ClaimPlan) {
    if (!plan || !Array.isArray(plan.todo)) {
        return;
    }
    const autoIds = Array.isArray(plan.auto_added) ? plan.auto_added.map(String) : [];
    setText('wb-' + kind + '-selected-count', plan.todo.length);
    setText('wb-' + kind + '-selected-list', plan.todo.join(', '));
    setText('wb-' + kind + '-auto-count', autoIds.length);
    const scope = document.getElementById('wb-' + kind + '-scope');
    if (scope) {
        const boxes = scope.querySelectorAll<HTMLInputElement>('input.wb-scope-pick');
        const total = Array.isArray(plan.rows) ? plan.rows.length : boxes.length;
        setText('wb-' + kind + '-rest-count', Math.max(0, total - plan.todo.length));
        boxes.forEach(function (box) {
            markAutoBox(scope, box, autoIds.indexOf(String(box.value)) !== -1);
        });
    }
    const autoEl = document.getElementById('wb-' + kind + '-scope-auto');
    if (autoEl) {
        autoEl.hidden = !autoIds.length;
    }
    const errEl = document.getElementById('wb-' + kind + '-scope-error');
    if (errEl) {
        errEl.textContent = plan.ok ? '' : String(plan.message || '');
        errEl.hidden = !!plan.ok;
    }
    const confirmBtn = document.getElementById('wb-' + kind + '-confirm') as HTMLButtonElement | null;
    if (confirmBtn) {
        confirmBtn.disabled = !plan.ok;
    }
}

/**
 * 본품을 따라 저절로 들어가는 상품은 켜고 잠근다. 더는 아니면 끄고 푼다.
 * 보낼 수 없는 상품과 그대로인 상품은 건드리지 않는다.
 */
function markAutoBox(scope: HTMLElement, box: HTMLInputElement, isAuto: boolean) {
    if (box.dataset.sendable !== '1' || isAuto === (box.dataset.auto === '1')) {
        return;
    }
    box.checked = isAuto;
    box.disabled = isAuto;
    box.dataset.auto = isAuto ? '1' : '0';
    const notes = Array.from(scope.querySelectorAll<HTMLElement>('.wb-scope__note')).filter(function (el) {
        return el.dataset.poNote === String(box.value);
    });
    const note = notes[notes.length - 1];
    if (note) {
        note.textContent = isAuto ? '본품과 함께 자동 포함' : '';
    }
}
