import { expect, it } from 'vitest';
import { textOf } from '../support/screen';
import { ALL_CHECKED, DEPARTED, LIST, LOADED, ONLY_SECOND, answer, group, load } from './factory-data';
import { click, ok, refuse, remove, same, sentOf, together } from './packing-screen';

const LABEL = '#split1 [data-pf-label]';

it('공장마다 나눈 창을 열면 옛것처럼 공장 묶음 · 줄 · 추가 칸 · 상차 단추를 그린다', async () => {
  const seen = await same({ answers: [answer({ legacy_count: 4 })], steps: [click('#split1')] });
  expect(sentOf(seen)).toEqual([['GET', '/api/erp/shipment/packing/101', null]]);
  expect(seen.shots[0]?.[0].html).toContain('불러오는 중...');
  expect(document.querySelectorAll('.foms-pf__g')).toHaveLength(2);
  expect(document.querySelectorAll('.foms-pf__row')).toHaveLength(5);
  expect(textOf(document, LABEL)).toBe('패킹 1공장 1/2 · 2공장 1/2');
  expect(textOf(document, '.foms-pf__legacy')).toContain('4줄');
});

it('생산 작업 시트의 단추에는 옛것처럼 내가 체크하는 공장만 적는다', async () => {
  await same({ answers: [answer(ONLY_SECOND)], steps: [click('#split2')] });
  expect(textOf(document, '#split2')).toBe('패킹 2공장 2/2');
  expect(document.querySelectorAll('[data-pf-add] select')).toHaveLength(0);
});

it('공장이 하나거나 없거나 답이 비어도 옛것과 같은 창이 된다', async () => {
  for (const more of [{ groups: [group(1)], can_check: [1] }, { groups: [], can_check: [] }]) {
    await same({ answers: [answer(more)], steps: [click('#split1')] });
    expect(textOf(document, LABEL)).toBe('패킹 3/6');
  }
  await same({ answers: [ok({ layout: 'factory' })], steps: [click('#split1')] });
});

it('공장 번호가 1 · 2 가 아니어도 옛것과 같은 표시를 붙인다', async () => {
  await same({ answers: [answer({ groups: [group(9)] })], steps: [click('#split1')] });
});

it('볼 수만 있는 사람에게는 옛것처럼 체크 칸과 단추를 막는다', async () => {
  const groups = [group(1, 2, { can_check: false }), group(2, 2, { can_check: false })];
  await same({ answers: [answer({ groups, can_check: [] })], steps: [click('#split2'), load(1)] });
  expect(document.querySelector('[data-pf-add]')).toBeNull();
  expect(document.querySelectorAll('[data-pf-check]:not([disabled])')).toHaveLength(0);
});

it('상차하고 출발한 주문에는 옛것처럼 상차한 때와 출발한 때를 적는다', async () => {
  const groups = [group(1, 2, { loaded: LOADED }), group(2, 2, { loaded: { at: '엉터리' } })];
  await same({ answers: [answer({ ...DEPARTED, groups })], steps: [click('#split1')] });
  expect(textOf(document, '[data-pf-load="1"]')).toBe('1공장 상차 완료 00:30 시험직원');
  expect(textOf(document, '[data-pf-load="2"]')).toBe('2공장 상차 완료');
  expect(textOf(document, LABEL)).toBe('출발 보고됨');
});

it('영어 보기에서는 옛것처럼 사람이 적은 글과 직원 이름에 번역하지 말라는 표시를 단다', async () => {
  await same({ english: true, answers: [answer(DEPARTED)], steps: [click('#split1')] });
  expect(textOf(document, '[data-foms-packing-departed] [translate="no"]')).toBe('· 시험직원');
  expect(document.querySelector('.foms-packing-row__label')?.getAttribute('translate')).toBe('no');
});

it('아직 다 만들지 않은 공장은 옛것처럼 상차 단추를 끄고 까닭을 적는다', async () => {
  const groups = [group(1, 2, { made: false }), group(2, 2, { made: false, can_check: false })];
  await same({ answers: [answer({ groups, can_check: [1] })], steps: [click('#split1'), load(1)] });
  expect(document.querySelectorAll('[data-pf-why]')).toHaveLength(1);
});

it.each([
  ['거절', refuse('주문이 없습니다.', 404), '주문이 없습니다.'],
  ['끊김', 'cut' as const, '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'],
  ['공장마다 나누지 않은 주문', LIST, '공장마다 상차하는 주문이 아니에요.'],
  ['자료 없는 답', ok(null), '공장마다 상차하는 주문이 아니에요.'],
])('열다가 못 그리면(%s) 옛것처럼 창에 까닭만 적고, 다시 열면 지운다', async (_name, first, text) => {
  const seen = await same({ answers: [first, answer()], steps: [click('#split1'), click('#split2')] });
  expect(seen.shots[0]?.[1].html).toContain(text);
  expect(textOf(document, '.foms-pf__err')).toBe('');
});

it.each([['답', answer()], ['실패', 'cut' as const]])('다른 주문을 이어서 열면 앞 주문의 %s은 버린다', async (_name, late) => {
  await same({ answers: [late, answer(ALL_CHECKED)], steps: [together(click('#split1'), click('#split2'))] });
  expect(textOf(document, LABEL)).toBe('패킹');
  expect(textOf(document, '#split2')).toBe('패킹 1공장 2/2 · 2공장 2/2');
});

it('목록 창으로 옮기면 옛것처럼 공장 칸을 걷고, 다시 돌아오면 새로 그린다', async () => {
  const seen = await same({
    answers: [LIST, answer(ALL_CHECKED), LIST, LIST, answer()],
    steps: [click('#list1'), click('#split1'), load(1), click('#list1'), click('[data-key="z"] input'), click('#split2')],
  });
  expect(seen.shots[3]?.[0].html).not.toContain('foms-pf__g');
  expect(seen.shots[5]?.[0].html).toContain('is-pf');
  expect(sentOf(seen).map((sent) => (sent as unknown[])[1])).not.toContain('/api/erp/shipment/packing/101?date=');
});

it('여는 중에 목록 창으로 옮기면 옛것처럼 늦은 답을 버린다', async () => {
  await same({ answers: [answer(), LIST], steps: [together(click('#split1'), click('#list1'))] });
  expect(document.querySelector('.foms-pf')).toBeNull();
});

it('주문 번호 · 창 · 머리글 · 단추 글이 없는 화면에서도 옛것과 똑같이 움직인다', async () => {
  await same({ answers: [], steps: [click('#split3'), click('#other')] });
  await same({ answers: [], steps: [remove('[data-foms-packing-sheet]'), click('#split1')] });
  await same({ noBootstrap: true, answers: [answer(DEPARTED)], steps: [remove('[data-foms-packing-departed], [data-foms-packing-subtitle]'), click('#split4')] });
  await same({ answers: [answer()], steps: [click('#split1'), click('#other')] });
});
