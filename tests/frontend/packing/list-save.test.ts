import { expect, it } from 'vitest';
import type { Answer } from './packing-screen';
import { need, textOf } from '../support/screen';
import { ADD, DONE, ITEMS, LEAVE } from './list-data';
import { click, fill, ok, refuse, remove, same, sentOf, submit, together, wait } from './packing-screen';

const START = ok({ items: ITEMS });
const FULL = ok({ items: DONE });
const LEFT = { items: DONE, departed_at: '2026-05-03T18:20:00+09:00', departed_by_name: '시험직원' };
const check = (key: string) => click(`[data-key="${key}"] input`);
const issue = (key: string, part: string) => click(`[data-key="${key}"] [data-foms-packing-issue-${part}]`);
const bodies = (sent: unknown[]) => (sent as unknown[][]).slice(1).map(([, , body]) => body);

it('항목을 체크하고 풀면 옛것과 같은 요청을 보내고 받은 값으로 다시 그린다', async () => {
  const seen = await same({ answers: [START, ok({ items: ITEMS, total: 4, checked_count: 3 }), START], steps: [click('#list1'), check('b'), check('a')] });
  expect(bodies(sentOf(seen))).toEqual([{ updates: [{ key: 'b', checked: true }] }, { updates: [{ key: 'a', checked: false }] }]);
});

it.each<[string, Answer, string]>([
  ['거절', refuse('이미 출발했습니다.'), '이미 출발했습니다.'],
  ['message 로 온 거절', [200, { success: false, message: '권한 없음' }], '권한 없음'],
  ['객체로 온 거절', refuse({ code: 'X' }, 400), '요청에 실패했습니다.'],
  ['글이 아닌 답', [502, '<html>'], '요청에 실패했습니다.'],
  ['끊김', 'cut', '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'],
])('체크를 저장하지 못하면(%s) 옛것처럼 체크를 되돌리고 까닭을 적는다', async (_name, answer, text) => {
  await same({ answers: [START, answer], steps: [click('#list1'), check('b')] }, text);
  expect(need<HTMLInputElement>(document, '[data-key="b"] input').checked).toBe(false);
  expect(need(document, '[data-key="b"]').classList.contains('foms-packing-row--checked')).toBe(false);
  expect(textOf(document, '[data-foms-packing-error]')).toBe(text);
});

it('답이 오기 전에 같은 줄을 두 번 누르고 둘 다 저장하지 못하면 옛것처럼 저장된 모습으로 되돌린다', async () => {
  await same({ answers: [START, 'cut', 'cut'], steps: [click('#list1'), together(check('b'), check('b'))] }, '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.');
  expect(need<HTMLInputElement>(document, '[data-key="b"] input').checked).toBe(false);
  expect(need(document, '[data-key="b"]').classList.contains('foms-packing-row--checked')).toBe(false);
});

it('저장은 옛것처럼 공용 저장 함수로 보내고 읽기는 그냥 읽는다', async () => {
  const seen = await same({ writer: true, answers: [START, START], steps: [click('#list1'), check('b')] });
  expect(seen.log.map(([kind]) => kind).filter((kind) => String(kind).includes('etch'))).toEqual(['fetch', 'fomsWriteFetch']);
});

it('누락 까닭을 펴고 고르고 거두는 일이 옛것과 같다', async () => {
  const seen = await same({
    answers: [START, START, START, refuse()],
    steps: [click('#list1'), issue('a', 'toggle'), issue('a', 'toggle'), issue('a', 'toggle'), issue('a', 'chip="missing"'),
      issue('b', 'chip="damaged"'), issue('a', 'chip="short"')],
  });
  expect(bodies(sentOf(seen))).toEqual([
    { updates: [{ key: 'a', issue: 'missing' }] }, { updates: [{ key: 'b', issue: null }] }, { updates: [{ key: 'a', issue: 'short' }] },
  ]);
});

