/** 금액 칸 · 결제 확인 · 결제수단 · 시공자 칸 · 알림이 옛 스크립트와 똑같이 도는지 견준다. */
import { beforeEach, expect, it, vi } from 'vitest';
import { nextTurn } from '../support/turn';
import { answer, asked, clean, PAY, reset, same, sameEach, type Step } from './old-shared';

beforeEach(() => {
  reset();
  vi.useRealTimers();
});

const cell = (id: string) => {
  const found = document.querySelector<HTMLInputElement>(`#${id}`);
  if (!found) throw new Error(`${id} 칸이 없다`);
  return found;
};
const change = (id: string, value: string, kind = 'change') => {
  cell(id).value = value;
  cell(id).dispatchEvent(new Event(kind, { bubbles: true }));
};
const press = (selector: string) => document.querySelector<HTMLElement>(selector)?.click();
const AMOUNTS = (deposit: string, discount: string, text: string, amount: string) => `
  <input id="erp-deposit-amount" value="${deposit}"><input id="erp-discount-amount" value="${discount}">
  <input id="erp-free-input-text" value="${text}"><input id="erp-free-input-amount" value="${amount}">`;

it('금액 칸을 읽어 저장할 글을 만든다', async () => {
  const read: Step = (api) => [api.erpParseDepositValue(), api.erpParseDiscountValue(), api.erpParseFreeInputLabelText(),
    api.erpParseFreeInputAmountFromField(), api.erpBuildFreeInputStoredValue(), api.erpParseFreeInputText()];
  expect((await same('', read)).result).toEqual([0, 0, '', 0, '', '']);
  expect((await same(AMOUNTS('50,000원', '3,000원', ' 배송 ', '12,000원'), read)).result)
    .toEqual([50000, 3000, '배송', 12000, '배송 : 12,000', '배송 : 12,000']);
  expect((await same(AMOUNTS('', '없음', '', '7,000원'), read)).result).toEqual([0, 0, '', 7000, '7,000원', '7,000원']);
  expect((await same(AMOUNTS('0', '1', '배송만', '0'), read)).result).toEqual([0, 1, '배송만', 0, '배송만', '배송만']);
});

it('금액을 쉼표와 원이 붙은 글로 바꾼다', async () => {
  await sameEach([0, 1234.6, '5000', null, undefined, 'x', Infinity, -3000], (api, v) => api.erpFormatMoneyKRW(v));
  await sameEach([0, 1234, 1234.5, null, undefined, -1, NaN, Infinity], (api, v) => api.erpFormatDepositDisplay(v));
});

const lines = ['배송 : 12,000', '배송：12,000원', '\n\n 설치: 3000 \r\n둘째 : 5', '12,000원', '3호 5', '메모만', '배송: 없음', '배송:', ':700', '첫째: 1\r둘째\n\n9000', '시간 1:2', '제작: 1: 2', '배송: 약 3천원', '', '   ', '\n', null, undefined];

it('저장된 기타 금액 글을 항목과 금액으로 나누고 보낼 글로 바꾼다', async () => {
  const parts = await sameEach(lines, (api, v) => api.erpSplitFreeInputForForm(v));
  expect(parts.slice(0, 4)).toEqual([{ text: '배송', amount: 12000 }, { text: '배송', amount: 12000 }, { text: '설치', amount: 3000 }, { text: '', amount: 12000 }]);
  const sent = await sameEach([...lines, 9000, 0], (api, v) => api.erpFormatFreeInputForConversion(v));
  expect(sent.slice(0, 3)).toEqual(['배송 : 12,000원', '배송 : 12,000원', '설치 : 3,000원\n둘째 : 5원']);
});

const ONE = '<input id="money" value="">';
/** 다음 장면에 할 일을 모아 두었다가 시험이 고른 때에 돌린다. */
function holdFrames() {
  const frames: (() => void)[] = [];
  vi.stubGlobal('requestAnimationFrame', (run: () => void) => frames.push(run));
  return () => frames.splice(0).forEach((run) => run());
}

