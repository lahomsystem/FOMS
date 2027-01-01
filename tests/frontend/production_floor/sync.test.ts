import { describe, expect, it } from 'vitest';
import floorAlarm from '../../../static/js/foms/foms-floor-alarm.js?raw';
import { cardOf, mark, ME, no, press, run } from './board-parts-scene';
import { ok, refuse, sentOf, type Step, together, wait } from './home-screen';
import { arrived, asked, floor, hooks, LATER, leave, line, onlyNew, show, signal, sinces, synced } from './sync-scene';

const FIRST = '2026-12-16T04:59:45.000000';
const tick = wait(30000);
const taken = line('cut', '2/1', 'need', { picked_by_name: '김철수', picked_by_user_id: 90 });
const online = (value: boolean): Step => () => { Object.defineProperty(navigator, 'onLine', { value, configurable: true }); };
/** 판에 주문 번호를 많이 더한다. 한 번에 물을 수 있는 수를 넘기는 데 쓴다. */
const watchMany = (count: number): void => {
  document.querySelector('[data-pp-since]')?.setAttribute('data-pp-orders', Array.from({ length: count }, (_, turn) => 1000 + turn).join(' '));
};

describe('30초마다 표시 받기', () => {
  it('화면의 주문을 모두 묻고, 다음에는 서버가 준 시각부터 받는다', async () => {
    const seen = await floor('board-lead', [synced([taken]), synced([])], [wait(29999), wait(1), tick]);
    expect(asked(seen).map((url) => url.searchParams.get('order_ids'))).toEqual(['2,1,29,3', '2,1,29,3']);
    expect(sinces(seen)).toEqual([FIRST, LATER]);
    expect(cardOf('2/1').dataset.pickedName).toBe('김철수');
    expect(arrived(seen)).toBeGreaterThan(0);
  });

  it('카드가 빠진 주문도 함께 묻고 같은 주문은 한 번만 묻는다', async () => {
    const seen = await floor('mine-cutter', [synced([])], [tick]);
    expect(asked(seen)[0]?.searchParams.get('order_ids')).toMatch(/^14,6,1,2,3,29,4,5,16,/);
  });

  it.each([
    ['거절', refuse('못 합니다', 500)],
    ['끊김', 'cut' as const],
    ['글로 된 답', [200, '<p>점검 중</p>'] as [number, unknown]],
    ['빈 답', [200, null] as [number, unknown]],
    ['성공이 아닌 답', [200, { success: false }] as [number, unknown]],
    ['표시 줄이 없는 답', ok({ server_time: LATER })],
    ['시각이 없는 답', ok({ marks: [] })],
  ])('%s이면 버리고 다음에 같은 때부터 다시 받는다', async (_name, answer) => {
    const seen = await floor('board-lead', [answer, synced([taken])], [tick, tick]);
    expect(sinces(seen)).toEqual([FIRST, FIRST]);
    expect(cardOf('2/1').dataset.pickedName).toBe('김철수');
  });

  it('주문이 300개를 넘으면 나눠 받고 가장 이른 시각부터 이어 받는다', async () => {
    const early = '2026-12-16T05:00:10+00:00';
    const answers = [synced([taken]), synced([], { server_time: early, blocks: { 3: { all: { kind: 'hold', text: '보류', why: '보류한 주문이에요.' } } } }), synced([]), synced([])];
    const seen = await floor('board-lead', answers, [tick, tick], { before: () => { watchMany(400); } });
    expect(asked(seen).map((url) => url.searchParams.get('order_ids')?.split(',').length)).toEqual([300, 104, 300, 104]);
    expect(sinces(seen)).toEqual([FIRST, FIRST, early, early]);
    expect(cardOf('3/1').dataset.ppBlock).toBe('hold');
    expect(cardOf('2/1').dataset.pickedName).toBe('김철수');
  });

  it('나눠 받다가 하나라도 못 받으면 모두 버린다', async () => {
    const seen = await floor('board-lead', [synced([taken]), 'cut'], [tick], { before: () => { watchMany(400); } });
    expect(asked(seen)).toHaveLength(2);
    expect(cardOf('2/1').dataset.pickedName).toBe('');
    expect(arrived(seen)).toBe(0);
  });
});

