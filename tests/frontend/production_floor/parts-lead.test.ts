import { describe, expect, it } from 'vitest';
import { board, cardOf, close, countReloads, keyOf, mark, MATE, ME, modalHidden, modalText, press, run, saved, statusText } from './board-parts-scene';
import { type Answer, changed, click, ok, refuse, type Seen, sentOf, wait } from './home-screen';

const PEOPLE: Answer = ok({ people: [
  { user_id: 11, name: '시험반장', me: true }, { user_id: 13, name: '시험재단' }, { user_id: 15, name: '시험보조', line: '시험보조 → 시험보조' },
] });
const posts = (seen: Seen): unknown[] => sentOf(seen).filter((sent) => (sent as unknown[])[0] === 'POST').map((sent) => (sent as unknown[])[2]);
const give = click('[data-pp-choice][data-pp-next]');
const bulk = click('[data-pp-act="bulk"]');
const unseen = (): string => document.querySelector('[data-pp-count="unseen"]')?.textContent ?? '';

describe('남은 도면을 한 번에 기본으로 처리한다', () => {
  const spots = ['2/2', '1/3', '29/2', '2/1'];
  const basic = (list: string[], changedToo = true) => list.map((spot) => mark(spot, 'basic', [], { changed: changedToo, basic_by_user_id: 13 }));

  it('모두 처리하면 남은 수가 0이 되고 단추가 숨는다', async () => {
    const seen = await board('board-cutter', [ok({ applied: basic(spots), run_started: [2, 29] })], [bulk, run]);
    expect(posts(seen)).toEqual([{ part: 'cut', seen: 'none', items: spots.map((spot) => ({ order_id: Number(spot.split('/')[0]), drawing_key: keyOf(spot) })) }]);
    expect(statusText()).toBe('4장 기본으로 했어요 · 제작 시작도 같이 됐어요');
    expect(unseen()).toBe('0');
    expect(document.querySelector<HTMLElement>('[data-pp-act="bulk"]')?.hidden).toBe(true);
    expect(cardOf('2/2').hasAttribute('data-pp-first')).toBe(false);
  });

  it('답이 끊긴 사이 이미 처리됐으면 다시 눌렀을 때 처리한 장수를 알린다', async () => {
    await board('board-cutter', ['cut', ok({ applied: basic(spots, false) })], [bulk, run, run]);
    expect(statusText()).toBe('4장 기본으로 했어요');
    expect(unseen()).toBe('0');
  });

  it('한 장을 못 했으면 그 까닭을, 여러 장이면 장수를 알린다', async () => {
    const skip = (spot: string, error?: string) => ({ order_id: Number(spot.split('/')[0]), drawing_key: keyOf(spot), error, mark: mark(spot, 'need', [MATE]) });
    await board('board-cutter', [ok({ applied: basic(['2/2', '1/3']), skipped: [skip('2/1', '보류 중이에요')] })], [bulk, run]);
    expect(statusText()).toBe('2장 기본으로 했어요 · 1장은 보류 중이에요');
    expect(unseen()).toBe('1');
    await board('board-cutter', [ok({ applied: [], skipped: [skip('2/1')] })], [bulk, run]);
    expect(statusText()).toBe('1장은 그사이 다른 사람이 바꿨어요');
    await board('board-cutter', [ok({ applied: basic(['2/2']), skipped: [skip('2/1'), skip('1/3')] })], [bulk, run]);
    expect(statusText()).toBe('1장 기본으로 했어요 · 2장은 그사이 다른 사람이 바꿨어요');
    expect(document.querySelector('[data-foms-home-status]')?.classList.contains('is-bad')).toBe(true);
  });

  it('바뀐 것이 없으면 아무 글도 띄우지 않고, 거절되면 창에 까닭을 보인다', async () => {
    await board('board-cutter', [ok({ applied: basic(['2/2'], false) })], [bulk, run]);
    expect(statusText()).toBe('');
    const seen = await board('board-lead', [refuse('그사이 바뀌었어요.')], [bulk, run]);
    expect(posts(seen)).toHaveLength(1);
    expect(modalText()).toContain('그사이 바뀌었어요.');
  });

  it('남은 도면이 없으면 창을 열지 않는다', async () => {
    const seen = await board('board-cutter', [ok({ applied: basic(spots) })], [bulk, run, bulk]);
    expect(modalHidden()).toBe(true);
    expect(changed(seen)).toEqual([true, true, false]);
  });
});

