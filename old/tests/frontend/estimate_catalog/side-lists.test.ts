/** 현장 스펙 프리셋과, 계산기에 없는 가구 목록을 옛 화면과 새 화면에서 견준다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { FAILURES, ODD, only, PRODUCTS } from './samples';
import { MISSING_URL, openTwin, press, type Side } from './twin';

const URL = '/api/wdcalculator/spec-field-presets';
const COLOR = '[data-spec-field=color]';
const PRESETS = { color: [{ id: 1, name: '화이트' }, { id: 2, name: ODD }], handle: [{ id: 'a/b', name: '히든' }], inner: [{ id: 9, name: '안 보임' }] };
const chip = (id: number | string) => `[data-preset-id="${id}"] .spec-preset-del-btn`;

function put(name: string) {
  return (side: Side) => {
    side.document.querySelector<HTMLInputElement>(`${COLOR} input`)!.value = name;
    press(side, `${COLOR} .spec-preset-add-btn i`);
  };
}

const focused = (side: Side) => side.document.activeElement === side.document.querySelector(`${COLOR} input`);

beforeEach(() => {
  for (const name of ['log', 'warn', 'error'] as const) vi.spyOn(console, name).mockImplementation(() => undefined);
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('프리셋', () => {
  it('더하면 받은 목록으로 다시 그리고 칸을 비운다', async () => {
    const { both, old, fresh } = await openTwin({
      presets: PRESETS,
      answer: () => ({ json: { success: true, spec_field_presets: { color: [...PRESETS.color, { id: 3, name: '베이지' }] } } }),
    });
    expect(await both(put(' 베이지 '))).toEqual([
      `요청 POST ${URL} {"Content-Type":"application/json"}  {"field":"color","name":"베이지"}`,
      '토스트 [toast bg-success text-white] 프리셋이 추가되었습니다.',
    ]);
    expect([focused(old), focused(fresh)]).toEqual([true, true]);
  });

  it('엔터로도 더하고, 다른 글쇠와 빈칸은 보내지 않는다', async () => {
    const { both } = await openTwin({ presets: PRESETS, answer: () => ({ json: { success: true } }) });
    const strike = (key: string, name: string) => (side: Side) => {
      const input = side.document.querySelector<HTMLInputElement>(`${COLOR} input`)!;
      input.value = name;
      const event = new side.window.KeyboardEvent('keydown', { key, bubbles: true, cancelable: true });
      input.dispatchEvent(event);
      side.log.push(`막음 ${event.defaultPrevented}`);
    };
    expect(await both(strike('a', '가'))).toEqual(['막음 false']);
    expect(await both(strike('Enter', ' '))).toEqual(['토스트 [toast bg-danger text-white] 값을 입력해주세요.', '막음 true']);
    expect(await both(strike('Enter', '가'))).toHaveLength(3);
  });

  it('같은 값을 넣어 서버가 거절하면 그 글을 띄우고 칸은 그대로 둔다', async () => {
    const { both } = await openTwin({ presets: PRESETS, answer: () => ({ status: 400, json: { success: false, message: '이미 있는 값입니다.' } }) });
    expect((await both(put('화이트')))[1]).toBe('토스트 [toast bg-danger text-white] 이미 있는 값입니다.');
  });

  it.each(FAILURES)('실패하면(%s) 더하기도 지우기도 같은 글로 알리고 되돌린다', async (_, reply) => {
    const { both } = await openTwin({ presets: PRESETS, answer: () => reply });
    expect((await both(put('가')))[1]).toContain('bg-danger');
    expect((await both((side) => press(side, chip(1))))[2]).toContain('bg-danger');
  });

  it('더하거나 지우는 동안의 모습이 같다', async () => {
    const { both, fresh } = await openTwin({ presets: PRESETS, answer: () => new Promise(() => undefined) });
    await both(put('가'));
    expect(fresh.document.querySelector(`${COLOR} .spec-preset-add-btn`)).toMatchObject({ disabled: true });
    await both((side) => press(side, chip(2)));
    expect(fresh.document.querySelectorAll('.is-deleting')).toHaveLength(1);
  });

  it('지우면 조각이 사라지고, 마지막이면 없다는 글이 나온다', async () => {
    const { both } = await openTwin({ presets: PRESETS });
    expect(await both((side) => press(side, chip(2)))).toEqual([
      `확인 "${ODD}" 프리셋을 삭제하시겠습니까?`,
      `요청 DELETE ${URL}/color/2 {}  `,
      '토스트 [toast bg-success text-white] 프리셋이 삭제되었습니다.',
    ]);
    await both((side) => press(side, chip(1)));
    expect((await both((side) => press(side, chip('a/b'))))[1]).toContain('/handle/a%2Fb');
  });

  it('취소하거나 번호가 비었거나 다른 곳을 누르면 보내지 않는다', async () => {
    const { both } = await openTwin({ presets: { color: [{ id: 1, name: '가' }, { id: '', name: '나' }] }, confirm: false });
    expect(await both((side) => press(side, chip(1)))).toHaveLength(1);
    expect(await both((side) => press(side, chip('')))).toEqual([]);
    expect(await both((side) => press(side, `${COLOR} label`))).toEqual([]);
  });
});

describe('계산기에 없는 가구', () => {
  const items = [
    { name: ODD, count: 3, last_date: '2026-01-02', in_calculator: false },
    { name: '있는 장', count: 1, last_date: null, in_calculator: true },
  ];

  it('목록을 그리고, 누르면 고치던 제품을 비운 뒤 이름을 채운다', async () => {
    const { both, old, fresh } = await openTwin({ admin: true, products: PRODUCTS, answer: only(`GET ${MISSING_URL}`, { json: { success: true, data: { items } } }) });
    expect(fresh.log).toEqual([`요청 GET ${MISSING_URL} {"Accept":"application/json"} same-origin `]);
    expect(fresh.document.querySelectorAll('#missingProductsBody tr')).toHaveLength(2);
    await both((side) => press(side, '.edit-product-btn'));
    expect(await both((side) => press(side, '#missingProductsBody button'))).toEqual(['스크롤 productForm {"behavior":"smooth"}']);
    expect(fresh.document.getElementById('productName')).toMatchObject({ value: ODD });
    expect([old, fresh].map(({ document: page }) => page.activeElement?.id)).toEqual(['productName', 'productName']);
  });

  it.each([...FAILURES, ['빈 목록', { json: { success: true, data: { items: [] } } }], ['목록 없음', { json: { success: true } }]] as typeof FAILURES)(
    '못 읽으면(%s) 알리지 않고 숨긴 채 둔다', async (_, reply) => {
      const { fresh } = await openTwin({ admin: true, answer: () => reply });
      expect(fresh.log).toHaveLength(1);
      expect(fresh.document.getElementById('missingProductsCard')!.classList.contains('d-none')).toBe(true);
    },
  );

  it('관리자가 아니면 부르지 않는다', async () => {
    expect((await openTwin()).fresh.log).toEqual([]);
  });
});
