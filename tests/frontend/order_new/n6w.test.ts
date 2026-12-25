/** 쓰던 주문 저절로 저장 · 기기 사본 · 이어쓰기 목록을 옛 스크립트와 나란히 돌려 견준다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import oldClient from '../../../static/js/foms/draft.js?raw';
import oldDevice from '../../../static/js/foms/draft-device.js?raw';
import oldResume from '../../../static/js/foms/draft_resume.js?raw';
import { nextTurn } from '../support/turn';

type Kind = 'old' | 'new';
interface Plan { status?: number; body?: unknown; down?: boolean; html?: boolean; redirected?: boolean; hang?: boolean; wait?: boolean }
interface Copy { id: number; key: string; body: string; headers: Record<string, string>; createdAt: number; earlier: string[]; since?: number; state?: string }
interface Client {
  markBaseline(): void; load(): Promise<unknown>; bindAutosave(): void; scheduleSave(): void;
  flush(options?: object): Promise<boolean>; submitOrder(): Promise<unknown>; deleteDraft(): Promise<boolean>;
  applyRemote(remote: unknown): void; updatedAt: string | null; [name: string]: unknown;
}
type ClientCtor = new (root: Element, options: object) => Client;

const STATE = ['updatedAt', '_unsent', '_queuedFlush', '_saving', '_submitted', '_guardOff', '_askedKey', '_unanswered', '_inFlight', '_unsure', '_since', '_warned', '_baseline'];
const ok = (updated = 'v2', more: object = {}): Plan => ({ body: { success: true, updated_at: updated, ...more } });
const conflict: Plan = { status: 409, body: { success: false, current: { payload: { data: { a: '남의 글' } }, updated_at: 'v9' } } };

const log: unknown[] = [];
let plans: Plan[] = [];
let waiting: ((plan: Plan) => void)[] = [];
let copies: Copy[] = [];
let nextId = 1;
let opened: { sendKey?: 'reject' | 'none'; enqueue?: 'reject'; forget?: 'reject' } = {};
let bound: [EventTarget, string, EventListenerOrEventListenerObject][] = [];

function reply(plan: Plan) {
  return {
    ok: (plan.status ?? 200) < 300,
    status: plan.status ?? 200,
    redirected: !!plan.redirected,
    json: () => (plan.html ? Promise.reject(new SyntaxError('html')) : Promise.resolve(plan.body ?? null)),
  };
}

function fakeFetch(url: string, init: RequestInit = {}) {
  const { signal, ...rest } = init;
  log.push(['fetch', url, rest, !!signal]);
  const plan = plans.shift() ?? { down: true };
  if (plan.down) return Promise.reject(new TypeError('down'));
  if (plan.hang) {
    return new Promise((_, reject) => {
      signal?.addEventListener('abort', () => reject(Object.assign(new Error('abort'), { name: 'AbortError' })));
    });
  }
  if (plan.wait) return new Promise((resolve) => { waiting.push((later) => resolve(reply(later))); });
  return Promise.resolve(reply(plan));
}

function device() {
  vi.stubGlobal('fomsOfflineStore', {
    within: (promise: Promise<unknown>, ms: number) => { log.push(['within', ms]); return promise; },
  });
  vi.stubGlobal('fomsOfflineSendKey', opened.sendKey === 'none' ? undefined : (key: string, ms: number) => {
    log.push(['sendKey', key, ms]);
    if (opened.sendKey === 'reject') return Promise.reject(new Error('다른 탭'));
    return Promise.resolve(copies.filter((c) => c.key === key).slice(-1)[0] ?? null);
  });
  vi.stubGlobal('fomsOfflineHold', (key: string) => { log.push(['hold', key]); });
  vi.stubGlobal('fomsOfflineEnqueueRequest', (url: string, request: Omit<Copy, 'id' | 'createdAt'> & { method: string }) => {
    log.push(['enqueue', url, request]);
    if (opened.enqueue === 'reject') return Promise.reject(new Error('가득'));
    const headers = Object.fromEntries(Object.entries(request.headers).map(([k, v]) => [k.toLowerCase(), v]));
    copies.push({ ...request, headers, id: nextId, createdAt: Date.now() });
    return Promise.resolve(nextId++);
  });
  vi.stubGlobal('fomsOfflineForget', (key: string, id?: number, since?: number) => {
    log.push(['forget', key, id, since]);
    if (opened.forget === 'reject') return Promise.reject(new Error('x'));
    copies = copies.filter((c) => !(c.key === key && (id === undefined || c.id === id) && (since === undefined || since === 0 || c.createdAt >= since)));
    return Promise.resolve();
  });
  vi.stubGlobal('fomsShowToast', (text: string) => { log.push(['toast', text]); });
}

function watch(target: EventTarget) {
  const real = target.addEventListener.bind(target);
  vi.spyOn(target, 'addEventListener').mockImplementation(((name: string, heard: EventListenerOrEventListenerObject) => {
    bound.push([target, name, heard]);
    real(name, heard);
  }) as EventTarget['addEventListener']);
}

function begin() {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] });
  vi.setSystemTime(new Date('2026-03-04T05:06:07Z'));
  log.length = 0;
  plans = [];
  waiting = [];
  copies = [];
  nextId = 1;
  opened = {};
  for (const name of ['fomsHub', 'FomsDraftClient']) Reflect.deleteProperty(window, name);
  vi.stubGlobal('fetch', vi.fn(fakeFetch));
  vi.stubGlobal('navigator', { onLine: true });
  vi.spyOn(console, 'warn').mockImplementation((...args) => { log.push(['warn', args[0]]); });
  watch(window);
  watch(document);
  device();
}

function end() {
  for (const [target, name, heard] of bound) target.removeEventListener(name, heard);
  bound = [];
  Reflect.deleteProperty(document, 'visibilityState');
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
}
afterEach(end);

async function wait(ms = 0) {
  for (let i = 0; i < 4; i += 1) await nextTurn();
  await vi.advanceTimersByTimeAsync(ms);
  for (let i = 0; i < 4; i += 1) await nextTurn();
}

async function loadScripts(kind: Kind, withDevice = true): Promise<ClientCtor> {
  Reflect.deleteProperty(window, 'fomsHub');
  if (kind === 'old') {
    new Function(oldClient.replace(/\r\n/g, '\n'))();
    if (withDevice) new Function(oldDevice.replace(/\r\n/g, '\n'))();
  } else {
    vi.resetModules();
    (await import('../../../frontend/order_new/draft/client')).startDraftClient();
    if (withDevice) (await import('../../../frontend/order_new/draft/device')).startDraftDevice();
  }
  return Reflect.get(window, 'FomsDraftClient') as ClientCtor;
}

/** 마법사 화면 하나를 새로 그리고 손잡이를 만든다. 화면을 갈아 끼우면 스크립트도 다시 돈다. */
async function screen(kind: Kind, given: { key?: string; value?: string; withDevice?: boolean; conflict?: boolean; payload?: boolean } = {}) {
  const Ctor = await loadScripts(kind, given.withDevice ?? true);
  document.body.innerHTML = `<div id="root" data-draft-key="${given.key ?? 'k 1&'}">
    <input data-wizard-field value="${given.value ?? ''}"><input data-wizard-field></div><p id="foms-wizard-autosave"></p>`;
  const inputs = [...document.querySelectorAll('input')] as [HTMLInputElement, HTMLInputElement];
  const client = new Ctor(document.querySelector('#root')!, {
    getStep: () => 2,
    getPayload: () => (given.payload === false ? null : { schema_version: 1, step: 2, data: { a: inputs[0].value, b: inputs[1].value } }),
    onConflict: given.conflict === false ? undefined : (current: unknown) => { log.push(['onConflict', current]); },
    onRecovered: (remote: unknown) => { log.push(['onRecovered', remote]); },
  });
  const type = (value: string, index = 0) => {
    inputs[index as 0].value = value;
    inputs[index as 0].dispatchEvent(new Event('input'));
  };
  const blur = () => { inputs[0].dispatchEvent(new Event('blur')); };
  return { client, type, blur };
}

