/** 붙인 결과와 남은 돈을 보여 준다. */

/**
 * 살아 있는 옛 결제 한 줄 — `2026000000000001(7건 · 1,156,500원)`.
 *
 * 실행 **전** i 칸이 쓰는 모양과 같다(pane 템플릿). 두 자리가 다른 모양이면 같은
 * 결제가 두 번 다르게 읽힌다.
 * @param {Object} row 살아 있는 옛 결제 한 건.
 * @returns {string} 사람이 읽는 한 줄.
 */
function originAliveText(row: HTMLElement) {
    const no = (row && row.external_order_no) || '';
    const count = Number((row && row.product_order_count) || 0);
    const amount = Number((row && row.amount_total) || 0);
    return no + '(' + count + '건 · ' + amount.toLocaleString('ko-KR') + '원)';
}

/**
 * 실행 결과를 카드 안에 쓴다. 새로고침으로 바로 넘기지 않는 이유는 **예약금에 넣을
 * 금액** 때문이다 — 시스템이 넣지 않으므로 사람이 그 숫자를 읽고 주문 화면에 옮겨
 * 적어야 한다. 새로고침이 먼저 오면 그 숫자가 사라진다.
 */
/**
 * 정리 결과의 돈 한 줄 — `추가 결제 1,290,850원` (2026-09-10 사용자 지시, ERP 도크와 같은 규칙).
 *
 * 예약금 목표액·"지금 값에 더해 고치세요" 문장·"시스템이 넣지 않습니다" 안내는 뺐다.
 * 금액은 지금 집(새 결제)의 합계(`deposit.new_amount`)다 — 옛 예약금을 더한 목표액이 아니다.
 * @param {Object} data 정리 응답(`relation`·`deposit.new_amount`).
 * @returns {string} 한 줄 텍스트(돈 정보가 없으면 빈 문자열).
 */
function planMoneyLine(data: Record<string, unknown>) {
    if (!data || !data.deposit) return '';
    const label = data.relation === 'ADDON' ? '추가 결제' : '재결제';
    return label + ' ' + Number(data.deposit.new_amount || 0).toLocaleString('ko-KR') + '원';
}

export function showPlanResult(card: HTMLElement, data: Record<string, unknown>) {
    const done = card.querySelector<HTMLElement>('.wb-plan__done');
    const acts = card.querySelector<HTMLElement>('.wb-plan__acts');
    if (!done) {
        window.location.reload();
        return;
    }
    card.dataset.done = '1';
    if (acts) {
        acts.hidden = true;
    }
    done.textContent = '';
    const title = document.createElement('div');
    title.className = 'wb-plan__h';
    title.textContent = data.discarded
        ? '✓ 취소 처리 완료 — 주문 #' + data.order_id + ' 이 휴지통으로 갔습니다'
        : '✓ 붙이기 완료 — 주문 #' + data.order_id + ' 에 ' + data.attached + '건';
    done.appendChild(title);

    // 남은 일을 **여기서** 센다(2026-09-09 담당자 지적). 예전에는 옛 결제를 취소·반품
    // 하라는 말이 실행 **전** 카드(i 칸)에만 있어서, 성공 화면을 읽고 닫은 담당자가
    // 환불을 통째로 빠뜨렸다. 재결제는 돈이 두 번 움직인다 — 옛 결제를 환불하고 새
    // 결제를 받는다. 화면이 그 둘을 한자리에서 세지 않으면 한쪽이 조용히 남는다.
    const todos = [];
    if (Array.isArray(data.origin_alive) && data.origin_alive.length) {
        todos.push('옛 결제 취소·반품 — '
            + data.origin_alive.map(originAliveText).join(', ')
            + ' (위 관계 줄에서 옛 주문 열기)');
    }
    if (data.deposit) {
        todos.push(planMoneyLine(data) + ' — 예약금(선금) 칸 확인');
    }
    if (todos.length) {
        const head = document.createElement('div');
        head.className = 'wb-plan__h';
        head.textContent = '남은 일 ' + todos.length + '개';
        done.appendChild(head);
        const list = document.createElement('ol');
        list.className = 'wb-plan__todo';
        todos.forEach(function (text) {
            const item = document.createElement('li');
            item.textContent = text;
            list.appendChild(item);
        });
        done.appendChild(list);
    }

    if (data.deposit) {
        const money = document.createElement('div');
        money.className = 'wb-plan__money';
        const strong = document.createElement('b');
        strong.textContent = planMoneyLine(data);
        money.appendChild(strong);
        if (data.deposit.verb === '그대로') {
            // 전부 환불된 옛 결제 — 그 돈을 예약금에 옮기면 잔금이 틀린다. 표식 하나만.
            const refunded = document.createElement('div');
            refunded.className = 'wb-plan__d';
            refunded.textContent = '환불된 옛 결제';
            money.appendChild(refunded);
        }
        done.appendChild(money);
    }
    if (data.edit_url && !data.discarded) {
        const link = document.createElement('a');
        link.className = 'btn btn-sm btn-outline-primary';
        link.href = data.edit_url;
        link.target = '_blank';
        link.rel = 'noopener';
        link.textContent = '주문 #' + data.order_id + ' 열어서 넣기 ↗';
        done.appendChild(link);
    } else if (data.discarded) {
        const hint = document.createElement('div');
        hint.className = 'wb-plan__d';
        // + 주문 만들기 버튼이 같은 화면에 열려 있다.
        hint.textContent = '새 주문은 처리 목록에 그대로 있습니다.';
        done.appendChild(hint);
    }
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'btn btn-sm btn-outline-secondary wb-plan-close ms-2';
    close.textContent = '닫기';
    done.appendChild(close);
    done.hidden = false;
}
