/** PC 시공 목록을 옛 스크립트와 새 스크립트로 한 번씩 돌려 견준다. 공용 스크립트는 진짜 파일을 돌린다. 이름은 모두 지어낸 것이다. */
import { expect, onTestFinished, vi } from 'vitest';
import oldList from '../../../static/js/construction/dashboard.js?raw';
import bigViewScript from '../../../static/js/foms/attachment-preview-modal-bridge.js?raw';
import itemsScript from '../../../static/js/foms/order-items-md.js?raw';
import detailScript from '../../../static/js/orders/order-detail-fragment.js?raw';
import { need } from '../support/screen';
import { startServer } from '../support/server';
import type { Reply } from '../support/server';
import { nextTurn } from '../support/turn';

type Side = 'old' | 'new';
type Listening = Pick<EventTarget, 'addEventListener' | 'removeEventListener'>;
export type Did = [what: string, ...detail: unknown[]];

export interface Setting {
  html?: string;
  /** 주소에서 물음표 뒤. */
  search?: string;
  width?: number;
  replies?: Record<string, Reply>;
  agree?: boolean;
  /** 돌리지 않을 공용 스크립트. */
  without?: ('items' | 'bigView' | 'badge')[];
  before?: () => void;
}

export interface Screen {
  side: Side;
  root: HTMLElement;
  did: Did[];
  find: <T extends HTMLElement = HTMLElement>(selector: string) => T;
  press: (selector: string) => Promise<void>;
  key: (selector: string, name: string) => void;
  /** 부트스트랩이 줄을 다 펼친 뒤에 알리는 것처럼 한다. */
  unfold: (orderId: number) => Promise<void>;
  look: (name: string) => void;
  /** 읽지 않은 알림 수가 바뀐 것처럼 한다. */
  count: (count: number) => void;
  leave: () => void;
  comeBack: () => Promise<void>;
}

const unix = (text: string): string => text.replace(/\r\n/g, '\n');
const OLD = unix(oldList);
const SHARED = { items: unix(itemsScript), bigView: unix(bigViewScript), detail: unix(detailScript) };
/** 옛 스크립트가 바깥 어디에나 쓰는 이름. */
const NAMES = Array.from(`${OLD}\n${SHARED.detail}`.matchAll(/^ {0,2}(?:async )?(?:function|var) (\w+)|window\.(\w+) = /gm), (found) => found[1] ?? found[2] ?? '');

const row = (id: number, note = ''): string => `
  <tr class="erp-main-row" data-order-id="${id}"><td>${note}<span class="erp-btn-attachments-preview" data-order-id="${id}">2</span></td></tr>
  <tr><td><div class="collapse" id="order-detail-collapse-${id}"><div class="fw-bold erp-order-detail-title">주문 상세</div><div id="order-detail-content-${id}" class="order-detail-content"></div></div></td></tr>`;

/** 새 템플릿의 PC 목록에서 이 스크립트가 만지는 자리만 추린 것. */
export const LIST = `
  <span id="notification-badge" data-foms-notif-badge hidden>0</span>
  <div class="erp-pro-alert" data-alert-type="urgent" tabindex="0"><b>긴급</b></div><div class="erp-pro-alert" data-alert-type="measurement_d4" tabindex="0">실측</div>
  <div class="erp-pro-pipeline__stage" data-stage="실측" tabindex="0"><b>실측</b></div><div class="erp-pro-pipeline__stage" data-stage="시공" tabindex="0">시공</div>
  <form id="erp-filters-form" action="/erp/construction/dashboard">
    <input type="hidden" name="mine" value="1"><input type="text" name="q" value="">
    <select name="stage" data-cons-filter-submit><option value="">전체</option><option value="실측">실측</option><option value="시공">시공</option></select>
    <select name="team" data-cons-filter-submit><option value="">전체</option><option value="CS">CS</option></select>
    <input type="checkbox" name="urgent" value="1" data-cons-filter-submit><input type="checkbox" name="has_alert" value="1" data-cons-filter-submit>
  </form>
  <table><tbody>${row(7)}${row(8)}</tbody></table>
  <div class="modal" id="erpAttachmentsCategoryModal"><div id="erp-attachments-category-tabs"></div><div id="erp-attachments-category-gallery"></div></div>`;

