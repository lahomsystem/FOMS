/** 승인 대기 화면 전체 시험 재료 — 지어낸 카드 · 화면 뼈대 · 가짜 서버 · 옛것과 새것 켜기. */
import { readFileSync } from 'node:fs';
import { vi } from 'vitest';

export const BULK = '/api/brain/proposals/bulk-apply';
const INBOX = '/api/brain/inbox';
export type View = 'inbox' | 'recheck' | 'releases' | 'requests' | 'learned';
export type Data = Record<string, unknown>;

const DISPLAY = { types: { lesson: { label: '배운 점' }, question: { label: '물어볼 것' } }, layers: {},
  ops: { create: '새 지식', update: '고침', link_add: '연결 더함' }, links: { applies_to: { out: '적용 대상', label: '적용' } },
  rejects: { other: '그 밖', one_customer: '한 손님 일' } };

const ACTIONS = [{ name: 'recheck', label: '아직 맞음', params: [] }, { name: 'apply', label: '승인', params: [] },
  { name: 'edit_apply', label: '수정 후 승인', params: [] }, { name: 'reject', label: '거절', params: [
  { name: 'code', choices: [{ value: 'one_customer', label: '한 손님 일' }, { value: 'knowledge_right', label: '지식이 맞음' },
    { value: 'outside_right', label: '바깥 글이 맞음' }, { value: 'both_right', label: '둘 다 맞음' }, { value: 'other', label: '그 밖' }] }, { name: 'note', choices: [] }] }];

export function card(n: number, bin: string, extra: Data = {}, main: Data = {}): Data & { main: Data } {
  return { id: `c${n}`, type: 'lesson', key: `key-${n}`, name: `key-${n}`, title: `지식 ${n}`, exists: true, bin,
    attached: [], similar: null, touches: null, copies: 0, ...extra,
    main: { id: n * 10, op: 'update', grade: 'A', ai: false, action: null, proposer: '홍길동', reason: '까닭', photos: [],
      evidence: [], fields: [{ field: 'name', before: '옛 이름', after: '새 이름' }], edit_extra: [], base_version: 1,
      base: { changed: false, current: 1 }, gates: [], meaning: '', confirm: null, phone_ok: true, bulk_ok: true, rollback_of: null,
      link: null, created_at: '2030-01-01 10:00', sentence: '직원이 알게 될 글', visible_to: '', prices: [], about: [], ...main } };
}

export const nameCard = (n: number, bulkOk = true) => card(n, 'names', {}, { bulk_ok: bulkOk, phone_ok: false, fields: [
  { field: 'payload.pref_label', before: null, after: `한글 이름 ${n}` }, { field: 'payload.aliases', before: null, after: ['가', '나'] }] });

/** 연결 카드 — 고를 곳 · 근거를 덧붙일 수 있다. */
export const linkCard = (n: number, extra: Data = {}, main: Data = {}) => card(n, 'rules', extra, { phone_ok: false, bulk_ok: false,
  fields: [], op: main.action ? 'link_remove' : 'link_add', grade: 'B', ai: !main.action, reason: '밤 배우기 이어 붙이기 — 합성 키 큰 장에 걸려요',
  base_version: main.action ? 4 : null, link: { kind: 'applies_to', from: 'lahom/r', to: 'lahom/s', from_label: '합성 높이 추가비',
    to_label: '합성 슬라이딩장' }, choices: [], proof: null, meaning: '규칙과 제품 · 옵션을 잇기만 해요. 글 · 금액은 그대로예요.', ...main });