describe('받지 않을 때', () => {
  it('화면이 가려져 있거나 인터넷이 끊겨 있으면 쉰다', async () => {
    const seen = await floor('board-lead', [synced([])], [show(false), tick, show(true), online(false), tick, online(true), tick]);
    expect(seen.shots).toHaveLength(8);
    expect(asked(seen)).toHaveLength(1);
  });

  it('받는 중에 또 부르면 한 번만 받는다', async () => {
    const answers: unknown[] = [];
    const twice = together(() => { answers.push(hooks().syncTick?.()); }, () => { answers.push(hooks().syncTick?.()); });
    const seen = await floor('board-lead', [synced([]), synced([])], [twice, twice]);
    expect(asked(seen)).toHaveLength(2);
    expect(answers).toEqual([true, false, true, false, true, false, true, false]);
  });

  it('물을 주문이 없으면 묻지 않는다', async () => {
    const answers: unknown[] = [];
    const seen = await floor('board-lead', [], [
      () => { document.querySelectorAll('[data-pp-card]').forEach((card) => { card.remove(); }); },
      () => { answers.push(hooks().syncTick?.()); }, tick,
    ]);
    expect(asked(seen)).toHaveLength(0);
    expect(answers).toEqual([true, true]);
  });

  it('서버가 그린 시각이 비어 있거나 도면 판이 없으면 묻지 않는다', async () => {
    const holder = (): Element | null => document.querySelector('[data-pp-since]');
    expect(asked(await floor('board-lead', [], [tick], { before: () => { holder()?.setAttribute('data-pp-since', ''); } }))).toHaveLength(0);
    const bare = await floor('board-lead', [], [tick, signal(2)], { before: () => { holder()?.removeAttribute('data-pp-since'); } });
    expect(asked(bare)).toHaveLength(0);
  });

  it('화면을 떠나면 그만 받는다', async () => {
    const seen = await onlyNew('board-lead', [synced([])], [tick, leave, tick, tick]);
    expect(asked(seen)).toHaveLength(1);
  });
});

/** 받는 중에 내가 저장했다고 알린다. 카드는 저장한 것으로 먼저 고쳐 둔다. */
const wrote = (action: string, data: unknown): Step => () => {
  document.dispatchEvent(new CustomEvent('foms:prod-parts-written', { detail: { action, data } }));
};
const mine = (spot: string): Step => () => { cardOf(spot).dataset.pickedName = '내 이름'; };
const ask: Step = () => { hooks().syncTick?.(); };
const held = { kind: 'hold', text: '보류', why: '보류한 주문이에요.' };
const others = line('cut', '3/1', 'need', { picked_by_name: '이영희', picked_by_user_id: 91 });

