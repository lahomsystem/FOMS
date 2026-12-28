/** 붙인 결과와 남은 돈을 보여 준다. */

/** 아직 환불하지 않은 옛 결제 하나. */
interface OriginAlive {
    external_order_no?: string;
    product_order_count?: number;
    amount_total?: number;
}

/** 정리를 마치고 서버가 돌려준 답. */
export interface PlanDone {
    discarded?: boolean;
    order_id?: number;
    attached?: number;
    edit_url?: string;
    relation?: string;
    origin_alive?: OriginAlive[];
    deposit?: { new_amount?: number; verb?: string } | null;
}

/** 이름표가 붙은 칸을 만들어 뒤에 붙인다. */
function addBox(parent: HTMLElement, className: string, text: string) {
    const box = document.createElement('div');
    box.className = className;
    box.textContent = text;
    parent.appendChild(box);
}

/** 옛 결제 한 줄. 정리하기 전 안내와 같은 꼴로 적는다. */
function originAliveText(row: OriginAlive) {
    const no = (row && row.external_order_no) || '';
    const count = Number((row && row.product_order_count) || 0);
    const amount = Number((row && row.amount_total) || 0);
    return no + '(' + count + '건 · ' + amount.toLocaleString('ko-KR') + '원)';
}

/** 새로 받은 돈 한 줄. 옛 예약금을 더한 값이 아니다. */
function planMoneyLine(data: PlanDone) {
    if (!data || !data.deposit) return '';
    const label = data.relation === 'ADDON' ? '추가 결제' : '재결제';
    return label + ' ' + Number(data.deposit.new_amount || 0).toLocaleString('ko-KR') + '원';
}

/** 사람이 마저 할 일. 옛 결제 환불과 새 결제 예약금을 한자리에서 세어 빠뜨리지 않게 한다. */
function addTodos(done: HTMLElement, data: PlanDone) {
    const todos: string[] = [];
    if (Array.isArray(data.origin_alive) && data.origin_alive.length) {
        todos.push('옛 결제 취소·반품 — '
            + data.origin_alive.map(originAliveText).join(', ')
            + ' (위 관계 줄에서 옛 주문 열기)');
    }
    if (data.deposit) {
        todos.push(planMoneyLine(data) + ' — 예약금(선금) 칸 확인');
    }
    if (!todos.length) {
        return;
    }
    addBox(done, 'wb-plan__h', '남은 일 ' + todos.length + '개');
    const list = document.createElement('ol');
    list.className = 'wb-plan__todo';
    todos.forEach(function (text) {
        const item = document.createElement('li');
        item.textContent = text;
        list.appendChild(item);
    });
    done.appendChild(list);
}

/** 예약금에 옮겨 적을 금액. */
function addMoney(done: HTMLElement, data: PlanDone) {
    if (!data.deposit) {
        return;
    }
    const money = document.createElement('div');
    money.className = 'wb-plan__money';
    const strong = document.createElement('b');
    strong.textContent = planMoneyLine(data);
    money.appendChild(strong);
    if (data.deposit.verb === '그대로') {
        // 모두 환불된 옛 결제다. 이 돈까지 예약금에 넣으면 잔금이 틀린다.
        addBox(money, 'wb-plan__d', '환불된 옛 결제');
    }
    done.appendChild(money);
}

/** 붙인 주문을 새 탭에 여는 단추. */
export function addOrderLink(parent: HTMLElement, href: string, orderId: number | undefined) {
    const link = document.createElement('a');
    link.className = 'btn btn-sm btn-outline-primary';
    link.href = href;
    link.target = '_blank';
    link.rel = 'noopener';
    link.textContent = '주문 #' + orderId + ' 열어서 넣기 ↗';
    parent.appendChild(link);
}

/** 붙인 주문을 여는 단추, 또는 새 주문이 어디 있는지. */
function addNext(done: HTMLElement, data: PlanDone) {
    if (data.edit_url && !data.discarded) {
        addOrderLink(done, data.edit_url, data.order_id);
    } else if (data.discarded) {
        addBox(done, 'wb-plan__d', '새 주문은 처리 목록에 그대로 있습니다.');
    }
}

/** 결과를 카드 안에 쓴다. 옮겨 적을 금액이 사라지지 않게 화면은 닫을 때 새로 받는다. */
export function showPlanResult(card: HTMLElement, data: PlanDone) {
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
    addBox(done, 'wb-plan__h', data.discarded
        ? '✓ 취소 처리 완료 — 주문 #' + data.order_id + ' 이 휴지통으로 갔습니다'
        : '✓ 붙이기 완료 — 주문 #' + data.order_id + ' 에 ' + data.attached + '건');
    addTodos(done, data);
    addMoney(done, data);
    addNext(done, data);
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'btn btn-sm btn-outline-secondary wb-plan-close ms-2';
    close.textContent = '닫기';
    done.appendChild(close);
    done.hidden = false;
}
