/** 손님과 현장에 보낼 글이 옛 양식과 글자까지 같은지 견준다. */

import { afterEach, describe, expect, it, vi } from 'vitest';
import * as lines from '../../../frontend/measure_form/conversion-lines';
import * as text from '../../../frontend/measure_form/conversion-text';
import type { Amounts, OpenOrder, OrderDoc } from '../../../frontend/measure_form/model';
import { setState } from '../../../frontend/measure_form/state';
import { call, FULL_ORDER, loadOldForm, openOrder, watch } from './support/old-form-c';
import type { Case, Form } from './support/old-form-c';

const LINES = ['convHasValue', 'convFormatDateToKorean', 'convAppendLine', 'convAppendExtraInputLine',
  'convAppendFreeInputBlock', 'erpBalanceConfirmedSuffix', 'convAppendMoneyLine'];
const TEXT = ['sliceConversionTextForChannelPush', 'buildConversionText', 'refreshConversionText', 'copyConversionText'];
const old = loadOldForm([...LINES, ...TEXT]);
const now = { ...lines, ...text, open: (order: OpenOrder | null) => setState(order as OpenOrder) } as unknown as Form;

/** 옛 양식에는 발주사 기본값이 코드에 박혀 있다. 새 양식에는 서버가 화면에 적어 주므로 시험에서도 적어 준다. */
old.open(openOrder({}));
const ORDERER = /발주사 : (.*)/.exec(String(call(old, 'buildConversionText')))?.[1] ?? '';
old.open(null);
document.documentElement.dataset.defaultOrderer = ORDERER;

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

function sameCall(name: string, ...args: unknown[]): unknown {
  const made = call(now, name, ...args);
  expect(made, `${name} ${JSON.stringify(args)}`).toEqual(call(old, name, ...args));
  return made;
}

function sameText(structured: OrderDoc, amounts: Partial<Amounts> = {}, changed: Partial<OpenOrder> = {}): string {
  for (const form of [old, now]) form.open(openOrder(structured, amounts, changed));
  const made = String(sameCall('buildConversionText'));
  sameCall('sliceConversionTextForChannelPush', made);
  for (const form of [old, now]) form.open(null);
  return made;
}

async function sameAsOld(given: Case): Promise<string> {
  const before = await watch(old, given);
  const after = await watch(now, given);
  expect(after).toEqual(before);
  return JSON.stringify(after);
}

describe('한 줄 만들기', () => {
  const VALUES = [null, undefined, '', '  ', 0, '0', '1,000', '-5,000', -300, 1234567, '1000원', '글자', '둘\n\n 셋 ', false,
    '2026-03-05', '2026-03-05, 2026-12-31', '2026-3-5', '상담,', '계약금: 50000', '계약금 :', ': 3', '할인: -1,000\n메모', 'a:b:3', 1.5];

  it('어떤 값이 와도 같은 줄이 된다', () => {
    for (const value of VALUES) {
      sameCall('convHasValue', value);
      sameCall('convFormatDateToKorean', value);
      for (const name of ['convAppendExtraInputLine', 'convAppendFreeInputBlock']) sameCall(name, '앞\n', value);
      for (const name of ['convAppendLine', 'convAppendMoneyLine']) sameCall(name, '앞\n', '이름', value);
      sameCall('convAppendMoneyLine', '앞\n', '이름', value, ' (받음)');
    }
  });

  it('잔금을 받은 방법에 따라 같은 꼬리말이 붙는다', () => {
    const methods = ['카드', '현금', '계좌이체', '이체', ' 현금 ', 'custom', 'card', '', null, 3];
    const texts = ['상품권', ' ', null, '스무 글자가 넘는 아주 긴 결제 방법을 손으로 적은 것'];
    const payments = methods.flatMap((method) => texts.flatMap((written) => [true, false, 'true', null].map(
      (confirmed) => ({ balance_method: method, balance_method_text: written, balance_confirmed: confirmed }))));
    for (const payment of [null, undefined, {}, ...payments]) sameCall('erpBalanceConfirmedSuffix', payment);
    const paid = { balance_method: 'custom', balance_method_text: '상품권', balance_confirmed: true };
    expect(sameText({ items: [{ price: 1000 }] }, {}, { paymentBase: paid })).toContain('(결제 완-상품권)');
  });
});

