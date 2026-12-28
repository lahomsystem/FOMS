/** 카드 승인 단추와 승인 뒤 보던 자리 찾기: 옛 스크립트와 새 모듈이 같은 일을 하는지 견준다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import oldScript from '../../../static/js/foms/erp-quest-approve.js?raw';
import { nextTurn } from '../support/turn';

type Side = 'old' | 'new';
type Log = unknown[][];

const KEY = 'foms:quest-approve:restore';
const PAGE = '/erp/dashboard?tab=a';
const BUTTON = '.erp-queue-card__quest-approve';

let bound: [string, EventListenerOrEventListenerObject][] = [];

beforeEach(() => {
  const real = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((type, listener, options) => {
    bound.push([type, listener as EventListener]);
    real(type, listener as EventListener, options);
  });
});

afterEach(() => {
  clean();
  vi.restoreAllMocks();
});

function clean(): void {
  for (const [type, listener] of bound) document.removeEventListener(type, listener);
  bound = [];
  document.body.innerHTML = '';
  sessionStorage.clear();
  for (const name of ['fomsHub', 'fomsFlashToast', 'FOMS_ERP_SHELL', 'FomsAdminOverride', '__fomsQuestApproveRestore']) Reflect.deleteProperty(window, name);
  vi.unstubAllGlobals();
  vi.useRealTimers();
}

async function load(side: Side): Promise<() => void> {
  if (side === 'old') {
    new Function(oldScript)();
    return () => {};
  }
  vi.resetModules();
  const fresh = await import('../../../frontend/order_quest/approve/approve');
  fresh.startQuestApprove();
  return fresh.startQuestApprove;
}

async function turns(): Promise<void> {
  for (let i = 0; i < 8; i += 1) await nextTurn();
}

interface World {
  answers?: (object | Error)[];
  confirm?: boolean;
  shell?: 'primary' | 'fragment';
  flash?: boolean;
  retry?: object | null;
  hash?: string;
}

function world(log: Log, { answers = [{ success: true }], confirm = true, shell, flash = true, retry, hash = '' }: World): void {
  const queue = [...answers];
  vi.stubGlobal('location', { pathname: '/erp/dashboard', search: '?tab=a', hash, reload: () => log.push(['reload']) });
  vi.spyOn(window.history, 'replaceState').mockImplementation((...args) => { log.push(['replaceState', args[2]]); });
  vi.stubGlobal('alert', (text: string) => log.push(['alert', text]));
  vi.stubGlobal('confirm', (text: string) => { log.push(['confirm', text]); return confirm; });
  vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
    log.push(['fetch', url, init.method, init.headers, init.body]);
    const answer = queue.shift();
    if (answer instanceof Error) throw answer;
    return new Response(JSON.stringify(answer));
  });
  if (flash) Object.assign(window, { fomsFlashToast: (text: string) => log.push(['toast', text]) });
  if (shell === 'primary') Object.assign(window, { FOMS_ERP_SHELL: { invalidatePrimaryNavFragmentCache: () => log.push(['primary']), invalidateFragmentCache: () => log.push(['wrong']) } });
  if (shell === 'fragment') Object.assign(window, { FOMS_ERP_SHELL: { invalidateFragmentCache: (all: boolean) => log.push(['fragment', all]) } });
  if (retry !== undefined) Object.assign(window, { FomsAdminOverride: { retry: async (request: object) => { log.push(['retry', request]); return retry; } } });
}

async function clickRun(side: Side, attributes: string, options: World = {}, tag = 'button'): Promise<Log> {
  clean();
  const log: Log = [];
  world(log, options);
  document.body.innerHTML = `<${tag} class="erp-queue-card__quest-approve" ${attributes}><span>승인</span></${tag}>`;
  await load(side);
  const target = document.querySelector('span')!;
  const click = new MouseEvent('click', { bubbles: true, cancelable: true });
  target.dispatchEvent(click);
  await turns();
  log.push(['prevented', click.defaultPrevented], ['disabled', document.querySelector<HTMLButtonElement>(BUTTON)!.disabled]);
  const stored = sessionStorage.getItem(KEY);
  log.push(['stored', stored && { ...JSON.parse(stored), at: 'x' }]);
  return log;
}

async function same(attributes: string, options: World = {}, tag = 'button'): Promise<Log> {
  const before = await clickRun('old', attributes, options, tag);
  const after = await clickRun('new', attributes, options, tag);
  expect(after).toEqual(before);
  return after;
}

const ID = 'data-order-id="7"';

describe('승인 단추', () => {
  it.each<[string, World]>([
    ['그냥 승인', {}],
    ['단계가 넘어감', { answers: [{ success: true, auto_transitioned: true, next_stage: '생산' }] }],
    ['다시 넘김', { answers: [{ success: true, retransitioned: true, next_stage: '시공' }] }],
    ['남은 팀', { answers: [{ success: true, missing_team_labels: ['영업', '도면'] }] }],
    ['막힌 완료', { answers: [{ success: true, completion_blocked: { message: '아직 안 됩니다' } }] }],
    ['빈 안내', { answers: [{ success: true, completion_blocked: { message: '' } }] }],
    ['알림 띄우개 없음', { flash: false }],
    ['화면 보관 비우기', { shell: 'primary' }],
    ['조각 보관 비우기', { shell: 'fragment' }],
    ['거절 까닭과 코드', { answers: [{ success: false, message: '안 됩니다', code: 'QUEST_INCOMPLETE' }] }],
    ['거절 error', { answers: [{ success: false, error: '막힘' }] }],
    ['거절 까닭 없음', { answers: [{ success: false }] }],
    ['관리자 다시 보내기 성공', { answers: [{ success: false, message: 'm', code: 'C' }], retry: { ok: true, data: { success: true, next_stage: '생산', auto_transitioned: true } } }],
    ['관리자 다시 보내기 실패', { answers: [{ success: false, message: 'm' }], retry: { ok: false, data: { error: '여전히 막힘', code: 'D' } } }],
    ['관리자 창에서 그만둠', { answers: [{ success: false, error: 'e' }], retry: null }],
    ['연결 끊김', { answers: [new Error('끊김')] }],
    ['까닭 없는 실패', { answers: [new Error('')] }],
  ])('%s', async (_name, options) => {
    await same(`${ID} data-team="영업"`, options);
  });

  it('팀이 없으면 빈 몸을 보내고, 앵커가 있으면 자리를 적지 않고 앵커를 건다', async () => {
    const log = await same(`${ID} data-refresh-anchor="#quest"`);
    expect(log).toContainEqual(['replaceState', '/erp/dashboard?tab=a#quest']);
    expect(log).toContainEqual(['stored', null]);
  });

  it('이미 그 앵커면 주소를 바꾸지 않는다', async () => {
    const log = await same(`${ID} data-refresh-anchor="#quest"`, { hash: '#quest' });
    expect(log.some(([what]) => what === 'replaceState')).toBe(false);
  });

  it.each([[true], [false]])('확인 창에서 %s 를 고른다', async (confirm) => {
    await same(`${ID} data-confirm="승인할까요?"`, { confirm });
  });

  it('주문 번호가 없거나 링크면 보내지 않는다', async () => {
    await same('');
    const log = await same(ID, {}, 'a');
    expect(log).toContainEqual(['prevented', false]);
  });

  it('화면이 바뀌어 다시 시작해도 한 번만 보낸다', async () => {
    clean();
    const log: Log = [];
    world(log, {});
    const restart = await load('new');
    document.body.innerHTML = `<button class="erp-queue-card__quest-approve" ${ID}></button>`;
    restart();
    document.querySelector<HTMLButtonElement>(BUTTON)!.click();
    await turns();
    expect(log.filter(([what]) => what === 'fetch')).toHaveLength(1);
  });
});

interface Saved {
  raw: string | null;
  handled?: boolean;
  loading?: boolean;
}

async function restoreRun(side: Side, { raw, handled = false, loading = false }: Saved): Promise<Log> {
  clean();
  vi.useFakeTimers({ now: 100_000 });
  const log: Log = [];
  world(log, {});
  vi.spyOn(window, 'scrollTo').mockImplementation(((x: number, y: number) => { log.push(['scrollTo', x, y]); }) as typeof window.scrollTo);
  document.body.innerHTML = '<article class="queue-card" data-order-id="7"></article>';
  const card = document.querySelector('article')!;
  card.scrollIntoView = (where) => { log.push(['intoView', where]); };
  if (raw !== null) sessionStorage.setItem(KEY, raw);
  document.addEventListener('foms:quest-approve:before-restore', (event) => {
    log.push(['event', (event as CustomEvent).detail, event.cancelable]);
    if (handled) event.preventDefault();
  });
  if (loading) vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading');
  await load(side);
  if (loading) {
    log.push(['before-ready', card.className]);
    document.dispatchEvent(new Event('DOMContentLoaded'));
  }
  log.push(['class', card.className]);
  vi.advanceTimersByTime(2399);
  log.push(['class', card.className]);
  vi.advanceTimersByTime(1);
  log.push(['class', card.className], ['left', sessionStorage.getItem(KEY)], ['global', Reflect.get(window, '__fomsQuestApproveRestore')]);
  return log;
}

const saved = (over: object): string => JSON.stringify({ path: PAGE, y: 120, orderId: '7', at: 99_000, ...over });

describe('보던 자리', () => {
  it.each<[string, Saved]>([
    ['카드로', { raw: saved({}) }],
    ['다른 화면이 맡음', { raw: saved({}), handled: true }],
    ['카드가 없으면 높이로', { raw: saved({ orderId: '9' }) }],
    ['주문 번호 없이 높이로', { raw: saved({ orderId: '' }) }],
    ['높이가 0', { raw: saved({ orderId: '9', y: 0 }) }],
    ['다른 주소', { raw: saved({ path: '/x' }) }],
    ['오래된 것', { raw: saved({ at: 60_000 }) }],
    ['때가 0', { raw: saved({ at: 0 }) }],
    ['때를 안 적음', { raw: saved({ at: undefined }) }],
    ['깨진 글', { raw: '{' }],
    ['객체가 아님', { raw: '3' }],
    ['아무것도 없음', { raw: null }],
    ['문서를 읽는 중', { raw: saved({}), loading: true }],
  ])('%s', async (_name, given) => {
    const before = await restoreRun('old', given);
    const after = await restoreRun('new', given);
    expect(after).toEqual(before);
  });

  it('승인하면 적는 자리가 옛것과 같고, 저장이 막혀도 새로 읽는다', async () => {
    const at = async (side: Side): Promise<unknown> => {
      vi.spyOn(Date, 'now').mockReturnValue(5_000);
      await clickRun(side, ID);
      return JSON.parse(sessionStorage.getItem(KEY)!);
    };
    expect(await at('new')).toEqual(await at('old'));
    vi.spyOn(sessionStorage, 'setItem').mockImplementation(() => { throw new Error('막힘'); });
    expect(await same(ID)).toContainEqual(['reload']);
  });
});
