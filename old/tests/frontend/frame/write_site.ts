/** 저장 스크립트 셋의 옛것과 새것을 같은 가짜 기기 · 가짜 서버에 붙여 견준다. */
import { vi } from 'vitest';
import oldQueue from '../../../static/js/foms/offline-queue.js?raw';
import oldSync from '../../../static/js/foms/sync.js?raw';
import oldWrite from '../../../static/js/foms/foms-write.js?raw';
import { nextTurn } from '../support/turn';
import { FakeDevice, FakeLocks } from './fake_device';
import { page, put, run, type Note, type Pair } from './head_old_and_new';

export const DAY = 24 * 60 * 60 * 1000;
export const NOW = Date.UTC(2030, 0, 7, 3, 0, 0);
export const DRAFT = '/api/erp/order-draft';

export interface Reply {
  status?: number;
  body?: unknown;
  /** JSON 이 아닌 답. */
  text?: string;
  redirected?: boolean;
  /** 이것이 끝날 때까지 답하지 않는다. */
  after?: Promise<unknown>;
}
/** `offline` 은 서버에 닿지 못한 것, `lost` 는 서버가 받았지만 답을 못 받은 것, `silent` 는 끝내 답이 없는 것이다. */
export type Answer = Reply | 'offline' | 'lost' | 'silent';

interface Site {
  device: FakeDevice;
  locks: FakeLocks | undefined;
  now: number;
  online: boolean;
  visible: boolean;
  /** 서버가 다음에 줄 답. 다 쓰면 받았다고 답한다. */
  answers: Answer[];
  /** 서버가 실제로 받은 본문. */
  received: unknown[];
}
export const site: Site = {
  device: new FakeDevice(), locks: undefined, now: NOW, online: true, visible: true, answers: [], received: [],
};

/** 브라우저는 머리글 이름을 소문자로 바꿔 준다. 시험용 문서의 `Headers` 는 그러지 않는다. */
class LowerCaseHeaders extends Map<string, string> {
  constructor(given: Record<string, string> = {}) {
    super(Object.entries(given).map(([name, value]) => [name.toLowerCase(), String(value)]));
  }
}

async function serve(note: Note, url: string, options: RequestInit): Promise<unknown> {
  const { method, body, credentials, signal } = options;
  note('fetch', method, url, { ...options.headers }, body, credentials);
  const answer = site.answers.shift() ?? {};
  if (answer !== 'offline' && answer !== 'silent') site.received.push(body);
  if (answer === 'offline' || answer === 'lost') throw new TypeError('Failed to fetch');
  const stopped = new Promise((_resolve, reject) => {
    signal?.addEventListener('abort', () => reject(new DOMException('stopped', 'AbortError')));
  });
  await Promise.race([stopped, answer === 'silent' ? new Promise(() => {}) : answer.after]);
  const { status = 200, body: data = { success: true, updated_at: `표식${site.received.length}` }, text, redirected = false } = answer as Reply;
  return {
    status, redirected, ok: status >= 200 && status < 300,
    json: async () => (text === undefined ? data : JSON.parse(text) as unknown),
  };
}

/** 기기 · 서버 · 화면을 처음 모습으로 차린다. */
export function prepare(note: Note): void {
  Object.assign(site, { device: new FakeDevice(), locks: new FakeLocks(), now: NOW, online: true, visible: true, answers: [], received: [] });
  put(window, 'indexedDB', () => site.device);
  put(navigator, 'locks', () => site.locks);
  put(navigator, 'onLine', () => site.online);
  put(document, 'visibilityState', () => (site.visible ? 'visible' : 'hidden'));
  put(document, 'hidden', () => !site.visible);
  put(document, 'readyState', () => 'interactive');
  vi.spyOn(Date, 'now').mockImplementation(() => site.now);
  put(globalThis, 'Headers', () => LowerCaseHeaders);
  put(window, 'fetch', () => (url: string, options: RequestInit) => serve(note, url, options));
  put(window, 'alert', () => (text: string) => note('alert', text));
  put(window, 'fomsShowToast', () => (text: string) => note('toast', text));
  document.body.innerHTML = `<div id="foms-sw-config" data-foms-subject="7" data-offline-sw="true"></div>
    <span data-foms-sync-badge hidden></span><span data-foms-sync-badge hidden></span>`;
  window.addEventListener('foms:sync-changed', (event) => note('changed', { ...(event as CustomEvent<object>).detail }));
}

