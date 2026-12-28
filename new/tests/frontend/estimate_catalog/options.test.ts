/** 추가 옵션 더하기 · 고치기 · 지우기를 옛 화면과 새 화면에 똑같이 시켜 견준다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { FAILURES, ODD, only, OPTIONS } from './samples';
import { openTwin, press, write, type Side } from './twin';

const URL = '/api/wdcalculator/additional-options/categories';
const SAVE = '#additionalOptionForm [type=submit]';
const edit = (id: number) => `.edit-additional-option-btn[data-option-id="${id}"]`;
const remove = (id: number) => `.delete-additional-option-btn[data-option-id="${id}"]`;

function save(category: string, name: string, price: string) {
  return (side: Side) => {
    write(side, { additionalOptionCategoryName: category, additionalOptionName: name, additionalOptionPrice: price });
    press(side, SAVE);
  };
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  for (const name of ['log', 'warn', 'error'] as const) vi.spyOn(console, name).mockImplementation(() => undefined);
});
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('옵션 더하기', () => {
  it.each([
    ['새 분류', '새 분류', `${URL} {"Content-Type":"application/json"}  {"name":"새 분류","options":[{"id":null,"name":"거울","price":12000}]}`],
    ['있던 분류', ' 서랍 ', `${URL}/10/options {"Content-Type":"application/json"}  {"id":null,"name":"거울","price":12000}`],
  ])('%s 에 넣고 1초 뒤 새로 고친다', async (_, category, request) => {
    const { both, wait } = await openTwin({ categories: OPTIONS });
    const news = await both(save(category, ' 거울 ', '12000'));
    expect(news[0]).toBe(`요청 POST ${request}`);
    expect(await wait(999)).toEqual([]);
    expect(await wait(1)).toEqual(['새로 고침']);
  });

  it('분류나 이름이 빈칸뿐이면 알리고, 0원은 받는다', async () => {
    const { both } = await openTwin();
    expect(await both(save('  ', '거울', '1'))).toEqual(['토스트 [toast bg-danger text-white] 카테고리·옵션명을 입력하고 가격은 0원 이상으로 입력해주세요.']);
    expect(await both(save('서랍', ' ', '1'))).toHaveLength(1);
    expect((await both(save('서랍', '거울', '0')))[0]).toContain('"price":0');
  });

  it.each(FAILURES)('실패하면(%s) 새 분류도 있던 분류도 같은 글로 알린다', async (_, reply) => {
    const { both, wait } = await openTwin({ categories: OPTIONS, answer: () => reply });
    for (const category of ['새 분류', '서랍']) expect((await both(save(category, '거울', '1')))[1]).toContain('bg-danger');
    expect(await wait(2000)).toEqual([]);
  });
});

describe('옵션 고치기', () => {
  it('칸을 채우고 옵션만 고친다', async () => {
    const { both, wait } = await openTwin({ categories: OPTIONS });
    expect(await both((side) => press(side, edit(2)))).toEqual(['스크롤 additionalOptionForm {"behavior":"smooth","block":"start"}']);
    await both((side) => press(side, edit(1)));
    const news = await both((side) => press(side, SAVE));
    expect(news[0]).toContain(`요청 POST ${URL}/10/options`);
    expect(news[0]).toContain('{"id":1,');
    expect(await wait(1000)).toEqual(['새로 고침']);
  });

  it('분류 이름도 바꾸면 분류를 먼저 보낸다', async () => {
    const { both, wait } = await openTwin({ categories: OPTIONS });
    await both((side) => press(side, edit(5)));
    const news = await both(save('새 이름', '큰 거울', '1'));
    expect(news.map((line) => line.split(' {')[0])).toEqual([
      `요청 POST ${URL}`, `요청 POST ${URL}/12/options`, '토스트 [toast bg-success text-white] 저장했습니다.',
    ]);
    expect(news[0]).toContain('{"id":12,"name":"새 이름"}');
    expect(await wait(1000)).toEqual(['새로 고침']);
  });

  it.each(FAILURES)('분류 이름 바꾸기가 실패하면(%s) 옵션은 보내지 않는다', async (_, reply) => {
    const { both } = await openTwin({ categories: OPTIONS, answer: () => reply });
    await both((side) => press(side, edit(5)));
    const news = await both(save('새 이름', '큰 거울', '1'));
    expect(news).toHaveLength(2);
    expect(news[1]).toContain('bg-danger');
  });

  it('분류 이름만 바뀌고 옵션이 실패하면, 다시 저장할 때 옵션만 보낸다', async () => {
    const { both } = await openTwin({ categories: OPTIONS, answer: only(`POST ${URL}/`, '끊김') });
    await both((side) => press(side, edit(5)));
    expect(await both(save('새 이름', '큰 거울', '1'))).toHaveLength(3);
    expect(await both((side) => press(side, SAVE))).toHaveLength(2);
  });

  it('초기화하면 새 옵션을 더하는 칸으로 돌아간다', async () => {
    const { both } = await openTwin({ categories: OPTIONS });
    await both((side) => press(side, edit(1)));
    await both((side) => press(side, '#resetAdditionalOptionFormBtn'));
    expect((await both(save('서랍', '거울', '1')))[0]).toContain('{"id":null');
  });
});

describe('찾지 못하는 옵션', () => {
  it.each([
    ['None', '1'], ['10', 'None'], ['', '1'], ['글자', '1'], ['99', '1'], ['11', '1'], ['10', '99'],
  ])('분류 %s · 옵션 %s 을 고치거나 지우면 같은 글로 알린다', async (categoryId, optionId) => {
    const { both } = await openTwin({ categories: OPTIONS });
    for (const button of ['.edit-additional-option-btn', '.delete-additional-option-btn']) {
      await both((side) => {
        Object.assign(side.document.querySelector<HTMLElement>(button)!.dataset, { categoryId, optionId });
        press(side, button);
      });
    }
  });

  it('글로 적힌 번호와 목록이 없는 분류도 같은 글로 알린다', async () => {
    const { both, old } = await openTwin({ categories: [{ id: '10', name: '글 번호', options: [{ id: 1, name: '가', price: 1 }] }, ...OPTIONS] });
    expect(await both((side) => press(side, edit(1)))).toHaveLength(1);
    expect(old.log).toHaveLength(1);
  });
});

describe('옵션 지우기', () => {
  it('묻고 지우고 1초 뒤 새로 고친다', async () => {
    const { both, wait } = await openTwin({ categories: OPTIONS, answer: () => ({ json: { success: true } }) });
    expect(await both((side) => press(side, remove(1)))).toEqual([
      `확인 정말 "서랍 > ${ODD}" 옵션을 삭제하시겠습니까?\n삭제된 옵션은 복구할 수 없습니다.`,
      `요청 DELETE ${URL}/10/options/1 {}  `,
      '토스트 [toast bg-success text-white] 옵션이 삭제되었습니다.',
    ]);
    expect(await wait(1000)).toEqual(['새로 고침']);
  });

  it('취소하면 보내지 않는다. 이름이 비면 이름 없이 묻는다', async () => {
    const { both } = await openTwin({ categories: [{ id: 1, name: '', options: [{ id: 1, name: '가', price: 0 }] }], confirm: false });
    expect(await both((side) => press(side, remove(1)))).toEqual(['확인 정말 이 옵션을 삭제하시겠습니까?\n삭제된 옵션은 복구할 수 없습니다.']);
  });

  it.each(FAILURES)('실패하면(%s) 알리고 단추를 되돌린다', async (_, reply) => {
    const { both, fresh } = await openTwin({ categories: OPTIONS, answer: () => reply });
    expect((await both((side) => press(side, remove(2)))).slice(-1)[0]).toContain('bg-danger');
    expect(fresh.document.querySelector(remove(2))).toMatchObject({ disabled: false });
  });
});