describe('반장이 남의 도면을 다룬다', () => {
  const preview = ok({ run_cancelled: false });

  it('고르는 창에서 바로 완료한다', async () => {
    const seen = await board('board-lead', [preview, saved('1/2', 'done', [{ ...MATE, done: true }])], [press('1/2', 'held'), click('[data-pp-choice="done"], [data-pp-choice="check"]')]);
    expect(posts(seen)).toHaveLength(1);
    expect(changed(seen)).toEqual([true, true]);
    expect(cardOf('1/2').getAttribute('data-state')).toBe('done');
    expect(modalHidden()).toBe(true);
  });

  it('남의 시작을 취소한다', async () => {
    const seen = await board('board-lead', [preview, saved('1/2', 'none')], [press('1/2', 'held'), click('[data-pp-choice]:not([data-pp-next])')]);
    expect(posts(seen)[0]).toMatchObject({ seen: 'need', seen_by: 15, seen_cancel: false });
    expect(statusText()).toContain('취소했어요');
    expect(unseen()).toBe('5');
  });

  it('받을 사람을 골라 넘긴다', async () => {
    const answer = saved('1/2', 'need', [ME], { gave: { self: false, to: { name: '시험재단' } } });
    const seen = await board('board-lead', [preview, PEOPLE, answer], [press('1/2', 'held'), give, run, click('[data-pp-who="13"]'), run]);
    expect(changed(seen)).toEqual([true, true, false, true, true]);
    expect(posts(seen)).toEqual([expect.objectContaining({ action: 'takeover', to_user_id: 13 })]);
    expect(statusText()).toBe('시험재단에게 줬어요');
  });

  it('내가 받으면 담당을 바꿨다고 알린다', async () => {
    const answer = saved('1/2', 'need', [{ uid: 11, name: '시험반장' }], { gave: { self: true, to: { name: '시험반장' } } });
    await board('board-lead', [preview, PEOPLE, answer], [press('1/2', 'held'), give, click('[data-pp-who="11"]'), run]);
    expect(statusText()).toBe('담당 바꿨어요');
  });

  it('미정 도면을 고르지 않고 시작하거나 다른 사람을 골라 시작한다', async () => {
    const alone = await board('board-lead', [PEOPLE, saved('1/3', 'need')], [press('1/3', 'take'), run]);
    expect(posts(alone)[0]).toMatchObject({ action: 'take' });
    const other = await board('board-lead', [PEOPLE, saved('1/3', 'need', [MATE], { gave: { self: false, to: { name: '시험보조' } } })],
      [press('1/3', 'take'), click('[data-pp-who="15"]'), run]);
    expect(posts(other)[0]).toMatchObject({ action: 'takeover', seen: 'none', seen_by: null, to_user_id: 15 });
  });

  it('작업 중 화면에서는 누른 카드의 파트로 묻고 저장한다', async () => {
    const seen = await board('crew-lead', [preview, PEOPLE, saved('29/1', 'need', [ME])],
      [press('29/1', 'held'), give, click('[data-pp-who="13"]'), run]);
    expect(sentOf(seen).map((sent) => (sent as unknown[])[1]).join()).toContain('part=assemble');
    expect(posts(seen)[0]).toMatchObject({ order_id: 29, part: 'assemble', to_user_id: 13 });
  });
});

