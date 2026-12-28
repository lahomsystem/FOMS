/** 옛 머리의 실시간 연결 스크립트와 새 코드가 같은 차례로 같은 일을 하는지 본다. */
import { expect, test, vi } from 'vitest';
import oldHead from '../../../templates/partials/shared/layout_head.html?raw';
import { page, put, run, same, type Note, type Pair, type Stage } from './head_old_and_new';

const oldText = /\(function initGlobalSocketIO\(\) \{[\s\S]*?\n {8}\}\)\(\);/.exec(oldHead.replace(/\r\n/g, '\n'))![0];
const LOADER = '<script id="global-socketio-loader" type="text/plain"></script>';
const config = (text: string): string => `<script id="socket-config" type="application/json">${text}</script>`;
const PLAIN = '{"forcePolling":false,"allowPollingFallback":false}';
const EVENTS = ['connect', 'connect_error', 'disconnect', 'connected', 'erp_notification'];

let note: Note;
let made: ReturnType<typeof makeSocket>[] = [];

function makeSocket(id: string) {
  const heard = new Map<string, Set<(data?: unknown) => void>>();
  const of = (name: string) => heard.get(name) ?? heard.set(name, new Set()).get(name)!;
  return {
    id,
    connected: false,
    connectFails: false,
    on(name: string, listener: () => void) { note('on', name); of(name).add(listener); },
    off(name: string, listener: () => void) { note('off', name); of(name).delete(listener); },
    connect() { note('다시 이음', id); if (this.connectFails) throw new Error('못 이음'); },
    tell(name: string, data?: unknown) { note('소식', name, of(name).size); of(name).forEach((listener) => listener(data)); },
  };
}

const io = (options: unknown) => {
  note('연결 엶', options);
  made.push(makeSocket(`소켓${made.length + 1}`));
  return made[made.length - 1];
};
const called = (name: string) => (...words: unknown[]): void => note(name, ...words);

const pair: Pair = {
  old: () => run(oldText),
  now: () => import('../../../frontend/frame/head/socket'),
  names: ['io', 'getAppSocketOptions', 'getAppSocket', '__appSocket', 'globalSocket', '__globalSocketHandlers', '__globalSocketInitialized',
    '__appSocketReconnectScheduled', 'FOMSNotificationBadge', 'FOMSNotificationCenter', 'FOMSAlertSync', 'FOMSUrgentAlert', 'FOMSDrawingAlert',
    'loadGlobalNotificationBadge', 'loadNotificationBadge', 'loadNotifications'],
  prepare(write) {
    note = write;
    made = [];
    page.FOMS_DEBUG = true;
    page.io = io;
    document.body.innerHTML = LOADER + config(PLAIN);
  },
};

const state = ({ note: write }: Stage): void => write('상태', page.__globalSocketInitialized, page.__appSocketReconnectScheduled,
  page.globalSocket?.id, page.__appSocket?.id, Object.keys(page.__globalSocketHandlers ?? {}), typeof page.getAppSocket, typeof page.getAppSocketOptions);
const lines = (log: unknown[][], word: string): unknown[][] => log.filter(([first]) => first === word);

function fillAlerts(): void {
  page.FOMSNotificationBadge = { refresh: called('배지') };
  page.FOMSNotificationCenter = { refreshIfOpen: called('목록') };
  page.FOMSAlertSync = { resync: called('다른 탭') };
  page.FOMSUrgentAlert = { resync: called('급한 창 맞춤'), handle: called('급한 창') };
  page.FOMSDrawingAlert = { handle: called('도면 창') };
}

test.each([
  ['처음 값', PLAIN],
  ['폴링도 됨', '{"forcePolling":false,"allowPollingFallback":true}'],
  ['폴링만', '{"forcePolling":true,"allowPollingFallback":true}'],
  ['폴링만 · 되돌림 없음', '{"forcePolling":true,"allowPollingFallback":false}'],
  ['빈 값', '{}'],
  ['깨진 글', '{'],
])('설정에 맞는 방법으로 연결을 한 번 연다: %s', async (_name, text) => {
  const log = await same(pair, (stage) => {
    state(stage);
    stage.note('다시 부름', page.getAppSocket() === page.globalSocket, page.getAppSocketOptions());
  }, () => { document.body.innerHTML = config(text); });
  expect(lines(log, '연결 엶')).toHaveLength(1);
  expect(lines(log, 'on').map(([, name]) => name)).toEqual(EVENTS);
});

test('설정 자리가 없으면 폴링도 쓴다', async () => {
  const log = await same(pair, state, () => { document.body.innerHTML = ''; });
  expect(lines(log, '연결 엶')[0]![1]).toMatchObject({ transports: ['websocket', 'polling'], upgrade: true, timeout: 30000 });
});