it('금액을 치면 쉼표와 원을 붙이고 커서를 지킨다', async () => {
  const runFrames = holdFrames();
  const typed: [string, number][] = [['1', 1], ['1234', 4], ['12934원', 3], ['1,234원5', 7], ['12a34', 0], ['원', 1], ['없음', 2], ['0', 1]];
  const { result } = await same(ONE, (api) => {
    const log: unknown[] = [];
    const el = cell('money');
    el.focus();
    api.erpBindAmountInput(el, null, () => { log.push('다시 셈'); });
    for (const [value, caret] of typed) {
      el.value = value;
      el.setSelectionRange(caret, caret);
      el.dispatchEvent(new Event('input'));
      log.push(el.value, el.selectionStart);
      el.setSelectionRange(0, 0);
      runFrames(); // 아이폰처럼 커서가 튀었을 때
      log.push(el.selectionStart);
      el.dispatchEvent(new Event('input'));
      el.blur();
      el.setSelectionRange(0, 0);
      runFrames(); // 칸을 떠났으면 커서를 건드리지 않는다
      log.push(el.selectionStart);
      el.focus();
    }
    return log;
  });
  expect((result as unknown[]).slice(0, 10)).toEqual(['다시 셈', '1원', 1, 1, '다시 셈', 0, '다시 셈', '1,234원', 5, 5]);
});

it('커서를 옮길 수 없는 칸이어도 금액은 들어간다', async () => {
  const runFrames = holdFrames();
  const { result } = await same(ONE, (api) => [0, 1].map((canMove) => {
    const el = cell('money');
    let left = canMove;
    el.setSelectionRange = () => {
      left -= 1;
      if (left < 0) throw new Error('옮길 수 없음');
    };
    api.erpBindAmountInput(el, null, () => {});
    el.focus();
    el.value = '5000';
    el.dispatchEvent(new Event('input'));
    runFrames();
    return [el.value, left];
  }));
  expect(result).toEqual([['5,000원', -1], ['5,000원', -1]]);
});

it('지우기 단추는 원 앞의 숫자부터 지운다', async () => {
  holdFrames();
  const keys = [
    () => new KeyboardEvent('keydown', { key: 'Backspace', cancelable: true }),
    () => new KeyboardEvent('keydown', { key: 'Delete', cancelable: true }),
    () => new InputEvent('beforeinput', { inputType: 'deleteContentBackward', cancelable: true }),
    () => new InputEvent('beforeinput', { inputType: 'insertText', cancelable: true }),
  ];
  const places: [string, number, number][] = [['1,234원', 6, 6], ['1,234원', 5, 5], ['1,234원', 0, 6], ['1,234', 5, 5], ['7원', 2, 2], ['원', 1, 1]];
  const { result } = await same(ONE, (api) => {
    const log: unknown[] = [];
    const el = cell('money');
    api.erpBindAmountInput(el, null, () => { log.push('다시 셈'); });
    for (const key of keys) {
      for (const [value, start, end] of places) {
        el.value = value;
        el.setSelectionRange(start, end);
        const event = key();
        el.dispatchEvent(event);
        log.push([el.value, el.selectionStart, event.defaultPrevented]);
      }
    }
    return log;
  });
  expect((result as unknown[]).slice(0, 3)).toEqual(['다시 셈', ['123원', 3, true], ['1,234원', 5, false]]);
});

const ITEMS = (prices: string[], open = '') => `
  <div id="erp-items">${prices.map((one) => `<input data-erp="price" value="${one}">`).join('')}</div>
  <b id="erp-items-total"></b><b id="erp-remaining-amount"></b>
  ${AMOUNTS('50,000원', '3,000원', '배송', '12,000원')}
  <div id="erp-discount-section"></div><div id="erp-remaining-section"></div>
  <div id="erp-free-input-section"></div><div id="erp-cash-receipt-section"></div>
  <div id="erp-balance-note-toggle-row"></div><button id="erp-balance-note-toggle"></button>
  <div id="erp-balance-note-section" data-erp-open="${open}"><textarea id="erp-balance-note">현장 결제</textarea></div>`;