const escape = (value: unknown): string => JSON.stringify(value).replace(/&/g, '&amp;').replace(/"/g, '&quot;');

const BINS = ['names', 'content', 'decide', 'mark', 'calc', 'rules'];
const navItem = (key: string) => `<a class="f-nav-item fb-nav-item--muted" href="/brain?tab=inbox&bin=${key}" data-ds-inbox-bin-nav="${key}">`
  + `${key}<span class="f-count" data-ds-inbox-bin-count="${key}" hidden></span></a>`;
const SIDE = '<nav><a class="f-nav-item is-selected" data-ds-nav="inbox" href="/brain?tab=inbox">전체'
  + '<span data-ds-count="inbox">0</span></a>' + BINS.concat('later').map(navItem).join('')
  + '<span data-ds-count="recheck">0</span><span data-ds-count="learned">0</span></nav>';

const stat = (key: string, first: string) => `<span data-ds-inbox-stat="${key}">${first}</span>`;
const MAIN = '<p class="fb-status" data-ds-inbox-status></p>'
  + '<p data-ds-inbox-undo hidden><span data-ds-inbox-undo-text></span><button type="button" data-ds-inbox-undo-do>되돌리기</button></p>'
  + `<div data-ds-inbox-strip>${stat('today', '0')}${stat('minutes', '–')}<span data-ds-inbox-stat-box="actions" hidden>`
  + `${stat('actions', '0')}</span>${stat('knowledge', '0')}</div><div data-ds-inbox-erp></div>`
  + '<section data-ds-inbox-know><button type="button" data-ds-inbox-back hidden>승인 대기</button><span data-ds-inbox-title>지식 수정</span>'
  + '<span data-ds-inbox-know-count>0</span><span data-ds-inbox-sub></span>'
  + '<button type="button" data-ds-inbox-bulk hidden><span data-ds-inbox-bulk-text></span></button><ol data-ds-inbox-bins></ol>'
  + '<div data-ds-inbox-open hidden><ol data-ds-inbox-cards></ol><details data-ds-inbox-later-box hidden>'
  + '<summary data-ds-inbox-later-title>보류한 항목</summary><ol data-ds-inbox-later></ol></details></div>'
  + '<p data-ds-inbox-ai hidden></p></section>'
  + '<section data-ds-inbox-phone><span data-ds-phone-count>0</span><ol data-ds-phone-list></ol>'
  + '<button type="button" data-ds-phone-more hidden></button><button type="button" aria-expanded="false" data-ds-phone-pc-toggle hidden>'
  + '<span data-ds-phone-pc-title></span><span data-ds-phone-pc-sub></span></button><ol data-ds-phone-pc-list hidden></ol></section>';

const PARTS: Record<View, string> = {
  inbox: MAIN,
  recheck: '<span data-ds-recheck-line></span><p data-ds-recheck-status></p><ol data-ds-recheck></ol>',
  releases: '<p data-ds-releases-status></p><ol data-ds-releases></ol><button data-ds-releases-prev disabled>이전</button>'
    + '<span data-ds-releases-text></span><button data-ds-releases-next disabled>다음</button>',
  requests: '<p data-ds-reqs-status></p><ol data-ds-reqs data-list-url="/api/brain/changes" data-request-base="/brain/requests/"'
    + ' data-tones="{}"></ol><button data-ds-reqs-prev disabled>이전</button><span data-ds-reqs-text></span>'
    + '<button data-ds-reqs-next disabled>다음</button>',
  learned: '<span data-ds-learned-line></span><p data-ds-learned-status></p><ol data-ds-learned></ol>',
};

const ERP_SECTION = '<section data-erp-section data-erp-api="/api/erp-actions"><span data-erp-count>0</span><p data-erp-status></p>'
  + '<ol data-erp-cards></ol><div data-erp-more-row hidden><span data-erp-rest></span><button type="button" data-erp-act="more">'
  + '<span data-erp-more-text></span></button></div></section>';
const ERP_OLD = ['erp-nav', 'erp-card', 'erp-aside', 'erp'].map((name) => 'ds/ds-inbox-' + name);

function page(view: View, erp: boolean): string {
  return '<div data-ds-shell data-ds-uid="7">' + SIDE
    + `<div data-ds-inbox data-ds-inbox-view="${view}" data-knowledge-count="3" data-page-url="/brain" data-item-base="/brain/items/"`
    + ` data-display="${escape(DISPLAY)}" data-actions="${escape(ACTIONS)}"`
    + ` data-wide-bins="calc mark names" data-is-admin="1" data-inbox-url="${INBOX}" data-proposals-url="/api/brain/proposals"`
    + ` data-bulk-url="${BULK}" data-recheck-url="/api/brain/recheck" data-recheck-confirm-url="/api/brain/recheck/confirm"`
    + ' data-recheck-link-url="/api/brain/recheck/link" data-releases-url="/api/brain/releases" data-learned-url="/api/brain/learned">'
    + `${erp ? PARTS[view].replace('<div data-ds-inbox-erp></div>', `<div data-ds-inbox-erp>${ERP_SECTION}</div>`) : PARTS[view]}</div><aside data-ds-inbox-aside hidden></aside></div>`;
}

export const flush = async (): Promise<void> => {
  for (let i = 0; i < 6; i += 1) await new Promise((resolve) => setTimeout(resolve, 0));
};
export const q = <T extends Element = HTMLElement>(sel: string, within: ParentNode = document): T => within.querySelector<T>(sel) as T;
export const qa = (sel: string, within: ParentNode = document): HTMLElement[] => Array.from(within.querySelectorAll<HTMLElement>(sel));
export const text = (node: string | Element): string => (typeof node === 'string' ? q(node) : node).textContent || '';
export const shown = (node: string | Element): boolean => !(typeof node === 'string' ? q(node) : node).closest('[hidden]');
export const ids = (sel: string): (string | null)[] => qa(sel + ' [data-card-id]').map((n) => n.getAttribute('data-card-id'));

export interface Options {
  side?: 'old' | 'new'; view?: View; erp?: boolean;
  /** 지식은 못 보고 AI 업무 제안만 보는 사람 — 지식 목록 주소가 없다. */
  actionsOnly?: boolean; cards?: Data[]; phone?: boolean; search?: string; confirm?: boolean[];
  /** '방법 주소' → 답 몸통. 없으면 읽기는 카드, 쓰기는 '했어요.' */
  replies?: Record<string, object>;
  /** 창을 열기 전에 보류해 둔 카드 번호. */
  later?: string[];
}

export interface Sent { method: string; url: string; body: unknown }

let cleanups: (() => void)[] = [];

export function close(): void {
  cleanups.forEach((undo) => undo());
  cleanups = [];
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.resetModules();
  document.body.innerHTML = '';
}

function trackListeners(target: Document | Window | HTMLElement): void {
  const add = target.addEventListener.bind(target);
  vi.spyOn(target, 'addEventListener').mockImplementation((type: string, listener: EventListenerOrEventListenerObject, opts?: unknown) => {
    add(type, listener, opts as AddEventListenerOptions);
    cleanups.push(() => target.removeEventListener(type, listener));
  });
}

function fakeServer(options: Options, sent: Sent[]): void {
  const replies = options.replies || {};
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    const method = (init?.method || 'GET').toUpperCase();
    const body = init?.body ? JSON.parse(String(init.body)) : null;
    sent.push({ method, url, body });
    let reply = replies[`${method} ${url}`];
    if (!reply) {
      const data = method === 'GET' ? { cards: options.cards || [], items: [], page: 1, pages: 1, total: 0, per_page: 20, counts: { new: 0, line: '', links: { total: 0 } } }
        : url === BULK ? { applied: (body as { ids: number[] }).ids, failed: [] } : { message: '했어요.', change_id: 10, added: 99 };
      reply = { success: true, data };
    }
    const json = structuredClone(reply);
    return { status: 200, ok: true, headers: { get: () => 'application/json' }, json: async () => json, text: async () => JSON.stringify(json) };
  });
}

