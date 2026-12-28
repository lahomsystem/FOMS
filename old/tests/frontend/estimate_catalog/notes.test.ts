/** 비고 더하기 · 고치기 · 지우기와 다시 그린 표를 옛 화면과 새 화면에서 견준다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { CatalogCategory } from '../../../frontend/estimate_catalog/page-data';
import { FAILURES, NOTES, ODD, only } from './samples';
import { openTwin, press, write, type Answering, type Reply, type Side } from './twin';

const URL = '/api/wdcalculator/notes/categories';
const SAVE = '#notesCategoryForm [type=submit]';
const DELETE = '.delete-notes-option-btn';
const edit = (at: number) => `#notesCategoriesTableBody tr:nth-child(${at}) .edit-notes-option-btn`;
const remove = (at: number) => `#notesCategoriesTableBody tr:nth-child(${at}) ${DELETE}`;

/** 목록을 달라는 요청에 이 분류들을 준다. */
const listing = (categories: unknown, rest?: Answering): Answering => (request) => (
  request === `GET ${URL}` ? { json: { success: true, categories } } : rest?.(request));

function save(category: string, name: string) {
  return (side: Side) => {
    write(side, { notesCategoryName: category, notesOptionName: name });
    press(side, SAVE);
  };
}

const heads = (news: string[]) => news.map((line) => line.split(' {')[0]);

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  for (const name of ['log', 'warn', 'error'] as const) vi.spyOn(console, name).mockImplementation(() => undefined);
});
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('비고 더하기', () => {
  it.each([
    ['새 분류', '새 분류', '{"name":"새 분류","options":[{"id":null,"name":"주차"}]}', URL],
    ['있던 분류', ' 배송 ', '{"id":null,"name":"주차"}', `${URL}/20/options`],
  ])('%s 에 넣고, 목록을 받은 뒤 1초 뒤 새로 고친다', async (_, category, body, url) => {
    const { both, wait } = await openTwin({ notes: NOTES, answer: listing(NOTES) });
    const news = await both(save(category, ' 주차 '));
    expect(heads(news)).toEqual([`요청 POST ${url}`, '토스트 [toast bg-success text-white] 저장했습니다.', `요청 GET ${URL}`]);
    expect(news[0]).toContain(body);
    expect(await wait(999)).toEqual([]);
    expect(await wait(1)).toEqual(['새로 고침']);
  });

  it('빈칸뿐이면 알린다', async () => {
    const { both } = await openTwin();
    for (const [category, name] of [[' ', '주차'], ['배송', ' ']] as const) {
      expect(await both(save(category, name))).toEqual(['토스트 [toast bg-danger text-white] 모든 필드를 올바르게 입력해주세요.']);
    }
  });

  it.each(FAILURES)('실패하면(%s) 새 분류도 있던 분류도 저마다의 글로 알린다', async (_, reply) => {
    const { both, wait } = await openTwin({ notes: NOTES, answer: () => reply });
    for (const category of ['새 분류', '배송']) {
      const news = await both(save(category, '주차'));
      expect(news).toHaveLength(2);
      expect(news[1]).toContain('bg-danger');
    }
    expect(await wait(2000)).toEqual([]);
  });

  it.each(FAILURES)('저장은 됐는데 목록을 받지 못해도(%s) 새로 고칠지가 같다', async (_, reply) => {
    const { both, wait } = await openTwin({ notes: NOTES, answer: only('GET', reply) });
    await both(save('배송', '주차'));
    await wait(1000);
  });
});

