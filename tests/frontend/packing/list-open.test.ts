import { expect, it } from 'vitest';
import { textOf } from '../support/screen';
import { click, ok, refuse, remove, same, sentOf, together } from './packing-screen';
import { DONE, ITEMS, LEAVE } from './list-data';

const PATH = '/api/erp/shipment/packing/';

it('목록 창을 열면 옛것처럼 불러오는 중을 보이고 항목 줄 · 합계 · 배지를 그린다', async () => {
  const seen = await same({ answers: [ok({ items: ITEMS })], steps: [click('#list1')] });
  expect(sentOf(seen)).toEqual([['GET', `${PATH}101?date=2026-05-03`, null]]);
  expect(seen.shots[0]?.[0].html).toContain('foms-packing-skeleton');
  expect(textOf(document, '[data-foms-packing-count]')).toBe('2 / 4');
  expect(textOf(document, '#list1 [data-foms-packing-badge]')).toBe('2/4');
  expect(document.querySelectorAll('.foms-packing-row')).toHaveLength(4);
});

it('날짜가 없는 단추로 열면 주소에 날짜를 붙이지 않고 서버가 준 개수를 그대로 적는다', async () => {
  const seen = await same({ answers: [ok({ items: ITEMS, total: 9, checked_count: 9, can_check: ['1공장'] })], steps: [click('#list2')] });
  expect(sentOf(seen)).toEqual([['GET', `${PATH}1%200%2F2`, null]]);
  expect(textOf(document, '[data-foms-packing-count]')).toBe('9 / 9');
});

it.each([['빈 답', {}], ['자료 없는 답', null], ['항목이 빈 답', { items: [] }]])('%s이 와도 옛것과 같은 창이 된다', async (_name, data) => {
  await same({ answers: [ok(data)], steps: [click('#list1')] });
  expect(document.querySelectorAll('.foms-packing-row')).toHaveLength(0);
});

it('볼 수만 있는 사람에게는 옛것처럼 체크 칸과 단추를 막고 항목 추가 칸을 감춘다', async () => {
  await same({ answers: [ok({ items: DONE, can_check: [] })], steps: [click('#list1'), click(LEAVE)] });
  expect(document.querySelector('[data-foms-packing-add]')?.classList.contains('d-none')).toBe(true);
  expect(document.querySelector('.foms-packing-row [data-foms-packing-issue-toggle]')).toBeNull();
});

it.each([
  ['거절', refuse('주문이 없습니다.', 404), '주문이 없습니다.'],
  ['끊김', 'cut' as const, '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'],
  ['글이 아닌 답', [502, '<html>'] as [number, string], '요청에 실패했습니다.'],
])('열다가 못 읽으면(%s) 옛것과 같은 오류 글을 적고, 다시 열면 지운다', async (_name, answer, text) => {
  const seen = await same({ answers: [answer, ok({ items: ITEMS })], steps: [click('#list1'), click('#list2')] });
  expect(seen.shots[0]?.[1].html).toContain(text);
  expect(textOf(document, '[data-foms-packing-error]')).toBe('');
});

it.each([['답', ok({ items: ITEMS })], ['실패', refuse()]])('다른 주문을 이어서 열면 앞 주문의 %s은 버린다', async (_name, late) => {
  await same({ answers: [late, ok({ items: DONE })], steps: [together(click('#list1'), click('#list2'))] });
  expect(textOf(document, '[data-foms-packing-count]')).toBe('2 / 2');
  expect(textOf(document, '#list1 [data-foms-packing-badge]')).toBe('');
});

it('주문 번호가 없는 단추와 상관없는 단추는 옛것처럼 창을 열지 않는다', async () => {
  const seen = await same({ answers: [], steps: [click('#list3'), click('#other')] });
  expect(sentOf(seen)).toEqual([]);
});

it('부트스트랩이나 창이 없는 화면에서도 옛것과 똑같이 움직인다', async () => {
  const seen = await same({ noBootstrap: true, answers: [ok({ items: ITEMS })], steps: [click('#list1')] });
  expect(seen.log.some(([kind]) => kind === 'show')).toBe(false);
  await same({ answers: [], steps: [remove('[data-foms-packing-sheet]'), click('#list1')] });
});

it('창의 칸이 하나씩 빠진 화면에서도 옛것과 똑같이 그린다', async () => {
  const parts = ['subtitle', 'departed', 'count', 'done', 'loading', 'error', 'list', 'issue-template', 'add', 'depart', 'depart-label', 'badge'];
  for (const part of parts) {
    await same({ answers: [ok({ items: DONE }), refuse()], steps: [remove(`[data-foms-packing-${part}]`), click('#list1'), click('#list2')] });
  }
});

it('영어 보기에서는 옛것처럼 사람이 적은 글에 번역하지 말라는 표시를 달고 24시로 적는다', async () => {
  await same({ english: true, answers: [ok({ items: ITEMS })], steps: [click('#list1')] });
  const meta = document.querySelector('.foms-packing-row__meta');
  expect(meta?.getAttribute('translate')).toBe('no');
  expect(meta?.textContent).toBe('시험직원 · 2026. 5. 3. 15:04');
});

it('스크립트를 두 번 실어도 옛것처럼 한 번만 묶는다', async () => {
  const seen = await same({ twice: true, answers: [], steps: [] });
  expect(seen.log).toEqual([
    ['listen', 'click', true], ['listen', 'change', false], ['listen', 'submit', false],
    ['listen', 'click', false], ['listen', 'change', false], ['listen', 'submit', false], ['listen', 'keydown', false],
  ]);
});
