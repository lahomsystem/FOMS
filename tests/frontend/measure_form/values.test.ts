/** 금액 · 규격 · 주문 값이 옛 실측 양식과 똑같이 나오는지 본다. */

import { beforeEach, describe, expect, it } from 'vitest';
import * as amounts from '../../../frontend/measure_form/amounts';
import * as choices from '../../../frontend/measure_form/choices';
import type { Amounts, OpenOrder, OrderDoc } from '../../../frontend/measure_form/model';
import * as values from '../../../frontend/measure_form/order-values';
import { setState, state } from '../../../frontend/measure_form/state';
import { oldForm } from './support/old-form-a';

type AnyFunction = (...given: never[]) => unknown;

const NOTHING: Amounts = { deposit: 0, discount: 0, freeText: '', freeAmount: 0, cashReceipt: '', balanceNote: '' };

function order(structured: unknown, more: object = {}): OpenOrder {
  const open = { structured, amounts: { ...NOTHING }, paymentBase: {}, top: {}, ...more };
  return structuredClone(open) as unknown as OpenOrder;
}

/** 옛 함수와 새 함수를 같은 값으로 부른다. 오류가 나면 그 이름을 답으로 본다. */
function answer(run: () => unknown): unknown {
  try {
    return run();
  } catch (error) {
    return `오류 ${(error as Error).name}`;
  }
}

function sameFor(name: string, now: AnyFunction, inputs: unknown[]): void {
  const old = oldForm([name]);
  for (const input of inputs) {
    const before = answer(() => old[name]?.(structuredClone(input)));
    const after = answer(() => (now as (given: unknown) => unknown)(structuredClone(input)));
    expect(after, `${name}(${JSON.stringify(input)})`).toStrictEqual(before);
  }
}

/** 열린 주문을 고치는 함수를 양쪽에서 부르고, 고친 뒤의 주문을 글자까지 견준다. */
function sameAfter(name: string, now: () => unknown, open: OpenOrder): OpenOrder {
  const old = oldForm([name]);
  old.setState(structuredClone(open));
  setState(structuredClone(open));
  const before = old[name]?.();
  expect(now()).toStrictEqual(before);
  expect(JSON.stringify(state)).toBe(JSON.stringify(old.getState()));
  return state;
}

const LOOSE = [
  undefined, null, '', ' ', 0, '0', 1500000, '1,500,000', '1,500,000원', -30000, '-30,000', '3-4', '없음', 12.7, '12.7',
  true, [], ['5'], {}, { amount: '20,000' }, { amount: 0 }, { amount: null, raw: '7,000' }, { raw: '' }, NaN,
];

beforeEach(() => { document.body.innerHTML = ''; });

