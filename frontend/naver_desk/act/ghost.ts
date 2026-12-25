/** 네이버에서 취소된 주문을 정리한다. */
import { safeId } from '../lib/dom';
import { BASE, postJson } from '../lib/net';
import { softRefresh } from '../pane/refresh';

export function submitGhostDiscard(button: HTMLButtonElement) {
    const orderId = safeId(button.dataset.orderId);
    if (!orderId) {
        return;
    }
    const who = button.dataset.customer || '';
    const stage = button.dataset.stage || '';
    const message = '주문 #' + orderId + (who ? ' (' + who + ')' : '')
        + ' 을 휴지통으로 보냅니다. 복구할 수 있습니다.';
    let note = '';
    if (button.dataset.needsReason) {
        // 접수 이후 단계는 실측 방문·치수 같은 기록이 함께 화면에서 사라진다. 그래서
        // 확인창이 아니라 **사유 입력**을 받는다 — 서버도 같은 조건으로 막는다(관리자 + 사유).
        note = window.prompt([
            message,
            '',
            (stage ? stage + ' 단계라 ' : '') + '실측·도면 기록도 함께 화면에서 사라집니다.',
            '왜 접는지 한 줄 적어 주세요.'
        ].join('\n'), '');
        if (note === null) {
            return;
        }
        note = String(note).trim();
        if (!note) {
            window.alert('사유를 적어야 접을 수 있습니다.');
            return;
        }
    } else if (!window.confirm(message)) {
        return;
    }
    button.disabled = true;
    postJson(BASE + 'ghost/' + orderId + '/discard', { reason: note }).then(function (result) {
        if (!result.ok) {
            button.disabled = false;
            window.alert(result.error);
            return;
        }
        // 목록에서 그 줄만 걷어낸다 — 페이지를 다시 받지 않는다(v3 규율 ②).
        const row = button.closest<HTMLElement>('[data-ghost-order-id]');
        if (row && row.parentNode) {
            row.parentNode.removeChild(row);
        }
    });
}

/**
 * 집 pane 의 **이 ERP 주문을 휴지통으로** (2026-09-04).
 *
 * 유령 주문 띠와 **같은 라우트**를 부른다 — 라우트가 호출마다 `find_ghost_orders`
 * 로 다시 판정하므로 link_id·집과 무관하다. 새 라우트를 만들지 않는 이유이기도 하다.
 *
 * 띠와 다른 점은 둘뿐이다: 사유를 확인창(prompt)이 아니라 **화면의 칸**에서 읽고,
 * 성공 뒤에 지울 행이 없어 `softRefresh()` 로 화면을 다시 읽는다(pane 에는
 * `data-ghost-order-id` 행이 없다).
 *
 * @param {HTMLElement} button 눌린 버튼.
 * @returns {Promise<void>}
 */
export async function submitPaneGhostDiscard(button: HTMLButtonElement) {
    const orderId = safeId(button.dataset.orderId);
    if (!orderId) {
        return;
    }
    const who = button.dataset.customer || '';
    let note = '';
    if (button.dataset.needsReason) {
        const field = document.getElementById('wb-pane-discard-reason') as HTMLInputElement | null;
        note = field ? String(field.value || '').trim() : '';
        if (!note) {
            // 서버도 같은 조건으로 막는다(관리자 + 사유). 한쪽만 좁히면 열린 버튼이 400 을 받는다.
            window.alert('왜 접는지 한 줄 적어 주세요 — 접수 이후 단계라 실측·도면 기록이 '
                + '함께 화면에서 사라집니다.');
            if (field) {
                field.focus();
            }
            return;
        }
    }
    // 휴지통이라 되돌릴 수 있다 — 4종 세트 모달 대신 확인창 1회다(D-3 선례).
    // 다만 **주문번호와 고객명을 재진술**한다: pane 은 집 화면이고 접히는 것은 주문이다.
    if (!window.confirm('주문 #' + orderId + (who ? ' (' + who + ')' : '')
            + ' 을 휴지통으로 보냅니다. 복구할 수 있습니다.')) {
        return;
    }
    button.disabled = true;
    const result = await postJson(BASE + 'ghost/' + orderId + '/discard', { reason: note });
    if (!result.ok) {
        button.disabled = false;
        window.alert(result.error);
        return;
    }
    await softRefresh();
}