const fire = (name: string) => { window.dispatchEvent(new Event(name)); };
const visibility = (state: string) => {
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => state });
  document.dispatchEvent(new Event('visibilitychange'));
};
const online = (value: boolean) => { (navigator as unknown as { onLine: boolean }).onLine = value; };
function shot(client: Client, tag: string) {
  const el = document.querySelector('#foms-wizard-autosave');
  log.push(['shot', tag, el?.textContent, el?.className, JSON.stringify(STATE.map((n) => client[n] ?? null)), JSON.stringify(copies)]);
}

async function both(steps: (kind: Kind) => Promise<void>) {
  const out: unknown[][] = [];
  for (const kind of ['old', 'new'] as const) {
    begin();
    await steps(kind);
    out.push(JSON.parse(JSON.stringify(log)) as unknown[]);
    end();
  }
  expect(out[1]).toEqual(out[0]);
  return out[1] as unknown[][];
}
const count = (entries: unknown[][], name: string) => entries.filter((e) => e[0] === name).length;

describe('초안 저장', () => {
  it('끊긴 채 고치고 다른 화면에 갔다가 이어진 뒤 돌아와 새로고침한다', async () => {
    const seen = await both(async (kind) => {
      plans = [{ body: { success: true, draft: { payload: { data: {} }, updated_at: 'v1' } } }];
      const one = await screen(kind);
      await one.client.load();
      one.client.markBaseline();
      one.client.bindAutosave();
      online(false);
      one.type('홍길동');
      await wait(1000);
      shot(one.client, '끊김');
      one.type('홍길동 2');
      await wait(1000);
      await wait(60000);
      shot(one.client, '다시 해 봄');
      const away = await screen(kind, { key: 'other' });
      await wait(60000);
      shot(away.client, '다른 화면');
      online(true);
      fire('online');
      plans = [ok('v2'), ok('v3'), ok('v4'), { body: { success: true, draft: { updated_at: 'v4' } } }];
      await wait();
      const back = await screen(kind);
      await back.client.load();
      await wait();
      shot(back.client, '돌아옴');
      shot(one.client, '앞 손잡이');
      const fresh = await screen(kind);
      plans = [{ body: { success: true, draft: { updated_at: 'v4' } } }];
      log.push(['loaded', await fresh.client.load()]);
      shot(fresh.client, '새로고침');
    });
    expect(count(seen, 'enqueue')).toBeGreaterThan(0);
    expect(count(seen, 'toast')).toBeGreaterThan(0);
  });

  it('저장이 도는 중에 또 고치면 끝난 뒤 한 번 더 저장한다', async () => {
    await both(async (kind) => {
      const one = await screen(kind);
      one.client.markBaseline();
      one.client.bindAutosave();
      plans = [{ wait: true }, ok('v3')];
      one.type('a');
      await wait(1000);
      one.type('ab');
      await wait(1000);
      one.blur();
      await wait();
      shot(one.client, '도는 중');
      fire('beforeunload');
      await wait(300);
      fire('pagehide');
      await wait();
      waiting[0]!(ok('v2'));
      await wait(3000);
      shot(one.client, '끝');
    });
  });

  it('저장 중에 등록을 누르면 그 뒤로는 아무것도 저장하지 않는다', async () => {
    const seen = await both(async (kind) => {
      const one = await screen(kind);
      one.client.bindAutosave();
      plans = [{ wait: true }, { body: { success: true, data: { order_id: 7 } } }];
      one.type('a');
      await wait(1000);
      one.type('ab');
      await wait(1000);
      const submitted = one.client.submitOrder();
      await wait();
      waiting[0]!(ok('v2'));
      await wait();
      log.push(['submit', await submitted, await one.client.submitOrder()]);
      one.type('abc');
      fire('pagehide');
      visibility('hidden');
      await wait(400000);
      log.push(['flush', await one.client.flush()]);
      shot(one.client, '끝');
    });
    expect(seen.filter((e) => e[0] === 'fetch').map((e) => e[1])).toContain('/api/erp/order-draft/submit');
  });

  it('등록이 거절되거나 답이 이상하면 다시 보낼 수 있다', async () => {
    await both(async (kind) => {
      const one = await screen(kind);
      plans = [{ status: 400, body: { success: false } }, { html: true }, { body: { success: true } }];
      for (let i = 0; i < 3; i += 1) {
        const sent = await one.client.submitOrder().catch((error: Error) => error.name);
        log.push(['submit', sent, one.client._submitted]);
      }
    });
  });

  it('판 번호가 달라 서버가 겹쳤다고 답한다', async () => {
    for (const withCallback of [true, false]) {
      await both(async (kind) => {
        const one = await screen(kind, { conflict: withCallback });
        one.client.updatedAt = 'v1';
        plans = [conflict, ok('v10')];
        one.type('a');
        log.push(['flush', await one.client.flush()]);
        shot(one.client, '겹침');
        log.push(['quiet', await one.client.flush({ quiet: true })]);
        log.push(['loud', await one.client.flush()]);
        shot(one.client, '다시');
      });
    }
  });

  const answers: Plan[] = [
      { status: 500 }, { status: 408 }, { status: 429 }, { status: 401 }, { status: 403 }, { redirected: true },
      { status: 400, body: { success: false } }, { html: true }, { status: 500, html: true }, { down: true }, { hang: true },
    ok('', { saved: false }), ok(), { body: { success: false } }, { status: 409, body: null },
  ];
  it('저장이 도는 중에 화면을 떠나면 끝난 뒤 다시 저장한다', async () => {
    for (const connected of [true, false]) {
      await both(async (kind) => {
        const one = await screen(kind);
        one.client.bindAutosave();
        plans = [{ wait: true }, ok('v3'), ok('v4'), ok('v5')];
        one.type('a');
        await wait(1000);
        one.type('ab');
        online(connected);
        fire('pagehide');
        shot(one.client, '떠남');
        online(true);
        waiting[0]!(ok('v2'));
        await wait();
        shot(one.client, '끝');
      });
    }
  });

  it('겹쳤다는 답 뒤에는 같은 글을 저절로 다시 보내지 않는다', async () => {
    await both(async (kind) => {
      const one = await screen(kind);
      one.client.bindAutosave();
      plans = [{ wait: true }, ok('v3'), ok('v4')];
      one.type('a');
      await wait(1000);
      one.blur();
      waiting[0]!(conflict);
      await wait();
      shot(one.client, '겹침');
      one.blur();
      await wait();
      shot(one.client, '칸을 벗어남');
    });
  });

  it('알림 글은 2.5초 뒤에 흐려지고, 떠날 때 저장은 250밀리초 뒤에 다시 한다', async () => {
    await both(async (kind) => {
      const one = await screen(kind);
      one.client.bindAutosave();
      plans = [ok('v1'), ok('v2'), ok('v3')];
      one.type('z');
      await one.client.flush();
      await vi.advanceTimersByTimeAsync(2499);
      shot(one.client, '한 번 아직');
      await vi.advanceTimersByTimeAsync(1);
      shot(one.client, '한 번 흐려짐');
      one.type('a');
      fire('pagehide');
      await wait();
      one.type('ab');
      await vi.advanceTimersByTimeAsync(250);
      fire('pagehide');
      await wait();
      shot(one.client, '두 번');
      await vi.advanceTimersByTimeAsync(2499);
      shot(one.client, '아직');
      await vi.advanceTimersByTimeAsync(1);
      shot(one.client, '흐려짐');
    });
  });

  it('답 없는 요청은 꼭 15초 뒤에 끊는다', async () => {
    await both(async (kind) => {
      const one = await screen(kind);
      plans = [{ hang: true }];
      one.type('a');
      const done = one.client.flush();
      await wait();
      await vi.advanceTimersByTimeAsync(14999);
      shot(one.client, '아직');
      await vi.advanceTimersByTimeAsync(1);
      await wait();
      shot(one.client, '끊음');
      log.push(['done', await done]);
    });
  });

  it('지운 뒤에는 답 못 받은 글을 다시 보내지 않는다', async () => {
    await both(async (kind) => {
      const one = await screen(kind);
      plans = [{ down: true }, { body: { success: true } }, ok('v2'), ok('v3')];
      one.type('a');
      log.push(['flush', await one.client.flush()]);
      log.push(['deleted', await one.client.deleteDraft()]);
      one.type('b');
      log.push(['flush', await one.client.flush()]);
      shot(one.client, '끝');
    });
  });

  it('등록한 뒤에 온 실패는 알리지 않는다', async () => {
    await both(async (kind) => {
      const one = await screen(kind);
      plans = [{ wait: true }, { body: { success: true } }];
      one.type('a');
      const done = one.client.flush();
      await wait();
      one.client._queuedFlush = true;
      await one.client.submitOrder();
      shot(one.client, '등록');
      waiting[0]!({ status: 500 });
      await wait();
      log.push(['done', await done]);
      shot(one.client, '끝');
    });
  });

  it.each(answers.map((plan) => [JSON.stringify(plan), plan] as const))('답 %s 에 같은 말을 하고 다시 해 본다', async (_name, plan) => {
    for (const withDevice of plan.hang ? [true] : [true, false]) {
        await both(async (kind) => {
          const one = await screen(kind, { withDevice });
          one.client.updatedAt = 'v1';
          plans = [plan, plan, ok('v5'), ok('v6'), ok('v7')];
          one.type('a');
          const done = one.client.flush();
          await wait(plan.hang ? 15000 : 0);
          await wait(plan.hang ? 15000 : 0);
          shot(one.client, '첫 답');
          log.push(['done', await Promise.race([done, wait().then(() => 'pending')])]);
          await wait(2500);
          shot(one.client, '흐려짐');
          one.type('b');
          const second = one.client.flush();
          await wait(15000);
          await wait(15000);
          log.push(['second', await second]);
          await wait(60000);
          shot(one.client, '끝');
        });
    }
  });

  it('기기에 넣거나 지우지 못해도 저장은 이어진다', async () => {
    await both(async (kind) => {
      opened = { enqueue: 'reject' };
      const one = await screen(kind);
      plans = [{ down: true }, ok()];
      one.type('a');
      log.push(['flush', await one.client.flush()]);
      await wait(60000);
      shot(one.client, '끝');
    });
    await both(async (kind) => {
      opened = { forget: 'reject' };
      const one = await screen(kind);
      plans = [{ body: { success: true } }, { body: { success: true } }];
      log.push(['deleted', await one.client.deleteDraft()]);
      shot(one.client, '끝');
    });
  });

  it('답을 다루다 터지면 적고 다음 저장은 된다', async () => {
    await both(async (kind) => {
      const one = await screen(kind);
      const real = one.client._finish;
      one.client._finish = () => { throw new Error('x'); };
      plans = [ok(), ok()];
      one.type('a');
      log.push(['flush', await one.client.flush()]);
      one.client._finish = real;
      log.push(['flush', await one.client.flush()]);
    });
  });

  it('화면을 떠나는 네 가지 신호와 다시 이어짐', async () => {
    await both(async (kind) => {
      const one = await screen(kind);
      one.client.markBaseline();
      one.client.bindAutosave();
      fire('beforeunload');
      await wait(1000);
      one.type('a');
      await wait(100);
      fire('beforeunload');
      fire('pagehide');
      await wait(100);
      one.type('b');
      fire('pagehide');
      await wait(249);
      fire('pagehide');
      await wait(1);
      fire('pagehide');
      shot(one.client, '떠남');
      plans = [ok('v2')];
      await wait(1000);
      online(false);
      one.type('c');
      visibility('hidden');
      await wait(300);
      shot(one.client, '끊겨 떠남');
      visibility('visible');
      await wait();
      visibility('hidden');
      fire('online');
      await wait();
      online(true);
      plans = [ok('v3'), ok('v4'), ok('v5')];
      visibility('visible');
      await wait(300);
      shot(one.client, '돌아옴');
      one.type('d');
      await wait(299999);
      plans = [ok('v6'), ok('v7')];
      await wait(1);
      shot(one.client, '가만히');
    });
  });

  it('열쇠가 없거나 화면 내용이 없으면 아무것도 보내지 않는다', async () => {
    await both(async (kind) => {
      const one = await screen(kind, { key: '' });
      one.client.bindAutosave();
      log.push(['load', await one.client.load()]);
      one.type('a');
      fire('pagehide');
      await wait(2000);
      log.push(['flush', await one.client.flush(), await one.client.deleteDraft()]);
      const empty = await screen(kind, { payload: false });
      empty.client.markBaseline();
      log.push(['same', await empty.client.flush(), empty.client._baseline]);
    });
  });

  it('지우기와 복구', async () => {
    await both(async (kind) => {
      const one = await screen(kind);
      for (const plan of [{ down: true }, { body: { success: false } }, { body: null }, { body: { success: true } }]) {
        plans = [plan];
        one.client.updatedAt = 'v1';
        one.client._unsure = true;
        one.client._guardOff = true;
        log.push(['deleted', await one.client.deleteDraft()]);
        shot(one.client, '지움');
      }
      one.client.applyRemote(null);
      one.client.applyRemote({ updated_at: 'v7' });
      shot(one.client, '서버 것');
      one.client.applyRemote({});
      shot(one.client, '번호 없음');
      plans = [ok('v9')];
      one.client.applyRemote({ kept: true });
      await wait(1000);
      shot(one.client, '사본');
    });
  });

  it('불러오기가 실패하거나 초안이 없다', async () => {
    await both(async (kind) => {
      for (const plan of [{ down: true }, { body: null }, { body: { success: true } }, { body: { success: false, draft: {} } }, { body: { success: true, draft: {} } }]) {
        const one = await screen(kind, { withDevice: false });
        plans = [plan];
        log.push(['load', await one.client.load()]);
        shot(one.client, '불러옴');
      }
    });
  });
});