it('품목 금액을 더해 합계와 잔금을 적고 금액 줄을 보이거나 숨긴다', async () => {
  const recalc: Step = (api, page) => {
    let synced = 0;
    page.ErpItemsMasterDetail = { syncRailTotal: () => { synced += 1; } };
    api.erpRecalcItemsTotal();
    return [synced, api.erpSumItemsSubtotal(), api.erpSumItemsSubtotal(document.body), document.querySelector('#erp-items-total')?.textContent, document.querySelector('#erp-remaining-amount')?.textContent];
  };
  expect((await same(ITEMS(['100,000원', '', '200,000']), recalc)).result).toEqual([2, 300000, 300000, '309,000원', '259,000원']);
  await same(ITEMS(['100,000원'], '1'), recalc);
  await same(ITEMS(['', '없음'], '1'), recalc);
  await same(ITEMS(['10,000']), recalc);
  await same('<div id="erp-items"></div>', recalc);
  await same('<b id="erp-items-total"></b><b id="erp-remaining-amount"></b>', recalc);
  await same(ITEMS(['5000']), (api, page) => { page.ErpItemsMasterDetail = {}; api.erpRecalcItemsTotal(); });
  await same(ITEMS(['5000']), (api) => api.erpCalculateRemaining());
  await same('<div id="erp-items"></div><b id="erp-items-total"></b>', (api) => api.erpCalculateRemaining());
});

it('품목 금액 칸을 고치면 합계가 따라 바뀐다', async () => {
  holdFrames();
  const { html } = await same(ITEMS(['1000', '2000']), (api) => {
    api.erpBindPriceInput(null);
    api.erpBindAmountInput(null);
    api.erpBindAllPriceInputs(document.createElement('div'));
    const outside = document.body.innerHTML;
    api.erpBindAllPriceInputs();
    api.erpBindAllPriceInputs(document.querySelector('#erp-items'));
    const first = document.querySelector<HTMLInputElement>('[data-erp="price"]')!; // 바로 위에서 그린 칸
    first.value = '7000';
    first.dispatchEvent(new Event('input'));
    const total = document.querySelector('#erp-items-total')?.textContent;
    first.value = '없음';
    first.dispatchEvent(new Event('change'));
    return [total, first.value, outside];
  });
  expect(html).toContain('data-items-subtotal="2000"');
});

it('금액 칸을 떠나면 읽는 법에 맞춰 다시 적고 따로 준 셈이 없으면 잔금을 다시 셈한다', async () => {
  const { result } = await same(ITEMS(['100000']), (api) => {
    api.erpBindAmountInput(cell('erp-deposit-amount'), () => 777);
    api.erpBindAmountInput(cell('erp-discount-amount'));
    change('erp-deposit-amount', '1');
    change('erp-discount-amount', '2,000');
    return [cell('erp-deposit-amount').value, cell('erp-discount-amount').value, document.querySelector('#erp-remaining-amount')?.textContent];
  });
  expect(result).toEqual(['777원', '2,000원', '109,223원']);
});

it('잔금 메모 칸을 열고 닫는다', async () => {
  const state = () => [document.querySelector('#erp-balance-note-toggle')?.outerHTML, document.querySelector<HTMLElement>('#erp-balance-note-section')?.hidden, cell('erp-balance-note').value, document.activeElement?.id];
  const { result } = await same(ITEMS(['1000']), (api) => {
    const log = [];
    api.erpToggleBalanceNoteSection();
    log.push(state());
    api.erpSetBalanceNoteSectionOpen(false, { clearValue: false });
    log.push(state());
    api.erpSetBalanceNoteSectionOpen(true);
    log.push(state());
    api.erpToggleBalanceNoteSection();
    log.push(state());
    cell('erp-balance-note').value = '다시';
    api.erpSetBalanceNoteSectionOpen(false);
    log.push(state());
    return log;
  });
  const states = result as unknown[][];
  expect(states[0]?.slice(1)).toEqual([false, '현장 결제', 'erp-balance-note']);
  expect(states.map((one) => one[2])).toEqual(['현장 결제', '현장 결제', '현장 결제', '', '']);
  await same('', (api) => { api.erpSetBalanceNoteSectionOpen(true); api.erpToggleBalanceNoteSection(); });
  await same('<div id="erp-balance-note-section"></div>', (api) => { api.erpToggleBalanceNoteSection(); api.erpToggleBalanceNoteSection(); });
});

