/** 제품 더하기 · 고치기 · 지우기 · 초기화를 옛 화면과 새 화면에 똑같이 시켜 견준다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { FAILURES, NOTES, ODD, only, OPTIONS, PRODUCTS } from './samples';
import { openTwin, press, write, type Side } from './twin';

const SAVE = '#productForm [type=submit]';
const edit = (id: number) => `.edit-product-btn[data-product-id="${id}"]`;
const remove = (id: number) => `.delete-product-btn[data-product-id="${id}"]`;

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  for (const name of ['log', 'warn', 'error'] as const) vi.spyOn(console, name).mockImplementation(() => undefined);
});
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('제품 저장', () => {
  it.each([
    ['1m', { pricingType: '1m', price1m: '1234567' }, '"price_1m":1234567'],
    ['30cm', { pricingType: '30cm', price30cm: '90000', price1cm: '3000' }, '"price_30cm":90000,"price_1cm":3000'],
    ['글자가 섞인 값', { pricingType: '1m', price1m: '약 12만', couponValue: '1,100.5' }, '"coupon_value":1100.5,"price_1m":12'],
    ['브랜드와 규칙', { pricingType: '1m', price1m: '0', productBrand: 'LAHOM', productQuoteRule: 'slide', couponType: 'fixed', couponValue: '없음' }, '"coupon_type":"fixed","coupon_value":0,"brand":"LAHOM","quote_rule":"slide","price_1m":0'],
    ['최소 길이', { pricingType: '1m', price1m: '5', productQuoteRule: 'floor', productQuoteMin: '1,500' }, '"quote_rule":"floor","quote_min_mm":1500,"price_1m":5'],
  ])('%s 제품을 더하면 같은 몸을 보내고 1초 뒤 새로 고친다', async (_, values, expected) => {
    const { both, wait } = await openTwin();
    const news = await both((side) => {
      write(side, { productName: ` ${ODD} `, productCategory: ' 주방 ', ...values });
      press(side, SAVE);
    });
    expect(news[0]).toContain('요청 POST /api/wdcalculator/products {"Content-Type":"application/json"}');
    expect(news[0]).toContain('{"id":null,"name":" 문');
    expect(news[0]).toContain(expected);
    expect(news[1]).toBe('토스트 [toast bg-success text-white] 저장했습니다.');
    expect(await wait(999)).toEqual([]);
    expect(await wait(1)).toEqual(['새로 고침']);
  });

  it.each(['', '0', '글자'])('최소 길이가 "%s" 이면 보내지 않고 알린다', async (minimum) => {
    const { both } = await openTwin();
    const news = await both((side) => {
      write(side, { productName: '장', pricingType: '1m', price1m: '1', productQuoteRule: 'floor', productQuoteMin: minimum });
      press(side, SAVE);
    });
    expect(news).toEqual(['토스트 [toast bg-danger text-white] 최소 길이(mm)를 숫자로 넣어 주세요.']);
  });

  it.each(FAILURES)('저장이 실패하면(%s) 같은 글로 알리고 새로 고치지 않는다', async (_, reply) => {
    const { both, wait } = await openTwin({ answer: only('POST', reply) });
    const news = await both((side) => {
      write(side, { productName: '장', pricingType: '1m', price1m: '1' });
      press(side, SAVE);
    });
    expect(news[1]).toContain('bg-danger');
    expect(await wait(2000)).toEqual([]);
  });

  it('꼭 적어야 하는 칸은 고른 가격 방식을 따른다', async () => {
    const { both, fresh, old } = await openTwin();
    for (const type of ['1m', '30cm', '', '1m']) {
      await both((side) => write(side, { pricingType: type }));
      const needed = (side: Side) => ['price1m', 'price30cm', 'price1cm'].map((id) => (side.document.getElementById(id) as HTMLInputElement).required);
      expect(needed(fresh)).toEqual(needed(old));
      expect(needed(fresh)).toEqual([type === '1m', type === '30cm', type === '30cm']);
    }
  });
});

describe('제품 고치기와 초기화', () => {
  it('차례로 고르면 앞 제품에서 남는 값까지 같고, 저장하면 그 번호로 보낸다', async () => {
    const { both } = await openTwin({ products: PRODUCTS });
    for (const id of [1, 2, 3, 1, 3]) {
      expect(await both((side) => press(side, edit(id)))).toEqual(['스크롤 productForm {"behavior":"smooth"}']);
    }
    const news = await both((side) => press(side, SAVE));
    expect(news[0]).toContain('{"id":3,"name":"값 없는 장"');
  });

  it('초기화하면 칸이 비고, 그 뒤 저장은 새 제품이 된다', async () => {
    const { both } = await openTwin({ products: PRODUCTS });
    await both((side) => press(side, edit(1)));
    await both((side) => press(side, '#resetFormBtn'));
    const news = await both((side) => {
      write(side, { productName: '새 장', pricingType: '30cm', price30cm: '1', price1cm: '2' });
      press(side, SAVE);
    });
    expect(news[0]).toContain('{"id":null,"name":"새 장"');
  });

  it('규칙을 바꾸면 최소 길이 칸이 보였다 숨는다', async () => {
    const { both, fresh } = await openTwin();
    for (const rule of ['floor', 'none', 'floor', '']) {
      await both((side) => write(side, { productQuoteRule: rule }));
      expect(fresh.document.getElementById('productQuoteMinGroup')!.classList.contains('d-none')).toBe(rule !== 'floor');
    }
  });

  it('화면 자료에 없는 제품은 눌러도 가만히 있는다', async () => {
    const { both } = await openTwin({ products: PRODUCTS });
    expect(await both((side) => {
      side.document.querySelector<HTMLElement>(edit(1))!.dataset.productId = '99';
      press(side, edit(99));
    })).toEqual([]);
  });
});

describe('제품 지우기', () => {
  it('묻고 지우고 1초 뒤 새로 고친다', async () => {
    const { both, wait } = await openTwin({ products: PRODUCTS, answer: () => ({ json: { success: true } }) });
    expect(await both((side) => press(side, remove(1)))).toEqual([
      `확인 정말 "${ODD}" 제품을 삭제하시겠습니까?\n삭제된 제품은 복구할 수 없습니다.`,
      '요청 DELETE /api/wdcalculator/products/1 {}  ',
      '토스트 [toast bg-success text-white] 제품이 삭제되었습니다.',
    ]);
    expect(await wait(999)).toEqual([]);
    expect(await wait(1)).toEqual(['새로 고침']);
  });

  it('취소하면 보내지 않는다', async () => {
    const { both } = await openTwin({ products: PRODUCTS, confirm: false });
    expect(await both((side) => press(side, remove(1)))).toHaveLength(1);
  });

  it('지우는 동안 단추가 잠긴다', async () => {
    const { both, fresh } = await openTwin({ products: PRODUCTS, answer: () => new Promise(() => undefined) });
    await both((side) => press(side, remove(1)));
    expect(fresh.document.querySelector(remove(1))).toMatchObject({ disabled: true, textContent: ' 삭제 중...' });
  });

  it.each(FAILURES)('실패하면(%s) 알리고 단추를 되돌린다', async (_, reply) => {
    const { both, fresh, wait } = await openTwin({ products: PRODUCTS, answer: () => reply });
    const news = await both((side) => press(side, remove(2)));
    expect(news.slice(-1)[0]).toContain('bg-danger');
    expect(fresh.document.querySelector(remove(2))).toMatchObject({ disabled: false });
    expect(await wait(2000)).toEqual([]);
  });

  it.each(['None', '', '글자'])('번호가 "%s" 이면 물은 뒤 알리기만 한다', async (id) => {
    const { both } = await openTwin({ products: PRODUCTS });
    const news = await both((side) => {
      side.document.querySelector<HTMLElement>(remove(1))!.dataset.productId = id;
      press(side, '.delete-product-btn');
    });
    expect(news).toHaveLength(2);
  });
});

describe('금액 칸', () => {
  it.each([['price1m', '1234'], ['price30cm', '12a34567'], ['price1cm', '없음'], ['additionalOptionPrice', '0012345'], ['couponValue', '12345.5']])(
    '%s 에 %s 를 적으면 쉼표와 커서 자리가 같다', async (id, text) => {
      const { both, fresh, old } = await openTwin();
      const caret = (side: Side) => (side.document.getElementById(id) as HTMLInputElement).selectionStart;
      for (const at of [text.length, 2]) {
        await both((side) => {
          const input = side.document.getElementById(id) as HTMLInputElement;
          input.value = text;
          input.setSelectionRange(at, at);
          input.dispatchEvent(new side.window.Event('input', { bubbles: true }));
        });
        expect(caret(fresh)).toBe(caret(old));
      }
    },
  );

  it('글자를 짜 맞추는 동안에는 건드리지 않는다', async () => {
    const { both, fresh } = await openTwin();
    await both((side) => {
      const input = side.document.getElementById('price1m') as HTMLInputElement;
      input.value = '1234';
      input.dispatchEvent(new side.window.InputEvent('input', { bubbles: true, isComposing: true }));
    });
    expect(fresh.document.getElementById('price1m')).toMatchObject({ value: '1234' });
  });
});

it('자료가 하나도 없는 회사와 모두 있는 회사의 첫 화면이 같다', async () => {
  await openTwin();
  await openTwin({ products: PRODUCTS, categories: OPTIONS, notes: NOTES, presets: { color: [{ id: 1, name: ODD }] }, admin: true });
});