describe('주문 글', () => {
  it('다 적은 주문은 옛 글과 글자까지 같다', () => {
    const made = sameText(FULL_ORDER, { deposit: '100,000', discount: '50,000', freeText: '배송비', freeAmount: 30000, cashReceipt: '010-0000-0000', balanceNote: '현장에서' });
    expect(made).toContain('★★\n실측일 : 3월 5일');
    expect(made).toContain('1.\n제품명 : 붙박이장');
    expect(made).toContain('3000*600*2300, 900*2000');
  });

  it('빈 주문은 발주사와 시공일만 기본값으로 적힌다', () => {
    expect(ORDERER).not.toBe('');
    expect(sameText({})).toContain(`발주사 : ${ORDERER}\n시공일 : 상담`);
    for (const form of [old, now]) form.open(null);
    expect(sameCall('buildConversionText')).toBe('');
  });

  it('제품이 하나면 번호가 없고, 빈 제품은 번호를 건너뛰지 않는다', () => {
    const one = { product_name: '책장', price: 0 };
    expect(sameText({ items: [one] })).not.toContain('1.\n');
    const odd = [null, one, '글자', {}, { spec_rows: [null, {}, { spec_width: 0, d: 5 }], color: ' (SK)', price: '-1,000' }];
    sameText({ items: odd as unknown as NonNullable<OrderDoc['items']> });
    sameText({ items: [] });
    sameText({ items: [{ spec: 0, spec_rows: 'x', extra_input: ' ', color: 0, price: 'abc' }, { spec: '  ', spec_rows: [{ w: 1 }] }] });
  });

  it('금액이 0이거나 비었거나 음수거나 쉼표가 있어도 같다', () => {
    const money = [0, '', null, '0', '100,000', 100000, '-20,000', 9999999, 'abc'];
    for (const deposit of money) {
      for (const discount of money) {
        for (const freeAmount of money) {
          sameText(FULL_ORDER, { deposit, discount, freeAmount, freeText: '설치비', cashReceipt: '소득공제', balanceNote: '메모\n둘째 줄' });
        }
        sameText({ items: [{ price: 1000 }] }, { deposit, discount, cashReceipt: ' ' });
      }
    }
  });

  it('칸을 하나씩 비워도 같다', () => {
    const { parties, schedule, notes } = FULL_ORDER;
    for (const key of Object.keys(FULL_ORDER)) sameText({ ...FULL_ORDER, [key]: undefined }, { cashReceipt: '1' });
    for (const key of Object.keys(parties ?? {})) sameText({ ...FULL_ORDER, parties: { ...parties, [key]: { name: ' ' } } });
    for (const key of Object.keys(schedule ?? {})) sameText({ ...FULL_ORDER, schedule: { ...schedule, [key]: { date: '미정', time: ' ' } } });
    for (const key of Object.keys(notes ?? {})) sameText({ ...FULL_ORDER, notes: { ...notes, [key]: '' } });
    sameText({ ...FULL_ORDER, site: { address_main: '서울시', address_detail: '3층' } });
  });
});

it('채널톡 글에서 실측일과 특이사항을 빼고 ★★ 는 맨 위에 둔다', () => {
  const pieces = ['', ' ', '★★', ' ★★ \n\n고객명: 홍길동', '고객명: 홍길동\n★★', '실측일: 3월 5일\n시   간: 오전', '★★\n실측일 : x\n시간:9',
    '실측 특이사항: 가\n주소 특이사항 : 나\n연락처 특이사항:다\n시공 특이사항: 라', '\n\n\n끝\n', '★★★\n글'];
  for (const piece of pieces) sameCall('sliceConversionTextForChannelPush', piece);
  expect(sameCall('sliceConversionTextForChannelPush', '고객명: 홍길동\n★★')).toBe('★★\n고객명: 홍길동');
});

describe('미리보기와 복사', () => {
  const order = openOrder(FULL_ORDER);
  const copyIt = (form: Form): unknown => call(form, 'copyConversionText');

  it('미리보기 칸을 채우고 만든 글을 적어 둔다', async () => {
    const seen = await sameAsOld({ order, act: (form) => { call(form, 'refreshConversionText'); } });
    expect(seen).toContain('"convText":"★★');
    await sameAsOld({ order: null, act: (form) => { call(form, 'refreshConversionText'); } });
    await sameAsOld({ order, act: (form) => { document.body.replaceChildren(); document.body.innerHTML = '<textarea></textarea><p data-tmf-banner></p>'; copyIt(form); } });
  });

  it('클립보드에 넣고, 막히면 칸을 골라 복사하고, 그것도 안 되면 알린다', async () => {
    expect(await sameAsOld({ order, act: copyIt, copy: () => Promise.resolve() })).toContain('변환 텍스트 복사됨');
    const command = vi.fn(() => true);
    Object.defineProperty(document, 'execCommand', { value: command, configurable: true });
    await sameAsOld({ order, act: copyIt, copy: () => Promise.reject(new Error('막힘')) });
    await sameAsOld({ order, act: copyIt });
    expect(command.mock.calls).toEqual([['copy'], ['copy'], ['copy'], ['copy']]);
    command.mockImplementation(() => { throw new Error('막힘'); });
    expect(await sameAsOld({ order, act: copyIt })).toContain('복사 실패');
  });
});
