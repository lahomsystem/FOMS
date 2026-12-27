import { describe, expect, it, vi } from 'vitest';
import { cardOf } from './board-parts-scene';
import { together, wait } from './home-screen';
import { asked, floor, hear, leave, onlyNew, show, signal, socket, synced } from './sync-scene';

const joins = (seen: { log: unknown[][] }): number => seen.log.filter(([kind, name]) => kind === 'emit' && name === 'join_production_floor').length;
const none = synced([]);

describe('도면이 바뀌었다는 신호', () => {
  it('화면에 있는 주문이면 곧바로 받는다', async () => {
    const seen = await floor('board-lead', [none, none], [signal(2), signal('3')]);
    expect(asked(seen)).toHaveLength(2);
  });

  it('카드가 빠져 있어도 함께 지켜보는 주문이면 받는다', async () => {
    const seen = await floor('mine-cutter', [none], [signal(33)]);
    expect(asked(seen)).toHaveLength(1);
  });

  it('화면에 없는 주문이나 이상한 신호는 넘긴다', async () => {
    const heard = [signal(999), signal(0), signal(-2), signal('둘'), signal(null), hear('production_drawing_changed'), hear('production_drawing_changed', null)];
    const seen = await floor('board-lead', [none], [...heard, signal(1)]);
    expect(asked(seen)).toHaveLength(1);
  });

  it('이미 받는 중이면 0.7초 뒤에 다시 받는다', async () => {
    const seen = await floor('board-lead', [none, none], [together(signal(2), signal(1)), wait(699), wait(1), wait(5000)]);
    expect(asked(seen)).toHaveLength(2);
  });

  it.each([[4199, 1], [4200, 0]])('인터넷이 끊겨 있으면 0.7초마다 여섯 번까지만 다시 해 본다: %i밀리초 뒤에 이어지면 %i번 받는다', async (ms, times) => {
    let online = false;
    const before = (): void => {
      online = false;
      vi.spyOn(navigator, 'onLine', 'get').mockImplementation(() => online);
    };
    const seen = await floor('board-lead', times ? [none] : [], [signal(2), wait(ms), () => { online = true; }, wait(10000)], { before });
    expect(asked(seen)).toHaveLength(times);
  });

  it('화면이 가려져 있으면 다시 보일 때 한 번 받는다', async () => {
    const seen = await floor('board-lead', [none], [show(true), show(false), together(signal(2), signal(1)), wait(5000), show(false), show(true), show(true)]);
    expect(asked(seen)).toHaveLength(1);
  });

  it('가려진 동안 온 신호를 이미 받았으면 다시 보일 때 또 받지 않는다', async () => {
    let seen = 0;
    const result = await floor('board-lead', [none], [
      show(false), signal(2), () => { vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible'); }, signal(2), () => { seen += 1; }, show(true),
    ]);
    expect(asked(result)).toHaveLength(1);
    expect(seen).toBe(2);
  });
});

describe('소켓', () => {
  it('붙어 있으면 바로 방에 들고, 다시 이어질 때마다 또 든다', async () => {
    const seen = await floor('board-lead', [], [hear('connect'), hear('connect')]);
    expect(joins(seen)).toBe(3);
  });

  it('아직 붙지 않았으면 붙을 때 든다', async () => {
    const seen = await floor('board-lead', [], [hear('connect')], { before: () => { socket.connected = false; } });
    expect(joins(seen)).toBe(1);
  });

  it('소켓이 늦게 생기면 1초마다 찾아서 듣는다', async () => {
    const seen = await floor('board-lead', [none], [wait(2000), signal(2), wait(1000), signal(2)], { late: 3 });
    expect(asked(seen)).toHaveLength(1);
    expect(joins(seen)).toBe(1);
  });

  it('40초 안에 생기지 않으면 그만 찾는다', async () => {
    const answers = [none, none];
    expect(joins(await floor('board-lead', [none], [wait(40000), wait(5000)], { late: 40 }))).toBe(1);
    expect(joins(await floor('board-lead', answers, [wait(40000), wait(20000)], { late: 41 }))).toBe(0);
  });

  it('찾아 주는 함수가 없으면 창에 걸린 소켓을 쓰고, 소켓이 아니면 쓰지 않는다', async () => {
    const heard: string[] = [];
    const hang = (value: unknown) => (): void => {
      vi.stubGlobal('getAppSocket', undefined);
      vi.stubGlobal('__appSocket', value);
    };
    const live = { connected: false, on: (name: string) => { heard.push(name); }, off: () => undefined };
    const drawn = (): number => heard.filter((name) => name === 'production_drawing_changed').length;
    await floor('board-lead', [], [], { before: hang(live) });
    expect(drawn()).toBe(2);
    await onlyNew('board-lead', [], [], { before: hang(live) });
    expect(drawn()).toBe(3);
    await floor('board-lead', [none], [wait(30000)], { before: hang({ connected: true }) });
  });

  it('방에 드는 것이 실패해도 신호는 듣는다', async () => {
    const listeners = new Map<string, (message: unknown) => void>();
    const broken = {
      connected: true, off: () => undefined, emit: () => { throw new Error('끊겼습니다'); },
      on: (name: string, listener: (message: unknown) => void) => { listeners.set(name, listener); },
    };
    const seen = await floor('board-lead', [none], [() => { listeners.get('production_drawing_changed')?.({ order_id: 2 }); }], {
      before: () => { vi.stubGlobal('getAppSocket', () => broken); },
    });
    expect(asked(seen)).toHaveLength(1);
    expect(seen.log.filter(([kind]) => kind === 'error')).toEqual([]);
  });
});

describe('화면을 떠나면', () => {
  it('방에서 나가지 않고 듣기만 모두 그만둔다', async () => {
    const counts: number[] = [];
    const count = (): void => { counts.push([...socket.heard.values()].flat().length); };
    const seen = await onlyNew('board-lead', [], [count, leave, count, signal(2), hear('connect'), wait(60000), show(false), show(true)]);
    expect(counts).toEqual([2, 0]);
    expect(seen.log.filter(([kind]) => kind === 'emit')).toEqual([['emit', 'join_production_floor']]);
    expect(asked(seen)).toHaveLength(0);
  });

  it('소켓을 찾던 것과 다시 받으려던 것도 그만둔다', async () => {
    const late = await onlyNew('board-lead', [], [leave, wait(10000)], { late: 3 });
    expect(joins(late)).toBe(0);
    const seen = await onlyNew('board-lead', [none], [together(signal(2), signal(2)), leave, wait(5000)]);
    expect(asked(seen)).toHaveLength(1);
  });

  it('가려진 사이에 떠났으면 다시 보여도 받지 않는다', async () => {
    const seen = await onlyNew('board-lead', [], [show(false), signal(2), leave, show(true)]);
    expect(asked(seen)).toHaveLength(0);
  });
});

it('도면 판이 없는 화면에서도 신호를 듣다가, 받는 부품이 없으면 넘긴다', async () => {
  const seen = await floor('board-lead', [], [signal(2), wait(5000)], { before: () => { document.querySelector('[data-pp-since]')?.removeAttribute('data-pp-since'); } });
  expect(joins(seen)).toBe(1);
  expect(asked(seen)).toHaveLength(0);
  expect(cardOf('2/1')).toBeTruthy();
});
