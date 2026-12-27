/** 태블릿 실측 양식의 칸들이 옛 양식과 글자까지 같은 HTML 을 그리는지 견준다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import * as fields from '../../../frontend/measure_form/fields';
import * as items from '../../../frontend/measure_form/item-cards';
import type { OpenOrder, OrderDoc } from '../../../frontend/measure_form/model';
import * as cards from '../../../frontend/measure_form/order-cards';
import * as flags from '../../../frontend/measure_form/order-flags';
import { setState } from '../../../frontend/measure_form/state';
import type { Html } from '../../../frontend/shell/html';
import { need } from '../support/screen';
import { CS_TEAM, FACTORY2, loadOldForm } from './support/old-form-b';

const RENDERERS = {
  renderContextCard: flags.renderContextCard,
  renderItemsCard: items.renderItemsCard,
  renderItemBody: items.renderItemBody,
  renderItemSpec: items.renderItemSpec,
  renderPhotosCard: cards.renderPhotosCard,
  renderNotesCard: cards.renderNotesCard,
  renderScheduleCard: cards.renderScheduleCard,
  renderOrderInfoCard: cards.renderOrderInfoCard,
  renderAmountsCard: cards.renderAmountsCard,
  renderConversionCard: cards.renderConversionCard,
};
const old = loadOldForm([
  ...Object.keys(RENDERERS), 'textField', 'textAreaField', 'selectField', 'checkboxField', 'amountField', 'timeControlGroup',
  'specDim', 'orderFlagLock', 'confirmOrderFlagToggle', 'refreshBadges', 'refreshNotesBadge',
]);


const TRICKY = `<b title="a">'값' & "둘"</b>`;

function order(structured: OrderDoc, changes: Partial<OpenOrder> = {}): OpenOrder {
  const top = { received_date: '2030-01-02', received_time: '09:30', is_self_measurement: false, is_regional: false, construction_type: '' };
  return {
    orderId: '7', ctx: {}, structured, notes: '', schemaVersion: 1, confidence: null, mutationVersion: 3, conflict: false,
    canToggleFlags: true, canToggleFactory2: true, topBaseline: { ...top }, top,
    amounts: { deposit: 0, discount: 0, freeText: '', freeAmount: 0, cashReceipt: '', balanceNote: '' },
    paymentBase: {}, ordererDirect: false, activeItem: 0, activeTab: 'order', convText: '', photos: [],
    saving: false, pendingSave: false, dirty: false, saveTimer: null, ...changes,
  };
}

const FULL: OrderDoc = {
  parties: { customer: { name: '홍길동', phone: '01000000000' }, orderer: { name: '숨고' }, manager: { name: '김철수' } },
  site: { address_full: '서울 가상로 1', address_detail: '101호' },
  flags: { urgent: true, urgent_reason: '시공일 임박', factory2: true },
  workflow: { stage: 'MEASURE' },
  notes: { phone_note: '저녁에', address_note: '  ', measurement_note: '벽이 기욺' },
  shipment: { construction_workers: ['홍길동', '이영희'] },
  schedule: { measurement: { date: '2030-01-05', time: '오전' }, construction: { date: '2030-01-20', time: '09:30' } },
  items: [
    {
      product_name: '붙박이장', color: '흰색', option_detail: '거울', handle: '', price: '1,200,000', misc: null,
      measurement_date: '2030-01-05', extra_input: '콘센트',
      spec_rows: [{ spec_width: '2400', spec_depth: 600, spec_height: '2300' }, { w: 900, d: 0, h: null }],
    },
    { name: '이름만 있는 옛 제품', price: { amount: 5000 }, spec_rows: [] },
    {},
  ],
};
const AMOUNTS = { deposit: 300000, discount: 10000, freeText: '배송비', freeAmount: 50000, cashReceipt: '번호', balanceNote: '당일' };

function trickyDoc(): OrderDoc {
  const row = { spec_width: TRICKY, spec_depth: TRICKY, spec_height: TRICKY };
  return {
    parties: { customer: { name: TRICKY, phone: TRICKY }, orderer: { name: TRICKY }, manager: { name: TRICKY } },
    site: { address_main: TRICKY, address_detail: TRICKY },
    flags: { urgent: 1, urgent_reason: TRICKY },
    workflow: { stage: TRICKY },
    notes: { phone_note: TRICKY, address_note: TRICKY, measurement_note: TRICKY },
    shipment: { construction_workers: TRICKY, item_workers: { 0: ['이영희'] } },
    schedule: { measurement: { date: TRICKY, time: TRICKY }, construction: { date: TRICKY, time: TRICKY } },
    items: [{
      product_name: TRICKY, color: TRICKY, option_detail: TRICKY, handle: TRICKY, internal: TRICKY, misc: TRICKY, price: TRICKY,
      measurement_date: TRICKY, construction_date: TRICKY, extra_input: TRICKY, spec_rows: [row],
    }],
  };
}

const FLAGS_ON = { ...order({}).top, is_regional: true, is_self_measurement: true, construction_type: '협력사 시공' };
const ORDERS: Record<string, () => OpenOrder> = {
  '빈 주문 문서': () => order({}),
  '칸의 모양이 어긋난 문서': () => order({ parties: { customer: undefined }, items: undefined, notes: undefined, flags: undefined } as unknown as OrderDoc),
  '제품이 없는 주문': () => order({ ...FULL, items: [] }),
  '제품 하나': () => order({ ...FULL, items: (FULL.items ?? []).slice(0, 1) }, { amounts: AMOUNTS }),
  '제품 여럿의 첫째': () => order(FULL, { amounts: AMOUNTS, notes: '비고 글', convText: '만든 글' }),
  '제품 여럿의 둘째': () => order(FULL, { activeItem: 1 }),
  '빈 제품': () => order(FULL, { activeItem: 2 }),
  '지방 · 자가 실측을 켠 주문': () => order({ ...FULL, flags: {} }, { top: FLAGS_ON }),
  '표시를 아무것도 못 바꾸는 사람': () => order(FULL, { canToggleFlags: false, canToggleFactory2: false }),
  '제2공장 표시만 바꾸는 사람': () => order(FULL, { canToggleFlags: false }),
  '발주사를 직접 적은 주문': () => order(FULL, { ordererDirect: true }),
  '금액이 글자이거나 음수인 주문': () => order(FULL, { amounts: { ...AMOUNTS, deposit: '5000', discount: -3, freeAmount: null } }),
  '꺾쇠와 따옴표가 든 주문': () => order(trickyDoc(), {
    ordererDirect: true, notes: TRICKY, convText: TRICKY, orderId: TRICKY,
    amounts: { deposit: 1, discount: 1, freeText: TRICKY, freeAmount: 1, cashReceipt: TRICKY, balanceNote: TRICKY },
  }),
};

/** 금액 칸은 그리면서 주문을 고친다. 옛것과 새것에 따로 만든 주문을 준다. */
function openBoth(make: () => OpenOrder): void {
  old.open(structuredClone(make()));
  setState(structuredClone(make()));
}