const runScript = (text: string): unknown => (0, eval)(text);
const clearNames = (): void => { for (const name of [...NAMES, 'fomsHub', '__FOMS_FLD_HOME_BOUND']) Reflect.deleteProperty(window, name); };

/** 답과 이어지는 일이 모두 끝나기를 기다린다. 시계로 미룬 일은 시험이 따로 돌린다. */
export async function answered(): Promise<void> {
  for (let turn = 0; turn < 12; turn += 1) await nextTurn();
}

function rememberListeners(): () => void {
  const spies = [document, window, document.body].map((target: Listening) => [target, vi.spyOn(target, 'addEventListener')] as const);
  return () => {
    for (const [target, spy] of spies) for (const [name, listener, options] of spy.mock.calls) target.removeEventListener(name, listener, options);
  };
}

function attach(html: string, side: Side): HTMLElement {
  const root = document.createElement('div');
  root.className = 'erp-construction-dashboard';
  // 옛 화면은 고르면 찾기 줄이 스스로 보냈다.
  root.innerHTML = side === 'old' ? html.replace(/data-cons-filter-submit/g, 'onchange="this.form.submit()"') : html;
  document.body.append(root);
  return root;
}

/** 표시에 적힌 글을 그 요소의 일로 돌린다. happy-dom 은 이런 글을 스스로 돌리지 않는다. */
function runWritten(target: HTMLElement, name: 'onclick' | 'onchange'): void {
  const element = target.closest(`[${name}]`);
  if (element) new Function(element.getAttribute(name) ?? '').call(element);
}

function recordOutside(did: Did[], { replies = {}, agree = true }: Setting): void {
  const server = startServer();
  for (const [route, reply] of Object.entries(replies)) server.on(route, reply);
  const answer = globalThis.fetch;
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
    did.push(['fetch', url, init]);
    return answer(url, init);
  });
  vi.stubGlobal('alert', (text: unknown) => { did.push(['alert', text]); });
  vi.stubGlobal('confirm', (text: string) => { did.push(['confirm', text]); return agree; });
  vi.stubGlobal('scrollTo', (to: unknown) => { did.push(['scrollTo', to]); });
  vi.stubGlobal('bootstrap', { Modal: { getOrCreateInstance: (element: Element) => ({ show: () => { did.push(['창', element.id]); } }) } });
  vi.stubGlobal('GlobalImageViewer', { open: (list: unknown, index: number) => { did.push(['사진 창', structuredClone(list), index]); } });
  vi.stubGlobal('fomsOpenErpAttachmentPreviewModal', (file: unknown) => { did.push(['미리보기', file]); return true; });
  vi.stubGlobal('escapeHtml', (text: unknown) => String(text || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;'));
  vi.spyOn(HTMLFormElement.prototype, 'submit').mockImplementation(function submit(this: HTMLFormElement) { did.push(['submit', fields(this)]); });
  vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(function scroll(this: Element, how) { did.push(['보이게', this.getAttribute('data-order-id'), how]); });
  for (const name of ['warn', 'error'] as const) vi.spyOn(console, name).mockImplementation(() => undefined);
}

export function fields(form: HTMLFormElement): string[] {
  return Array.from(form.querySelectorAll<HTMLInputElement>('[name]')).map((box) => `${box.name}=${box.type === 'checkbox' ? box.checked : box.value}`);
}

/** 옛 화면은 표시에 적던 모양과 누름을, 새 화면은 클래스와 data-* 로 적는다. 그 둘을 뺀 나머지가 같아야 한다. */
function shape(root: HTMLElement): string {
  const copy = root.cloneNode(true) as HTMLElement;
  for (const element of copy.querySelectorAll('*')) {
    for (const name of ['style', 'onclick', 'onchange', 'data-cons-filter-submit', 'data-attachment-category', 'data-attachment-open', 'data-attachment-delete']) element.removeAttribute(name);
    element.classList.remove(...Array.from(element.classList).filter((name) => name.startsWith('foms-cons-')));
  }
  copy.querySelector('#notification-badge')?.remove();
  return copy.innerHTML.replace(/\s+/g, ' ').replace(/ ?(<[^>]*>) ?/g, '$1');
}

const badgeState = (badge: HTMLElement): Did => ['종', badge.textContent, !badge.hidden && (badge.style.display === 'block' || badge.classList.contains('is-counted'))];

async function start(side: Side): Promise<void> {
  if (side === 'old') {
    runScript(OLD);
  } else {
    vi.resetModules();
    await import('../../../frontend/construction_home/main');
  }
  await answered();
}

function controls(side: Side, html: string, did: Did[], listeners: Map<string, (count: number) => void>): Screen {
  const screen: Screen = {
    side,
    root: attach(html, side),
    did,
    find: (selector) => need(screen.root, selector),
    press: async (selector) => {
      const target = screen.find(selector);
      target.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
      runWritten(target, 'onclick');
      await answered();
    },
    key: (selector, name) => {
      const free = screen.find(selector).dispatchEvent(new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true }));
      did.push(['키', name, free]);
    },
    unfold: async (orderId) => {
      screen.find(`#order-detail-collapse-${orderId}`).dispatchEvent(new Event('shown.bs.collapse', { bubbles: true }));
      await answered();
    },
    look: (name) => {
      did.push(['모양', name, shape(screen.root)]);
      const badge = screen.root.querySelector<HTMLElement>('#notification-badge');
      if (badge) did.push(badgeState(badge));
    },
    count: (count) => { for (const listener of listeners.values()) listener(count); },
    leave: () => screen.root.remove(),
    comeBack: async () => {
      screen.root.remove();
      screen.root = attach(html, side);
      document.dispatchEvent(new Event('foms:main-content-swapped'));
      await start(side);
    },
  };
  return screen;
}

