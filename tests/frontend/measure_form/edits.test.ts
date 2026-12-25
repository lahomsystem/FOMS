/** 양식의 칸을 고쳤을 때 주문 문서와 화면이 옛 양식과 똑같이 바뀌는지 견준다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { startEdits } from '../../../frontend/measure_form/form-edits';
import type { OpenOrder, OrderDoc } from '../../../frontend/measure_form/model';
import { renderItemsCard } from '../../../frontend/measure_form/item-cards';
import { renderAmountsCard, renderNotesCard, renderOrderInfoCard, renderPhotosCard, renderScheduleCard } from '../../../frontend/measure_form/order-cards';
import { renderContextCard } from '../../../frontend/measure_form/order-flags';
import { setState } from '../../../frontend/measure_form/state';
import { need } from '../support/screen';
import { startServer } from '../support/server';
import { CS_TEAM, FACTORY2, loadOldForm } from './support/old-form-b';
import { FULL_ORDER, openOrder } from './support/old-form-c';

/** 옛 파일은 돌리는 순간 문서에 듣기를 건다. 주문을 열지 않은 동안에는 아무 일도 하지 않는다. */
const old = loadOldForm(['applyFieldEdit']);

const PRICED = { deposit: 300000, discount: 10000, freeText: '배송비', freeAmount: 50000, cashReceipt: '번호', balanceNote: '당일' };
const EMPTY_PARTS = { flags: undefined, notes: undefined, schedule: undefined, shipment: undefined, site: undefined, workflow: undefined } as unknown as OrderDoc;
const ORDERS: Record<string, () => OpenOrder> = {
  '다 적은 주문': () => openOrder({ ...FULL_ORDER, workflow: { stage: 'MEASURE' } }, PRICED, { notes: '비고' }),
  '제품만 있는 주문': () => openOrder({ items: [{}] }),
  '묶음이 빠진 주문': () => openOrder({ ...EMPTY_PARTS, parties: { customer: { name: '홍길동' } } }),
  '긴급 · 지방 · 직접 적은 발주사': () => openOrder(
    { ...FULL_ORDER, flags: { urgent: true, urgent_reason: '급함' }, schedule: { construction: { time: '09:30', raw: '원문' } } },
    PRICED,
    { ordererDirect: true, activeItem: 1, top: { received_date: '', received_time: '', is_self_measurement: true, is_regional: true, construction_type: '협력사 시공' } },
  ),
  '규격 줄의 모양이 어긋난 주문': () => openOrder({ items: [{ product_name: '장', spec_rows: ['글', { w: 900, spec_depth: 600 }] }] }),
};

/** 새 양식의 카드로 화면을 그린다. 카드가 옛것과 같은 글을 내는 것은 cards.test.ts 가 본다. */
function draw(order: OpenOrder): void {
  const cards = [renderContextCard, renderItemsCard, renderPhotosCard, renderNotesCard, renderScheduleCard, renderOrderInfoCard, renderAmountsCard];
  document.body.innerHTML = `<input id="outside" data-tmf-field="notes">
    <div class="foms-tablet-measure-detail" data-orderer-options='["가나가구", "숨고"]'>
      <b data-foms-tablet-measure-context-name></b><p data-foms-tablet-measure-status></p>
      <div data-foms-tablet-measure-detail data-factory2-label="${FACTORY2}" data-cs-team-short="${CS_TEAM}"><form data-foms-tmf></form></div>
    </div>`;
  // 카드는 회사 이름과 발주사 목록을 화면에서 읽으므로 틀을 먼저 놓는다.
  setState(order);
  need(document, 'form').innerHTML = cards.map((card) => card().text).join('');
  setState(null as unknown as OpenOrder);
}

type Act = () => void;
type Control = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;
const control = (selector: string): Control => need<Control>(document, selector);
const fire = (target: Control, type: string): void => { target.dispatchEvent(new Event(type, { bubbles: true })); };

/** 글을 적고 칸을 떠난다. */
const type = (selector: string, value: string) => (): void => {
  const target = control(selector);
  target.value = value;
  fire(target, 'input');
  fire(target, 'change');
};
const pick = type;
const check = (selector: string, on: boolean) => (): void => {
  const target = control(selector) as HTMLInputElement;
  target.checked = on;
  fire(target, 'input');
  fire(target, 'change');
};

/** 한 손길을 한 양식에서만 해 보고, 바뀐 주문 · 화면 · 물은 말을 모은다. */
function outcome(isNew: boolean, order: OpenOrder, act: Act, agree: boolean): unknown {
  const asked: string[] = [];
  vi.stubGlobal('confirm', (text: string) => { asked.push(text); return agree; });
  draw(order);
  const leaving = new AbortController();
  if (isNew) { setState(order); startEdits(leaving.signal); } else old.open(order);
  let failed = '';
  try { act(); } catch (error) { failed = String(error); }
  leaving.abort();
  old.open(null);
  setState(null as unknown as OpenOrder);
  const values = Array.from(document.querySelectorAll<Control>('input, select, textarea'), (one) => [one.value, (one as HTMLInputElement).checked, one.disabled]);
  const { saveTimer, ...rest } = order;
  return structuredClone({ asked, failed, values, html: document.body.innerHTML, order: rest, waits: saveTimer !== null, timers: vi.getTimerCount() });
}

