/** 붙일 주문을 찾는다. */
import { safeId } from '../lib/dom';
import { BASE, postJson } from '../lib/net';

/** 주문에 붙인 결과. */
interface AttachResult {
    order_id?: number;
    attached?: number;
    edit_url?: string;
}

/** 몇 번째 찾기인지. 늦게 온 답이 새로 찾은 목록을 덮으면 엉뚱한 주문에 붙이게 된다. */
let seekToken = 0;

/** 이름 · 전화 · 주문번호로 붙일 주문을 찾는다. 서버가 그린 목록을 그대로 넣는다. */
export async function submitSeek(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    const input = document.getElementById('wb-seek-q') as HTMLInputElement | null;
    const box = document.getElementById('wb-seek-result');
    if (!id || !input || !box) {
        return;
    }
    const token = ++seekToken;
    box.setAttribute('aria-busy', 'true');
    box.innerHTML = '<p class="wb-seek__msg">찾는 중…</p>';
    try {
        const response = await fetch(
            BASE + id + '/order-search?q=' + encodeURIComponent(String(input.value || '')),
            { credentials: 'same-origin', headers: { 'X-Requested-With': 'XMLHttpRequest' } });
        if (!response.ok) {
            throw new Error('HTTP ' + response.status);
        }
        const html = await response.text();
        if (token !== seekToken) {
            return;
        }
        box.innerHTML = html;
    } catch (error) {
        if (token !== seekToken) {
            return;
        }
        // 비워 두면 그런 주문이 없다는 말로 읽힌다.
        box.innerHTML = '<p class="wb-seek__msg wb-seek__msg--err">찾지 못했습니다'
            + '(연결 오류). 잠시 뒤 다시 시도하세요.</p>';
    } finally {
        if (token === seekToken) {
            box.setAttribute('aria-busy', 'false');
        }
    }
}

/** 찾은 주문에 붙인다. 되돌릴 수 있다. */
export async function submitSeekAttach(btn: HTMLButtonElement) {
    const linkId = safeId(btn.dataset.linkId);
    const orderId = safeId(btn.dataset.orderId);
    if (!linkId || !orderId) {
        return;
    }
    const relation = btn.dataset.relation === 'ADDON' ? 'ADDON' : 'REPAY';
    const label = relation === 'ADDON' ? '추가결제' : '재결제';
    const who = btn.dataset.customer ? ' (' + btn.dataset.customer + ')' : '';
    if (!window.confirm('이 집을 주문 #' + orderId + who + ' 에 ' + label + ' 로 붙입니다.'
            + '\n\n새 주문을 만들지 않습니다. 되돌릴 수 있습니다.')) {
        return;
    }
    btn.disabled = true;
    const result = await postJson<AttachResult>(BASE + linkId + '/attach', {
        order_id: Number(orderId),
        relation: relation
    });
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    showSeekResult(result.data || {}, label, btn.dataset.deposit || '');
}

/**
 * 붙인 결과를 그 자리에 쓴다. 예약금은 사람이 보고 옮겨 적어야 하므로
 * 화면을 바로 새로 받지 않고 금액을 남겨 둔다.
 */
function showSeekResult(data: AttachResult, label: string, depositSentence: string) {
    const done = document.getElementById('wb-seek-done');
    const box = document.getElementById('wb-seek-result');
    if (!done) {
        window.location.reload();
        return;
    }
    if (box) {
        box.innerHTML = '';   // 같은 목록에서 또 누르지 못하게 한다.
    }
    done.textContent = '';
    const title = document.createElement('div');
    title.className = 'wb-plan__h';
    title.textContent = '✓ 붙이기 완료 — 주문 #' + data.order_id + ' 에 '
        + data.attached + '건 (' + label + ')';
    done.appendChild(title);

    if (depositSentence) {
        const money = document.createElement('div');
        money.className = 'wb-plan__money';
        const strong = document.createElement('b');
        strong.textContent = depositSentence;
        money.appendChild(strong);
        done.appendChild(money);
    }
    if (data.edit_url) {
        const link = document.createElement('a');
        link.className = 'btn btn-sm btn-outline-primary';
        link.href = data.edit_url;
        link.target = '_blank';
        link.rel = 'noopener';
        link.textContent = '주문 #' + data.order_id + ' 열어서 넣기 ↗';
        done.appendChild(link);
    }
    const hint = document.createElement('div');
    hint.className = 'wb-plan__d';
    hint.textContent = '잘못 붙였으면 화면을 새로 고친 뒤 관계 줄의 되돌리기를 누르세요.';
    done.appendChild(hint);
    done.hidden = false;
}
