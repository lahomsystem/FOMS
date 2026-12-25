/** 승인 대기 'AI 업무 제안' 시험 재료 — 지어낸 자료 · 화면 뼈대 · 가짜 서버와 바탕. */
import { readFileSync } from 'node:fs';
import { vi } from 'vitest';
import { startErp } from '../../../frontend/knowledge/inbox/erp';
import { startErpNav } from '../../../frontend/knowledge/inbox/erp-nav';
import type { ErpHost } from '../../../frontend/knowledge/inbox/erp-types';

export const API = '/api/erp-actions';
export const REJECT = [['wrong_date', '날짜가 틀림'], ['misread', '손님 말을 잘못 읽음'], ['no_slot', '팀 자리 없음'],
  ['already_done', '이미 처리함'], ['other', '그 밖']].map(([value, label]) => ({ value, label }));
const AGENTS: Record<string, string> = { cs: '상담 AI', schedule: '일정 AI', ops: '운영 AI' };

export function card(n: number, agent: string, extra: object = {}) {
  return { id: n, action: 'a' + n, action_label: `할 일 ${n}`, agent, agent_label: AGENTS[agent],
    title: `할 일 ${n} — #${n} 없음 → 11-21(토) 오전`, created_at: '2030-01-01 09:14', order_id: n,
    order_href: `/erp/orders/${n}`, field: '시공 날', before: '없음', after: '11-21(토) 오전',
    evidence: [{ kind: 'cs_turn', label: '상담 · 토요일 원함', href: null }, { kind: 'order', label: `주문 #${n}`, href: `/erp/orders/${n}` }],
    level: 2, mode: 'run', phone_ok: true, base_changed: false, status: 'open', snoozed: false, ...extra };
}

export const CARDS = [card(11, 'schedule'), card(12, 'cs'), card(13, 'ops', { mode: 'link', phone_ok: false }), card(14, 'cs'),
  card(15, 'cs', { snoozed: true })];
export const INBOX = { cards: CARDS, counts: { total: 4, by_agent: { cs: 2, schedule: 1, ops: 1 }, snoozed: 1 },
  reject_codes: REJECT, est_seconds: 120 };

export function detail(of: object, extra: object = {}) {
  return { ...of, reason: '손님이 토요일 오전이 좋다고 했어요.', changes: [{ field: '시공 날', before: '없음', after: '11-21(토) 오전' }],
    steps: ['FOMS 시공일 · 시간대 쓰기 — 주문 화면 시공일 칸과 같은 기능', '손님 알림톡 1건 — 시공일 안내'],
    rate: { days: 14, decided: 8, approved: 7, pct: 88 },
    params: [{ name: 'date', label: '시공 날', kind: 'date', value: '2030-11-21', choices: [] },
      { name: 'time', label: '시간대', kind: 'time_slot', value: '오전', choices: [{ value: '', label: '정하지 않음' }, { value: '오전', label: '오전' }] },
      { name: 'notify_customer', label: '손님에게 시공일 안내 보내기', kind: 'flag', value: true, choices: [] }],
    base_version: 3, source_label: '손님 상담에서 나옴', change_reason: { required: false, codes: [] }, ...extra };
}

export interface Reply { status?: number; body: object }
export const ok = (data: unknown): Reply => ({ body: { success: true, data, error: null } });
export const no = (status: number, error: string, data: unknown = null): Reply => ({ status, body: { success: false, data, error } });
/** '방법 길' → 답 목록(마지막 답은 계속 쓴다). */
export type Routes = Record<string, Reply[]>;

export const inboxRoute = (data: unknown = INBOX): Routes => ({ [`GET ${API}/inbox`]: [ok(data)] });
export const propose = (n: number, ...replies: Reply[]): Routes => ({ [`GET ${API}/proposals/${n}`]: replies });
export const decision = (n: number, verb: string, ...replies: Reply[]): Routes => ({ [`POST ${API}/proposals/${n}/${verb}`]: replies });

const agentNav = Object.entries(AGENTS).map(([key, label]) => `<a class="f-nav-item fb-nav-item--muted" href="?agent=${key}"`
  + ` data-erp-agent-nav="${key}">${label}<span class="f-count" data-erp-agent-count="${key}">0</span></a>`).join('');
const SECTION = `<section data-erp-section data-erp-api="${API}"><span class="f-count" data-erp-count>0</span>`
  + '<p class="fb-status" data-erp-status></p><ol data-erp-cards></ol><div data-erp-more-row hidden><span data-erp-rest></span>'
  + '<button type="button" data-erp-act="more"><span data-erp-more-text></span></button></div></section>';

function page(view: string, ready: boolean): string {
  const navApi = view === 'inbox' ? '' : ` data-erp-nav-api="${API}"`;
  return `<div data-ds-inbox${ready ? ' data-ds-inbox-ready="1"' : ''}><a data-ds-nav="inbox" class="is-selected" aria-current="page">모두</a>`
    + `<div data-erp-nav${navApi}>AI 업무 제안</div>${agentNav}<p data-ds-inbox-status></p>${view === 'inbox' ? SECTION : ''}`
    + '<ol data-ds-phone-list><li data-ds-inbox-card="k"></li></ol><ol data-ds-phone-pc-list></ol><aside data-ds-inbox-aside hidden></aside></div>';
}