/** 옛 화면이 싣던 파일과 차례. */
const COMMON = ['brain-view', 'brain-dom', 'brain-review-view', 'ds/ds-inbox-view', 'ds/ds-inbox-plain', 'ds/ds-inbox-kit'];
const OWN: Record<View, string[]> = {
  inbox: ['clock', 'merge', 'bundle', 'linkpick', 'ask', 'group', 'card', 'table', 'question', 'phone', 'act', 'undo']
    .map((name) => 'ds/ds-inbox-' + name),
  recheck: ['ds/ds-inbox-recheck'], releases: ['ds/ds-inbox-releases'], requests: ['ds/ds-request-list'], learned: ['ds/ds-inbox-learned'],
};

async function bootOld(view: View, erp: boolean): Promise<void> {
  const w = window as unknown as Record<string, unknown>;
  Object.keys(w).filter((key) => /^_{0,2}FOMS_(BRAIN|DS)/.test(key)).forEach((key) => { delete w[key]; });
  const { setCount } = await import('../../../frontend/knowledge/shell/frame');
  w.FOMS_DS_SHELL = { setCount, PHONE_QUERY: '(max-width: 991.98px)' };
  for (const file of [...(erp ? ERP_OLD : []), ...COMMON, ...OWN[view], 'ds/ds-inbox']) {
    new Function('module', readFileSync(`static/js/brain/${file}.js`, 'utf8'))(undefined);
  }
}