it('화면을 갈아 끼우면 금액 칸은 새로 묶이고 잔금 메모 단추는 옛것처럼 처음 한 번만 묶인다', async () => {
  const { result } = await same(ITEMS(['100000']), (api, page) => {
    const bind = () => {
      api.erpBindAllPriceInputs();
      api.bindErpFreeInputTextField();
      api.bindErpBalanceNoteControls();
    };
    let synced = 0;
    page.ErpItemsMasterDetail = { syncRailTotal: () => { synced += 1; } };
    const use = () => {
      synced = 0;
      change('erp-free-input-text', '배송비');
      change('erp-free-input-text', '배송비', 'input');
      press('#erp-balance-note-toggle');
      return [synced, document.querySelector<HTMLElement>('#erp-balance-note-section')?.dataset.erpOpen];
    };
    bind();
    bind();
    const first = use();
    document.body.innerHTML = ITEMS(['200000']);
    bind();
    return [first, use()];
  });
  expect(result).toEqual([[2, '1'], [2, '']]);
  await same('', (api) => { api.bindErpFreeInputTextField(); api.bindErpBalanceNoteControls(); });
});

const CARD = '<div class="card" data-order-id="7"></div>';
const METHOD = (editable = '1') => `
  <div id="erp-balance-method-section" data-editable="${editable}" hidden>
    <select id="erp-balance-method"><option value="">-</option><option value="카드">카드</option><option value="네이버">네이버</option><option value="custom">직접입력</option></select>
    <button data-balance-method="카드"></button><button data-balance-method="네이버"></button><button data-balance-method="custom"></button>
    <div id="erp-balance-method-text-row"><input id="erp-balance-method-text"></div>
  </div><i id="erp-status-text"></i>`;
const MONEY = CARD + PAY('deposit') + PAY('balance') + METHOD();
const PAID = { balance_confirmed: true, balance_confirmed_by: '홍길동', balance_method: '카드', deposit_confirmed: true, deposit_confirmed_by: '김철수' };

function quietClock(): void {
  vi.useFakeTimers({ toFake: ['Date'], now: new Date('2026-03-04T05:06:07Z') });
  vi.spyOn(console, 'error').mockImplementation(() => {});
}
/** 두 단추를 누르고 보내는 동안의 화면과 답을 받은 뒤의 주문 값을 준다. */
const toggle = (type: 'deposit' | 'balance', saved?: unknown): Step => async (api, page) => {
  page.erpRenderBalanceMethodUI = api.erpRenderBalanceMethodUI;
  page.__erpLastStructuredData = structuredClone(saved);
  const btn = document.querySelector<HTMLElement>(`[data-payment-type="${type}"]`)!; // MONEY 에 늘 있다
  if (saved) api.erpUpdatePaymentConfirmUI(type, (saved as { payment: object }).payment);
  const first = api.erpTogglePayment(btn, type);
  const again = api.erpTogglePayment(btn, type);
  const waiting = [document.body.innerHTML, structuredClone(page.__erpLastStructuredData)];
  await Promise.all([first, again]);
  return [waiting, page.__erpLastStructuredData];
};

it('결제 확인을 보내고 답대로 바꾼다', async () => {
  quietClock();
  vi.stubGlobal('fetch', answer({ success: true, payment: { deposit_confirmed: true, balance_confirmed: true, balance_confirmed_by: '이영희', deposit_confirmed_by: '이영희', balance_confirmed_at: '2026-03-04T05:06' } }));
  for (const type of ['deposit', 'balance'] as const) {
    await same(MONEY, toggle(type, { payment: PAID }));
    await same(MONEY, toggle(type, { payment: { deposit: 50000, balance_method: '카드' } }));
    const after = await same(MONEY, toggle(type));
    expect(after.asked).toHaveLength(1);
    expect(asked[0]).toEqual(['/api/orders/7/payment-confirm', expect.objectContaining({ method: 'POST', body: JSON.stringify({ type, confirmed: true }) })]);
    expect(after.html).toContain('이영희');
  }
});

it('결제 확인이 안 되면 알리고 처음 값으로 되돌린다', async () => {
  quietClock();
  for (const body of [{ success: false, message: '권한이 없습니다.' }, { success: false }, { success: true }]) {
    vi.stubGlobal('fetch', answer(body));
    const after = await same(MONEY, toggle('balance', { payment: PAID }));
    expect(after.alerts).toEqual([body.message ?? '상태 변경에 실패했습니다.']);
    expect(after.html).toContain('홍길동');
    await same(MONEY, toggle('deposit'));
  }
  vi.stubGlobal('fetch', vi.fn(async () => { throw new Error('끊김'); }));
  expect((await same(MONEY, toggle('deposit', { payment: PAID }))).alerts).toEqual([]);
});