describe('금액', () => {
  it('숫자 · 쉼표 든 글자 · 음수 · 묶음을 옛것과 같은 금액으로 읽는다', () => {
    sameFor('coerceAmount', amounts.coerceAmount, LOOSE);
    sameFor('formatWon', amounts.formatWon, LOOSE);
    sameFor('defaultConsult', amounts.defaultConsult, LOOSE);
    sameFor('escapeHtml', amounts.escapeHtml, [...LOOSE, `<b a="1">'&'</b>`]);
    expect(amounts.coerceAmount('1,500,000원')).toBe(1500000);
  });

  it('예약금 · 할인은 새 자리의 값을 먼저 쓰고, 없으면 예전 자리에서 찾는다', () => {
    const deposits = LOOSE.flatMap((v) => [
      { payment: { deposit: v } }, { payments: { deposit: v } }, { payment: { deposit: v }, payments: { deposit: '900' } },
    ]);
    const discounts = LOOSE.flatMap((v) => [
      { payment: { discount: v } }, { totals: { discount_amount: v } }, { payment: { discount: v }, totals: { discount_amount: 70 } },
    ]);
    sameFor('resolveDepositAmount', amounts.resolveDepositAmount, [undefined, null, {}, ...deposits]);
    sameFor('resolveDiscountAmount', amounts.resolveDiscountAmount, [undefined, null, {}, ...discounts]);
  });

  it('현금영수증과 자유 입력은 새 칸이 비어 있어도 그 값을 쓰고, 칸이 없을 때만 예전 글을 쓴다', () => {
    const texts = [...LOOSE, ' 010-0000-0000 ', { value: ' 가 ', raw: '나' }, { value: '', raw: ' 나 ' }];
    const docs = (key: string): unknown[] => [undefined, null, {}, { payment: null, payments: null }, ...texts.flatMap((v) => [
      { payment: { [key]: v } }, { payments: { [key]: v } }, { payment: { [key]: v }, payments: { [key]: '예전 글' } },
    ])];
    sameFor('resolveCashReceipt', amounts.resolveCashReceipt, docs('cash_receipt'));
    sameFor('resolveFreeInputText', amounts.resolveFreeInputText, docs('free_input'));
    sameFor('resolveBalanceNote', amounts.resolveBalanceNote, docs('balance_note'));
    const cleared = { payment: { cash_receipt: '' }, payments: { cash_receipt: '예전 글' } };
    expect(amounts.resolveCashReceipt(cleared as unknown as OrderDoc)).toBe('');
  });

  it('자유 입력 글을 이름과 금액으로 똑같이 나누고, 똑같이 이어 적는다', () => {
    const lines = ['배송비: 50,000', '배송비：50,000원', '50,000', '50,000원', '\r\n\n 사다리차 : -3만 \n둘째 줄', '이름만', ':', '3동 501호', '가:나:7'];
    sameFor('splitFreeInputForForm', amounts.splitFreeInputForForm, [...LOOSE, ...lines]);
    const old = oldForm(['buildFreeInputStored']);
    for (const text of ['', ' ', '배송비', '배송비:', null, undefined]) {
      for (const amount of [0, 50000, -50000, null, '1,000']) {
        const now = (amounts.buildFreeInputStored as AnyFunction)(text as never, amount as never);
        expect(now).toStrictEqual(old.buildFreeInputStored?.(text, amount));
      }
    }
  });
});

describe('합계', () => {
  const items = [{ price: '1,000,000' }, { price: 250000 }, { price: '' }, { price: null }, { price: '-50,000' }, {}, null];
  const paymentBase = {
    deposit_confirmed: true, deposit_confirmed_at: '2026-01-02T03:04:05', deposit_confirmed_by: '홍길동', deposit_confirmed_by_user_id: 1,
    balance_confirmed: true, balance_confirmed_at: '2026-01-03T03:04:05', balance_confirmed_by: '김철수', balance_confirmed_by_user_id: 2,
    balance_method: 'other', balance_method_text: '나눠 받음',
  };
  const cases: [string, OrderDoc, Partial<Amounts>][] = [
    ['제품이 없는 주문', {}, {}],
    ['제품이 여럿인 주문', { items } as unknown as OrderDoc, { deposit: 300000 }],
    ['할인과 추가 금액이 있는 주문', { items } as unknown as OrderDoc,
      { deposit: 300000, discount: 45500, freeText: '배송비', freeAmount: 50000, cashReceipt: '010-0000-0000', balanceNote: ' 설치 날 ' }],
    ['할인이 제품값보다 큰 주문', { items: [{ price: 1000 }] } as unknown as OrderDoc, { discount: 5000, deposit: 900 }],
    ['추가 금액이 음수인 주문', { items: [{ price: '90,000' }] } as unknown as OrderDoc, { freeText: '깎음', freeAmount: -10000 }],
    ['예전 합계와 결제가 남은 주문', { items, totals: { x: 1, discount_amount: 3 }, payment: { deposit: 1, old: 'y' } } as unknown as OrderDoc, { deposit: 7 }],
  ];

  it.each(cases)('%s의 합계와 결제 묶음이 칸 차례까지 같다', (_name, doc, given) => {
    for (const base of [{}, null, paymentBase]) {
      sameAfter('recomputeTotals', amounts.recomputeTotals, order(doc, { amounts: { ...NOTHING, ...given }, paymentBase: base }));
    }
  });

  it('돈을 받았다고 확인한 기록은 합계를 다시 내도 남는다', () => {
    const after = sameAfter('recomputeTotals', amounts.recomputeTotals, order({ items }, { paymentBase }));
    expect(after.structured.payment).toMatchObject(paymentBase);
  });
});