export async function open(options: Options = {}) {
  close();
  const { side = 'new', view = 'inbox', search = '?tab=inbox', erp = false } = options;
  const phone = { on: !!options.phone };
  const media: (() => void)[] = [];
  const sent: Sent[] = [];
  const confirms: string[] = [];
  const answers = [...(options.confirm || [])];
  window.sessionStorage.clear();
  window.localStorage.clear();
  if (options.later) window.sessionStorage.setItem('foms-ds-inbox-later:7', JSON.stringify(options.later));
  window.history.replaceState(null, '', '/brain' + search);
  document.body.innerHTML = page(view, erp);
  if (options.actionsOnly) { q('[data-ds-inbox]').removeAttribute('data-inbox-url'); q('[data-ds-inbox]').dataset.knowledgeCount = '0'; }
  trackListeners(document);
  trackListeners(window);
  trackListeners(document.body);
  fakeServer(options, sent);
  vi.stubGlobal('matchMedia', () => ({ get matches() { return phone.on; },
    addEventListener: (_type: string, listener: () => void) => { media.push(listener); }, removeEventListener: () => {} }));
  vi.stubGlobal('confirm', (words: string) => { confirms.push(words); return answers.length ? answers.shift()! : false; });
  vi.spyOn(window.performance, 'now').mockReturnValue(1000);
  const ready: unknown[] = [];
  document.addEventListener('ds:inbox-ready', (event) => { ready.push((event as CustomEvent).detail); });
  if (side === 'old') await bootOld(view, erp);
  else await import('../../../frontend/knowledge/inbox/main');
  await flush();
  return { sent, confirms, answers, ready,
    posts: () => sent.filter((s) => s.method === 'POST').map((s) => ({ url: s.url, body: s.body as Data })),
    click: async (target: string | Element): Promise<void> => {
      (typeof target === 'string' ? q(target) : target as HTMLElement).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
      await flush();
    },
    fire: async (target: string | Element, type: string): Promise<void> => {
      (typeof target === 'string' ? q(target) : target).dispatchEvent(new Event(type, { bubbles: true })); await flush();
    },
    setPhone: async (on: boolean): Promise<void> => { phone.on = on; media.forEach((run) => run()); await flush(); },
    /** 지금 화면 · 칸의 값 · 주소 · 보낸 요청 · 확인 창. */
    snap: () => ({ html: document.body.innerHTML, url: window.location.pathname + window.location.search,
      sent: structuredClone(sent), confirms: [...confirms],
      fields: qa('input, textarea, select, button').map((n) => [(n as HTMLInputElement).value, (n as HTMLInputElement).checked,
        (n as HTMLButtonElement).disabled]) }) };
}

export type Screen = Awaited<ReturnType<typeof open>>;