it('결제 확인을 한 번 마치면 다시 누를 수 있고 화면을 갈아 끼워도 보내는 중에는 막는다', async () => {
  quietClock();
  vi.stubGlobal('fetch', answer({ success: false }));
  const after = await same(MONEY, async (api) => {
    const button = () => document.querySelector<HTMLElement>('[data-payment-type="deposit"]')!; // MONEY 에 늘 있다
    const first = api.erpTogglePayment(button(), 'deposit');
    document.body.innerHTML = MONEY;
    await api.erpTogglePayment(button(), 'deposit');
    const during = asked.length;
    await first;
    await api.erpTogglePayment(button(), 'deposit');
    return [during, asked.length];
  });
  expect(after.result).toEqual([1, 2]);
});

it('저장 전 주문의 결제 확인은 화면에만 넣는다', async () => {
  quietClock();
  vi.stubGlobal('fetch', answer({ success: true }));
  for (const type of ['deposit', 'balance'] as const) {
    for (const saved of [undefined, { meta: { draft: true }, payment: PAID }, { meta: { draft: true }, payment: {} }]) {
      const after = await same(MONEY.replace('data-order-id="7"', `data-order-id="${saved ? 7 : 0}"`), toggle(type, saved));
      expect(after.asked).toEqual([]);
      expect(after.html).toContain('저장 전 임시 반영되었습니다');
    }
  }
});

it('잔금 결제수단을 그리고 뒤에 붙일 글을 만든다', async () => {
  const marks = [null, undefined, {}, { balance_confirmed: true }, { balance_confirmed: true, balance_method: '카드' }, { balance_confirmed: false, balance_method: '카드' },
    { balance_confirmed: true, balance_method: 'custom', balance_method_text: ` 스무 글자가 넘는 아주 긴 결제수단 이름입니다 정말 ` }, { balance_confirmed: true, balance_method: 'custom', balance_method_text: ' ' }, { balance_confirmed: true, balance_method: '모름' }];
  await sameEach(marks, (api, v) => api.erpBalanceConfirmedSuffix(v));
  const seen = new Set<string>();
  for (const editable of ['1', '0']) {
    for (const mark of marks) seen.add(JSON.stringify((await same(METHOD(editable), (api) => api.erpRenderBalanceMethodUI(mark))).cells));
  }
  expect(seen.size).toBeGreaterThan(5);
  await same(METHOD(), (api) => { cell('erp-balance-method-text').focus(); cell('erp-balance-method-text').value = '쓰는 중'; api.erpRenderBalanceMethodUI(marks[4]); });
  await same('', (api) => api.erpRenderBalanceMethodUI(marks[4]));
  // '직접입력'만 고르고 잔금 확인을 취소했다가 다시 확인하면 고른 것이 남지 않는다.
  const { cells } = await same(METHOD(), async (api, page) => {
    page.__erpLastStructuredData = { payment: { balance_confirmed: true } };
    await api.erpSaveBalanceMethod('custom', '');
    const picked = cell('erp-balance-method').value;
    api.erpRenderBalanceMethodUI({});
    api.erpRenderBalanceMethodUI({ balance_confirmed: true });
    return picked;
  });
  expect(cells[0]?.[1]).toBe('');
  await same('<div id="erp-balance-method-section"></div>', (api) => { api.erpRenderBalanceMethodUI(marks[4]); api.erpBindBalanceMethodControls(); });
});

/** 결제수단을 고르는 화면에서 차례로 눌러 보고 그때마다 화면을 적는다. */
const choose = (saved: unknown, moves: (() => void)[], swap = false): Step => async (api, page) => {
  page.erpRenderBalanceMethodUI = api.erpRenderBalanceMethodUI;
  page.__erpLastStructuredData = saved === undefined ? undefined : { payment: saved };
  api.erpBindBalanceMethodControls();
  api.erpBindBalanceMethodControls();
  if (swap) {
    document.body.innerHTML = MONEY;
    api.erpBindBalanceMethodControls();
  }
  const log = [];
  for (const move of moves) {
    move();
    log.push(document.body.innerHTML, document.activeElement?.id, structuredClone(page.__erpLastStructuredData));
    await nextTurn();
    await nextTurn();
    log.push(document.body.innerHTML, structuredClone(page.__erpLastStructuredData));
  }
  return log;
};
const naver = () => press('[data-balance-method="네이버"]');
const direct = () => press('[data-balance-method="custom"]');
const pick = (value: string) => () => change('erp-balance-method', value);

