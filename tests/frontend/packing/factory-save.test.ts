import { expect, it } from 'vitest';
import { need, textOf } from '../support/screen';
import { ALL_CHECKED, DEPARTED, FORM, LIST, LOADED, ONLY_SECOND, answer, check, group, issue, load } from './factory-data';
import { click, fill, ok, refuse, same, savedBodies, sentOf, submit, together, wait } from './packing-screen';
import type { Answer, Step } from './packing-screen';

const ERROR = '[data-pf-error]';
const OPEN = click('#split1');

it('줄을 체크하고 풀면 옛것과 같은 요청을 보내고 받은 값으로 다시 그린다', async () => {
  const seen = await same({ writer: true, answers: [answer(), answer(ALL_CHECKED), answer()], steps: [OPEN, check('b'), check('a')] });
  expect(savedBodies(seen)).toEqual([{ updates: [{ key: 'b', checked: true }] }, { updates: [{ key: 'a', checked: false }] }]);
  expect(seen.log.filter(([kind]) => kind === 'fomsWriteFetch')).toHaveLength(2);
});

it.each<[string, Answer, Answer, string]>([
  ['거절', refuse(), answer(ONLY_SECOND), '못 합니다'],
  ['거절되고 다시 읽기도 못함', refuse('막혔습니다', 403), refuse('고장', 500), '막혔습니다'],
  ['거절되고 이제 공장마다 나누지 않음', refuse(), LIST, '못 합니다'],
  ['message 로 온 거절', [200, { success: false, message: '권한 없음' }], answer(), '권한 없음'],
  ['글이 아닌 답', [502, '<html>'], answer(), '요청에 실패했습니다.'],
  ['끊김', 'cut', 'cut', '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'],
])('체크를 저장하지 못하면(%s) 옛것처럼 다시 읽어 그리고 까닭을 적는다', async (_name, answered, again, text) => {
  const seen = await same({ answers: [answer(), answered, again], steps: [OPEN, check('b')] });
  expect(sentOf(seen)).toHaveLength(3);
  expect(textOf(document, ERROR)).toBe(text);
  expect(need(document, ERROR).hidden).toBe(false);
  expect(need<HTMLInputElement>(document, '[data-pf-key="b"] input').checked).toBe(false);
});

it('누락 까닭을 펴고 고르고 거두는 일이 옛것과 같다', async () => {
  const seen = await same({
    answers: [answer(), answer(), answer(), refuse(), answer()],
    steps: [OPEN, issue('a', '-toggle'), issue('a', '-toggle'), issue('a', '-toggle'), issue('a', '="missing"'), issue('b', '="damaged"'), issue('a', '="short"')],
  });
  expect(savedBodies(seen)).toEqual([
    { updates: [{ key: 'a', issue: 'missing' }] }, { updates: [{ key: 'b', issue: null }] }, { updates: [{ key: 'a', issue: 'short' }] },
  ]);
});

it('항목을 추가하면 옛것처럼 고른 공장과 함께 한 번만 보낸다', async () => {
  const seen = await same({
    answers: [answer(), answer(), answer(ONLY_SECOND), answer(ONLY_SECOND)],
    steps: [OPEN, fill(FORM, { label: '  상판  ', qty: '3', factory: '2' }), together(submit(FORM), submit(FORM)), fill(FORM, { label: '유리', qty: '-2' }), submit(FORM),
      fill(FORM, { label: '문짝', qty: '' }), submit(FORM)],
  });
  expect(savedBodies(seen)).toEqual([{ add: { label: '상판', qty: 3, factory: 2 } }, { add: { label: '유리', qty: 1, factory: 1 } }, { add: { label: '문짝', qty: 1 } }]);
});

it('두 창의 추가 칸에는 셸이 화면을 옮기지 않게 하는 표시가 있다', async () => {
  await same({ answers: [answer()], steps: [OPEN] });
  for (const form of [FORM, '[data-foms-packing-add]']) expect(need(document, form).hasAttribute('data-foms-erp-no-shell')).toBe(true);
});

it('추가할 이름이 비었으면 옛것처럼 보내지 않고 이름 칸으로 옮긴다', async () => {
  const seen = await same({ answers: [answer()], steps: [OPEN, fill(FORM, { label: '   ' }), submit(FORM)] });
  expect(savedBodies(seen)).toEqual([]);
  expect(document.activeElement?.getAttribute('name')).toBe('label');
});

