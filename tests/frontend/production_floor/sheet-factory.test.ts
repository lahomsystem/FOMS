/** 두 공장이 섞인 주문의 작업 시트에서 공장마다 누르는 단추를 옛 `sheet-factory` 와 견준다. */
import { describe, expect, it } from 'vitest';
import { find, textOf } from './home-scene';
import { type Answer, changed, click, key, ok, play, refuse, type Scene, type Seen, sentOf, type Step, wait } from './home-screen';
import { alertsOf, hangOnce, keysOf, SLOW } from './lost-answer';
import { PAGE, sheet, STATUS } from './sheet-page-scene';

const start = async (): Promise<void> => { (await import('../../../frontend/production_floor/sheet-more/factory')).startSheetFactory(); };
const swap: Scene['swap'] = { 'sheet-factory': start };
const BOX = '[data-foms-sheet-confirm]';
const YES = click('[data-foms-sheet-confirm-yes]');
const GUARD = wait(400);
const ONE = '[data-foms-sheet-factory="1"]';
const TWO = '[data-foms-sheet-factory="2"]';
const REOPEN = '[data-foms-sheet-reopen="2"]';
const OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';

/** 받아 둔 화면에는 회색인 [1공장 제작 완료]만 있다. 2공장은 완료할 수 있고, 완료한 공장의 취소 단추도 있는 주문으로 만든다. */
function useButtons(): void {
  find(ONE).insertAdjacentHTML('afterend', '<button type="button" class="foms-prod-page__btn foms-prod-page__btn--big foms-prod-page__btn--pri" data-foms-sheet-factory="2" data-done="1" data-order-id="4"><b><em class="foms-fac">2공장</em> 제작 완료</b></button>'
    + '<button type="button" class="foms-prod-page__btn foms-prod-page__btn--big foms-prod-page__btn--ghost" data-foms-sheet-factory="3" data-done="0" data-order-id="4"><b>3공장 완료 취소</b></button>'
    + '<button type="button" class="foms-prod-page__btn foms-prod-page__btn--ghost" data-foms-sheet-reopen="2" data-order-id="4">2공장 완료 취소</button>');
}

type Extra = Partial<Omit<Scene, 'answers'>>;
const factory = (answers: Answer[], steps: Step[], { before, ...extra }: Extra = {}): Promise<Seen> => (
  sheet('sheet-lead-4', answers, steps, { swap, before: (log) => { useButtons(); before?.(log); }, ...extra }));
const reloads = (seen: Seen): number => seen.log.filter(([kind]) => kind === 'reload').length;