describe('도면이 모두 끝나 제작 완료를 묻는다', () => {
  const check = [press('1/2', 'check'), run];
  const settled = [wait(800), run];
  /** 도면을 저장하면 위 탭의 숫자를 다시 받는다. */
  const counts = ok({});

  it('제작 완료하면 그 주문 카드를 모두 막는다', async () => {
    const seen = await board('board-lead', [saved('1/2', 'done', [], { order_ready: true }), counts, ok({}), counts], [...check, ...settled]);
    expect(sentOf(seen)[2]).toEqual(['POST', '/api/orders/1/production/complete', {}]);
    expect(statusText()).toBe('제작 완료했어요 — 시공 대기로 넘어갔어요');
    expect(cardOf('1/1').getAttribute('data-pp-block')).toBeTruthy();
  });

  const keys = (seen: Seen): unknown[] => seen.log.filter(([, url]) => String(url).endsWith('/production/complete'))
    .map(([, , init]) => (init as { headers: Record<string, string> }).headers['Idempotency-Key']);

  it.each<[string, Answer]>([['끊기면', 'cut'], ['답이 JSON 이 아니면', [502, '<html>']]])(
    '%s 다시 눌러도 같은 열쇠로 보내 한 번만 처리되고, 성공하면 화면을 새로 받는다', async (_name, lost) => {
      const watch = countReloads();
      const ready = saved('1/2', 'done', [], { order_ready: true });
      const seen = await board('board-lead', [ready, counts, lost, ok({}), counts], [watch.first, ...check, ...settled, run]);
      const [first, second] = keys(seen);
      expect(first).toBeTruthy();
      expect(second).toBe(first);
      expect(statusText()).toBe('제작 완료했어요 — 시공 대기로 넘어갔어요');
      expect(watch.reloads()).toBe(2);
    });

  it('서버가 못 한다고 답했으면 다음에는 새 열쇠로 보낸다', async () => {
    const ready = saved('1/2', 'done', [], { order_ready: true });
    const seen = await board('board-lead', [ready, counts, refuse('서버가 바빠요.', 500), ok({}), counts], [...check, ...settled, run]);
    const [first, second] = keys(seen);
    expect(first).toBeTruthy();
    expect(second).toBeTruthy();
    expect(second).not.toBe(first);
  });

  it('나중에 하면 도면만 완료로 남는다', async () => {
    const seen = await board('board-lead', [saved('1/2', 'done', [], { order_ready: true }), counts], [...check, wait(800), close]);
    expect(sentOf(seen)).toHaveLength(2);
    expect(changed(seen)[1]).toBe(true);
    expect(modalHidden()).toBe(true);
  });

  it('공장이 나뉜 주문은 공장마다 완료한다', async () => {
    const factory = { factory: 2, label: '2공장', message: '2공장 도면이 모두 완료됐어요.' };
    const answers = (final: boolean): Answer[] => [saved('1/2', 'done', [], { factory_ready: factory }), counts, ok({ final }), counts];
    const seen = await board('board-lead', answers(false), [...check, ...settled]);
    expect(sentOf(seen)[2]).toEqual(['POST', '/api/orders/1/production/factory-done', { factory: 2, done: true }]);
    expect(statusText()).toBe('2공장 제작 완료했어요');
    await board('board-lead', answers(true), [...check, ...settled]);
    expect(statusText()).toBe('제작 완료했어요 — 시공 대기로 넘어갔어요');
  });

  it('제작 완료가 거절되면 카드는 그대로 두고 까닭을 보인다', async () => {
    const answer = [409, { success: false, error: '검수가 남았어요.', data: { mark: mark('1/2', 'none') } }] as Answer;
    // '작업 중' 화면은 창이 닫힌 뒤에야 새로 받는다.
    await board('crew-lead', [saved('1/2', 'done', [], { order_ready: true }), answer], [...check, ...settled]);
    expect(cardOf('1/2').getAttribute('data-state')).toBe('done');
    expect(modalText()).toContain('검수가 남았어요.');
  });
});