function both(make: () => OpenOrder, act: Act, agree = true): { before: unknown; after: unknown } {
  vi.clearAllTimers();
  const before = outcome(false, make(), act, agree);
  vi.clearAllTimers();
  return { before, after: outcome(true, make(), act, agree) };
}

/** 두 양식의 결과가 같고, 아무 일도 없었던 것은 아닌지 본다. */
function sameEdit(make: () => OpenOrder, act: Act): void {
  const { before, after } = both(make, act);
  expect(before).toMatchObject({ waits: true, order: { dirty: true } });
  expect(after).toEqual(before);
}

beforeEach(() => {
  vi.useFakeTimers();
  startServer();
});
afterEach(async () => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  document.body.innerHTML = '';
  // 브라우저 흉내(happy-dom)는 한 번 쉬어야 지운 화면을 놓아준다. 쉬지 않으면 시험이 이어지는 동안 쌓여 메모리가 모자란다.
  await new Promise((done) => { setTimeout(done); });
});

const TEXT_FIELDS = [
  'customer_name', 'customer_phone', 'site_address', 'orderer', 'manager', 'construction_workers', 'product_name', 'notes', 'phone_note',
  'address_note', 'measurement_note', 'measurement_date', 'measurement_time', 'construction_date', 'construction_time', 'received_date',
  'received_time', 'urgent_reason', '__free_text__', '__cash_receipt__', '__balance_note__',
];
const TEXTS: Record<string, readonly string[]> = { received_date: ['2030-02-03', ''], received_time: ['10:20', ''] };
const PICKS: Record<string, readonly string[]> = {
  orderer_select: ['숨고', ''], workflow_stage: ['DRAWING', ''], measurement_time_select: ['오전', '__direct__', ''],
  construction_time_select: ['오전', '__direct__', ''], construction_type: ['협력사 시공', ''],
};
const CHECKS = ['orderer_direct', 'self_measurement', 'regional', 'urgent', 'factory2'];
const byField = (field: string): string => `[data-foms-tmf] [data-tmf-field="${field}"]`;

describe.each(Object.entries(ORDERS))('%s 고치기', (_name, make) => {
  it.each(TEXT_FIELDS)('%s 칸에 적은 글이 옛것과 같이 들어간다', (field) => {
    draw(make());
    // 제품 이름 칸은 제품이 있을 때만 보인다.
    if (field === 'product_name' && !make().structured.items?.length) return;
    for (const value of TEXTS[field] ?? ['', ' 홍길동, 이영희,홍길동 ', '<b>"글"</b>']) sameEdit(make, type(byField(field), value));
  });

  it.each(Object.entries(PICKS))('고르는 %s 칸이 옛것과 같이 들어간다', (field, values) => {
    for (const value of values) sameEdit(make, pick(byField(field), value));
  });

  it.each(CHECKS)('체크하는 %s 칸이 옛것과 같이 들어간다', (field) => {
    for (const on of [true, false]) sameEdit(make, check(byField(field), on));
  });

  it.each(['deposit', 'discount', 'free_amount'])('금액 %s 칸이 옛것과 같이 들어가고 쉼표로 다시 적힌다', (key) => {
    for (const value of ['1234567', '1,200원', '-500', '0', '', '글']) sameEdit(make, type(`[data-tmf-amount="${key}"]`, value));
  });
});

const WITH_ITEM = Object.entries(ORDERS).filter(([, make]) => make().structured.items?.length);

describe.each(WITH_ITEM)('%s 제품 고치기', (_name, make) => {
  it.each(['-1500', '1234567', '', '글 "하나"'])('제품 칸이 옛것과 같이 들어간다(%j)', (value) => {
    draw(make());
    const keys = Array.from(document.querySelectorAll('[data-tmf-itemfield]'), (one) => one.getAttribute('data-tmf-itemfield') ?? '');
    expect(keys).toContain('price');
    for (const key of keys) sameEdit(make, type(`[data-tmf-itemfield="${key}"]`, value));
  });

  it.each(['1800', '900+900', ' ', ''])('규격 칸이 옛것과 같이 들어간다(%j)', (value) => {
    draw(make());
    const count = document.querySelectorAll('[data-tmf-spec]').length;
    expect(count).toBeGreaterThan(0);
    for (let at = 0; at < count; at += 1) {
      sameEdit(make, () => {
        const target = document.querySelectorAll<HTMLInputElement>('[data-tmf-spec]')[at] as HTMLInputElement;
        target.value = value;
        fire(target, 'input');
        fire(target, 'change');
      });
    }
  });
});

const FULL = ORDERS['다 적은 주문'] as () => OpenOrder;
const spec = (item: string, row: string): Act => () => {
  const target = control('[data-tmf-spec="depth"]');
  target.setAttribute('data-item-index', item);
  target.setAttribute('data-row-index', row);
  type('[data-tmf-spec="depth"]', '610')();
};

