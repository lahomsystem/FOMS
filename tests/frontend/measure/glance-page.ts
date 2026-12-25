/** 휴대폰 목록을 옛 스크립트와 새 코드로 똑같이 만져 보고, 일어난 일을 차례대로 적는다. */
import { readFileSync } from 'node:fs';
import { expect, vi } from 'vitest';

export type Kind = '옛' | '새';
type Step = () => void | Promise<unknown>;

const globals = window as unknown as Record<string, unknown>;
const OLD_SCRIPTS = ['', '-tabs', '-sheet-parts', '-sheet'].map((name) =>
  readFileSync(`static/js/measurement/mobile-glance${name}.js`, 'utf8').replace(/\r\n/g, '\n'));
const OLD_NAMES = ['__FOMS_MEAS_GLANCE_BOUND', '__FOMS_MEAS_GLANCE_TABS_BOUND', '__FOMS_MEAS_GLANCE_SHEET_BOUND',
  'FomsMeasGlance', 'FomsMeasSheetParts'];

interface Order {
  id: number;
  done?: boolean;
  handed?: boolean;
  photos?: number;
  noPermit?: boolean;
}

type Group = [manager: string, orders: Order[]];

/** 진짜 줄에는 href 가 있다. happy-dom 은 화면 코드가 막은 이동도 해 버려 방문 기록이 바뀌므로 뺐다. */
function rowHtml({ id, done, handed, noPermit }: Order): string {
  return `<div class="foms-meas-glance__row${done ? ' is-done' : ''}" data-meas-glance-row="${id}"${handed ? ' data-meas-glance-handed' : ''}>
    <button data-meas-visit-toggle="${id}" data-meas-visit-date="2026-12-25" aria-pressed="${done ? 'true' : 'false'}"${noPermit ? ' disabled' : ''}><i></i></button>
    <a tabindex="0" data-meas-glance-go="${id}"><span class="name">줄 ${id}</span></a></div>`;
}

function cardHtml({ id, handed, photos = 0 }: Order): string {
  const pictures = Array.from({ length: photos }, () => '<a data-foms-erp-attachment-view-url="/p"><img></a>').join('');
  return `<article id="meas-card-${id}"><div class="foms-queue-card-v2__head"><span class="foms-stage-badge ${id % 2 ? 'foms-stage-badge--measure' : ''}"></span></div>
    <h3 class="queue-card__title">카드 ${id}</h3><div class="queue-card__attachments">${pictures}</div>
    <dl class="queue-card__meta"><div><dt></dt><dd data-queue-card-field="address"><a data-queue-card-map-link></a></dd></div>
      <div><dt></dt><dd data-queue-card-field="phone"><a data-queue-card-call-link></a></dd></div><div><dt></dt><dd class="foms-tabular"></dd></div>
      <div><dt></dt><dd data-queue-card-field="manager"></dd></div><div><dt></dt><dd></dd></div></dl>
    ${id % 2 ? '<div data-meas-memo>메모</div>' : ''}${handed ? '<span class="foms-measure-done"></span>' : ''}
    <div class="queue-card__action"><button>단추</button><input></div></article>`;
}

function tabHtml(name: string, at: number): string {
  return `<button role="tab" id="tab-${at}" data-meas-glance-tab="${name}" aria-selected="${at ? 'false' : 'true'}" tabindex="${at ? -1 : 0}">
    <span data-meas-glance-tab-count></span><progress></progress></button>`;
}

function groupHtml([name, orders]: Group, open: boolean): string {
  return `<div class="foms-meas-glance__grp${open ? '' : ' is-closed'}" data-meas-glance-grp="${name}">
    <button data-meas-glance-tog aria-expanded="false"><progress class="foms-meas-glance__prog"></progress><span data-meas-glance-grp-count></span></button>
    <a class="foms-meas-glance__call" href="tel:01000000000"><i class="call"></i></a>${orders.map(rowHtml).join('')}</div>`;
}

export const GROUPS: Group[] = [
  ['홍길동', [{ id: 1, photos: 2 }, { id: 2, done: true, handed: true }]],
  ['김철수', [{ id: 3, photos: 1 }, { id: 4, noPermit: true }]],
  ['홍길동', [{ id: 5, handed: true, photos: 3 }]],
];

/** `mine` 은 '내 일정'. 탭과 접는 단추가 없고 모두 펼쳐져 있다. */
export function pageHtml(mine = false): string {
  const names = ['', ...new Set(GROUPS.map(([name]) => name))];
  const list = GROUPS.map((group) => groupHtml(group, mine)).join('');
  return `<header id="top"><a href="#">머리</a></header><div class="modal" id="modal"></div>
    <div id="wrap"><nav id="menu"></nav><div class="toast-container"></div></div><script type="text/plain"></script>
    <main id="main"><div class="erp-measurement-dashboard"><section data-meas-glance>
      <span data-meas-glance-count></span><p data-meas-glance-msg hidden></p>
      ${mine ? '' : `<div data-meas-glance-tabs>${names.map(tabHtml).join('')}</div>`}
      <div data-meas-glance-list>${mine ? '' : `<div data-meas-glance-ctl><b data-meas-glance-open-count>0</b>
        <button data-meas-glance-all="open"><span data-meas-glance-all-label>모두 펼치기</span></button></div>`}${list}</div></section>
      <div data-meas-sheet hidden><div class="scrim" data-meas-sheet-close></div><span data-meas-sheet-mgr></span><span data-meas-sheet-pos></span>
        <button data-meas-sheet-step="-1"></button><button data-meas-sheet-step="1"></button>
        <button class="foms-meas-sheet__ibtn" data-meas-sheet-close></button>
        <div data-meas-sheet-body><button data-meas-sheet-check aria-pressed="false">체크<em data-meas-sheet-check-state>아직</em></button>
          <div data-meas-sheet-slot></div></div></div>
      <div id="cards" hidden>${GROUPS.flatMap(([, orders]) => orders).map(cardHtml).join('')}</div></div></main>`;
}

