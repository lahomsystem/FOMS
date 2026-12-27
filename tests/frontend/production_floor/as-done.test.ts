/** 날짜 목록의 [AS 생산 완료]와 [취소]를 옛 `as-done` 과 견준다. */
import { describe, expect, it } from 'vitest';
import { need } from '../support/screen';
import { type Answer, type Scene, type Seen, type Step, click, fire, ok, refuse, same, sentOf, together, wait } from './home-screen';
import { STATUS, textOf } from './home-scene';

const CELL = '[data-foms-as-done]';
const BUTTON = `${CELL} button`;
const TODO = '<button type="button" class="fph-asdone"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12 5 5 9-10"/></svg>AS 생산 완료</button>';
const DONE = '<span class="fph-asok"><b>✓ 생산 완료</b><small>김철수 · 12/16 13:00</small><button type="button">취소</button></span>';
const URL_OF_7 = '/api/orders/7/production/as-done';

/** 옛 스크립트가 저만 읽으려고 뿌리에 남기는 표시를 똑같이 붙이고 새것을 시작한다. */
async function start(): Promise<void> {
  need(document, '[data-foms-prod-home]').setAttribute('data-foms-as-done-bound', '1');
  (await import('../../../frontend/production_floor/actions/as-done')).startAsDone();
}

/** 받아 둔 화면에는 AS 줄이 없어 주문 7 의 칸을 넣는다. */
function press(cell: string, answers: Answer[], steps: Step[], more: Partial<Scene> = {}): Promise<Seen> {
  return same({
    page: 'date-as', swap: { 'as-done': start }, answers, steps, ...more,
    before: () => need(document, '[data-foms-prod-home]').insertAdjacentHTML('beforeend', `<div class="fph-asdone-cell" data-foms-as-done="7">${cell}</div>`),
  });
}
const by = (name: string): Answer => ok({ as_done: { by: name, at_text: '12/16 14:00' } });

describe('AS 생산 완료', () => {
  it('저장하면 그 칸에 누른 사람과 때가 나온다', async () => {
    const seen = await press(TODO, [by('홍길동')], [click(BUTTON)]);
    expect(sentOf(seen)).toEqual([['POST', URL_OF_7, { done: true }]]);
    expect(textOf(CELL)).toBe('✓ 생산 완료홍길동 · 12/16 14:00취소');
  });

  it('취소하면 단추가 처음 꼴로 돌아온다', async () => {
    const seen = await press(DONE, [ok({ as_done: null })], [click(BUTTON)]);
    expect(sentOf(seen)).toEqual([['POST', URL_OF_7, { done: false }]]);
    expect(need(document, CELL).querySelector('.fph-asdone svg path')).not.toBeNull();
    expect(textOf(CELL)).toBe('AS 생산 완료');
  });

  it('다시 그린 단추도 이어서 누를 수 있다', async () => {
    const seen = await press(TODO, [by('홍길동'), ok({}), ok(null)], [click(BUTTON), click(BUTTON), click(BUTTON)]);
    expect(sentOf(seen).map((sent) => (sent as unknown[])[2])).toEqual([{ done: true }, { done: false }, { done: true }]);
  });

  it('이름과 때가 비어 와도 칸을 그린다', async () => {
    await press(TODO, [ok({ as_done: {} })], [click(BUTTON)]);
    expect(textOf(CELL)).toBe('✓ 생산 완료 · 취소');
  });

  it('답을 기다리는 동안에는 칸을 잠그고 두 번째 누름을 버린다', async () => {
    const again = fire(() => need(document, BUTTON), () => new MouseEvent('click', { bubbles: true, cancelable: true }));
    const seen = await press(TODO, [by('홍길동')], [together(click(BUTTON), again)]);
    expect(sentOf(seen)).toHaveLength(1);
    expect(seen.shots[1]?.[0].html).toContain('aria-busy="true"');
  });

  it('칸 밖이나 단추가 아닌 곳을 누르면 보내지 않는다', async () => {
    const seen = await press(DONE, [], [click(`${CELL} small`), click(STATUS)]);
    expect(sentOf(seen)).toEqual([]);
  });

  it('영어 화면에서는 취소 단추에 무엇을 취소하는지까지 적는다', async () => {
    await press(TODO, [by('홍길동')], [click(BUTTON)], { page: 'date-english' });
    expect(need(document, `${CELL} small`).getAttribute('translate')).toBe('no');
    expect(textOf(CELL)).not.toMatch(/생산|취소/);
  });
});

describe('저장하지 못했을 때', () => {
  const failed = async (answer: Answer, more: Partial<Scene> = {}): Promise<string> => {
    await press(TODO, [answer], [click(BUTTON)], more);
    expect(need<HTMLButtonElement>(document, BUTTON).disabled).toBe(false);
    expect(need(document, STATUS).classList.contains('is-bad')).toBe(true);
    return textOf(STATUS);
  };

  it('서버가 준 까닭을 그대로 보인다', async () => {
    expect(await failed(refuse('이미 끝난 주문이에요.'))).toBe('이미 끝난 주문이에요.');
  });

  it('인터넷이 끊겼으면 다시 눌러 달라고 한다', async () => {
    expect(await failed('cut')).toBe('연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.');
  });

  it('까닭이 없거나 알 수 없는 답이면 정해 둔 글을 보인다', async () => {
    const text = '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.';
    expect(await failed(refuse(null, 500))).toBe(text);
    expect(await failed([502, '<html>'])).toBe(text);
    expect(await failed([200, {}])).toBe(text);
  });

  it('공용 저장 함수가 없는 화면에서도 저장하고 까닭을 보인다', async () => {
    expect(await failed(refuse('못 합니다'), { noWriter: true })).toBe('못 합니다');
    expect(await failed('cut', { noWriter: true })).toContain('연결이 끊겼어요');
  });

  it('글은 10초 뒤에 지우고, 그사이 바뀐 글은 두고 간다', async () => {
    await press(TODO, [refuse()], [click(BUTTON), wait(9999), wait(1)]);
    expect(textOf(STATUS)).toBe('');
    const rewrite: Step = () => { need(document, STATUS).textContent = '다른 글'; };
    await press(TODO, [refuse()], [click(BUTTON), rewrite, wait(10000)]);
    expect(textOf(STATUS)).toBe('다른 글');
  });

  it('다시 실패하면 그때부터 10초를 센다', async () => {
    const seen = await press(TODO, [refuse(), refuse()], [click(BUTTON), wait(6000), click(BUTTON), wait(6000), wait(4000)]);
    expect(seen.shots.slice(-2).map(([, { html }]) => html.includes('못 합니다'))).toEqual([true, false]);
  });

  it('상태 줄이 없는 화면에서도 단추는 다시 누를 수 있다', async () => {
    const seen = await press(TODO, [refuse(), by('홍길동')], [() => need(document, STATUS).remove(), click(BUTTON), click(BUTTON)]);
    expect(sentOf(seen)).toHaveLength(2);
  });
});