it('잔금 결제수단을 골라 저장한다', async () => {
  quietClock();
  vi.stubGlobal('fetch', answer({ success: true, payment: { balance_confirmed: true, balance_confirmed_by: '이영희' } }));
  const after = await same(MONEY, choose(PAID, [naver, naver, direct, direct, direct, () => change('erp-balance-method-text', '상품권'), pick('카드'), pick('custom')]));
  expect(after.asked).toHaveLength(5);
  expect(after.html).toContain('잔금 결제수단을 저장했습니다.');
  await same(MONEY, choose(PAID, [pick('custom'), pick('네이버')], true));
  expect((await same(MONEY, choose(PAID, [() => { naver(); direct(); }]))).asked).toHaveLength(1);
  expect((await same(MONEY, choose(PAID, [pick('카드')]))).asked).toEqual([]);
  expect((await same(MONEY, choose({ balance_method: '카드' }, [naver]))).asked).toEqual([]);
  expect((await same(MONEY, choose(undefined, [naver]))).asked).toEqual([]);
  expect((await same(MONEY.replace('"7"', '"0"'), choose(PAID, [naver]))).html).toContain('임시 반영되었습니다');
});

it('잔금 결제수단을 저장하지 못하면 되돌리고 다시 고를 수 있다', async () => {
  quietClock();
  for (const body of [{ success: false, message: '잠긴 주문입니다.' }, { success: false }, { success: true }]) {
    vi.stubGlobal('fetch', answer(body));
    const after = await same(MONEY, choose(PAID, [naver, naver]));
    expect(after.asked).toHaveLength(2);
    expect(after.html).toContain(body.message ?? '결제수단 저장에 실패했습니다.');
  }
  vi.stubGlobal('fetch', vi.fn(async () => { throw new Error(''); }));
  expect((await same(MONEY, choose(PAID, [naver]))).html).toContain('결제수단 저장에 실패했습니다.');
});

const WORKERS = '<div><label for="erp-construction-workers">시공자</label><textarea id="erp-construction-workers" placeholder="이름">홍길동</textarea></div><i id="erp-status-text"></i>';

it('AS 접수 뒤 시공자 칸을 채우고 품목마다 정한 시공자를 지운다', async () => {
  const documents = [null, undefined, {}, { shipment: null }, { shipment: [] }, { shipment: { construction_workers: ['홍길동'], item_workers: { a: ['이영희'] } } }];
  for (const saved of documents) {
    for (const workers of [['김철수', { name: '이영희' }], [], null, '김철수']) {
      await same(WORKERS, (api, page) => {
        page.__erpLastStructuredData = structuredClone(saved);
        api.erpLockSplitWorkers({ shipment: { item_workers: { a: ['이영희'] } } }); // 잠겨 있던 칸이 풀리는지 본다
        api.erpApplyAsRegisterWorkers(workers);
        return page.__erpLastStructuredData;
      });
    }
  }
  const { result, cells } = await same(WORKERS, (api, page) => {
    page.__erpLastStructuredData = structuredClone(documents[5]);
    api.erpApplyAsRegisterWorkers(['김철수', { name: '이영희' }]);
    return page.__erpLastStructuredData;
  });
  expect(result).toEqual({ shipment: { construction_workers: ['김철수', '이영희'] } });
  expect(cells[0]?.[1]).toBe('김철수\n이영희');
  await same('', (api) => api.erpApplyAsRegisterWorkers(['김철수']));
});

it('품목마다 시공자가 다르면 시공자 칸을 잠근다', async () => {
  const readOnly = await same(WORKERS, (api) => [{ a: ['이영희'] }, { b: [] }, {}, { a: [] }, null].map((item_workers) => {
    api.erpLockSplitWorkers({ shipment: { item_workers } });
    return [cell('erp-construction-workers').readOnly, document.body.innerHTML];
  }).concat([null, undefined, { shipment: null }].map((sd) => {
    api.erpLockSplitWorkers(sd);
    return [cell('erp-construction-workers').readOnly, document.body.innerHTML];
  })));
  expect((readOnly.result as unknown[][]).map((one) => one[0])).toEqual([true, true, false, true, false, false, false, false]);
  await same(WORKERS, (api) => api.erpLockSplitWorkers({ shipment: {} }));
  await same(WORKERS, (api) => api.erpLockSplitWorkers({ shipment: { item_workers: JSON.parse('["이영희"]') } }));
  await same('', (api) => api.erpLockSplitWorkers({ shipment: { item_workers: { a: [] } } }));
});

