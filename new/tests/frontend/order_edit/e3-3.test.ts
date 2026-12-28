/** 품목 줄과 규격 줄이 옛 스크립트와 똑같이 도는지 견준다. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { OrderItem } from '../../../frontend/order_edit/shared/types';
import { add, BOTH, desk, el, loadNew, MOBILE, paste, PC, run, same, type } from './e3-3-both';
import { answer, asked, reset } from './old-shared';

beforeEach(reset);
afterEach(() => { vi.useRealTimers(); });

const full = {
  uid: 'u-1', product_name: '붙박이장 "가" & 나', no_drawing: true, price: 1234567, internal: ' 화이트 ', color: '오크 (SK) (SK)',
  option_detail: '<i>서랍</i>', handle: '푸시', misc: '거실', measurement_date: ' 2026-03-05,2026-03-06 ', construction_date: '2026-04-01',
  extra_input: '첫 줄\n둘째 "줄"', spec_rows: [{ spec_width: '5700(2402+1864)', spec_depth: 600, spec_height: '2300' }, { w: 1, d: '2', h: '<3>' }],
} as OrderItem;
const items = [
  undefined, {}, full,
  { product_name: '  장롱 ', no_drawing: 'true', price: '50,000원', color: ' (SK)', internal: '' },
  { spec: '100x200X300', price: 0 }, { spec: '100*200' }, { spec: '100×200×300×400', price: -5 }, { spec: '폭만' }, { spec: ' ' },
  { spec: '9x9x9', spec_width: ' 1 ', spec_depth: 2 }, { spec: '9x9x9', spec_height: '7' }, { spec_rows: [], spec: '4x5x6' },
  { spec_rows: [{ spec_width: null, w: '옛 폭' }], measurement_date: null, extra_input: null, product_name: null },
] as OrderItem[];

it('새 품목 줄을 PC 와 모바일에서 글자까지 똑같이 그린다', async () => {
  for (const html of BOTH) {
    for (const item of items) {
      const { shots } = await same(html, (api, shot) => { add(api, item); shot(); });
      expect(shots).toHaveLength(2);
    }
  }
});

it('제품명에 태그 모양의 글이 있어도 글자로만 보여 준다', async () => {
  const name = '붙박이장 <b>"가"</b> & 나';
  for (const html of BOTH) {
    const { result } = await run(html, (api) => {
      const row = add(api, { product_name: name });
      const drawn = [row.querySelectorAll('b').length, el('.erp-item-attachment-hint').textContent?.includes(name)];
      return [...drawn, el('[data-erp="product_name"]').value];
    }, await loadNew());
    expect(result).toEqual([0, true, name]);
  }
});

it('도면이 확정된 주문이면 도면 없음 칸을 잠그고 아니면 푼다', async () => {
  const orders = [
    null, 'CONFIRMED', {}, { drawing_status: ' confirmed ' }, { drawing_status: 'PENDING', drawing: { status: 'CONFIRMED' } },
    { drawing: { status: 'confirmed' } }, { drawing: 'CONFIRMED' }, { drawing: null },
  ];
  const { shots } = await same(PC, (api, shot) => {
    api.erpApplyNoDrawingLock(null, null);
    for (const saved of orders) {
      Reflect.set(window, '__erpLastStructuredData', saved);
      add(api, {});
      api.erpApplyNoDrawingLock(document, window.__erpLastStructuredData);
      shot();
    }
    el('[data-erp-no-drawing-label]').removeAttribute('data-erp-no-drawing-label');
    api.erpApplyNoDrawingLock(document, { drawing_status: 'CONFIRMED' });
  });
  expect(JSON.stringify(shots)).toContain('도면이 확정된 주문이라');
});

it('가로 칸에 붙여 넣은 규격을 세 칸에 나눠 적는다', async () => {
  const texts = ['5700*600*2300', ' 100 × 200 ', '10**30', '*20*30', '5700', '1x2x3', '', null, '1*2*3*4'];
  for (const html of BOTH) {
    const { result } = await same(html, (api, shot) => texts.map((text) => {
      el('#erp-items').innerHTML = '';
      add(api, { spec_width: '가', spec_depth: '나', spec_height: '다' });
      const stopped = paste('[data-erp="spec_width"]', text);
      shot();
      return stopped;
    }));
    expect(result).toEqual([true, true, true, false, false, false, false, false, true]);
  }
});

it('규격 줄을 더하고 빼면 빼기 단추가 따라 보이고 숨는다', async () => {
  for (const html of BOTH) {
    await same(html, (api, shot) => {
      const row = add(api, { spec: '1x2x3' });
      const press = (selector: string) => { el(selector).click(); shot(); };
      press('.erp-add-spec-row-btn');
      press('.erp-add-spec-row-btn');
      expect(row.querySelectorAll('.erp-spec-row')).toHaveLength(3);
      expect(paste('.erp-spec-row:last-child [data-erp="spec_width"]', '7*8*9')).toBe(true);
      shot();
      press('.erp-remove-spec-row-btn');
      press('.erp-spec-row:last-child .erp-remove-spec-row-btn');
      expect(row.querySelectorAll('.erp-spec-row')).toHaveLength(1);
      // 저장된 여러 줄에서도 뺀다.
      add(api, full);
      press('.erp-item-row:last-child .erp-remove-spec-row-btn');
    });
  }
});

it('채널톡에서 복사한 글만 줄바꿈을 줄여 넣는다', async () => {
  const texts = ['가\n\n나\n\n다', '가\r\n\r\n나', '가\n나', '가\n\n나\n다', '가\n\n\n나', '가\u200b\n\n나', '한 줄', '', null, '가\r\r나', '가\r\n\r\n\r\n나'];
  const { result } = await same(PC, (api, shot) => texts.map((text) => {
    el('#erp-items').innerHTML = '';
    add(api, { extra_input: '앞뒤' });
    const field = el('[data-erp="extra_input"]');
    field.setSelectionRange(1, 1);
    const stopped = paste('[data-erp="extra_input"]', text);
    shot();
    return [stopped, field.selectionStart, field.selectionEnd, field.value];
  }));
  expect(result).toContainEqual([true, 4, 4, '앞가\n나뒤']);
  expect(result).toContainEqual([false, 1, 1, '앞뒤']);
});

it('날짜를 둘 이상 적으면 모바일 날짜 칸을 위아래로 쌓는다', async () => {
  await same(MOBILE, (api, shot) => {
    add(api, { measurement_date: '2026-03-05' });
    shot();
    type('[data-erp="construction_date"]', '2026-03-05, 2026-03-06');
    shot();
    type('[data-erp="construction_date"]', '2026-03-05', 'change');
    expect(el('.erp-item-date-pair').className).toContain('field-grid-2');
  });
});

it('적는 대로 번호 · 머리 글 · 합계 · 목록을 맞춘다', async () => {
  const total = '<input id="erp-payment-items-total"><input id="erp-items-total">';
  for (const html of BOTH) {
    for (const active of [null, true, false]) {
      const { shots } = await same(html + total, (api, shot) => {
        if (active !== null) desk(active);
        add(api, full);
        add(api, {});
        api.erpRefreshItemRowIndices();
        shot();
        type('.erp-item-row:last-child [data-erp="product_name"]', ' 신발장 ');
        shot();
        type('.erp-item-row:last-child [data-erp="price"]', '30000');
        shot();
        type('.erp-item-row:last-child [data-erp="spec_depth"]', '350');
      });
      expect(JSON.stringify(shots).includes('목록 다시 그리기')).toBe(active === true);
    }
  }
});

it('품목 번호를 읽고 없는 품목은 -1 로 준다', async () => {
  const { result } = await same(PC, (api) => {
    const row = add(api, {});
    const numbers = ['3', '0', '-1', '1.5', '가'].map((n) => { row.dataset.itemIndex = n; return api.erpGetItemIndexFromRow(row); });
    api.erpUpdateItemSummary(null);
    api.erpToggleItemRow(null);
    const counts = [api.erpGetItemIndexFromRow(null), api.erpGetItemRows().length];
    document.body.innerHTML = '';
    return [numbers, counts, api.erpGetItemRows()];
  });
  expect(result).toEqual([[3, 0, -1, -1, -1], [-1, 1], []]);
});

it('모바일 품목은 하나만 펴고, 처음에는 첫 품목을 편다', async () => {
  for (const html of BOTH) {
    for (const active of [null, true, false]) {
      await same(html, (api, shot) => {
        api.erpOpenFirstItemRow();
        if (active !== null) desk(active);
        const [first, second] = [add(api, full), add(api, { product_name: '신발장' })];
        api.erpOpenFirstItemRow();
        shot();
        second.querySelector<HTMLElement>('.erp-item-head-toggle')?.click();
        shot();
        second.querySelector<HTMLElement>('.erp-item-head-toggle')?.click();
        shot();
        api.erpToggleItemRow(first, true);
        api.erpToggleItemRow(first, true);
        shot();
        api.erpToggleItemRow(first, false);
      });
    }
  }
});

it('품목을 지우면 번호를 다시 매기고 사진의 품목 자리를 맞춘다', async () => {
  const page = `${PC}<div id="erp-attachments-list"></div><div id="erp-attachments-gallery"></div><div id="erp-attachments-status"></div>`;
  const list = [0, 1, 2, null].map((item_index, i) => ({ id: i + 1, category: 'measurement', item_index, filename: `${i}.jpg`, file_type: 'image' }));
  const { shots } = await same(page, async (api, shot) => {
    desk(true);
    ['가', '나', '다'].forEach((product_name) => add(api, { product_name }));
    await vi.runAllTimersAsync();
    vi.stubGlobal('fetch', answer({ success: true, attachments: list }));
    await api.erpLoadAttachments();
    shot();
    el('.erp-item-row:nth-child(2) .erp-remove-item-btn').click();
    await vi.runAllTimersAsync();
    shot();
    expect(document.querySelectorAll('.erp-item-row')).toHaveLength(2);
  }, 7);
  expect(JSON.stringify(shots)).toContain('지운 뒤');
  expect(JSON.stringify(shots)).toContain('PATCH');
});

it('확정된 품목은 제품 취소 창이 가로채면 지우지 않는다', async () => {
  for (const caught of [true, false]) {
    await same(PC, async (api) => {
      const row = add(api, {});
      Reflect.set(window, 'fomsConfirmedItemRemoveIntercept', (target: Element, opener: Element) => {
        asked.push([target === row, opener.className]);
        return caught;
      });
      el('.erp-remove-item-btn').click();
      await vi.runAllTimersAsync();
      expect(document.querySelectorAll('.erp-item-row')).toHaveLength(caught ? 1 : 0);
      expect(asked).toEqual([[true, 'btn btn-sm btn-outline-danger erp-remove-item-btn']]);
    });
  }
});

it('달력을 붙이고, 규격 고르기는 켠 곳에서만 붙이며 터져도 줄은 남는다', async () => {
  for (const [enabled, broken] of [[true, false], [true, true], [false, false]]) {
    const { shots } = await same(PC, (api) => {
      Reflect.set(window, 'erpInitFlatpickrForItemRow', (row: Element) => { asked.push(['달력', row.className]); });
      Reflect.set(window, 'ERP_SPEC_PICKER_ENABLED', enabled);
      Reflect.set(window, 'ErpSpecCalc', {
        enhanceItemRow: (row: Element, item: OrderItem) => {
          asked.push(['규격', row.className, item]);
          if (broken) throw new Error('고장');
        },
      });
      add(api, full);
    });
    expect(JSON.stringify(shots).includes('enhance 실패')).toBe(broken);
    expect(JSON.stringify(shots).includes('"규격"')).toBe(enabled);
    expect(JSON.stringify(shots)).toContain('"달력"');
  }
});

it('적은 만큼 칸 높이를 맞춘다', async () => {
  const areas = ['', ' ', ' \n'.repeat(40), '짧게', '길게 '.repeat(30)].flatMap((text) => [
    `<textarea class="erp-autosize-textarea erp-flex-textarea" data-erp-min-height="32">${text}</textarea>`,
    `<textarea class="erp-autosize-textarea erp-flex-textarea" data-erp-min-height="60">${text}</textarea>`,
    `<textarea class="erp-autosize-textarea">${text}</textarea>`,
  ]).join('');
  for (const html of [`<div>${areas}</div>`, `<div class="erp-order-mobile-form">${areas}</div>`]) {
    await same(html, async (api, shot) => {
      vi.spyOn(HTMLElement.prototype, 'scrollHeight', 'get').mockImplementation(function (this: HTMLElement) {
        return this instanceof HTMLTextAreaElement && this.style.height === '0px' ? this.value.length : 999;
      });
      api.erpAutosizeTextarea(null);
      api.erpAutosizeTextarea(document.createElement('input'));
      api.erpBindAutosizeTextareas(null);
      api.erpBindAutosizeTextareas(document.body);
      shot();
      await vi.runAllTimersAsync();
      shot();
      type('textarea', '늘'.repeat(200));
      shot();
      type('textarea', '줄'.repeat(90), 'change');
      expect(el('textarea').style.height).toBe('90px');
    });
  }
});