/**
 * 유령 주문 '재결제 예정' 표시 켜기·끄기 (2026-09-14).
 *
 * 띠와 pane 이 **같은 버튼 id·같은 라우트**를 쓴다. 표시는 되돌릴 수 있어 4종 세트가
 * 아니라 켤 때 메모 한 줄(prompt, 빈 값 허용) · 끌 때 확인창 1회다.
 * 성공 뒤 `softRefresh()` — 띠와 pane 이 같은 판정을 다시 받아야 한다.
 *
 * @param {HTMLElement} button 눌린 버튼.
 * @returns {Promise<void>}
 */
export async function submitGhostRepayExpected(button: HTMLButtonElement) {
    const orderId = safeId(button.dataset.orderId);
    if (!orderId) {
        return;
    }
    const expected = button.dataset.expected === '1';
    const who = button.dataset.customer || '';
    const head = '주문 #' + orderId + (who ? ' (' + who + ')' : '');
    let note = '';
    if (expected) {
        note = window.prompt(head + ' 을 재결제 예정으로 표시합니다.\n'
            + '표시하는 동안 휴지통 버튼이 잠깁니다. 재결제가 붙으면 저절로 풀립니다.\n'
            + '메모가 있으면 한 줄 적어 주세요(없어도 됩니다).', '');
        if (note === null) {
            return;
        }
        note = String(note).trim();
    } else if (!window.confirm(head + ' 의 재결제 예정 표시를 풉니다.')) {
        return;
    }
    button.disabled = true;
    const result = await postJson(BASE + 'ghost/' + orderId + '/repay-expected',
        { expected: expected, note: note });
    if (!result.ok) {
        button.disabled = false;
        window.alert(result.error);
        return;
    }
    await softRefresh();
}

/**
 * 재결제 예정 주문을 손으로 끝내거나 되돌린다 (2026-10-01).
 * 계좌 입금처럼 FOMS 가 볼 수 없는 재결제용이다. 끝낼 때는 메모가 꼭 있어야 한다.
 * @param {HTMLButtonElement} button - `data-order-id`·`data-settled` 를 가진 버튼
 * @returns {Promise<void>}
 */
export async function submitGhostRepaySettled(button: HTMLButtonElement) {
    const orderId = safeId(button.dataset.orderId);
    if (!orderId) {
        return;
    }
    const settled = button.dataset.settled === '1';
    const who = button.dataset.customer || '';
    const head = '주문 #' + orderId + (who ? ' (' + who + ')' : '');
    let note = '';
    if (settled) {
        note = window.prompt(head + ' 의 재결제를 받은 것으로 끝냅니다.\n'
            + '끝내면 이 목록에서 빠집니다. 되돌리기는 오른쪽 상세 칸에서 합니다.\n'
            + '어떻게 받았는지 적어 주세요 (예: 10-01 계좌 입금, 입금자 이름).', '');
        if (note === null) {
            return;
        }
        note = String(note).trim();
        if (!note) {
            window.alert('메모를 적어야 끝낼 수 있습니다.');
            return;
        }
    } else if (!window.confirm(head + ' 의 받음 처리를 되돌립니다. 목록에 다시 나타납니다.')) {
        return;
    }
    button.disabled = true;
    const result = await postJson(BASE + 'ghost/' + orderId + '/repay-settled',
        { settled: settled, note: note });
    if (!result.ok) {
        button.disabled = false;
        window.alert(result.error);
        return;
    }
    await softRefresh();
}
