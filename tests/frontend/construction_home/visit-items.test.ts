import { beforeEach, expect, onTestFinished, test, vi } from 'vitest';
import { need, press, settled } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { ORDER, TODAY, startLog, visitItemsOf } from './gate-parts-screen';
import type { Side, VisitItems } from './gate-parts-screen';

const LIST = `GET /api/orders/${ORDER}/construction/visit-items`;
const BOX = 'input[data-foms-visit-item]';
const ITEMS = [
  { ref: 'uid-a', name: '부엌가구', last_label: '12/16', precheck: true },
  { ref: 'uid-b', name: '화장대 <b>', last_label: '12/20', precheck: false },
  { ref: null, name: null, last_label: null, precheck: false },
];
const list = (items: unknown, split = true): Reply => () => json({ success: true, data: { split, items } });

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'], now: new Date(`${TODAY}T00:30:00`) });
  onTestFinished(() => { vi.useRealTimers(); });
});

interface Opened {
  api: VisitItems;
  host: HTMLElement;
  log: string[];
  server: ReturnType<typeof startLog>['server'];
  headers: Record<string, string>[];
  isOpen: { now: boolean };
  mount(): Promise<void>;
  /** 지금 창의 모양과 부르는 쪽이 받는 값을 적는다. */
  note(): void;
}

async function open(side: Side, { day = '2026-12-14' as string | null, hasAnchor = true } = {}): Promise<Opened> {
  const { server, log, headers } = startLog();
  const row = day === null ? '' : `<i data-order-id="${ORDER}" data-visit-date="${day}"></i>`;
  document.body.innerHTML = `${row}<div id="host"><p id="anchor"></p><hr></div>`;
  const host = need(document, '#host');
  const api = await visitItemsOf(side);
  const isOpen = { now: true };
  const note = (): void => {
    const checks = Array.from(host.querySelectorAll<HTMLInputElement>(BOX), (box) => `${box.value}:${box.checked}`);
    log.push(JSON.stringify([host.innerHTML, checks, api.visitBlocked(host), api.leavesRemaining(host),
      api.visitButtonLabel(host, '시공 완료'), api.extendVisitBody(host, ORDER, { completion_note: '메모' })]));
  };
  const mount = (): Promise<void> => api.mountVisitItems(host, () => (hasAnchor ? host.querySelector('#anchor') : null), ORDER, () => isOpen.now, note);
  return { api, host, log, server, headers, isOpen, mount, note };
}

/** 같은 일을 옛 스크립트와 새 코드에 시키고, 남긴 것이 한 글자도 다르지 않은지 본다. */
async function same(scene: (opened: Opened) => Promise<void>, options: Parameters<typeof open>[1] = {}): Promise<string[]> {
  const logs: string[][] = [];
  for (const side of ['old', 'new'] as const) {
    const opened = await open(side, options);
    await scene(opened);
    opened.note();
    logs.push(opened.log);
  }
  expect(logs[1]).toEqual(logs[0]);
  return logs[1] ?? [];
}

test('읽는 동안에는 단추를 막고, 다 읽으면 마지막 시공일인 제품만 골라 둔다', async () => {
  const log = await same(async ({ server, mount }) => {
    server.on(LIST, list(ITEMS));
    await mount();
  });
  expect(log).toHaveLength(4);
  expect(log[0]).toContain('제품 목록을 읽는 중이에요');
  expect(log[1]).toBe(`GET /api/orders/${ORDER}/construction/visit-items?date=2026-12-14 same-origin `);
  expect(JSON.parse(log[2] ?? '').slice(1)).toEqual([
    ['uid-a:true', 'uid-b:false', ':false'], false, true, '오늘 시공 끝 — 남은 제품 2개',
    { completion_note: '메모', done_item_uids: ['uid-a'], visit_date: '2026-12-14' },
  ]);
  expect(log[2]).toContain('12/20 시공 남음');
});

test('고를 때마다 알리고, 하나도 안 고르면 막으며, 다 고르면 원래 단추 글로 돌아온다', async () => {
  const log = await same(async ({ server, host, mount }) => {
    server.on(LIST, list(ITEMS));
    await mount();
    for (const box of Array.from(host.querySelectorAll<HTMLInputElement>(BOX))) await press(box.parentElement as HTMLElement, BOX);
    await press(host, BOX);
  });
  const states = log.slice(3).map((line) => JSON.parse(line).slice(2, 5));
  expect(states).toEqual([
    [true, true, '오늘 시공 끝 — 남은 제품 3개'], [false, true, '오늘 시공 끝 — 남은 제품 2개'], [false, true, '오늘 시공 끝 — 남은 제품 1개'],
    [false, false, '시공 완료'], [false, false, '시공 완료'],
  ]);
});

test('넣을 자리를 못 찾으면 창 끝에 붙인다', async () => {
  const log = await same(async ({ server, mount }) => {
    server.on(LIST, list(ITEMS));
    await mount();
  }, { hasAnchor: false });
  expect(log[2]).toContain('<hr><section');
});