export interface Options { side?: 'old' | 'new'; view?: string; phone?: boolean; ready?: boolean; search?: string; routes?: Routes }

export const flush = async (): Promise<void> => {
  for (let i = 0; i < 5; i += 1) await new Promise((resolve) => setTimeout(resolve, 0));
};
export const q = <T extends Element = HTMLElement>(sel: string): T => document.querySelector<T & Element>(sel) as T;
export const qa = (sel: string): HTMLElement[] => Array.from(document.querySelectorAll<HTMLElement>(sel));
export const text = (sel: string): string => q(sel).textContent || '';

let cleanups: (() => void)[] = [];

/** 켠 것(문서 듣개 · 가짜 서버)을 걷는다. */
export function close(): void {
  cleanups.forEach((undo) => undo());
  cleanups = [];
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  document.body.innerHTML = '';
}

function trackListeners(): void {
  const add = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((type: string, listener: EventListenerOrEventListenerObject, opts?: unknown) => {
    add(type, listener, opts as AddEventListenerOptions);
    cleanups.push(() => document.removeEventListener(type, listener));
  });
}

function fakeServer(routes: Routes, calls: unknown[][]): void {
  const left: Routes = {};
  for (const key of Object.keys(routes)) left[key] = [...routes[key]!];
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    const method = (init?.method || 'GET').toUpperCase();
    calls.push(init?.body ? [method, url, JSON.parse(String(init.body))] : [method, url]);
    const queue = left[`${method} ${url}`] || [no(404, '찾을 수 없습니다.')];
    const reply = queue.length > 1 ? queue.shift()! : queue[0]!;
    const status = reply.status || 200;
    return { status, ok: status < 300, headers: { get: () => 'application/json' }, json: async () => structuredClone(reply.body),
      text: async () => JSON.stringify(reply.body) };
  });
}

function fakeMedia(phone: { on: boolean }, listeners: (() => void)[]): void {
  vi.stubGlobal('matchMedia', () => ({ get matches() { return phone.on; },
    addEventListener: (_type: string, listener: () => void) => { listeners.push(listener); }, removeEventListener: () => {} }));
}

/** 바탕(ds-inbox)이 내주는 네 가지 — 옆 창은 옛 바탕과 같이 비우고 넣는다. */
function fakeHost(phone: { on: boolean }, counts: unknown[][]): ErpHost {
  const aside = () => q('[data-ds-inbox-aside]');
  return { isPhone: () => phone.on, setCount: (kind, n) => { counts.push([kind, n]); },
    openAside: (node) => { aside().textContent = ''; aside().appendChild(node); aside().hidden = false; },
    closeAside: () => { aside().hidden = true; aside().textContent = ''; } };
}

function bootOld(host: ErpHost, view: string): void {
  const w = window as unknown as Record<string, unknown>;
  delete w.__FOMS_DS_INBOX_ERP_BOUND;
  delete w.__FOMS_DS_INBOX_ERP_NAV_BOUND;
  w.FOMS_DS_INBOX = host;
  const files = view === 'inbox' ? ['ds/ds-inbox-erp-card', 'ds/ds-inbox-erp-aside', 'ds/ds-inbox-erp'] : ['ds/ds-inbox-erp-nav'];
  for (const file of ['brain-view', 'brain-dom', ...files]) {
    new Function('module', readFileSync(`static/js/brain/${file}.js`, 'utf8'))(undefined);
  }
}

export async function open(options: Options = {}) {
  close();
  const { side = 'new', view = 'inbox', ready = true, search = '', routes = inboxRoute() } = options;
  const phone = { on: !!options.phone };
  const media: (() => void)[] = [];
  const calls: unknown[][] = [];
  const counts: unknown[][] = [];
  window.history.replaceState(null, '', '/brain' + search);
  document.body.innerHTML = page(view, ready);
  trackListeners();
  fakeServer(routes, calls);
  fakeMedia(phone, media);
  vi.spyOn(window.performance, 'now').mockReturnValue(5000);
  const host = fakeHost(phone, counts);
  const root = q('[data-ds-inbox]');
  if (side === 'old') bootOld(host, view);
  else {
    startErp(root, host);
    startErpNav(root, host);
  }
  await flush();
  return { calls, counts, root,
    click: async (sel: string): Promise<void> => { q(sel).click(); await flush(); },
    fire: async (sel: string, type: string): Promise<void> => { q(sel).dispatchEvent(new Event(type, { bubbles: true })); await flush(); },
    setPhone: async (on: boolean): Promise<void> => { phone.on = on; media.forEach((run) => run()); await flush(); },
    /** 지금 화면 · 칸의 값 · 보낸 요청 · 알린 수. */
    snap: () => ({ html: document.body.innerHTML, calls: structuredClone(calls), counts: structuredClone(counts),
      fields: qa('input, select, button').map((n) => [(n as HTMLInputElement).value, (n as HTMLInputElement).checked,
        (n as HTMLButtonElement).disabled]) }) };
}

export type Screen = Awaited<ReturnType<typeof open>>;