beforeEach(() => {
  document.body.innerHTML = `<div class="foms-tablet-measure-detail" data-orderer-options='["가나가구", "숨고"]'>
    <div data-foms-tablet-measure-detail data-factory2-label="${FACTORY2}" data-cs-team-short="${CS_TEAM}"></div></div>`;
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = '';
});

describe.each(Object.entries(ORDERS))('%s', (_, make) => {
  it.each(Object.entries(RENDERERS))('%s 가 그린 글자가 옛것과 같다', (name, render) => {
    openBoth(make);
    const drawn = render().text;
    expect(drawn).toBe(old.call(name));
    if (name !== 'renderItemSpec') expect(drawn).toContain('foms-tmf__');
  });
});

it('시간 · 배지 · 단추가 실제로 켜지고 꺼진 두 모양을 모두 견주었다', () => {
  const drawn = Object.values(ORDERS).map((make) => {
    setState(make());
    return [items.renderItemsCard(), cards.renderOrderInfoCard(), cards.renderScheduleCard()].map((card) => card.text).join('');
  });
  const seen = (part: string): number => drawn.filter((text) => text.includes(part)).length;
  for (const part of ['이 항목 삭제', '규격 행 삭제', '제품 항목이 없습니다', 'data-tmf-urgent-field hidden', 'data-tmf-ctype-field hidden',
    'data-tmf-orderer-wrap="direct" hidden', '만 변경할 수 있습니다.', 'data-tmf-time-direct="measurement" hidden', ' readonly']) {
    expect(seen(part), part).toBeGreaterThan(0);
    expect(seen(part), part).toBeLessThan(drawn.length);
  }
});