describe('비고 고치기', () => {
  it.each([1, 2, 4, 5])('%i번째 줄을 고르고 이름만 고친다', async (at) => {
    const { both, wait } = await openTwin({ notes: NOTES, answer: listing(NOTES) });
    expect(await both((side) => press(side, edit(at)))).toEqual(['스크롤 notesCategoryForm {"behavior":"smooth","block":"start"}']);
    const id = [2, 1, null, 7, 8][at - 1];
    const news = await both((side) => {
      write(side, { notesOptionName: '고친 이름' });
      press(side, SAVE);
    });
    expect(news[0]).toContain(`{"id":${id},"name":"고친 이름"}`);
    expect(await wait(1000)).toEqual(['새로 고침']);
  });

  it('번호 없는 옛 비고는 고쳐도 새 비고로 더해진다', async () => {
    const { both } = await openTwin({ notes: NOTES });
    await both((side) => press(side, edit(3)));
    expect((await both((side) => press(side, SAVE)))[0]).toContain('{"id":null,"name":"번호 없음"}');
  });

  it.each([
    ['서버가 새 분류를 주면', { id: 20, name: '새 이름', options: [] }, 3],
    ['서버가 새 분류를 주지 않으면', undefined, 3],
  ])('분류 이름도 바꾼다. %s 다시 저장할 때 보내는 것도 같다', async (_, category, count) => {
    const answer: Answering = (request) => (request === `POST ${URL}` ? { json: { success: true, message: '고쳤습니다.', category } } : '끊김');
    const { both } = await openTwin({ notes: NOTES, answer });
    await both((side) => press(side, edit(1)));
    const news = await both(save('새 이름', '고친 이름'));
    expect(news).toHaveLength(count);
    expect(news[0]).toContain('{"id":20,"name":"새 이름"}');
    expect(news[1]).toContain(`${URL}/20/options`);
    expect(await both((side) => press(side, SAVE))).toHaveLength(category ? 2 : 3);
  });

  it.each(FAILURES)('분류 이름 바꾸기가 실패하면(%s) 비고는 보내지 않는다', async (_, reply) => {
    const { both } = await openTwin({ notes: NOTES, answer: () => reply });
    await both((side) => press(side, edit(1)));
    expect(await both(save('새 이름', '고친 이름'))).toHaveLength(2);
  });

  it('초기화하면 새 비고를 더하는 칸으로 돌아간다', async () => {
    const { both } = await openTwin({ notes: NOTES });
    await both((side) => press(side, edit(1)));
    await both((side) => press(side, '#resetNotesCategoryFormBtn'));
    expect((await both(save('배송', '주차')))[0]).toContain('{"id":null');
  });
});