/** 고르는 칸을 바꾼다. 옛 화면은 표시에 적힌 일을 대신 돌린다. */
export function change({ find }: Screen, selector: string, set: (box: HTMLInputElement) => void): void {
  const box = find<HTMLInputElement>(selector);
  set(box);
  box.dispatchEvent(new Event('change', { bubbles: true }));
  runWritten(box, 'onchange');
}

async function runOne(side: Side, setting: Setting, play: (screen: Screen) => Promise<void> | void): Promise<Did[]> {
  const did: Did[] = [];
  const { html = LIST, search = '', width = 1400, without = [] } = setting;
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'requestAnimationFrame', 'cancelAnimationFrame'] });
  window.history.replaceState(null, '', `/erp/construction/dashboard${search}`);
  recordOutside(did, setting);
  vi.stubGlobal('innerWidth', width);
  const forget = rememberListeners();
  const listeners = new Map<string, (count: number) => void>();
  if (!without.includes('badge')) {
    vi.stubGlobal('FOMSNotificationBadge', {
      subscribe: (name: string, listener: (count: number) => void) => { did.push(['구독', name]); listeners.set(name, listener); listener(0); },
      startPolling: () => { did.push(['알림 수 읽기']); },
    });
  }
  const screen = controls(side, html, did, listeners);
  const close = (): void => {
    screen.root.remove();
    forget();
    clearNames();
    for (const name of ['FomsOrderItemsMD', '__fomsOrderItemsMdBound', 'openAttachmentPreviewModal', 'fomsOpenAttachmentPreviewFromRecord']) Reflect.deleteProperty(window, name);
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    vi.useRealTimers();
  };
  onTestFinished(close);
  runScript(SHARED.detail);
  if (!without.includes('items')) runScript(SHARED.items);
  if (!without.includes('bigView')) runScript(SHARED.bigView);
  setting.before?.();
  await start(side);
  await play(screen);
  await answered();
  screen.look('끝');
  close();
  return did;
}

/** 같은 일을 시켜 화면 모양과 바깥에 한 일이 옛것과 똑같은지 본다. 새 스크립트가 한 일을 돌려준다. */
export async function same(setting: Setting, play: (screen: Screen) => Promise<void> | void): Promise<Did[]> {
  const before = await runOne('old', setting, play);
  const after = await runOne('new', setting, play);
  expect(after).toEqual(before);
  return after;
}

/** 옛것과 일부러 다르게 한 자리만 이것으로 따로 돌린다. */
export const onlyNew = (setting: Setting, play: (screen: Screen) => Promise<void> | void): Promise<Did[]> => runOne('new', setting, play);
export const onlyOld = (setting: Setting, play: (screen: Screen) => Promise<void> | void): Promise<Did[]> => runOne('old', setting, play);

export function only(did: readonly Did[], what: string): unknown[][] {
  return did.filter(([name]) => name === what).map(([, ...detail]) => detail);
}

export const urls = (did: readonly Did[]): unknown[] => only(did, 'fetch').map(([url]) => url);
