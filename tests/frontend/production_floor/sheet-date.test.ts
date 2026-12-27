/** 나눠 시공하는 주문의 작업 시트에서 날마다 누르는 단추를 옛 `sheet-date` 와 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { find, textOf } from './home-scene';
import { type Answer, changed, click, ok, refuse, type Scene, type Seen, sentOf, type Step, wait } from './home-screen';
import { COMPLETE, PAGE, sheet, STATUS } from './sheet-page-scene';

const start = async (): Promise<void> => { (await import('../../../frontend/production_floor/sheet-more/date')).startSheetDate(); };
const YES = click('[data-foms-sheet-confirm-yes]');
const GUARD = wait(400);
const day = (date: string): string => `[data-foms-sheet-date="${date}"]`;
const READY = day('2026-12-16');
const GRAY = day('2026-12-18');
const DONE = day('2026-12-15');

const button = (date: string, label: string, done: '0' | '1', look: string, more = ''): string => (
  `<button type="button" class="foms-prod-page__btn foms-prod-page__btn--big foms-prod-page__btn--${look}" data-foms-sheet-date="${date}" data-done="${done}" data-order-id="1"${more}><b>${label}</b></button>`);

/** 날짜를 나눈 주문은 [제작 완료] 자리에 날마다 단추가 있다. */
function useDays(): void {
  find(COMPLETE).outerHTML = button('2026-12-15', '12/15 완료 취소', '0', 'ghost') + button('2026-12-16', '12/16 제작 완료', '1', 'pri')
    + button('2026-12-18', '12/18 제작 완료', '1', 'off', ' aria-disabled="true" data-foms-sheet-date-why="12/18 도면 1장이 남았어요"');
}

const SCRIPTS = ['foms/tablet-domain-sheets.js', 'foms/foms-reason-sheet.js', 'foms/foms-admin-override.js',
  'sheet-parts', 'sheet-page', 'row-return', 'lang', 'stylus-tap', 'sheet-swipe', 'sheet-rework', 'sheet-date', 'defect-report'];
const dates = (answers: Answer[], steps: Step[], { before, ...extra }: Partial<Omit<Scene, 'answers'>> = {}): Promise<Seen> => (
  sheet('sheet-lead-1', answers, steps, { scripts: SCRIPTS, swap: { 'sheet-date': start }, before: (log) => { useDays(); before?.(log); }, ...extra }));

describe('날마다 제작 완료', () => {
  it('확인 창에서 한 번 묻고, 누를 때마다 다른 번호로 저장한다', async () => {
    const seen = await dates([refuse('보류 중이에요.'), ok({})], [click(`${READY} b`), GUARD, YES, click(DONE), GUARD, YES]);
    expect(seen.shots[1]?.[1].html).toContain('12/16 제작 완료할까요?');
    expect(seen.shots[3]?.[1].html).toContain('보류 중이에요.');
    const sent = sentOf(seen) as [string, string, { idempotency_key: string }][];
    expect(sent).toEqual([
      ['POST', '/api/orders/1/production/date-done', { date: '2026-12-16', done: true, idempotency_key: expect.stringMatching(/^0000-/) }],
      ['POST', '/api/orders/1/production/date-done', { date: '2026-12-15', done: false, idempotency_key: expect.stringMatching(/^0000-/) }]]);
    expect(sent[0]?.[2].idempotency_key).not.toBe(sent[1]?.[2].idempotency_key);
    expect(seen.log.filter(([kind]) => kind === 'reload')).toHaveLength(1);
  });

  it('번호를 만드는 함수가 없는 기기에서는 때와 난수로 만든다', async () => {
    const seen = await dates([ok({})], [click(READY), GUARD, YES], { before: () => vi.stubGlobal('crypto', {}) });
    expect(sentOf(seen)).toEqual([['POST', expect.any(String), expect.objectContaining({ idempotency_key: expect.stringMatching(/^date-[a-z0-9]+-[a-z0-9]+$/) })]]);
  });

  it('회색이면 저장하지 않고 까닭만 보인다', async () => {
    const seen = await dates([], [click(GRAY)]);
    expect([textOf(STATUS), find(STATUS).classList.contains('is-bad')]).toEqual(['12/18 도면 1장이 남았어요', true]);
    expect(sentOf(seen)).toEqual([]);
  });

  it('끊기면 끊겼다는 글을 보이고 다시 누를 수 있다', async () => {
    await dates(['cut'], [click(READY), GUARD, YES]);
    expect(textOf(STATUS)).toBe('연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.');
    expect(find(READY).matches(':disabled')).toBe(false);
  });

  it('이미 맡은 시트이거나 다른 곳을 누르면 아무 일도 하지 않는다', async () => {
    const taken = await dates([], [click(READY)], { before: () => find(PAGE).setAttribute('data-foms-sheet-date-bound', '1') });
    expect(changed(taken)).toEqual([false]);
    expect(changed(await dates([], [click(STATUS)]))).toEqual([false]);
  });
});