test.each<[string, Reply]>([
  ['끊김', () => cut],
  ['거절 400', () => json({ success: false, error: '안 됨' }, 400)],
  ['거절 403', () => json({ success: false, error: '권한이 없습니다.' }, 403)],
  ['거절 409', () => json({ success: false, code: 'X' }, 409)],
  ['자료 없음', () => json({ success: true, data: null })],
  ['JSON 이 아닌 답', () => page(200)],
])('목록을 못 읽으면(%s) 단추를 막고, 다시 읽기를 누르면 다시 받는다', async (_name, reply) => {
  const log = await same(async ({ server, host, mount }) => {
    server.on(LIST, reply);
    await mount();
    server.on(LIST, list(ITEMS));
    await press(host, '.foms-visit-items__retry');
    await settled();
  });
  expect(log[2]).toContain('제품 목록을 못 읽었어요');
  expect(JSON.parse(log[2] ?? '').slice(1)).toEqual([[], true, false, '시공 완료', { completion_note: '메모' }]);
  expect(log.filter((line) => line.startsWith('GET'))).toHaveLength(2);
  expect(log.slice(-1)[0]).toContain('부엌가구');
});

test.each<[string, Reply]>([
  ['나눠 시공하지 않음', list(ITEMS, false)], ['남은 제품 없음', list([])], ['목록이 아님', list(null)],
])('고를 것이 없으면(%s) 아무것도 남기지 않는다', async (_name, reply) => {
  const log = await same(async ({ server, mount }) => {
    server.on(LIST, reply);
    await mount();
  });
  expect(JSON.parse(log[2] ?? '')).toEqual(['<p id="anchor"></p><hr>', [], false, false, '시공 완료', { completion_note: '메모' }]);
});

test('나눠 시공하는 줄이 없으면 서버를 부르지 않는다', async () => {
  const log = await same(({ mount }) => mount(), { day: null });
  expect(log).toHaveLength(2);
});

test('읽는 사이 창이 다른 주문으로 바뀌면 늦게 온 답을 버린다', async () => {
  const log = await same(async ({ server, isOpen, mount }) => {
    const { reply, send } = delayed();
    server.on(LIST, () => reply);
    const mounted = mount();
    isOpen.now = false;
    send(json({ success: true, data: { split: true, items: ITEMS } }));
    await mounted;
  });
  expect(log).toHaveLength(3);
});

test('같은 창을 두 번 열어도 목록은 하나만 남는다', async () => {
  const log = await same(async ({ server, host, mount }) => {
    server.on(LIST, list(ITEMS));
    await Promise.all([mount(), mount()]);
    expect(host.querySelectorAll('[data-foms-visit-items]')).toHaveLength(1);
  });
  expect(log.filter((line) => line.startsWith('GET'))).toHaveLength(2);
});

test.each([
  ['2026-12-16', TODAY], ['2026-12-17', TODAY], ['2026-12-03', '2026-12-03'], ['2026-12-02', TODAY], ['', TODAY], ['12/14', TODAY],
])('줄에 적힌 날이 "%s" 이면 %s 방문으로 남긴다', async (day, expected) => {
  const log = await same(async ({ server, mount }) => {
    server.on(LIST, list(ITEMS));
    await mount();
  }, { day });
  expect(log[1]).toContain(`?date=${expected} `);
  expect(JSON.parse(log[2] ?? '')[5].visit_date).toBe(expected);
});

test('목록을 치우면 단추와 요청 본문이 원래대로 돌아온다', async () => {
  const log = await same(async ({ server, host, api, mount }) => {
    server.on(LIST, list(ITEMS));
    await mount();
    api.removeVisitItems(host);
    api.removeVisitItems(host);
  });
  expect(JSON.parse(log[3] ?? '')[0]).toBe('<p id="anchor"></p><hr>');
});

test.each([true, false])('일부만 끝낸 답일 때만 알린다(알림 띠가 실려 있나: %s)', async (hasToast) => {
  const log = await same(async ({ api, log: lines }) => {
    vi.stubGlobal('fomsShowToast', hasToast ? (text: string) => lines.push(`띠 ${text}`) : undefined);
    for (const payload of [null, undefined, {}, { mode: 'complete' }, { mode: 'visit' }, { mode: 'visit', remaining_summary: '12/20 화장대' }]) {
      lines.push(String(api.notifyVisit(payload)));
    }
  });
  const word = hasToast ? '띠' : '알림';
  expect(log.slice(0, 8)).toEqual(['false', 'false', 'false', 'false', `${word} 오늘 시공 끝`, 'true', `${word} 오늘 시공 끝 — 남은 시공 12/20 화장대`, 'true']);
});

test('목록이 바뀌어 거절당한 답만 가려낸다', async () => {
  const log = await same(async ({ api, log: lines }) => {
    lines.push(String(api.TOAST_WAIT_MS));
    for (const payload of [null, undefined, {}, { code: 'X' }, { code: 'VISIT_ITEMS_STALE' }]) lines.push(String(api.isStaleVisit(payload)));
  });
  expect(log.slice(0, 6)).toEqual(['1200', 'false', 'false', 'false', 'false', 'true']);
});

test('목록을 받을 때 더 붙는 머리글은 Accept 하나다', async () => {
  const { server, mount, headers } = await open('new');
  server.on(LIST, list(ITEMS));
  await mount();
  expect(headers).toEqual([{ Accept: 'application/json' }]);
});