describe('제품', () => {
  const rows = [
    { spec_width: 1200, spec_depth: '600', spec_height: '' }, { w: '1200+600', d: 580, h: 2300 }, { spec_width: '', w: '900' },
    { spec_width: null, w: 0 }, { spec_width: 0 }, { d: 600 }, { h: 2300 }, { spec_width: ' ', spec_depth: ' ' }, null, '글자', {}, { w: '(끝)300,400' },
  ];

  it('자수가 옛것과 같다', () => {
    sameFor('itemJasuDisplay', amounts.itemJasuDisplay, [
      null, undefined, '글자', {}, { spec_rows: '글자' }, { spec_rows: rows }, ...rows.map((row) => ({ spec_rows: [row] })),
    ]);
    expect(amounts.itemJasuDisplay({ spec_rows: [{ w: '1200+600' }] } as never)).toBe('6');
  });

  it('저장하기 전에 다듬은 제품이 칸 차례까지 같다', () => {
    const items = [
      {}, null, '글자', { spec_rows: rows, spec: '예전 규격' }, { spec_rows: [], spec: '예전 규격', spec_width: '100' },
      { spec_rows: '글자', spec: 0 }, { price: '1,200,000원', color: '흰색 (SK) (SK)' }, { price: 0, color: ' (SK)' },
      { price: '없음', color: '(SK)' }, { price: -500, color: null }, { price: 12.5, color: 7 },
      { option_detail: ' 있음 ', handle: '', internal: null, misc: 0, name: '붙박이장', extra: [1] },
      ...rows.map((row) => ({ spec_rows: [row] })),
    ];
    sameAfter('normalizeItemsForSave', values.normalizeItemsForSave, order({ items }));
    sameAfter('normalizeItemsForSave', values.normalizeItemsForSave, order({ items: null }));
    sameAfter('normalizeItemsForSave', values.normalizeItemsForSave, order({}));
  });
});