test('개발 표시가 없으면 기록을 남기지 않는다', async () => {
  const log = await same(pair, () => { EVENTS.forEach((name) => made[0]!.tell(name, 'transport close')); }, () => { page.FOMS_DEBUG = false; });
  expect(lines(log, 'log')).toEqual([]);
  expect(lines(log, 'warn')).toEqual([]);
});

test('이미 연결했으면 다시 하지 않는다', async () => {
  const log = await same(pair, async (stage) => { await stage.again(); state(stage); });
  expect(lines(log, '연결 엶')).toHaveLength(1);
});

test('다른 스크립트가 먼저 만든 연결과 함수와 듣기를 그대로 쓴다', async () => {
  const log = await same(pair, (stage) => {
    state(stage);
    EVENTS.forEach((name) => made[0]!.tell(name));
    stage.note('그대로', page.getAppSocketOptions());
  }, () => {
    page.getAppSocketOptions = () => '남의 설정';
    page.getAppSocket = () => { note('남의 함수'); return io('남의 것'); };
    page.__globalSocketHandlers = Object.fromEntries(['onConnect', 'onConnectError', 'onDisconnect', 'onConnected', 'onErpNotification']
      .map((name) => [name, called(`남의 ${name}`)]));
  });
  expect(log).toContainEqual(['남의 onErpNotification', undefined]);
  expect(log).toContainEqual(['그대로', '남의 설정']);
});

test('먼저 열어 둔 연결이 있으면 새로 열지 않는다', async () => {
  const log = await same(pair, state, () => { page.__appSocket = makeSocket('먼저'); });
  expect(lines(log, '연결 엶')).toEqual([]);
});

test('연결을 만들지 못하면 알리고, 다음에 다시 할 수 있게 둔다', async () => {
  const log = await same(pair, state, () => { page.getAppSocket = () => null; });
  expect(log).toContainEqual(['error', '[Global Socket.IO] ❌ Socket.IO 인스턴스 생성 실패']);
});

test('Socket.IO 가 사라진 뒤 연결을 찾으면 null 을 준다', async () => {
  const log = await same(pair, ({ note: write }) => {
    delete page.io;
    page.__appSocket = null;
    write('찾음', page.getAppSocket());
  });
  expect(log).toContainEqual(['찾음', null]);
});

test('Socket.IO 가 늦게 실리면 그때 연결한다', async () => {
  const log = await same(pair, async (stage) => {
    await stage.again();
    stage.note('표시', document.getElementById('global-socketio-loader')!.dataset.fomsSocketLoadBound);
    page.io = io;
    document.getElementById('global-socketio-loader')!.dispatchEvent(new Event('load'));
    document.dispatchEvent(new Event('DOMContentLoaded'));
    state(stage);
  }, () => { delete page.io; });
  expect(lines(log, '연결 엶')).toHaveLength(1);
  expect(lines(log, 'error')).toEqual([]);
});

test('Socket.IO 를 못 받으면 한 번 알린다', async () => {
  const log = await same(pair, (stage) => {
    document.getElementById('global-socketio-loader')!.dispatchEvent(new Event('error'));
    document.dispatchEvent(new Event('DOMContentLoaded'));
    state(stage);
  }, () => { delete page.io; });
  expect(lines(log, 'error')).toEqual([['error', '[Global Socket.IO] ❌ Socket.IO 스크립트 로드 실패']]);
});

test('못 받았다는 이벤트가 먼저 지나갔어도 문서를 다 읽으면 알린다', async () => {
  const failed = (early: boolean) => async (stage: Stage): Promise<void> => {
    if (early) document.getElementById('global-socketio-loader')!.dispatchEvent(new Event('error'));
    document.dispatchEvent(new Event('DOMContentLoaded'));
    state(stage);
  };
  // 옛 스크립트는 파일보다 먼저 돌아 이벤트를 받고, 새 스크립트는 그 뒤에 돌아 받지 못한다. 남는 기록은 같아야 한다.
  let turn = 0;
  const log = await same(pair, (stage) => failed(turn++ === 0)(stage), () => { delete page.io; });
  expect(lines(log, 'error')).toHaveLength(1);
});

test('Socket.IO 를 싣는 줄이 없으면 알리고 그만둔다', async () => {
  const log = await same(pair, state, () => { delete page.io; document.body.innerHTML = config(PLAIN); });
  expect(log[0]).toEqual(['error', '[Global Socket.IO] ❌ Socket.IO loader를 찾을 수 없습니다.']);
});