export const $ = (selector: string): HTMLElement => {
  const found = document.querySelector<HTMLElement>(selector);
  if (!found) throw new Error(`화면에 없다: ${selector}`);
  return found;
};

export const click = (selector: string, init: MouseEventInit = {}): boolean =>
  $(selector).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, ...init }));

export const press = (selector: string, key: string): boolean =>
  $(selector).dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));

/** 브라우저가 뒤로 · 앞으로 가서 그 기록에 닿은 것처럼 한다. */
export function arrive(state: unknown): void {
  History.prototype.replaceState.call(window.history, state, '');
  window.dispatchEvent(new PopStateEvent('popstate', { state }));
}

function record(log: string[]): void {
  const say = (what: string, ...values: unknown[]): void => {
    log.push(`${what} ${JSON.stringify(values)}`);
  };
  for (const name of ['pushState', 'replaceState'] as const) {
    vi.spyOn(window.history, name).mockImplementation((state: unknown, _title: string, url?: string | URL | null) => {
      say(name, state, url);
      History.prototype.replaceState.call(window.history, state, '', url ?? undefined);
    });
  }
  vi.spyOn(window.history, 'back').mockImplementation(() => say('back'));
  vi.spyOn(window, 'scrollTo').mockImplementation(((...at: unknown[]) => say('scrollTo', ...at)) as typeof window.scrollTo);
  vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(function (this: Element, how) {
    say('scrollIntoView', this.outerHTML.slice(0, 80), how);
  });
  globals.FOMS_ERP_SHELL = {
    syncRenderedUrl: () => say('주소 알림', window.location.search),
    invalidatePrimaryNavFragmentCache: () => say('받아 둔 화면 버림'),
  };
  globals.fomsFlashToast = (text: string) => say('알림', text);
}

async function begin(kind: Kind, leaving: AbortSignal): Promise<void> {
  if (kind === '새') {
    vi.resetModules();
    const { startGlance } = await import('../../../frontend/measure/glance/start');
    startGlance(leaving);
    return;
  }
  for (const name of OLD_NAMES) delete globals[name];
  for (const target of [document, window]) {
    const add = target.addEventListener.bind(target);
    vi.spyOn(target, 'addEventListener').mockImplementation(((type: string, run: EventListener, capture?: boolean) =>
      add(type, run, { capture: capture === true, signal: leaving })) as typeof target.addEventListener);
  }
  OLD_SCRIPTS.forEach((script) => (0, eval)(script));
  vi.mocked(document.addEventListener).mockRestore();
  vi.mocked(window.addEventListener).mockRestore();
}

export interface Visit {
  mine?: boolean;
  url?: string;
  state?: unknown;
  /** 스크립트가 돌기 전에 할 일. */
  before?: Step;
  /** 서버의 답. */
  answer?: () => Promise<Response>;
  steps?: Step[];
}

const SERVER = 'http://localhost:3000/';

/** 한 걸음마다 화면 · 주소 · 기록 · 초점을 적는다. */
export async function visit(kind: Kind, { mine, url = '/erp/measurement', state = null, before, answer, steps = [] }: Visit): Promise<string[]> {
  vi.restoreAllMocks();
  vi.spyOn(console, 'warn').mockImplementation(() => undefined);
  // 전화 링크를 누르면 주소가 tel: 로 바뀌어, 다음 시험의 상대 주소를 풀지 못한다. 서버의 주소로 되돌려 놓고 시작한다.
  window.location.href = SERVER;
  History.prototype.replaceState.call(window.history, state, '', url);
  expect(window.location.href).toBe(new URL(url, SERVER).href);
  document.documentElement.className = '';
  document.body.replaceWith(document.createElement('body'));
  document.body.innerHTML = pageHtml(mine);
  delete globals.__fomsQuestApproveRestore;
  const log: string[] = [];
  record(log);
  vi.stubGlobal('fetch', vi.fn((...sent: unknown[]) => {
    log.push(`fetch ${JSON.stringify(sent)}`);
    return answer?.() ?? Promise.reject(new Error('끊김'));
  }));
  const leaving = new AbortController();
  document.addEventListener('foms:meas-glance:visit', (event) => {
    log.push(`체크 신호 ${JSON.stringify((event as CustomEvent).detail)}`);
  }, { signal: leaving.signal });
  const look = (): void => {
    log.push([document.documentElement.className, document.body.innerHTML, window.location.search, JSON.stringify(window.history.state),
      document.activeElement?.outerHTML.slice(0, 90), JSON.stringify(globals.__fomsQuestApproveRestore ?? null)].join('\n'));
  };
  await before?.();
  await begin(kind, leaving.signal);
  look();
  for (const step of steps) {
    const waiting = step();
    if (waiting) await waiting;
    look();
  }
  leaving.abort();
  return log;
}
