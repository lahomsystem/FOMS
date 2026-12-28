/** 새 요청이 왔을 때 서랍을 열고 줄을 짚는 일. 같은 시험을 옛 스크립트와 새 엔트리에 함께 건다. */
import { describe, expect, it, vi } from 'vitest';
import type { Item } from '../../../frontend/drawing_base/request_drawer/item';
import { need, press, settled } from '../support/screen';
import { json } from '../support/server';
import { answer, api, BOTH, DISMISS_URL, isOpen, LIST_URL, row, setGlobal, showDrawer } from './drawer-screen';

type Listener = (note?: { notification_type?: string }) => void;

function fakeSocket(connected = true) {
  const heard: [string, Listener][] = [];
  return {
    connected,
    on: (name: string, listener: Listener) => { heard.push([name, listener]); },
    async send(name: string, note?: { notification_type?: string }) {
      heard.filter(([one]) => one === name).forEach(([, listener]) => { listener(note); });
      await settled();
    },
    heard,
  };
}

const REVISION = { notification_type: 'DRAWING_REVISION' };
const fresh = (id: number, more: Partial<Item> = {}): Item => row(id, { unseen: true, ...more });
const flashed = (): string[] => Array.from(document.querySelectorAll('.is-flash'), (card) => card.getAttribute('data-dwrd-item')!);
const swap = (): boolean => document.dispatchEvent(new Event('foms:erp-shell-fragment-swapped'));