const kept = (more: Partial<Copy> = {}): Copy => ({
  id: 50, key: 'order-draft:k 1&', body: JSON.stringify({ draft_key: 'k 1&', step: 2, payload: { data: { a: '홍길동' } } }),
  headers: { 'content-type': 'application/json', 'x-if-match': 'v1' }, createdAt: Date.now() - 1000, earlier: ['{"앞":1}'], ...more,
});

describe('기기에 남은 사본', () => {
  it('옛 화면이 남긴 사본을 새 화면이 읽는다', async () => {
    const after: unknown[][] = [];
    for (const reader of ['old', 'new'] as const) {
      begin();
      const writer = await screen('old');
      writer.client.updatedAt = 'v1';
      plans = [{ down: true }, { down: true }];
      writer.type('홍길동');
      await writer.client.flush();
      writer.type('홍길동 2');
      await writer.client.flush();
      vi.clearAllTimers();
      const stored = JSON.stringify(copies);
      log.length = 0;
      plans = [{ body: { success: true, draft: { updated_at: 'v1' } } }, ok('v2'), ok('v3'), ok('v4')];
      const next = await screen(reader);
      log.push(['stored', stored], ['load', await next.client.load()]);
      await wait();
      shot(next.client, '읽음');
      after.push(JSON.parse(JSON.stringify(log)) as unknown[]);
      end();
    }
    expect(after[1]).toEqual(after[0]);
    expect((after[1] as unknown[][]).some((e) => e[0] === 'load')).toBe(true);
  });

  const cases: [string, () => Copy[], Plan[], Parameters<typeof screen>[1]?][] = [
    ['새 사본', () => [kept()], []],
    ['하루 지난 사본', () => [kept({ createdAt: Date.now() - 24 * 60 * 60 * 1000 })], []],
    ['겹친 사본', () => [kept({ state: 'conflict' })], [{ body: { success: true, draft: { updated_at: 'v8' } } }]],
    ['겹친 사본인데 서버에 없음', () => [kept({ state: 'conflict' })], [{ body: null }]],
    ['겹친 사본인데 물을 곳이 없음', () => [kept({ state: 'conflict' })], [{ body: { success: true, draft: { updated_at: 'v8' } } }], { conflict: false }],
    ['꼬리표 없는 사본', () => [kept({ headers: {}, earlier: undefined })], []],
    ['깨진 사본', () => [kept({ body: '{' })], [{ body: { success: true, draft: { updated_at: 'v3' } } }]],
    ['사본 없음', () => [], [{ body: { success: true, draft: { updated_at: 'v3' } } }]],
  ];
  it.each(cases)('%s', async (_name, make, replies, given) => {
    await both(async (kind) => {
      copies = make();
      const one = await screen(kind, given);
      one.client.markBaseline();
      plans = [...replies];
      log.push(['load', await one.client.load()]);
      shot(one.client, '읽음');
      plans = [ok('v4'), ok('v5'), ok('v6')];
      one.type('새 글');
      log.push(['flush', await one.client.flush()]);
      shot(one.client, '저장');
    });
  });

  it('살피는 중에 고치거나 떠나면 다 살핀 뒤 한 번만 저장한다', async () => {
    for (const leave of [false, true]) {
      await both(async (kind) => {
        const one = await screen(kind);
        one.client.markBaseline();
        one.client.bindAutosave();
        const loading = one.client.load();
        one.type('a');
        const first = one.client.flush();
        const second = one.client.flush();
        if (leave) fire('pagehide');
        plans = [ok('v2'), ok('v3'), ok('v4')];
        log.push(['load', await loading, await first, await second]);
        await wait(1000);
        shot(one.client, '끝');
      });
    }
  });

  it('살필 수 없으면 서버 것을 준다', async () => {
    for (const mode of ['reject', 'none'] as const) {
      await both(async (kind) => {
        opened = { sendKey: mode };
        device();
        const one = await screen(kind);
        plans = [{ body: { success: true, draft: { updated_at: 'v3' } } }, ok('v4')];
        log.push(['load', await one.client.load()]);
        shot(one.client, '읽음');
        one.type('a');
        log.push(['flush', await one.client.flush()]);
      });
    }
  });

  it('기기 저장소가 없으면 덧붙이지 않는다', async () => {
    await both(async (kind) => {
      vi.stubGlobal('fomsOfflineStore', undefined);
      const one = await screen(kind);
      plans = [{ down: true }];
      one.type('a');
      log.push(['flush', await one.client.flush()]);
      shot(one.client, '끝');
    });
  });
});

