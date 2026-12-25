/** 네이버에서 취소된 주문을 정리한다. */
import { safeId } from '../lib/dom';
import { BASE, postJson } from '../lib/net';
import { softRefresh } from '../pane/refresh';

/** 위쪽 띠에서 남은 주문을 휴지통으로 보낸다. */
export function submitGhostDiscard(button: HTMLButtonElement) {
    const orderId = safeId(button.dataset.orderId);
    if (!orderId) {
        return;
    }
    const who = button.dataset.customer || '';
    const stage = button.dataset.stage || '';
    const message = '주문 #' + orderId + (who ? ' (' + who + ')' : '')
        + ' 을 휴지통으로 보냅니다. 복구할 수 있습니다.';
    let note: string | null = '';
    if (button.dataset.needsReason) {
        // 접수를 지난 주문은 실측 기록도 함께 안 보이게 되므로 까닭을 받는다. 서버도 까닭이 없으면 막는다.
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
        // 목록에서 그 줄만 뺀다.
        const row = button.closest<HTMLElement>('[data-ghost-order-id]');
        if (row && row.parentNode) {
            row.parentNode.removeChild(row);
        }
    });
}

/** 옆 창에서 이 주문을 휴지통으로 보낸다. 까닭은 화면의 칸에서 읽는다. */
export async function submitPaneGhostDiscard(button: HTMLButtonElement) {
    const orderId = safeId(button.dataset.orderId);
    if (!orderId) {
        return;
    }
    const who = button.dataset.customer || '';
    let note: string | null = '';
    if (button.dataset.needsReason) {
        const field = document.getElementById('wb-pane-discard-reason') as HTMLInputElement | null;
        note = field ? String(field.value || '').trim() : '';
        if (!note) {
            window.alert('왜 접는지 한 줄 적어 주세요 — 접수 이후 단계라 실측·도면 기록이 '
                + '함께 화면에서 사라집니다.');
            if (field) {
                field.focus();
            }
            return;
        }
    }
    // 되돌릴 수 있는 일이라 한 번만 묻되, 어느 주문인지 번호와 이름을 다시 보여 준다.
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

/** 다시 결제할 주문이라고 표시하거나 표시를 푼다. */
export async function submitGhostRepayExpected(button: HTMLButtonElement) {
    const orderId = safeId(button.dataset.orderId);
    if (!orderId) {
        return;
    }
    const expected = button.dataset.expected === '1';
    const who = button.dataset.customer || '';
    const head = '주문 #' + orderId + (who ? ' (' + who + ')' : '');
    let note: string | null = '';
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

/** 계좌로 받은 것처럼 여기서 알 수 없는 재결제를 손으로 끝내거나 되돌린다. */
export async function submitGhostRepaySettled(button: HTMLButtonElement) {
    const orderId = safeId(button.dataset.orderId);
    if (!orderId) {
        return;
    }
    const settled = button.dataset.settled === '1';
    const who = button.dataset.customer || '';
    const head = '주문 #' + orderId + (who ? ' (' + who + ')' : '');
    let note: string | null = '';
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