it('항목을 추가하면 옛것처럼 한 번만 보내고 칸을 비운다', async () => {
  const seen = await same({
    answers: [START, START, START],
    steps: [click('#list1'), fill(ADD, { label: '  상판  ', qty: '3' }), together(submit(ADD), submit(ADD)), fill(ADD, { label: '유리', qty: '-2' }), submit(ADD)],
  });
  expect(bodies(sentOf(seen))).toEqual([{ add: { label: '상판', qty: 3 } }, { add: { label: '유리', qty: 1 } }]);
  expect(need<HTMLInputElement>(document, `${ADD} [name="label"]`).value).toBe('');
});

it('추가할 이름이 비었으면 옛것처럼 보내지 않고, 저장하지 못하면 적은 글을 남긴다', async () => {
  const seen = await same({
    answers: [START, refuse()],
    steps: [click('#list1'), fill(ADD, { label: '   ' }), submit(ADD), fill(ADD, { label: '상판', qty: '' }), submit(ADD)],
  });
  expect(bodies(sentOf(seen))).toEqual([{ add: { label: '상판', qty: 1 } }]);
  expect(need<HTMLInputElement>(document, `${ADD} [name="label"]`).value).toBe('상판');
});

it('추가 칸의 일부가 없는 화면에서도 옛것과 똑같이 보낸다', async () => {
  for (const name of ['[name="qty"]', '[type="submit"]', '[name="label"]']) {
    await same({
      answers: name.includes('label') ? [START] : [START, START],
      steps: [remove(`${ADD} ${name}`), click('#list1'), () => { document.querySelectorAll<HTMLInputElement>(`${ADD} [name="label"]`).forEach((node) => { node.value = '상판'; }); }, submit(ADD)],
    });
  }
});

it('출발 보고는 옛것처럼 두 번 눌러야 나가고 보고한 때와 직원을 적는다', async () => {
  const seen = await same({ answers: [FULL, ok(LEFT)], steps: [click('#list1'), click(LEAVE), click(LEAVE), click(LEAVE)] });
  expect(seen.shots[1]?.[0].html).toContain('한 번 더 탭해 확정');
  expect(seen.shots[2]?.[0].html).toContain('보고 중...');
  expect(bodies(sentOf(seen))).toEqual([{ departed: true }]);
  expect(textOf(document, LEAVE)).toBe('출발 보고 완료');
  expect(textOf(document, '[data-foms-packing-departed]')).toContain('시험직원');
});

it('영어 보기에서는 출발 보고한 직원 이름을 옛것처럼 따로 담는다', async () => {
  await same({ english: true, answers: [ok(LEFT)], steps: [click('#list1')] });
  expect(textOf(document, '[data-foms-packing-departed] [translate="no"]')).toBe('· 시험직원');
});

it('보고한 때를 읽을 수 없거나 직원 이름이 없어도 옛것과 같은 글을 적는다', async () => {
  await same({ answers: [ok({ ...LEFT, departed_at: '엉터리', departed_by_name: null }), ok({ ...LEFT, departed_by_name: '' })], steps: [click('#list1'), click('#list2')] });
});

it('확인을 묻고 정해진 시간이 지나면 옛것처럼 처음 글로 돌아간다', async () => {
  const seen = await same({ answers: [FULL], steps: [click('#list1'), click(LEAVE), wait(3199), wait(1), click(LEAVE)] });
  expect(seen.shots[2]?.[1].html).toContain('한 번 더 탭해 확정');
  expect(seen.shots[3]?.[1].html).not.toContain('한 번 더 탭해 확정');
  expect(sentOf(seen)).toHaveLength(1);
});

it('출발 보고를 저장하지 못하면 옛것처럼 다시 누를 수 있게 되돌린다', async () => {
  await same({ answers: [FULL, refuse(), 'cut'], steps: [click('#list1'), click(LEAVE), click(LEAVE), click(LEAVE), click(LEAVE)] });
  expect(need<HTMLButtonElement>(document, LEAVE).disabled).toBe(false);
});

it('저장하는 사이 다른 주문을 열면 앞 주문의 답과 오류를 옛것처럼 버린다', async () => {
  for (const late of [START, refuse()]) {
    await same({ answers: [START, late, FULL], steps: [click('#list1'), together(check('b'), click('#list2'))] });
    expect(textOf(document, '[data-foms-packing-error]')).toBe('');
  }
});