describe('공장마다 제작 완료', () => {
  it('확인 창에서 한 번 묻고 저장한 뒤 화면을 다시 받는다', async () => {
    const seen = await factory([ok({})], [click(`${TWO} em`), GUARD, YES]);
    expect(seen.shots[1]?.[1].html).toContain('2공장 제작 완료할까요?');
    expect(seen.shots[3]?.[0].html).toContain('저장하는 중…');
    expect(sentOf(seen)).toEqual([['POST', '/api/orders/4/production/factory-done', { factory: 2, done: true }]]);
    expect(reloads(seen)).toBe(1);
    expect(find(TWO).matches(':disabled')).toBe(true);
  });

  it('완료를 취소하는 단추는 단계마다 다른 자리로 보낸다', async () => {
    const seen = await factory([refuse(), ok({})], [click('[data-foms-sheet-factory="3"]'), GUARD, YES, click(REOPEN), GUARD, YES]);
    expect(sentOf(seen)).toEqual([
      ['POST', '/api/orders/4/production/factory-done', { factory: 3, done: false }],
      ['POST', '/api/orders/4/production/uncomplete', { factories: [2] }]]);
    expect(reloads(seen)).toBe(1);
  });

  it('회색이면 저장하지 않고 까닭만 보인다', async () => {
    const seen = await factory([], [click(ONE)]);
    expect(textOf(STATUS)).toContain('1공장에 미완료가 있어요');
    expect(find(STATUS).classList.contains('is-bad')).toBe(true);
    expect(sentOf(seen)).toEqual([]);
    await factory([], [click(ONE)], { before: () => find(ONE).removeAttribute('data-foms-sheet-factory-why') });
    expect(textOf(STATUS)).toBe('');
  });

  it('창을 닫거나, 이미 떠 있거나, 저장하는 동안에는 보내지 않는다', async () => {
    const seen = await factory([], [click(TWO), click(REOPEN), GUARD, key('Escape')]);
    expect(changed(seen)).toEqual([true, false, false, true]);
    expect(sentOf(seen)).toEqual([]);
    // 막힌 단추는 스스로 누를 수 없지만 안쪽 글에서 누르기가 올라올 수 있다.
    const busy = await factory([], [click(`${TWO} em`)], { before: () => find(TWO).setAttribute('disabled', '') });
    expect(changed(busy)).toEqual([false]);
  });

  it('확인 창이 없으면 브라우저 확인 창으로 묻는다', async () => {
    const before = (): void => find(BOX).remove();
    const yes = await factory([ok({})], [click(TWO)], { before });
    expect(yes.log).toContainEqual(['confirm', '2공장 제작 완료할까요?']);
    expect(reloads(yes)).toBe(1);
    expect(sentOf(await factory([], [click(TWO)], { before, sayNo: true }))).toEqual([]);
    // 창은 있어도 창을 여는 스크립트가 없는 화면.
    expect((await factory([ok({})], [click(TWO)], { scripts: ['sheet-factory'] })).log).toContainEqual(['confirm', '2공장 제작 완료할까요?']);
  });
});

describe('저장하지 못했을 때', () => {
  it.each<[string, Answer, string]>([
    ['거절하면 서버의 까닭을', refuse('보류 중이에요.'), '보류 중이에요.'],
    ['까닭이 다른 칸에 있으면 그 글을', [500, { message: '점검 중' }], '점검 중'],
    ['성공이라고 하지 않으면 끊겼다는 글을', [200, { data: {} }], OFFLINE],
    ['성공이라고 해도 상태가 나쁘면 끊겼다는 글을', [500, { success: true }], OFFLINE],
    ['답을 읽지 못하면 끊겼다는 글을', [502, '<html>'], OFFLINE],
    ['끊기면 끊겼다는 글을', 'cut', OFFLINE],
  ])('%s 보이고 다시 누를 수 있다', async (_name, answer, text) => {
    const seen = await factory([answer], [click(TWO), GUARD, YES]);
    expect([textOf(STATUS), find(STATUS).className.includes('is-bad'), find(TWO).matches(':disabled')]).toEqual([text, true, false]);
    expect(reloads(seen)).toBe(0);
  });

  it.each<[string, Answer]>([['끊기면', 'cut'], ['읽지 못할 답이 오면', [502, '<html>']]])('%s 같은 열쇠로 다시 보낸다', async (_name, lost) => {
    const press = [click(TWO), GUARD, YES];
    const [first, again, next] = keysOf(await factory([lost, refuse(), ok({})], [...press, ...press, ...press]));
    expect(first).toMatch(/^0000-/);
    expect(again).toBe(first);
    expect(next).not.toBe(first);
  });

  it('20초 동안 답이 없으면 끊고 다시 누르게 한다', async () => {
    const press = [click(TWO), GUARD, YES];
    const seen = await factory([ok({})], [...press, wait(19_999), wait(1), ...press], { before: hangOnce });
    expect(seen.shots[4]?.[1].html).toContain('저장하는 중…');
    expect(seen.shots[5]?.[1].html).toContain(SLOW);
    expect(new Set(keysOf(seen)).size).toBe(1);
    expect(reloads(seen)).toBe(1);
  });

  it.each<[string, unknown]>([
    ['공장 완료', { success: false, data: { code: 'INVALID_STAGE' }, error: '그사이 윤검수가 제작 완료했어요.' }],
    ['완료 취소', { success: false, code: 'INVALID_STAGE', message: '그사이 윤검수가 제작 완료했어요.' }],
  ])('%s의 답이 이미 다음 단계라고 하면 까닭을 보이고 화면을 다시 받는다', async (_name, body) => {
    const seen = await factory([[409, body]], [click(TWO), GUARD, YES]);
    expect(alertsOf(seen)).toEqual(['그사이 윤검수가 제작 완료했어요.']);
    expect(reloads(seen)).toBe(1);
  });

  it('까닭이 묶음으로 오면 안의 글만 보인다', async () => {
    const seen = await play('new', { page: 'sheet-lead-4', swap, before: useButtons, answers: [refuse({ code: 'X', message: '서버가 바빠요.' }, 500)], steps: [click(TWO), GUARD, YES] });
    expect(sentOf(seen)).toHaveLength(1);
    expect(textOf(STATUS)).toBe('서버가 바빠요.');
  });

  it('알림 줄이 없으면 까닭을 알림으로 띄운다', async () => {
    const before = (): void => find(STATUS).remove();
    const seen = await factory([refuse('보류 중이에요.')], [click(ONE), click(TWO), GUARD, YES], { before });
    expect(seen.log.filter(([kind]) => kind === 'alert').map(([, text]) => text)).toEqual([
      expect.stringContaining('1공장에 미완료가 있어요'), '보류 중이에요.']);
  });
});