const draft = (more: object = {}) => ({ draft_key: 'd 1', customer_name: '홍길동', step: '3', updated_label: '어제', expires_in_days: 2, address: '서울', has_send_history: true, ...more });
const bar = '<div id="foms-draft-resume" hidden><button id="foms-draft-resume-bar" aria-expanded="false"><span class="foms-draft-resume__count"></span></button><div id="foms-draft-resume-sheet" hidden></div></div>';

async function resume(kind: Kind, html: string, ready = 'complete') {
  Reflect.deleteProperty(window, 'fomsHub');
  document.body.innerHTML = html;
  vi.spyOn(document, 'readyState', 'get').mockReturnValue(ready as DocumentReadyState);
  if (kind === 'old') new Function(oldResume.replace(/\r\n/g, '\n'))();
  else {
    vi.resetModules();
    (await import('../../../frontend/order_new/draft/resume')).startDraftResume();
  }
}
const list = (drafts: unknown): Plan => ({ body: { success: true, data: { drafts } } });
const press = (selector: string) => {
  const through = () => { log.push(['passed', selector]); };
  document.body.addEventListener('click', through);
  const event = new Event('click', { bubbles: true, cancelable: true });
  document.querySelector(selector)?.dispatchEvent(event);
  log.push(['press', selector, event.defaultPrevented]);
  document.body.removeEventListener('click', through);
};
const html = () => { log.push(['html', document.body.innerHTML, [...document.querySelectorAll('button')].map((b) => b.disabled)]); };