it('추가를 저장하지 못하면 다시 그린 칸에 옛것처럼 적던 글을 되돌려 넣는다', async () => {
  const write = fill(FORM, { label: '상판', qty: '4', factory: '2' });
  await same({ answers: [answer(), refuse(), answer()], steps: [OPEN, write, submit(FORM)] });
  const value = (name: string) => need<HTMLInputElement>(document, `${FORM} [name="${name}"]`).value;
  expect([value('label'), value('qty'), value('factory')]).toEqual(['상판', '4', '2']);
  await same({ answers: [answer(), refuse(), answer(ONLY_SECOND)], steps: [OPEN, write, submit(FORM)] });
  expect(value('label')).toBe('상판');
  await same({ answers: [answer(), refuse(), answer({ can_check: [] })], steps: [OPEN, write, submit(FORM)] });
  expect(document.querySelector(FORM)).toBeNull();
});

it('상차 완료는 옛것처럼 두 번 눌러야 나가고, 마지막 공장이면 출발 보고가 된다', async () => {
  const first = [group(1, 2, { loaded: LOADED }), group(2, 2)];
  const both = [group(1, 2, { loaded: LOADED }), group(2, 2, { loaded: LOADED })];
  const seen = await same({
    answers: [answer(ALL_CHECKED), answer({ groups: first }), answer({ ...DEPARTED, groups: both })],
    steps: [OPEN, load(1), load(1), load(1), load(2), load(2)],
  });
  expect(seen.shots[1]?.[0].html).toContain('한 번 더 탭해 확정');
  expect(seen.shots[2]?.[0].html).toContain('처리 중...');
  expect(savedBodies(seen)).toEqual([{ loaded: 1 }, { loaded: 2 }]);
  expect(textOf(document, '#split1')).toBe('출발 보고됨');
});

it('확인을 묻는 사이 다른 공장을 누르거나 줄을 체크하면 옛것처럼 앞 단추를 되돌린다', async () => {
  const seen = await same({ answers: [answer(ALL_CHECKED), answer(ALL_CHECKED)], steps: [OPEN, load(1), load(2), check('b')] });
  expect(seen.shots[2]?.[0].html.match(/한 번 더 탭해 확정/g)).toHaveLength(1);
  expect(savedBodies(seen)).toEqual([{ updates: [{ key: 'b', checked: true }] }]);
});

it('확인을 묻고 정해진 시간이 지나면 옛것처럼 공장 이름 칩까지 되돌린다', async () => {
  const seen = await same({ answers: [answer(ALL_CHECKED)], steps: [OPEN, load(1), wait(3199), wait(1), load(1)] });
  expect(seen.shots[2]?.[1].html).toContain('한 번 더 탭해 확정');
  expect(seen.shots[3]?.[1].html).not.toContain('한 번 더 탭해 확정');
  expect(savedBodies(seen)).toEqual([]);
});

it('상차 완료를 저장하지 못하면 옛것처럼 다시 두 번 누를 수 있게 되돌린다', async () => {
  const seen = await same({ answers: [answer(ALL_CHECKED), refuse(), answer(ALL_CHECKED), 'cut', 'cut'], steps: [OPEN, load(1), load(1), load(1), load(1)] });
  expect(savedBodies(seen)).toEqual([{ loaded: 1 }, { loaded: 1 }]);
  expect(need<HTMLButtonElement>(document, '[data-pf-load="1"]').disabled).toBe(false);
});

it('저장하는 사이 다른 주문을 열거나 목록 창으로 옮겨도 옛것과 똑같이 움직인다', async () => {
  const moves: [Step, Answer][] = [[click('#split2'), answer(ONLY_SECOND)], [click('#list1'), LIST]];
  for (const [move, next] of moves) {
    for (const late of [answer(ALL_CHECKED), refuse()]) {
      await same({ answers: [answer(), late, next], steps: [OPEN, together(check('b'), move)] });
    }
  }
});

it('창으로 연 주문이 없으면 옛것처럼 창 밖의 같은 표시를 눌러도 아무 일도 하지 않는다', async () => {
  const marks = '<div id="mark" data-pf-key="x"><button data-pf-load="1">가</button><button data-pf-issue="short">나</button><input type="checkbox" data-pf-check></div>';
  const press: Step = () => { document.querySelectorAll<HTMLElement>('#mark *').forEach((node) => node.click()); };
  const seen = await same({ answers: [], steps: [() => { document.body.insertAdjacentHTML('beforeend', marks); }, press] });
  expect(sentOf(seen)).toEqual([]);
  await same({ answers: [ok({ layout: 'factory' })], steps: [OPEN] });
});