describe('비고 지우기', () => {
  it('한 번 묻고 한 번 보낸 뒤 표를 다시 그린다. 새 줄도 고치고 지울 수 있다', async () => {
    const left: CatalogCategory[] = [{ id: 20, name: '배송', options: [{ id: 1, name: '사다리차' }, { name: '번호 없음' }] }, NOTES[1]!];
    const { both, wait } = await openTwin({ notes: NOTES, answer: listing(left, () => ({ json: { success: true } })) });
    expect(await both((side) => press(side, remove(4)))).toEqual([
      '확인 정말 "같은 이름" 비고 옵션을 삭제하시겠습니까?\n삭제된 옵션은 복구할 수 없습니다.',
      `요청 DELETE ${URL}/21/options/7 {}  `,
      '토스트 [toast bg-success text-white] 비고 옵션이 삭제되었습니다.',
      `요청 GET ${URL} {}  `,
    ]);
    expect(await wait(2000)).toEqual([]);
    await both((side) => press(side, `${edit(3)} i`));
    expect(await both((side) => press(side, `${remove(1)} i`))).toHaveLength(4);
  });

  it.each([1, 2, 3, 5])('%i번째 줄을 지우는 동안 잠기는 단추가 같다', async (at) => {
    const { both, fresh } = await openTwin({ notes: NOTES, answer: () => new Promise(() => undefined) });
    await both((side) => press(side, remove(at)));
    expect(fresh.document.querySelectorAll(`${DELETE}:disabled`)).toHaveLength(1);
  });

  it.each([[2, 0, 1], [3, 2, 3]])('번호가 0이거나 없는 %i번째 줄을 지우면 %i번으로 보내고 %i번째 단추가 잠긴다', async (at, sentId, locked) => {
    const notes = [{ id: 20, name: '배송', options: [{ id: 5, name: '가' }, { id: 0, name: '나' }, { name: '다' }] }];
    const { both, fresh } = await openTwin({ notes, answer: () => new Promise(() => undefined) });
    expect((await both((side) => press(side, remove(at))))[1]).toContain(`${URL}/20/options/${sentId} `);
    expect(fresh.document.querySelector(remove(locked))).toMatchObject({ disabled: true });
  });

  it('취소하면 보내지 않는다', async () => {
    const { both } = await openTwin({ notes: NOTES, confirm: false });
    expect(await both((side) => press(side, remove(1)))).toHaveLength(1);
  });

  it.each(FAILURES)('실패하면(%s) 알리고 단추를 되돌린다', async (_, reply) => {
    const { both, fresh } = await openTwin({ notes: NOTES, answer: () => reply });
    expect((await both((side) => press(side, remove(2)))).slice(-1)[0]).toContain('bg-danger');
    expect(fresh.document.querySelectorAll(`${DELETE}:disabled`)).toHaveLength(0);
  });

  it.each(FAILURES)('지운 뒤 목록을 받지 못하면(%s) 같은 글로 알린다', async (_, reply) => {
    const { both } = await openTwin({ notes: NOTES, answer: only('GET', reply) });
    const news = await both((side) => press(side, remove(2)));
    expect(news.slice(-1)[0]).toContain('목록을 불러오는 중 오류가 발생했습니다: ');
  });

  it.each([
    ['아무것도 없음', []],
    ['분류 자리가 비었음', null],
    ['번호 없는 비고뿐', [{ id: 20, name: '배송', options: [{ name: '번호 없음' }] }]],
    ['이름 없는 비고와 빈 분류', [null, { id: null, name: null, options: [{ id: 1, name: '' }, null, { id: 3, name: ODD }] }, { id: 9, name: '빈 분류', options: null }]],
  ])('다시 받은 목록이 %s 이어도 같은 것을 그린다', async (_, categories) => {
    const { both } = await openTwin({ notes: NOTES, answer: listing(categories) });
    await both((side) => press(side, remove(1)));
  });

  it('둘을 잇달아 지울 때 늦게 온 답이 빈 표를 다시 채워도 같다', async () => {
    const waiting: ((reply: Reply) => void)[] = [];
    const { both } = await openTwin({ notes: NOTES, answer: (request) => (
      request.startsWith('GET') ? new Promise((done) => { waiting.push(done); }) : undefined) });
    await both((side) => { press(side, remove(1)); press(side, remove(2)); });
    expect(waiting).toHaveLength(4);
    for (const [at, categories] of [[1, []], [0, NOTES]] as const) {
      await both(() => undefined);
      waiting[at]!({ json: { success: true, categories } });
      waiting[at + 2]!({ json: { success: true, categories } });
    }
    await both(() => undefined);
  });
});

describe('찾지 못하는 비고', () => {
  const changes: Record<string, string>[] = [
    { categoryId: 'None' }, { categoryId: '' }, { categoryId: '글자' }, { categoryId: '99' }, { categoryId: '22' },
    { optionId: '99' }, { optionId: '99', optionIndex: '1' }, { optionId: '', optionIndex: '1' }, { optionId: '', optionIndex: '1', optionName: '' },
    { optionId: '99', optionIndex: '9' }, { optionId: '99', optionIndex: '', optionName: '사다리차' }, { optionId: '1', optionIndex: '', optionName: '' },
    { optionId: '99', optionIndex: '9', optionName: '없는 이름' }, { optionIndex: '2', optionName: '' }, { optionId: '', optionIndex: '', optionName: '번호 없음' },
    { optionIndex: '글자' }, { optionId: '99', optionIndex: '3', optionName: '' }, { categoryName: '' },
  ];

  it.each(changes)('단추에 적힌 것이 %o 이면 고치기와 지우기가 같다', async (change) => {
    const notes = [{ ...NOTES[0]!, options: [...NOTES[0]!.options!, { id: '글자', name: '이상한 번호' }] }, NOTES[1]!, { id: 22, name: '목록 없음', options: null }];
    const { both } = await openTwin({ notes });
    for (const button of [edit(1), remove(1)]) {
      await both((side) => {
        Object.assign(side.document.querySelector<HTMLElement>(button)!.dataset, change);
        press(side, button);
      });
    }
    await both((side) => press(side, SAVE));
  });
});