describe('받는 중에 내가 저장한 카드', () => {
  const during = (...steps: Step[]): Step => together(ask, mine('2/1'), ...steps);

  it('옛 답으로 덮지 않고, 다른 카드는 고치고, 다음에 같은 때부터 다시 받는다', async () => {
    const seen = await floor('board-lead', [synced([taken, others])], [during(wrote('start', { mark: mark('2/1', 'need', [ME]) }))]);
    expect([cardOf('2/1').dataset.pickedName, cardOf('3/1').dataset.pickedName]).toEqual(['내 이름', '이영희']);
    expect(arrived(seen)).toBeGreaterThan(0);
    const again = await floor('board-lead', [synced([taken]), synced([taken]), synced([])], [
      during(wrote('start', { mark: mark('2/1', 'need', [ME]) })), tick, tick]);
    expect(sinces(again)).toEqual([FIRST, FIRST, LATER]);
    expect(cardOf('2/1').dataset.pickedName).toBe('김철수');
  });

  it.each([['바꾼 카드', 'applied'], ['건너뛴 카드', 'skipped']])('여러 장을 함께 저장했으면 %s도 덮지 않는다', async (_name, list) => {
    await floor('board-lead', [synced([taken, others])], [during(wrote('bulk', { [list]: [mark('2/1', 'basic')] }))]);
    expect([cardOf('2/1').dataset.pickedName, cardOf('3/1').dataset.pickedName]).toEqual(['내 이름', '이영희']);
  });

  it('그 주문이 막혔는지도 옛 답으로 고치지 않는다', async () => {
    await floor('board-lead', [synced([], { blocks: { 2: { all: held }, 3: { all: held } } })], [during(wrote('start', { mark: mark('2/1', 'need', [ME]) }))]);
    expect([cardOf('2/1').dataset.ppBlock ?? '', cardOf('3/1').dataset.ppBlock]).toEqual(['', 'hold']);
  });

  it('제작 완료처럼 어느 주문인지 적히지 않은 저장이면 그 답은 그리지 않는다', async () => {
    const seen = await floor('board-lead', [synced([taken, others]), ok({}), synced([others])], [during(wrote('complete', {})), tick]); // 가운데 답은 탭 숫자의 것이다.
    expect(cardOf('2/1').dataset.pickedName).toBe('내 이름');
    expect(sinces(seen)).toEqual([FIRST, FIRST]);
    expect(cardOf('3/1').dataset.pickedName).toBe('이영희');
  });

  it('받기 전에 저장한 것은 받은 대로 그린다', async () => {
    const seen = await floor('board-lead', [synced([taken]), synced([])], [wrote('start', { mark: mark('2/1', 'need', [ME]) }), ask, tick]);
    expect(cardOf('2/1').dataset.pickedName).toBe('김철수');
    expect(sinces(seen)).toEqual([FIRST, LATER]);
  });

  it('저장을 거절당해 받는 것이면 막힌 것은 바로 그린다', async () => {
    await floor('board-lead', [synced([], { blocks: { 2: { all: held } } })], [
      together(() => { hooks().syncTick?.(true); }, wrote('start', { mark: mark('2/1', 'need', [ME]) }))]);
    expect(cardOf('2/1').dataset.ppBlock).toBe('hold');
  });
});

describe('다른 부품이 바로 받게 할 때', () => {
  it('저장이 막혔다는 답을 받으면 확인 창에 걸린 카드도 막힌 것으로 바꾼다', async () => {
    const seen = await floor('board-lead', [
      no('보류한 주문이에요.', { code: 'HOLD_ACTIVE', mark: mark('2/1', 'none') }),
      synced([], { blocks: { 2: { all: { kind: 'hold', text: '보류', why: '보류한 주문이에요.' } } } }),
    ], [press('2/1', 'basic'), wait(1000), run, wait(1000)]);
    expect(sentOf(seen)).toHaveLength(2);
    expect(cardOf('2/1').dataset.ppBlock).toBe('hold');
  });

  it('현장 알람이 오면 30초를 기다리지 않고 받는다', async () => {
    type Alarm = { handle: (note: unknown) => void };
    const alarm = (note: unknown): Step => () => { (window as unknown as { FOMSFloorAlarm: Alarm }).FOMSFloorAlarm.handle(note); };
    const seen = await floor('board-lead', [ok({ urgent: [], notices: [] }), synced([taken]), synced([])], [
      () => { new Function(floorAlarm)(); },
      alarm({ notification_type: 'PRODUCTION_FLOOR_RELEASE', order_id: 2 }),
      alarm({ floor_closed: true, notification_ids: [7] }),
      alarm({ notification_type: 'ORDER_CREATED', order_id: 2 }),
    ]);
    expect(asked(seen)).toHaveLength(2);
    expect(cardOf('2/1').dataset.pickedName).toBe('김철수');
  });

  it('이미 내 것인 카드도 서버가 준 사람으로 고친다', async () => {
    await floor('mine-cutter', [synced([{ part: 'cut', ...mark('6/1', 'need', [ME]) }])], [tick]);
    expect(cardOf('6/1').dataset.pickedName).toBe('시험재단');
  });
});
