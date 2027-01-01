/** 작업 시트의 제작 시작 · 완료 · 보류에서 답을 받지 못했을 때를 본다. 옛 `tablet-domain-sheets` 는 새 화면도 그대로 싣는다. */
import { describe, expect, it, vi } from 'vitest';
import { find } from './home-scene';
import { type Answer, click, ok, play, type Scene, type Seen, sentOf, type Step, wait } from './home-screen';
import { alertsOf, hangOnce, keysOf, LOST, reloadsOf, SLOW } from './lost-answer';
import { COMPLETE } from './sheet-page-scene';

const YES = click('[data-foms-sheet-confirm-yes]');
const press: Step[] = [click(COMPLETE), wait(400), YES];
const HOLD = '[data-tablet-sheet-action="production-hold"]';
const release: Step[] = [click(HOLD), wait(400), YES];
const useHeld = (): void => find(HOLD).setAttribute('data-hold-active', '1');
const MOVED: Answer = [409, { success: false, code: 'INVALID_STAGE', message: '제작 중인 주문만 완료할 수 있어요.' }];

const press1 = (answers: Answer[], steps: Step[], before?: Scene['before']): Promise<Seen> => (
  play('old', { page: 'sheet-lead-16', swap: {}, answers, steps, ...(before && { before }) }));

describe('답을 받지 못한 저장', () => {
  it.each<[string, Answer, string]>([
    ['끊기면', 'cut', LOST],
    ['읽지 못할 답이 오면', [502, '<html>'], '서버 응답 형식 오류'],
  ])('%s 같은 열쇠로 다시 보낸다', async (_name, lost, text) => {
    const seen = await press1([lost, ok({})], [...press, ...press]);
    const [first, second] = keysOf(seen);
    expect(first).toMatch(/\S/);
    expect(second).toBe(first);
    expect(alertsOf(seen)).toEqual([text]);
    expect(reloadsOf(seen)).toBe(1);
  });

  it('거절하는 답을 받았으면 다음에는 다른 열쇠로 보낸다', async () => {
    const seen = await press1([[409, { success: false, code: 'STEPS_INCOMPLETE', message: '검수가 남았어요.' }], ok({})], [...press, ...press]);
    const [first, second] = keysOf(seen);
    expect(second).not.toBe(first);
  });

  it('20초 동안 답이 없으면 끊고, 단추를 다시 누르게 한다', async () => {
    const seen = await press1([ok({})], [...press, wait(19_999), wait(1), ...press], hangOnce);
    expect(find(COMPLETE).matches(':disabled')).toBe(false);
    expect(seen.shots[4]?.[1].fields).toContainEqual(['', undefined, true, false]);
    expect(alertsOf(seen)).toEqual([SLOW]);
    expect(new Set(keysOf(seen)).size).toBe(1);
    expect(reloadsOf(seen)).toBe(1);
  });

  it('이미 다음 단계로 넘어간 주문이면 까닭을 보이고 화면을 다시 받는다', async () => {
    const seen = await press1([MOVED], press);
    expect(alertsOf(seen)).toEqual(['제작 중인 주문만 완료할 수 있어요.']);
    expect(reloadsOf(seen)).toBe(1);
  });

  it('관리자라도 앞 저장의 답을 못 받았으면 강제로 진행할지 묻지 않는다', async () => {
    const retry = vi.fn(() => Promise.resolve({ retried: true, ok: true }));
    const useAdmin: Step = () => { Object.defineProperty(window, 'FomsAdminOverride', { value: { retry }, configurable: true }); };
    await press1([MOVED], [useAdmin, ...press]);
    expect(retry).toHaveBeenCalledTimes(1);
    const seen = await press1(['cut', MOVED], [useAdmin, ...press, ...press]);
    expect(retry).toHaveBeenCalledTimes(1);
    expect(reloadsOf(seen)).toBe(1);
  });
});

describe('답을 받지 못한 보류', () => {
  it('끊긴 뒤 다시 눌러 이미 바뀌었다고 하면 화면을 다시 받는다', async () => {
    const moved: Answer = [409, { success: false, error: '이미 보류가 풀린 주문이에요.' }];
    const seen = await press1(['cut', moved], [...release, ...release], useHeld);
    expect(alertsOf(seen)).toEqual([LOST, '이미 보류가 풀린 주문이에요.']);
    expect(new Set(keysOf(seen)).size).toBe(1);
    expect(reloadsOf(seen)).toBe(1);
    expect(reloadsOf(await press1([moved], release, useHeld))).toBe(0);
  });

  it('20초 동안 답이 없으면 끊는다', async () => {
    const seen = await press1([], [...release, wait(20_000)], (log) => { useHeld(); hangOnce(log); });
    expect(alertsOf(seen)).toEqual([SLOW]);
    expect(find(HOLD).matches(':disabled')).toBe(false);
    expect(sentOf(seen)).toEqual([['POST', '/api/orders/16/production/hold', { active: false, reason: '' }]]);
  });
});
