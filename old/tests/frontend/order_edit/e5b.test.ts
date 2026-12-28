/** 규격 계산 · 품목 목록 · 견적 계산 화면 나란히 열기가 옛 스크립트와 같게 움직이는지 본다. */
import './company-words';
import { describe, expect, it } from 'vitest';
import { isLahomOrderer } from '../../../frontend/order_edit/items/catalog';
import { ANSWERS, asked, later, opened, page, rowHtml, same } from './e5b-both';
import type { RowValues, Tool } from './e5b-both';

const put = (row: HTMLElement, field: string, value: string, kind = 'input') => {
  const cell = row.querySelector<HTMLInputElement>(`[data-erp="${field}"]`)!;
  cell.value = value;
  cell.dispatchEvent(new Event(kind, { bubbles: true }));
};
const trigger = async (row: HTMLElement, field: string) => {
  const cell = row.querySelector(`[data-erp="${field}"]`)!;
  cell.parentElement!.querySelector('button')!.click();
  await later();
};

const lastOf = <T,>(list: T[]): T => list[list.length - 1]!;

describe('규격 계산', () => {
  it('적힌 값으로 제품 번호 · 폭 · 금액 · 옵션 줄을 낸다', async () => {
    const rows: RowValues[] = [
      { product_name: '라홈 슬라이딩 장', spec_width: '5700(2402+1864+1638)', price: '1,200,000원', option_detail: '거울, 거울, 상담, 손글씨, 추가 › 조명', internal: '서랍 2단, 상담, 바지 걸이, 반품' },
      { product_name: '피닉스바붙박이', spec_width: '1200.6+300', price: '', option_detail: '반품, 내부구성 > 반품, 기타옵션' },
      { product_name: '여닫이', spec_width: '', price: 'abc', option_detail: '' },
      { product_name: '없는 제품', spec_width: '폭', price: '500' },
      { product_name: '', spec_width: '(100)', price: '-3' },
      { product_name: '숫자 아님', spec_width: '10', price: '7' },
    ];
    const seen = await same(page(rows), () => {});
    expect(seen).toContain('"total_price":1200000');
    expect(seen).toContain('"width_mm":5700');
    expect(seen).toContain('"width_mm":1501');
    expect(seen).toContain('"quantity":2');
  });

  it('제품명을 바꾸면 손잡이를 채우고, 옵션 · 내부 칸을 고치면 다시 읽는다', async () => {
    const seen = await same(page([{ handle: '원래' }, {}]), async (t: Tool) => {
      const [first, second] = t.rows() as [HTMLElement, HTMLElement];
      for (const name of ['라홈 슬라이딩 장', '피닉스바 붙박이', '푸쉬 수납장', '여닫이', '모름', '']) {
        put(first, 'product_name', name);
        t.shot(name);
      }
      put(first, 'product_name', '푸쉬 수납장', 'change');
      put(second, 'product_name', '여닫이', 'change');
      put(second, 'option_detail', '거울, 서랍 2단, 서랍2단');
      t.shot('옵션');
      put(second, 'internal', '서랍 2단, 서랍 2단, 거울');
      put(second, 'color', '거울');
      second.dispatchEvent(new Event('input', { bubbles: true }));
    });
    expect(seen).toContain('"product_id":9');
    expect(seen).toContain('"quantity":4');
  });

  it('저장돼 있던 계산 정보를 읽어 들인다', async () => {
    const items = [
      undefined, {}, { pricing: 'x' }, { pricing: {} }, { pricing: { product_id: 5, option_rows: [{ name: 'a', price: 1, quantity: 1 }] } },
      { pricing: { enabled: false, product_id: 5 } }, { pricing: { product_id: 0, option_rows: 'x' } },
    ];
    await same(page([]), async (t) => {
      t.calc().enhanceItemRow(null);
      const list = document.querySelector('#erp-items')!;
      for (const item of items) {
        list.insertAdjacentHTML('beforeend', rowHtml({ product_name: '여닫이' }));
        t.calc().enhanceItemRow(lastOf(t.rows()), item);
        t.shot('받기 전');
        await later();
        t.calc().enhanceItemRow(lastOf(t.rows()), item);
      }
    });
  });

  it('상담이라는 옵션이 있고 내부 칸에 카테고리까지 적어도 같다', async () => {
    const options = [{ name: '상담', price: 100 }, { name: '서랍 2단', price: 30000 }];
    const answers = { ...ANSWERS, '/categories': { success: true, categories: [{ name: '내부구성', options }] } };
    const rows = [{ internal: '내부구성 > 서랍 2단, 상담, 상담', option_detail: '상담' }];
    const seen = await same(page(rows), async (t) => {
      const [row] = t.rows() as [HTMLElement];
      for (const field of ['internal', 'option_detail']) {
        await trigger(row, field);
        const groups = lastOf(opened).groups as { items: { payload: unknown }[] }[];
        lastOf(opened).onConfirm!(groups.flatMap((g) => g.items.map((i) => i.payload)));
        t.shot(field);
      }
    }, { answers });
    expect(seen).toContain('"name":"내부구성 > 서랍 2단"');
  });

  it('저장된 주문 정보를 받으면 그 발주사 이름으로 가린다', () => {
    const cases = [
      { parties: { orderer: '라홈' } }, { parties: { orderer: { name: '라홈' } } },
      { parties: { orderer: { value: '라홈' } } }, { parties: { orderer: '한샘' } }, { parties: {} }, {},
    ];
    expect(cases.map((data) => isLahomOrderer(data))).toEqual([true, true, true, false, false, false]);
  });

  it('고르는 창에 넘기는 목록과 고른 뒤의 칸이 같다', async () => {
    const rows = [{ option_detail: '거울, 거울, 상담, 손글씨, 조명, 추가>조명', internal: '서랍 2단, 상담, 서랍2단, 손글씨, 거울', color: '오크' }];
    const seen = await same(page(rows), async (t) => {
      const [row] = t.rows() as [HTMLElement];
      for (const field of ['product_name', 'color', 'handle', 'misc']) {
        await trigger(row, field);
        lastOf(opened).onPick!(field === 'color' ? '12' : '푸쉬 수납장');
        t.shot(field);
      }
      for (const field of ['option_detail', 'internal']) {
        await trigger(row, field);
        const groups = lastOf(opened).groups as { items: { payload: unknown }[] }[];
        const all = groups.flatMap((g) => g.items.map((i) => i.payload));
        lastOf(opened).onConfirm!(all.slice(0, 3));
        t.shot(field);
        await trigger(row, field);
        lastOf(opened).onConfirm!([]);
        t.shot(`${field} 비움`);
      }
      put(row, 'color', '');
      await trigger(row, 'color');
    });
    expect(seen).toContain('1,200,000원');
    expect(seen).toContain('"제품 선택"');
  });

  it('칸이 없는 줄도 넘어간다', async () => {
    await same('<input id="erp-orderer" value="라홈"><div id="erp-items"><div class="erp-item-row"><textarea data-erp="internal"></textarea></div><div class="erp-item-row"></div></div>', async (t) => {
      await trigger(t.rows()[0]!, 'internal');
      lastOf(opened).onConfirm!([{ name: '서랍 2단', token: '내부구성 > 서랍 2단' }]);
    });
  });

  it('고르는 창이 없으면 눌러도 아무것도 받지 않는다', async () => {
    await same(page([{}]), async (t) => {
      for (const field of ['product_name', 'color', 'internal', 'option_detail']) await trigger(t.rows()[0]!, field);
    }, { picker: false });
  });

  it('발주사에 따라 켜고 끈다', async () => {
    const html = '<input type="checkbox" id="erp-orderer-direct"><select id="erp-orderer-select"><option value="한샘" selected></option><option value="라홈"></option></select>'
      + page([{ product_name: '여닫이', price: '10' }], '라홈');
    await same(html, async (t) => {
      const select = document.querySelector('select')!;
      select.value = '라홈';
      t.calc().refreshForOrderer({});
      t.shot('라홈');
      await later();
      select.value = '한샘';
      t.shot('다시 한샘');
      const direct = document.querySelector<HTMLInputElement>('#erp-orderer-direct')!;
      direct.checked = true;
      t.shot('직접 입력');
      select.remove();
      direct.checked = false;
      t.calc().refreshForOrderer();
      document.querySelector('#erp-orderer')!.remove();
      t.shot('없음');
    });
  });

  it.each([false, undefined])('기능을 끄면(%s) 아무것도 붙이지 않는다', async (flag) => {
    await same(page([{}]), (t) => {
      t.calc().enhanceItemRow(t.rows()[0]!, {});
      t.calc().refreshForOrderer(document);
    }, { flag });
    expect(asked).not.toContain('요청');
  });

  it('문서를 읽는 중이면 다 읽은 뒤에 꾸민다', async () => {
    const seen = await same(page([{}]), (t) => {
      t.shot('전');
      document.dispatchEvent(new Event('DOMContentLoaded'));
    }, { loading: true });
    expect(seen).toContain('erp-calc-trigger');
  });

  const broken = [
    Object.fromEntries(Object.keys(ANSWERS).map((k) => [k, new Error('끊김')])),
    Object.fromEntries(Object.keys(ANSWERS).map((k) => [k, { success: false, ...(ANSWERS[k] as object), ok: 0 }])),
    Object.fromEntries(Object.keys(ANSWERS).map((k) => [k, { success: false }])),
    { '/products': { success: true, products: 'x' }, '/spec-field-presets': { success: true }, '/categories': { success: true, categories: 'x' } },
    {},
  ];
  it.each(broken.map((answers, at) => [at, answers]))('목록을 못 받아도(%i) 같다', async (_at, answers) => {
    await same(page([{ product_name: '여닫이', option_detail: '거울', internal: '서랍 2단' }]), async (t) => {
      const [row] = t.rows() as [HTMLElement];
      for (const field of ['product_name', 'color', 'internal', 'option_detail']) await trigger(row, field);
    }, { answers });
  });

  it('화면을 갈아 끼워도 받아 둔 목록을 이어 쓰고 새 줄을 꾸민다', async () => {
    const seen = await same(page([{ product_name: '여닫이' }]), async (t) => {
      await t.swap(page([{ product_name: '푸쉬 수납장', price: '3' }]));
      await trigger(t.rows()[0]!, 'product_name');
    });
    expect(seen.match(/\["요청","\/api\/wdcalculator\/products"/g)!.length).toBeGreaterThan(0);
    expect(asked.filter((a) => (a as string[])[0] === '요청')).toHaveLength(3);
  });
});