it('AS 접수 뒤 본 시공자와 시공자 이력을 바꾼다', async () => {
  const answers = [
    { as_main_names: ['홍길동', '<b>김철수</b>'], as_history_line: '홍길동 → 김철수' }, { as_main_names: ['이영희'], as_history_line: '새 이력' },
    { as_main_names: [], as_history_line: '' }, { as_main_names: null, as_history_line: null }, {}, null, undefined,
  ];
  const entry = '<div><label for="erp-construction-workers-entry">시공자</label><input id="erp-construction-workers-entry" placeholder="이름 입력"><input id="erp-construction-workers" placeholder=""></div>';
  for (const html of [WORKERS, entry, entry.replace('이름 입력', '미정 — 이름'), '', '<label for="erp-construction-workers">시공자</label>']) {
    await same(html, (api) => answers.map((one) => { api.erpApplyAsOwnersAfterRegister(one); return document.body.innerHTML; }));
  }
  const { html, cells } = await same(WORKERS, (api) => api.erpApplyAsOwnersAfterRegister(answers[0]));
  expect(html).toContain('AS 기사');
  expect(html).toContain('홍길동, &lt;b&gt;김철수&lt;/b&gt;');
  expect(cells).toHaveLength(1);
});

it('출고표의 시공자와 다르면 바꿀지 묻는다', async () => {
  const before = (workers: unknown) => ({ shipment: { construction_workers: workers } });
  const seen = [];
  for (const yes of [true, false]) {
    for (const saved of [undefined, {}, before([]), before('김철수, 이영희'), before(['김철수', '이영희']), before(['김철수'])]) {
      for (const typed of ['김철수, 이영희', '이영희\n김철수', '']) {
        const after = await same(WORKERS, (api, page) => {
          const questions: unknown[] = [];
          page.confirm = (text: unknown) => { questions.push(text); return yes; };
          page.__erpLastStructuredData = saved;
          cell('erp-construction-workers').value = typed;
          return [api.erpConfirmConstructionWorkerOverwrite(), questions];
        });
        seen.push(JSON.stringify([after.result, after.cells, after.html]));
      }
    }
  }
  expect(seen.some((one) => one.includes('공란(으)로 변경하시겠습니까?'))).toBe(true);
  expect(seen.some((one) => one.includes('시공 담당자 변경이 취소되었습니다.'))).toBe(true);
  expect((await same('', (api) => api.erpConfirmConstructionWorkerOverwrite())).result).toBe(true);
});

it('저장 상태를 적고 AS 접수 결과는 보이는 방법으로 알린다', async () => {
  await same('<i id="erp-status-text">옛 글</i>', (api) => [['저장했습니다.'], ['실패', true], [null], []].map(([text, bad]) => {
    api.erpSetStatus(text as string | null, bad as boolean);
    return document.body.innerHTML;
  }));
  await same('', (api) => api.erpSetStatus('자리 없음'));
  const root = '<div id="foms-alpine-toast-root"></div>';
  const stores = [undefined, {}, { store: () => null }, { store: (name: string) => name === 'fomsToast' }];
  const results = [];
  for (const [html, size] of [['', 1], [root, 0], [root, 1]] as const) {
    for (const alpine of stores) {
      for (const canShow of [true, false]) {
        results.push(await same(html, (api, page) => {
          const shown: unknown[] = [];
          const el = document.getElementById('foms-alpine-toast-root');
          if (el) el.getClientRects = () => ({ length: size }) as DOMRectList;
          page.Alpine = alpine;
          page.fomsShowToast = canShow ? (text: unknown) => { shown.push(text); } : undefined;
          api.erpNotifyAsReceiveResult('AS 를 접수했습니다.');
          return [api.erpToastVisibleHere(), shown];
        }));
      }
    }
  }
  expect(results.filter((one) => one.alerts.length === 0)).toHaveLength(1);
  clean();
});