it('칸 하나씩 그린 글자가 옛것과 같다', () => {
  const choices: [string, string][] = [['', '고르세요'], ['1', TRICKY], [TRICKY, '둘']];
  const same = (name: string, drawn: Html, ...args: unknown[]): void => expect(drawn.text).toBe(old.call(name, ...args));
  for (const value of ['', null, undefined, 0, 1, TRICKY]) {
    for (const opts of [undefined, {}, { full: true, placeholder: TRICKY, inputmode: 'tel', type: 'date', hidden: true }]) {
      same('textField', fields.textField(TRICKY, 'k', value, opts), TRICKY, 'k', value, opts);
    }
    for (const opts of [undefined, {}, { full: true, placeholder: TRICKY, rows: 5, readonly: true, note: TRICKY }]) {
      same('textAreaField', fields.textAreaField(TRICKY, 'k', value, opts), TRICKY, 'k', value, opts);
    }
    for (const opts of [undefined, {}, { full: true, disabled: true }]) {
      same('selectField', fields.selectField(TRICKY, '', value, choices, opts), TRICKY, '', value, choices, opts);
      same('selectField', fields.selectField(TRICKY, 'k', value, choices, opts), TRICKY, 'k', value, choices, opts);
    }
  }
  for (const value of ['', null, 0, 1234567, -5, '5000', '1,000', '글자']) {
    for (const opts of [undefined, { full: true, placeholder: TRICKY }]) {
      same('amountField', fields.amountField(TRICKY, 'k', value, opts), TRICKY, 'k', value, opts);
    }
  }
  for (const opts of [undefined, {}, { disabled: true }, { disabled: true, title: TRICKY }]) {
    same('checkboxField', fields.checkboxField(TRICKY, 'k', true, opts), TRICKY, 'k', true, opts);
    same('checkboxField', fields.checkboxField(TRICKY, 'k', false, opts), TRICKY, 'k', false, opts);
  }
  for (const row of [null, undefined, {}, { spec_width: 0, w: 3 }, { spec_width: null, w: 3 }, { spec_width: '' }]) {
    expect(items.specDim(row, 'spec_width', 'w')).toBe(old.call('specDim', row, 'spec_width', 'w'));
  }
});

it('표시를 바꿀 수 없는 사람에게 옛것과 같은 까닭을 보여 준다', () => {
  for (const [canToggleFlags, canToggleFactory2] of [[true, true], [false, true], [true, false], [false, false]] as const) {
    openBoth(() => order({}, { canToggleFlags, canToggleFactory2 }));
    for (const field of ['regional', 'factory2']) expect(flags.orderFlagLock(field)).toEqual(old.call('orderFlagLock', field));
  }
});

it('표시를 바꿀 때 옛것과 같이 묻고, 그만두면 체크를 되돌린다', () => {
  type Ask = (field: string, input: HTMLInputElement | HTMLSelectElement | null) => unknown;
  const tryAll = (ask: Ask): unknown[] => {
    const happened: unknown[] = [];
    for (const agree of [true, false]) {
      vi.stubGlobal('confirm', (question: string) => (happened.push(question), agree));
      for (const field of ['regional', 'factory2', 'urgent']) {
        for (const checked of [true, false]) {
          const input = document.createElement('input');
          input.type = 'checkbox';
          input.checked = checked;
          happened.push([field, ask(field, input), input.checked]);
        }
      }
      happened.push(ask('regional', document.createElement('select')), ask('regional', null));
      vi.unstubAllGlobals();
    }
    return happened;
  };
  const now = tryAll(flags.confirmOrderFlagToggle);
  expect(now).toEqual(tryAll((field, input) => old.call('confirmOrderFlagToggle', field, input)));
  expect(now).toContainEqual(['factory2', false, false]);
});

it('특이사항을 고치면 두 배지를 옛것과 같이 다시 그린다', () => {
  const place = need(document, '[data-foms-tablet-measure-detail]');
  const redraw = (badges: () => unknown, notes: () => unknown): string => {
    place.innerHTML = '<div data-foms-tmf><i data-tmf-badges>예전</i><i data-tmf-notes-badge>예전</i></div>';
    badges();
    notes();
    return place.innerHTML;
  };
  for (const make of Object.values(ORDERS)) {
    openBoth(make);
    const now = redraw(flags.refreshBadges, cards.refreshNotesBadge);
    expect(now).toBe(redraw(() => old.call('refreshBadges'), () => old.call('refreshNotesBadge')));
    expect(now).not.toContain('예전');
  }
  place.innerHTML = '';
  flags.refreshBadges();
  cards.refreshNotesBadge();
  expect(place.innerHTML).toBe('');
});
