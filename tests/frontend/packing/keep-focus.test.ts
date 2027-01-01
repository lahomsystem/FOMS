/** 저장하고 다시 그린 뒤에도 초점이 창 안에 남아야 Esc 로 닫힌다. 옛것과 새것이 같은 자리에 머무는지도 함께 견준다. */
import { expect, it } from 'vitest';
import { need } from '../support/screen';
import { ALL_CHECKED, FORM, LOADED, answer, group } from './factory-data';
import { ADD, DONE, ITEMS, LEAVE } from './list-data';
import { fill, ok, refuse, same, together } from './packing-screen';
import type { Answer, Step } from './packing-screen';

const SHEET = '#foms-packing-sheet';
const START = ok({ items: ITEMS });
const FULL = ok({ items: DONE });
const LEFT = ok({ items: DONE, departed_at: '2026-05-03T18:20:00+09:00' });
const ALL = answer(ALL_CHECKED);
const LOADED_ONE = answer({ groups: [group(1, 2, { loaded: LOADED }), group(2, 2)] });
const focus = (selector: string): Step => () => { need(document, selector).focus(); };
/** 브라우저처럼 초점을 주며 누른다. */
const press = (selector: string): Step => () => { need(document, selector).focus(); need(document, selector).click(); };
const row = (key: string, part: string) => `[data-key="${key}"] [data-foms-packing-${part}]`;
const line = (key: string, part: string) => `[data-pf-key="${key}"] [data-pf-${part}]`;

/** [하는 일, 여는 단추, 답, 누르기, 머무는 자리] */
const CASES: [string, string, Answer[], Step[], string][] = [
  ['목록: 체크', '#list1', [START, START], [press(row('b', 'check'))], row('b', 'check')],
  ['목록: 체크 거절', '#list1', [START, refuse()], [press(row('b', 'check'))], row('b', 'check')],
  ['목록: 까닭 고르기', '#list1', [START, START], [press(row('b', 'issue-chip="short"'))], row('b', 'issue-toggle')],
  ['목록: 저장하는 사이 다음 줄로 옮김', '#list1', [START, START], [together(press(row('a', 'check')), focus(row('b', 'check')))], row('b', 'check')],
  ['목록: 그 줄이 사라짐', '#list1', [START, ok({ items: ITEMS.slice(0, 1) })], [press(row('b', 'check'))], SHEET],
  ['목록: 체크할 수 없게 됨', '#list1', [START, ok({ items: ITEMS, can_check: [] })], [press(row('b', 'check'))], SHEET],
  ['목록: 추가 거절', '#list1', [START, refuse()], [fill(ADD, { label: '상판' }), press(`${ADD} [type="submit"]`)], `${ADD} [type="submit"]`],
  ['목록: 출발', '#list1', [FULL, LEFT], [press(LEAVE), press(LEAVE)], SHEET],
  ['목록: 출발 거절', '#list1', [FULL, refuse()], [press(LEAVE), press(LEAVE)], LEAVE],
  ['목록: 창 밖으로 옮김', '#list1', [START, START], [together(press(row('b', 'check')), focus('#other'))], '#other'],
  ['공장: 체크', '#split1', [answer(), answer()], [press(line('b', 'check'))], line('b', 'check')],
  ['공장: 체크 거절', '#split1', [answer(), refuse(), answer()], [press(line('b', 'check'))], line('b', 'check')],
  ['공장: 까닭 고르기', '#split1', [answer(), answer()], [press(line('b', 'issue="short"'))], line('b', 'issue-toggle')],
  ['공장: 추가', '#split1', [answer(), answer()], [fill(FORM, { label: '상판' }), press(`${FORM} [type="submit"]`)], `${FORM} [type="submit"]`],
  ['공장: 공장 고르는 칸', '#split1', [answer(), answer()], [together(press(line('b', 'check')), focus(`${FORM} [name="factory"]`))], `${FORM} [name="factory"]`],
  ['공장: 상차', '#split1', [ALL, LOADED_ONE], [press('[data-pf-load="1"]'), press('[data-pf-load="1"]')], SHEET],
  ['공장: 상차 거절', '#split1', [ALL, refuse(), ALL], [press('[data-pf-load="2"]'), press('[data-pf-load="2"]')], '[data-pf-load="2"]'],
];

it.each(CASES)('%s: 저장한 뒤 옛것과 같은 자리에 머문다', async (_name, trigger, answers, steps, spot) => {
  await same({ answers, steps: [press(trigger), focus(SHEET), ...steps] });
  expect(document.activeElement).toBe(need(document, spot));
});

it('공장: 체크를 저장하는 사이 적던 항목이 옛것처럼 남고, 추가하고 나면 빈다', async () => {
  const label = `${FORM} [name="label"]`;
  const typed = (): string => need<HTMLInputElement>(document, label).value;
  await same({ answers: [answer(), answer()], steps: [press('#split1'), together(press(line('b', 'check')), fill(FORM, { label: '상판', qty: '3', factory: '2' }), focus(label))] });
  expect(typed()).toBe('상판');
  await same({ answers: [answer(), answer()], steps: [press('#split1'), fill(FORM, { label: '상판' }), press(`${FORM} [type="submit"]`)] });
  expect(typed()).toBe('');
});

it('앞 주문에서 꺼진 단추 자리는 다른 주문을 열 때 잊는다', async () => {
  await same({ answers: [FULL, LEFT, FULL], steps: [press('#list1'), press(LEAVE), press(LEAVE), press('#list2'), focus(SHEET)] });
  expect(document.activeElement).toBe(need(document, SHEET));
});