describe('드문 경우', () => {
  it('아직 없는 규격 줄에 적으면 빈 줄을 채워 넣는다', () => {
    for (const row of ['4', '', 'x']) sameEdit(FULL, spec('0', row));
    sameEdit(FULL, spec('1', '2'));
  });

  it('없는 제품의 규격은 옛것과 같이 저장만 건다', () => {
    for (const item of ['9', '', 'x']) sameEdit(FULL, spec(item, '0'));
  });

  it('규격 목록에 빈 값이 섞인 주문은 옛것과 같은 자리에서 멈춘다', () => {
    const make = (): OpenOrder => openOrder({ items: [{ spec_rows: [{ spec_width: '1' }, null] }] } as unknown as OrderDoc);
    const { before, after } = both(make, () => {
      const target = control('[data-tmf-spec="width"][data-row-index="0"]');
      target.value = '2';
      fire(target, 'input');
    });
    expect(before).toMatchObject({ failed: expect.stringContaining('TypeError'), waits: false });
    expect(after).toEqual(before);
  });

  it('지방 주문과 제2공장 표시는 묻고, 그만두면 되돌리고 저장하지 않는다', () => {
    for (const field of ['regional', 'factory2']) {
      for (const on of [true, false]) {
        const { before, after } = both(FULL, check(byField(field), on), false);
        expect(before).toMatchObject({ asked: [expect.stringContaining(on ? '켤까요?' : '끌까요?')], waits: false, order: { dirty: false } });
        expect(after).toEqual(before);
      }
    }
  });

  it('부딪힌 동안에는 고친 것만 표시하고 저장을 걸지 않는다', () => {
    const { before, after } = both(() => ({ ...FULL(), conflict: true }), type(byField('manager'), '이영희'));
    expect(before).toMatchObject({ waits: false, order: { dirty: true } });
    expect(after).toEqual(before);
  });

  it('모르는 칸과 양식 밖의 칸은 건드리지 않는다', () => {
    const acts: Act[] = [
      type('#outside', '밖'),
      () => { control(byField('manager')).setAttribute('data-tmf-field', 'nothing'); type(byField('nothing'), '글')(); },
      () => { control('[data-tmf-amount="deposit"]').setAttribute('data-tmf-amount', 'nothing'); type('[data-tmf-amount="nothing"]', '5')(); },
    ];
    for (const act of acts) {
      const { before, after } = both(FULL, act);
      expect(before).toMatchObject({ waits: false, order: { dirty: false } });
      expect(after).toEqual(before);
    }
  });

  it('제품이 없으면 제품 칸을 고쳐도 아무 일이 없다', () => {
    const act = (): void => {
      control(byField('manager')).setAttribute('data-tmf-itemfield', 'price');
      control(byField('manager')).removeAttribute('data-tmf-field');
      type('[data-tmf-itemfield="price"]', '5')();
    };
    const { before, after } = both(ORDERS['묶음이 빠진 주문'] as () => OpenOrder, act);
    expect(before).toMatchObject({ waits: false, order: { dirty: false } });
    expect(after).toEqual(before);
  });

  it('금액이 글자로 들어 있으면 칸을 떠날 때 그 글자를 그대로 적는다', () => {
    const make = (): OpenOrder => openOrder(FULL_ORDER, { deposit: '5000', discount: null, freeAmount: -3 });
    for (const key of ['deposit', 'discount', 'free_amount']) {
      const { before, after } = both(make, () => { fire(control(`[data-tmf-amount="${key}"]`), 'change'); });
      expect(after).toEqual(before);
    }
  });

  it('사진을 고르면 옛것과 같은 곳으로 올린다', async () => {
    const sent: unknown[][] = [];
    for (const isNew of [false, true]) {
      startServer();
      const urls: unknown[] = [];
      const serve = globalThis.fetch;
      vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
        urls.push([url, init?.method, init?.body instanceof FormData ? Array.from(init.body.entries(), ([key, one]) => [key, one instanceof File ? one.name : one]) : null]);
        return serve(url, init);
      });
      outcome(isNew, FULL(), () => {
        const target = control('[data-tmf-upload]') as HTMLInputElement;
        Object.defineProperty(target, 'files', { value: [new File(['그림'], 'photo.png', { type: 'image/png' })] });
        fire(target, 'input');
        fire(target, 'change');
      }, true);
      await vi.advanceTimersByTimeAsync(100);
      sent.push(urls);
    }
    expect(sent[0]).not.toEqual([]);
    expect(sent[1]).toEqual(sent[0]);
  });

  it('화면을 떠나면 더 듣지 않는다', () => {
    const order = FULL();
    draw(order);
    const untouched = structuredClone(order);
    const leaving = new AbortController();
    setState(order);
    startEdits(leaving.signal);
    leaving.abort();
    type(byField('manager'), '이영희')();
    pick(byField('workflow_stage'), 'DRAWING')();
    setState(null as unknown as OpenOrder);
    expect(order).toEqual(untouched);
  });
});
