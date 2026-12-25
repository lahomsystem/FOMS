/** 취소 · 반품 창에서 고른 상품에 따라 달라지는 안내를 받아 그린다. */
import { safeId, setText } from '../lib/dom';
import { BASE, getJson } from '../lib/net';

/** 미리보기 요청 토큰(kind 별). 늦게 온 응답이 더 새 체크 상태를 덮지 않게 한다. */
const planToken = { cancel: 0, return: 0 };

/**
 * 사용자가 **직접 고른** 상품주문 id 목록(문자열). 자동 동반 행(`data-auto="1"`)과 보낼 수
 * 없는 행(`data-sendable="0"`)은 뺀다 — 자동 동반은 서버 `plan_claim_scope` 가 다시 붙이고,
 * 요청 본문에는 사람이 고른 것만 실린다(계약 §0). 빈 배열은 그대로 빈 배열이다 —
 * "선택 없으면 전체" 패턴은 여기서도 쓰지 않는다(`submitBulk` 주석, 2026-08-14 사고).
 */
export function scopeSelection(kind: string) {
    const scope = document.getElementById('wb-' + kind + '-scope');
    if (!scope) {
        return [];
    }
    const ids = [];
    scope.querySelectorAll<HTMLElement>('input.wb-scope-pick:checked').forEach(function (box) {
        if (box.dataset.sendable === '1' && box.dataset.auto !== '1' && box.value) {
            ids.push(String(box.value));
        }
    });
    return ids;
}

/**
 * 체크가 바뀌면 서버 `claim-plan` 미리보기를 다시 받아 재진술을 갱신한다(계약 C1 — 화면은
 * 서버 계획을 재진술만 한다). 네이버 호출은 없다(web 에서 계산만). `po=` 는 고른 목록
 * 그대로다 — 비어 있으면 서버가 "대상 상품주문을 고르세요" 로 답하고 확인 버튼이 닫힌다.
 * 요청 중에는 확인 버튼을 잠근다 — 옛 계획을 보고 누르는 자리가 없어야 한다.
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
    const result = await getJson(BASE + id + '/claim-plan?action=' + kind
        + '&po=' + encodeURIComponent(ids.join(',')));
    if (token !== planToken[kind]) {
        return;
    }
    if (!result.ok) {
        // 미리보기를 못 받았으면 확인 버튼은 잠긴 채 둔다 — 모르는 계획으로 불가역 호출을 열지 않는다.
        const errEl = document.getElementById('wb-' + kind + '-scope-error');
        if (errEl) {
            errEl.textContent = result.error;
            errEl.hidden = false;
        }
        return;
    }
    renderClaimPlan(kind, result.data);
}

/**
 * 서버 계획(`plan_claim_scope` dict)을 모달에 그린다 — textContent 만 쓴다.
 * 자동 동반 행은 체크+잠금(`data-auto="1"`), 자동에서 풀린 행은 체크 해제+잠금 해제,
 * 보낼 수 없는 행(`data-sendable="0"`)은 건드리지 않는다. 확인 버튼은 `plan.ok` 에만 열린다.
 */
function renderClaimPlan(kind: string, plan: Record<string, unknown>) {
    if (!plan || !Array.isArray(plan.todo)) {
        return;
    }
    const autoIds = Array.isArray(plan.auto_added) ? plan.auto_added.map(String) : [];
    setText('wb-' + kind + '-selected-count', plan.todo.length);
    setText('wb-' + kind + '-selected-list', plan.todo.join(', '));
    setText('wb-' + kind + '-auto-count', autoIds.length);
    const scope = document.getElementById('wb-' + kind + '-scope');
    if (scope) {
        const boxes = scope.querySelectorAll<HTMLElement>('input.wb-scope-pick');
        const total = Array.isArray(plan.rows) ? plan.rows.length : boxes.length;
        setText('wb-' + kind + '-rest-count', Math.max(0, total - plan.todo.length));
        const notes = scope.querySelectorAll<HTMLElement>('.wb-scope__note');
        boxes.forEach(function (box) {
            if (box.dataset.sendable !== '1') {
                return;
            }
            const isAuto = autoIds.indexOf(String(box.value)) !== -1;
            const wasAuto = box.dataset.auto === '1';
            if (isAuto === wasAuto) {
                return;
            }
            let note = null;
            notes.forEach(function (el) {
                if (el.dataset.poNote === String(box.value)) {
                    note = el;
                }
            });
            if (isAuto) {
                box.checked = true;
                box.disabled = true;
                box.dataset.auto = '1';
                if (note) {
                    note.textContent = '본품과 함께 자동 포함';
                }
            } else {
                box.checked = false;
                box.disabled = false;
                box.dataset.auto = '0';
                if (note) {
                    note.textContent = '';
                }
            }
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