describe('주문 값', () => {
  const docs: unknown[] = [
    {}, { parties: null, site: null, schedule: null, flags: null, notes: null, workflow: null, shipment: null },
    { notes: '글자', shipment: [], workflow: '글자', schedule: [], site: '글자' }, { notes: ['가'] },
    {
      parties: { customer: { name: '홍길동', phone: '010-0000-0000' }, orderer: { name: '가나가구' } },
      site: { address_full: '서울시 어느 길 1', address_main: '서울시', address_detail: '101호' },
      schedule: { measurement: { date: '2026-01-02', time: '오전' }, construction: { date: '' } },
      flags: { urgent: true, urgent_reason: '급함' }, notes: { measurement: '메모' }, workflow: { stage: 'measure' },
      shipment: { construction_workers: ['김철수', ' 이영희 '], item_workers: { 0: ['김철수'] } },
    },
    { workflow: { stage: 'DRAWING' }, site: { address_main: '서울시', address_detail: '101호' }, shipment: { construction_workers: '김철수, 이영희', item_workers: {} } },
    { workflow: { stage: 'MEASURE' }, shipment: { construction_workers: [{ name: '김철수' }, null, ''], item_workers: ['가'] } },
  ];
  const reads: [string, AnyFunction, string[][]][] = [
    ['partyValue', values.partyValue, [['customer', 'name'], ['orderer', 'name'], ['manager', 'name']]],
    ['siteAddress', values.siteAddress, [[]]],
    ['scheduleValue', values.scheduleValue, [['measurement', 'date'], ['construction', 'date']]],
    ['flagValue', values.flagValue, [['urgent'], ['urgent_reason']]],
    ['notesValue', values.notesValue, [['measurement']]],
    ['workflowStage', values.workflowStage, [[]]],
    ['isPostDrawingStage', values.isPostDrawingStage, [[]]],
    ['isMeasureStage', values.isMeasureStage, [[]]],
    ['constructionWorkersText', values.constructionWorkersText, [[]]],
    ['constructionWorkersSplit', values.constructionWorkersSplit, [[]]],
    ['itemsList', values.itemsList, [[]]],
    ['ensureParty', values.ensureParty, [['customer']]],
    ['ensureSite', values.ensureSite, [[]]],
    ['ensureFlags', values.ensureFlags, [[]]],
    ['ensureWorkflow', values.ensureWorkflow, [[]]],
    ['ensureNotesObj', values.ensureNotesObj, [[]]],
    ['ensureShipment', values.ensureShipment, [[]]],
    ['ensureMeasurementSchedule', values.ensureMeasurementSchedule, [[]]],
    ['ensureConstructionSchedule', values.ensureConstructionSchedule, [[]]],
  ];

  it.each(reads)('%s 의 답과 부른 뒤의 주문이 같다', (name, now, givens) => {
    const old = oldForm([name]);
    for (const doc of docs) {
      for (const given of givens) {
        old.setState(order(doc));
        setState(order(doc));
        const before = answer(() => old[name]?.(...given));
        expect(answer(() => now(...(given as never[]))), JSON.stringify(doc)).toStrictEqual(before);
        expect(JSON.stringify(state)).toBe(JSON.stringify(old.getState()));
      }
    }
  });

  it('시공 담당자 이름을 똑같이 읽는다', () => {
    sameFor('normalizeConstructionWorkers', values.normalizeConstructionWorkers, [
      ...LOOSE, '김철수, 이영희', '김철수/이영희', '김철수\n이영희', ['김철수', '김철수'], [{ name: '이영희' }, null],
    ]);
  });
});

describe('보기', () => {
  const page = (options: string): void => {
    document.body.innerHTML = '<div></div>';
    document.querySelector('div')?.setAttribute('data-orderer-options', options);
  };

  it('발주사 보기가 서버가 준 이름 그대로 나온다', () => {
    for (const names of [['가나가구'], ['가나가구', ' 다라가구 ', '', '가나가구', null, 3]]) {
      page(JSON.stringify(names));
      expect(choices.ordererSelectOptions()).toStrictEqual(oldForm(['ordererSelectOptions']).ordererSelectOptions?.());
    }
  });

  it('발주사 목록을 못 읽으면 보기가 비고, 회사 이름을 지어 넣지 않는다', () => {
    expect(choices.ordererSelectOptions()).toStrictEqual([]);
    for (const broken of ['', '{', '{}', 'null', '[]']) {
      page(broken);
      expect(choices.ordererSelectOptions()).toStrictEqual([]);
    }
  });

  it('고르는 칸의 보기가 옛것과 같다', () => {
    const names = [
      'POST_DRAWING_STAGES', 'WORKFLOW_STAGE_OPTIONS', 'CONSTRUCTION_TYPE_OPTIONS', 'TIME_SELECT_OPTIONS', 'ATTACHMENT_CATEGORY_OPTIONS', 'TIME_PRESETS',
    ] as const;
    const old = oldForm([...names]) as unknown as Record<string, unknown>;
    for (const name of names) expect(choices[name], name).toStrictEqual(old[name]);
  });

  it('지방주문 구분을 똑같이 읽는다', () => {
    const old = oldForm(['normalizedConstructionType']);
    for (const kind of ['', null, '하우드', '협력사', ' 하우드 ', '하우드시공', '협력사 시공', '모름']) {
      const open = order({}, { top: { construction_type: kind } });
      old.setState(structuredClone(open));
      setState(open);
      expect(choices.normalizedConstructionType()).toBe(old.normalizedConstructionType?.());
    }
  });
});