describe('이어쓰기 목록', () => {
  const drafts = [draft(), draft({ draft_key: 'e', customer_name: '', step: 0, updated_label: '', expires_in_days: 0, address: '', has_send_history: false }),
    draft({ draft_key: 'f', step: 9, expires_in_days: undefined }), draft({ draft_key: '', step: 'x' })];
  const run = async (replies: Plan[], after: () => Promise<void> = async () => {}, sure = true, page = bar) => both(async (kind) => {
    vi.stubGlobal('confirm', (text: string) => { log.push(['confirm', text]); return sure; });
    vi.stubGlobal('alert', (text: string) => { log.push(['alert', text]); });
    plans = [...replies];
    await resume(kind, page);
    await wait();
    html();
    await after();
    await wait();
    html();
  });

  it('줄을 그리고 띠를 여닫는다', async () => {
    const seen = await run([list(drafts)], async () => {
      press('#foms-draft-resume-bar');
      html();
      press('#foms-draft-resume-bar');
    });
    expect(count(seen, 'fetch')).toBe(1);
  });

  it('목록이 비거나 답이 이상해도 조용하다', async () => {
    for (const plan of [list([]), list('x'), { body: null }, { body: { success: false, data: {} } }, { body: { success: true } }, { status: 403, ...list(drafts) }, { down: true }]) {
      await run([plan]);
    }
    for (const page of ['', '<div id="foms-draft-resume"></div>', bar.replace('foms-draft-resume__count', 'x')]) {
      await run([list(drafts)], async () => {}, true, page);
    }
  });

  it('지운다', async () => {
    const del = '[data-draft-key="d 1"] button';
    for (const plan of [{ body: { success: true } }, { body: { success: false } }, { body: null }, { down: true }, { html: true }]) {
      await run([list(drafts), plan], async () => {
        press(del);
        html();
        press(del);
      });
    }
    await run([list([draft()]), { body: { success: true } }], async () => { press(del); });
    await run([list(drafts)], async () => { press(del); }, false);
    await run([list(drafts), { wait: true }], async () => {
      press(del);
      await wait();
      const old = document.querySelector('#foms-draft-resume')!;
      old.remove();
      waiting[0]!({ body: { success: true } });
      await wait();
      log.push(['old', old.outerHTML]);
    });
  });

  it('지운 뒤 화면 정리가 실패해도 실패했다고 하지 않는다', async () => {
    await run([list(drafts), { body: { success: true } }], async () => {
      const item = document.querySelector('[data-draft-key="d 1"]')!;
      press('[data-draft-key="d 1"] button');
      item.remove();
    });
  });

  it('본문을 갈아 끼우면 새 띠만 채운다', async () => {
    await both(async (kind) => {
      plans = [list(drafts), list([draft()])];
      await resume(kind, bar, 'loading');
      await wait();
      log.push(['before', count(log as unknown[][], 'fetch')]);
      document.dispatchEvent(new Event('DOMContentLoaded'));
      await wait();
      document.dispatchEvent(new Event('foms:main-content-swapped'));
      await wait();
      document.body.innerHTML = bar;
      document.dispatchEvent(new Event('foms:erp-shell-fragment-swapped'));
      await wait();
      html();
    });
  });
});
