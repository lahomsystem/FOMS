/** 붙일 주문을 찾는다. */
import { safeId } from '../lib/dom';
import { BASE, postJson } from '../lib/net';

/**
 * 검색 경합 토큰. 낱말을 고쳐 다시 찾으면 앞 요청이 아직 돌고 있다 — 늦게 온 결과가
 * 새 결과를 덮으면 화면이 지금 친 낱말과 다른 목록을 보여주고, 그 목록에서 누른
 * 붙이기는 담당자가 의도하지 않은 주문으로 나간다.
 */
let seekToken = 0;

/**
 * 이름·전화·주문번호로 붙일 주문을 찾는다(읽기 전용 GET).
 *
 * 서버가 그린 조각을 그대로 꽂는다. JS 로 표를 다시 지으면 판정 근거 열(옛 결제
 * 상태·금액 견주기)이 후보 표와 두 벌이 되고, 같은 판단을 하는 두 표가 서로 다른
 * 말을 하게 된다.
 */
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
            return;   // 늦게 온 응답 — 새 검색을 덮지 않는다.
        }
        box.innerHTML = html;
    } catch (error) {
        if (token !== seekToken) {
            return;
        }
        // 조용히 비우지 않는다 — 빈 결과는 "그런 주문이 없다"로 읽힌다.
        box.innerHTML = '<p class="wb-seek__msg wb-seek__msg--err">찾지 못했습니다'
            + '(연결 오류). 잠시 뒤 다시 시도하세요.</p>';
    } finally {
        if (token === seekToken) {
            box.setAttribute('aria-busy', 'false');
        }
    }
}

/**
 * 찾은 주문에 붙인다 — **기존 `/attach` 라우트 그대로**다.
 *
 * 후보 표의 `정리 실행`(붙이기 + ERP 처리 한 트랜잭션)이 아니다. `/reconcile` 은
 * 후보 목록 안 주문만 받고, 그 목록 밖을 받게 만들면 취소 처리(휴지통) 갈래가
 * 범용 삭제 경로가 된다. 여기서 하는 일은 **되돌릴 수 있는 붙이기 하나**다.
 */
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
    const result = await postJson(BASE + linkId + '/attach', {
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
 * 붙인 결과를 그 자리에 쓴다. 새로고침으로 바로 넘기지 않는 이유는 **예약금에 넣을
 * 금액** 때문이다 — 시스템이 넣지 않으므로(D-1) 사람이 그 숫자를 읽고 주문 화면에
 * 옮겨 적어야 하는데, 새로고침이 먼저 오면 그 숫자가 사라진다(정리 계획 카드와 같은 규율).
 */
function showSeekResult(data: Record<string, unknown>, label: string, depositSentence: string) {
    const done = document.getElementById('wb-seek-done');
    const box = document.getElementById('wb-seek-result');
    if (!done) {
        window.location.reload();
        return;
    }
    if (box) {
        box.innerHTML = '';   // 붙인 뒤에는 같은 목록에서 또 누르지 못하게 한다.
    }
    done.textContent = '';
    const title = document.createElement('div');
    title.className = 'wb-plan__h';
    title.textContent = '✓ 붙이기 완료 — 주문 #' + data.order_id + ' 에 '
        + data.attached + '건 (' + label + ')';
    done.appendChild(title);

    // 검색 경로 돈 한 줄 — 버튼의 data-deposit 이 이미 `추가 결제 N원` 꼴이다(2026-09-10,
    // 정리 계획 카드·완료 패널과 같은 규칙). 설명문은 붙이지 않는다.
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