describe('공정을 저장한 뒤', () => {
  const saved = (detail: unknown): Step => () => { find(PAGE).dispatchEvent(new CustomEvent('foms:sheet-steps', { detail })); };

  it('공장마다 색과 까닭을 바꾼다', async () => {
    const seen = await factory([], [saved({ factories: { 1: { ready: true }, 2: { ready: false, why: '검수 1장' }, 3: { ready: false, why: '손대지 않음' } } }), click(TWO)]);
    expect(changed(seen)).toEqual([true, true]);
    expect([find(ONE).className.includes('--pri'), find(ONE).hasAttribute('aria-disabled'), find(ONE).hasAttribute('data-foms-sheet-factory-why')]).toEqual([true, false, false]);
    expect(find(TWO).className).toContain('--off');
    expect(textOf(STATUS)).toBe('검수 1장');
    expect(find('[data-foms-sheet-factory="3"]').hasAttribute('aria-disabled')).toBe(false);
  });

  it('공장 상태가 오지 않으면 그대로 두고, 까닭이 없으면 비운다', async () => {
    const seen = await factory([], [saved(null), saved({}), saved({ factories: { 2: { ready: false } } })]);
    expect(changed(seen)).toEqual([false, false, true]);
    expect(find(TWO).getAttribute('data-foms-sheet-factory-why')).toBe('');
  });
});

describe('시작할 때', () => {
  it('영어 화면은 단추 글에 물음표만 붙인다', async () => {
    const { readFileSync } = await import('node:fs');
    const words = readFileSync('tests/frontend/production_floor/pages/words.json', 'utf8').replace(/\r\n/g, '\n');
    const before = (): void => {
      find(PAGE).setAttribute('data-foms-prod-words', words);
      find(TWO).textContent = 'Factory 2 complete';
    };
    const seen = await factory([ok({})], [click(TWO), GUARD, YES], { before });
    expect(seen.shots[1]?.[1].html).toContain('Factory 2 complete?');
    const saving = document.createElement('div');
    saving.innerHTML = seen.shots[3]?.[0].html ?? '';
    expect(saving.querySelector(STATUS)?.textContent).toMatch(/^[^가-힣]+$/);
    // 끊겼다는 글은 옛 화면처럼 한글이다.
    await factory(['cut'], [click(TWO), GUARD, YES], { before });
  });

  it('이미 맡은 시트이거나 작업 시트가 아니면 맡지 않는다', async () => {
    const taken = await factory([], [click(TWO)], { before: () => find(PAGE).setAttribute('data-foms-sheet-factory-bound', '1') });
    expect(changed(taken)).toEqual([false]);
    const other = await factory([], [click(TWO)], { before: () => find(PAGE).removeAttribute('data-foms-prod-sheet-page') });
    expect(changed(other)).toEqual([false]);
  });
});