describe.each(BOTH)('%s 요청 서랍의 실시간', (_, run) => {
  async function showLive(items: Item[], socket = fakeSocket()) {
    const drawer = await showDrawer(run, items, () => { setGlobal('__appSocket', socket); });
    const count = (): number => drawer.server.sentTo(LIST_URL).length;
    return { ...drawer, socket, count, next: (list: Item[]) => { drawer.server.on(LIST_URL, () => answer(list)); } };
  }

  it('화면을 처음 열 때는 안 본 요청이 있어도 저절로 열지 않는다', async () => {
    await showLive([fresh(5)]);
    expect(isOpen()).toBe(false);
  });

  it.each(['DRAWING_REVISION', 'DRAWING_FACTORY_REQUEST'])('%s 신호가 오면 열고 가장 새 줄을 짚는다', async (type) => {
    const { socket, next } = await showLive([fresh(5)]);
    next([fresh(5), fresh(7), fresh(6)]);
    await socket.send('erp_notification', { notification_type: type });
    expect([isOpen(), flashed()]).toEqual([true, ['7']]);
  });

  it('다른 알림이면 받아 오지 않는다', async () => {
    const { socket, count } = await showLive([fresh(5)]);
    await socket.send('erp_notification', { notification_type: 'CHAT' });
    await socket.send('erp_notification');
    expect(count()).toBe(1);
  });

  it('신호는 왔는데 새 번호가 없으면 안 본 요청 하나를 짚는다', async () => {
    const { socket } = await showLive([row(9), fresh(5, { src: 'as' }), fresh(4), fresh(3)]);
    await socket.send('erp_notification', REVISION);
    expect(flashed()).toEqual(['4']);
  });

  it('짚은 줄은 2.4초 뒤 가라앉고, 그 전에 다시 그리면 이어서 반짝인다', async () => {
    await showLive([fresh(5)]);
    vi.useFakeTimers({ toFake: ['setTimeout', 'Date'] });
    api().open();
    api().flash(5);
    vi.advanceTimersByTime(1000);
    api().open();
    expect(flashed()).toEqual(['5']);
    vi.advanceTimersByTime(1300);
    expect(flashed()).toEqual(['5']);
    vi.advanceTimersByTime(100);
    expect(flashed()).toEqual([]);
  });

  it('다시 붙었을 때만 받아 온다', async () => {
    const { socket, count, next } = await showLive([fresh(5)], fakeSocket(false));
    await socket.send('connect');
    expect(count()).toBe(1);
    next([fresh(5), fresh(6)]);
    await socket.send('connect');
    expect([count(), isOpen(), flashed()]).toEqual([2, true, ['6']]);
  });

  it('탭이 다시 보이면 받아 오고, 새 요청이 없으면 열지 않는다', async () => {
    const { count, next } = await showLive([fresh(5)]);
    next([fresh(5), fresh(8, { src: 'as' }), row(9)]);
    const state = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden');
    document.dispatchEvent(new Event('visibilitychange'));
    await settled();
    expect(count()).toBe(1);
    state.mockReturnValue('visible');
    document.dispatchEvent(new Event('visibilitychange'));
    await settled();
    expect([count(), isOpen()]).toEqual([2, false]);
  });

  it('소켓이 늦게 생기면 1.5초마다 스무 번까지 붙어 본다', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout'] });
    const opening = showDrawer(run, [], () => { setGlobal('__appSocket', undefined); });
    await vi.advanceTimersByTimeAsync(1500 * 19);
    await opening;
    const inTime = fakeSocket();
    setGlobal('__appSocket', inTime);
    await vi.advanceTimersByTimeAsync(1500);
    expect(inTime.heard).toHaveLength(2);
  });

  it('스무 번이 지나면 그만두고, 화면 조각이 바뀌면 다시 붙어 본다', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout'] });
    const opening = showDrawer(run, [], () => { setGlobal('__appSocket', undefined); });
    await vi.advanceTimersByTimeAsync(1500 * 25);
    await opening;
    const late = fakeSocket();
    setGlobal('__appSocket', late);
    await vi.advanceTimersByTimeAsync(1500 * 5);
    expect(late.heard).toHaveLength(0);
    setGlobal('__appSocket', undefined);
    swap();
    setGlobal('__appSocket', late);
    await vi.advanceTimersByTimeAsync(1500);
    expect(late.heard).toHaveLength(2);
  });

  it('같은 소켓은 한 번만 듣고, 바뀐 소켓에는 새로 붙는다', async () => {
    const { socket } = await showLive([]);
    swap();
    expect(socket.heard).toHaveLength(2);
    const other = fakeSocket();
    setGlobal('__appSocket', other);
    swap();
    expect(other.heard).toHaveLength(2);
    const taken = { ...fakeSocket(), __fomsDwrdBound: true };
    setGlobal('__appSocket', taken);
    swap();
    expect(taken.heard).toHaveLength(0);
  });

  it('종의 숫자가 바뀌면 받아 오되, 소켓으로 받아 온 바로 뒤에는 건너뛴다', async () => {
    let tell: (count: number) => void = () => undefined;
    const names: string[] = [];
    const socket = fakeSocket();
    const { server } = await showDrawer(run, [fresh(5)], () => {
      setGlobal('__appSocket', socket);
      setGlobal('FOMSNotificationBadge', { subscribe: (name: string, listener: typeof tell) => { names.push(name); tell = listener; } });
    });
    const count = (): number => server.sentTo(LIST_URL).length;
    expect(names).toEqual(['drawing-request-drawer']);
    tell(3);
    tell(3);
    await settled();
    expect(count()).toBe(1);
    tell(4);
    await settled();
    expect(count()).toBe(2);
    await socket.send('erp_notification', REVISION);
    tell(5);
    await settled();
    expect(count()).toBe(3);
    const now = Date.now();
    vi.spyOn(Date, 'now').mockReturnValue(now + 2100);
    tell(2);
    await settled();
    expect(count()).toBe(4);
  });

  it('서랍이 감춰진 사람에게는 신호가 와도 받아 오지 않는다', async () => {
    const socket = fakeSocket();
    const { server } = await showDrawer(run, () => json({}, 403), () => { setGlobal('__appSocket', socket); });
    await socket.send('erp_notification', REVISION);
    expect(server.requests).toHaveLength(1);
  });

  it('스크립트가 다시 돌면 전역은 빈 새것으로 바뀌고, 누르는 일은 두 번 하지 않는다', async () => {
    const { root, server, next } = await showLive([row(3, { late: true })]);
    const first = api();
    await run();
    expect(api()).not.toBe(first);
    expect([api().items(), first.items().length]).toEqual([[], 1]);
    await press(root, '[data-dwrd-tab]');
    expect([isOpen(), first.isOpen(), api().isOpen()]).toEqual([true, true, false]);
    server.on(DISMISS_URL, () => json({ success: true }));
    await press(root, '[data-dwrd-dismiss]');
    expect(server.sentTo(DISMISS_URL)).toHaveLength(0);
    next([row(3, { late: true })]);
    await api().reload();
    api().open();
    need(root, '[data-dwrd-dismiss]').click();
    await settled();
    expect(server.sentTo(DISMISS_URL)).toHaveLength(1);
  });
});