test('연결되면 종과 알림 창을 맞춘다', async () => {
  const log = await same(pair, () => { made[0]!.connected = true; made[0]!.tell('connect'); made[0]!.tell('connected', { user: 1 }); }, fillAlerts);
  expect(log).toContainEqual(['배지', { force: false, reason: 'socket-connect' }]);
  expect(log).toContainEqual(['급한 창 맞춤', 'socket-connect']);
});

test.each([
  ['급한 알림', { urgent: true, id: 1 }],
  ['보통 알림', { urgent: false, id: 2 }],
  ['값이 없는 알림', undefined],
  ['값이 null 인 알림', null],
])('알림이 오면 알맞은 창에 넘긴다: %s', async (_name, data) => {
  const log = await same(pair, () => { made[0]!.tell('erp_notification', data); }, fillAlerts);
  expect(log).toContainEqual(['배지', { force: true, reason: 'erp-notification' }]);
  expect(lines(log, '급한 창')).toHaveLength(data?.urgent ? 1 : 0);
  expect(lines(log, '도면 창')).toHaveLength(data && !data.urgent ? 1 : 0);
});

test('급한 알림 창이 없으면 급한 알림도 도면 알림 창에 넘긴다', async () => {
  const log = await same(pair, () => { made[0]!.tell('erp_notification', { urgent: true }); }, () => { fillAlerts(); delete page.FOMSUrgentAlert; });
  expect(lines(log, '도면 창')).toHaveLength(1);
});

test('알림 도구가 하나도 없어도 멈추지 않는다', async () => {
  await same(pair, () => { made[0]!.tell('connect'); made[0]!.tell('erp_notification', { urgent: true }); });
});

test('알림 도구에 부를 함수가 없으면 건너뛴다', async () => {
  await same(pair, () => { made[0]!.tell('connect'); made[0]!.tell('erp_notification', {}); }, () => {
    for (const name of ['FOMSNotificationBadge', 'FOMSNotificationCenter', 'FOMSAlertSync']) page[name] = {};
    page.loadNotificationBadge = '함수 아님';
  });
});

test.each(['block', 'none', ''])('배지 도구가 없으면 옛 함수로 새로 읽고, 펼친 목록만 다시 부른다: %s', async (display) => {
  const log = await same(pair, () => { made[0]!.tell('connect'); made[0]!.tell('erp_notification'); }, () => {
    for (const name of ['loadGlobalNotificationBadge', 'loadNotificationBadge', 'loadNotifications']) page[name] = called(name);
    const panel = document.createElement('div');
    panel.id = 'global-notification-panel';
    panel.style.display = display;
    document.body.append(panel);
  });
  expect(lines(log, 'loadNotifications')).toHaveLength(display === 'block' ? 2 : 0);
  expect(lines(log, 'loadNotificationBadge').map(([, force]) => force)).toEqual([false, true]);
});

test.each([
  ['transport close', 1], ['transport error', 1], ['ping timeout', 1], ['io client disconnect', 0], ['io server disconnect', 0],
])('끊긴 까닭에 따라 2초 뒤 다시 잇는다: %s', async (reason, times) => {
  const log = await same(pair, (stage) => {
    made[0]!.tell('disconnect', reason);
    made[0]!.tell('disconnect', reason);
    state(stage);
    vi.advanceTimersByTime(1999);
    stage.note('2초 바로 앞');
    vi.advanceTimersByTime(1);
    state(stage);
  });
  expect(lines(log, '다시 이음')).toHaveLength(times);
  if (times) expect(log.findIndex(([word]) => word === '다시 이음')).toBeGreaterThan(log.findIndex(([word]) => word === '2초 바로 앞'));
});

test.each([
  ['다시 이어진 뒤', () => { made[0]!.connected = true; }],
  ['잇다가 오류', () => { made[0]!.connectFails = true; }],
  ['잇는 함수 없음', () => { Object.assign(made[0]!, { connect: undefined }); }],
  ['자리가 빔', () => { page.__appSocket = null; }],
  ['다른 연결로 바뀜', () => { page.__appSocket = makeSocket('바뀐 것'); }],
])('기다리는 사이 달라졌으면 그때의 연결을 본다: %s', async (_name, change) => {
  for (const [event, data] of [['disconnect', 'ping timeout'], ['connect_error', { message: '막힘' }]] as const) {
    await same(pair, (stage) => {
      made[0]!.tell(event, data);
      change();
      vi.advanceTimersByTime(2000);
      state(stage);
      made[0]!.tell(event, data);
      vi.advanceTimersByTime(2000);
    });
  }
});

test('기록 표시는 부를 때마다 다시 본다', async () => {
  await same(pair, () => { made[0]!.tell('connect'); }, () => { let count = 0; put(page, 'FOMS_DEBUG', () => (count += 1) % 2 === 0); });
});