const NAMES = [
  'fomsOfflineQueueWrite', 'fomsOfflineEnabled', 'fomsOfflineEnqueueRequest', 'fomsOfflineForget', 'fomsOfflineHold', 'fomsOfflineStore',
  'fomsRegisterServiceWorker', '__fomsSwRegistrationPromise', '__FOMS_SYNC_BOUND', '__FOMS_OFFLINE_QUEUE_BOUND', 'fomsOfflineSendKey',
  'fomsSyncPendingCount', 'fomsWriteFetch', 'FOMS_MUTATION_TIMEOUT_MS', 'fomsMutationFetch', '__FOMS_WRITE_BOUND', 'FOMS_OFFLINE_SW_ENABLED',
];

export const load = {
  oldSync: () => run(oldSync),
  oldQueue: () => run(oldQueue),
  oldWrite: () => run(oldWrite),
  sync: () => import('../../../frontend/frame/write/sync'),
  queue: () => import('../../../frontend/frame/write/offline-queue'),
  write: () => import('../../../frontend/frame/write/write'),
};

/** 문서에 싣는 차례대로 셋을 싣는다. */
export async function openOld(): Promise<void> {
  load.oldWrite();
  load.oldSync();
  load.oldQueue();
}
export async function openNow(): Promise<void> {
  vi.resetModules();
  await load.write();
  await load.sync();
  await load.queue();
}

/** 탭을 하나 더 연 것처럼 만든다. 기기 · 잠금 · 서버는 함께 쓰고 스크립트가 쥔 값만 따로다. */
export function asNewTab(): void {
  [...NAMES, 'fomsHub'].forEach((name) => { delete page[name]; });
}

export const pairOf = (old: Pair['old'], now: Pair['now']): Pair => ({ old, now, names: NAMES, prepare });
export const scripts = pairOf(openOld, openNow);

/** 시계를 기다리지 않는 일이 모두 끝날 때까지 돈다. */
export async function settle(): Promise<void> {
  for (let turn = 0; turn < 60; turn += 1) await nextTurn();
}
/** 조금씩 나눠 간다. 한꺼번에 가면 저장소가 답할 틈이 없어 1초 제한에 걸린다. */
export async function wait(ms: number): Promise<void> {
  for (let left = ms; left > 0; left -= 500) {
    const step = Math.min(left, 500);
    site.now += step;
    await vi.advanceTimersByTimeAsync(step);
    await settle();
  }
}
export async function reconnect(): Promise<void> {
  site.online = true;
  window.dispatchEvent(new Event('online'));
  await settle();
}
export async function show(visible: boolean): Promise<void> {
  site.visible = visible;
  document.dispatchEvent(new Event('visibilitychange'));
  await settle();
}

export const draft = (text: string, more: object = {}): Record<string, unknown> => ({
  url: DRAFT, method: 'PUT', key: `order-draft:${text}`, headers: { 'X-If-Match': '처음', 'X-CSRF-Token': '비밀' },
  body: JSON.stringify({ draft_key: text, payload: { data: { customer_name: text } } }), ...more,
});
export const queue = (entry: object): Promise<number> => page.fomsOfflineQueueWrite(entry) as Promise<number>;
/** 서버에 나간 저장의 본문만 차례대로. */
export const sentBodies = (log: unknown[][]): unknown[] => log.filter(([what]) => what === 'fetch').map((line) => line[4]);
/** 끝에서 `back` 번째로 적은 줄. */
export const last = (log: unknown[][], back = 1): unknown[] | undefined => log[log.length - back];
export const badges = (): unknown[] => [...document.querySelectorAll<HTMLElement>('[data-foms-sync-badge]')]
  .map((badge) => [badge.hidden, badge.textContent, badge.getAttribute('class') || '']);
