/** 작업실 목록을 진짜 템플릿으로 띄우고, 옛 스크립트와 새 엔트리를 똑같이 눌러 일어난 일을 차례로 적는다. */
import { readFileSync } from 'node:fs';
import { expect, onTestFinished, vi } from 'vitest';
import oldBody from '../../../templates/drawing/partials/workbench_dashboard_body.html?raw';
import oldCard from '../../../templates/drawing/partials/workbench_mobile_queue_card.html?raw';
import newBody from '../../../templates/drawing_workbench/workbench_dashboard_body.html?raw';
import newCard from '../../../templates/drawing_workbench/workbench_mobile_queue_card.html?raw';
import { need, plainHtml } from '../support/screen';
import { startServer, type Server } from '../support/server';
import { nextTurn } from '../support/turn';

const OLD = readFileSync('static/js/drawing/workbench-dashboard.js', 'utf8');
const NAMES = ['toggleSelectAll', 'updateBatchBar', 'clearAllSelections', 'openBatchAssignModal', 'openSingleAssignModal', 'build_sort_url',
  'build_page_url', '__DW_WORKBENCH_PIPELINE_BOUND', '__DW_WORKBENCH_ROW_NAV_BOUND', '__DW_WORKBENCH_TABLE_BOUND', 'fomsHub', 'bootstrap',
  'FomsFixSend', '__FOMS_DRAWING_GALLERY_BOUND'];
export const HOME = '/erp/drawing-workbench';
export const USERS = { success: true, users: [{ id: 11, name: '김철수', team: 'DRAWING' }, { id: 12, name: '<b>이영희</b>', team: 'DRAWING' }] };

/** 옛 화면은 태그에 적은 onclick 으로, 새 화면은 data-* 로 찾는다. */
export const OPEN_BATCH = '[onclick="openBatchAssignModal()"], [data-dw-assign-picked]';
export const PICK_NONE = '[onclick="clearAllSelections()"], [data-dw-pick-none]';

export function runOld(): Promise<void> {
  (new Function(OLD) as () => void)();
  return Promise.resolve();
}

/** 셸이 스크립트를 새로 실은 것과 같게, 모듈을 처음부터 다시 돌린다. */
export async function runNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/drawing_workbench/list/dashboard-main');
}

export type Run = typeof runOld;

/** 주문 번호를 채우고 나머지 Jinja 는 걷어 낸다. */
export function fill(piece: string, id: number): string {
  const url = `${HOME}/${id}`;
  return plainHtml(piece.replace(/\{\{ r\.id \}\}/g, String(id)).replace(/\{\{ url_for\('erp_drawing_workbench\.[^}]*order_id=r\.id\) \}\}/g, url));
}

const ROW = /<tr class="erp-workbench-row[\s\S]*?<\/tr>/;

const PIECE = /\{% include 'drawing_workbench\/(workbench_dashboard_\w+)\.html' %\}/g;
const BODIES = [oldBody, newBody.replace(PIECE, (_, name) => readFileSync(`templates/drawing_workbench/${name}.html`, 'utf8'))] as const;

/** 템플릿이 `data-foms-run-once` 를 달아 부르는 스크립트. 셸은 이런 것을 탭마다 한 번만 돌린다. */
const ONCE_TAG = /<script src="[^>]*workbench-dashboard\.js'\) \}\}" defer data-foms-run-once>/;
const RUN_ONCE: ReadonlySet<Run> = new Set([runOld, runNew].filter((_, fresh) => ONCE_TAG.test(BODIES[fresh]!)));

/** 서버가 그린 목록. */
export function listHtml(ids: readonly number[], fresh = false): string {
  const body = BODIES[fresh ? 1 : 0];
  const card = fresh ? newCard : oldCard;
  const rowPiece = ROW.exec(body)![0];
  const html = body.replace(ROW, '@줄@').replace(/<link[^>]*>|<script[\s\S]*?<\/script>/g, '');
  const cards = ids.map((id) => fill(card, id)).join('');
  return plainHtml(html).replace('@줄@', ids.map((id) => fill(rowPiece, id)).join('')) + cards;
}

type Handler = (this: Element, event: Event) => void;

/** 시험 환경은 태그에 적은 onclick 을 돌리지 않으므로 대신 이어 준다. */
function wireInline(root: ParentNode): void {
  for (const name of ['onclick', 'onchange'] as const) {
    root.querySelectorAll<HTMLElement>(`[${name}]`).forEach((element) => {
      const source = element.getAttribute(name)!;
      const run = new Function('event', source) as Handler;
      element[name] = (event: Event) => { run.call(element, event); };
    });
  }
}

type Listen = (...args: unknown[]) => void;
let leaving: (() => void)[] = [];

/** 이제부터 문서와 창에 거는 듣기를 적어 두었다가 탭을 닫을 때 뗀다. */
function rememberListeners(target: Document | Window): void {
  const add = target.addEventListener.bind(target) as Listen;
  const remove = target.removeEventListener.bind(target) as Listen;
  const spy = vi.spyOn(target as Document, 'addEventListener').mockImplementation((...args: unknown[]) => {
    leaving.push(() => { remove(...args); });
    add(...args);
  });
  leaving.push(() => { spy.mockRestore(); });
}

function closeTab(): void {
  leaving.reverse().forEach((leave) => { leave(); });
  leaving = [];
  document.body.innerHTML = '';
  NAMES.forEach((name) => { delete (window as unknown as Record<string, unknown>)[name]; });
}

/** 부트스트랩 창 흉내. 진짜처럼 한 번도 안 띄운 창이나 없는 창을 찾으면 null 을 준다. */
function fakeBootstrap(log: string[]): unknown {
  const made = new Map<Element | null, { show(): void; hide(): void }>();
  const getInstance = (element: Element | null): unknown => made.get(element) ?? null;
  const getOrCreateInstance = (element: Element): unknown => {
    if (!made.has(element)) made.set(element, { show: () => { log.push(`창 열림 ${element.id}`); }, hide: () => { log.push(`창 닫힘 ${element.id}`); } });
    return made.get(element);
  };
  return { Modal: { getInstance, getOrCreateInstance } };
}

/** 요청을 적고, 화면이 거둔 요청은 진짜 브라우저처럼 AbortError 로 끝낸다. */
function watchFetch(log: string[]): void {
  const answer = window.fetch;
  vi.stubGlobal('fetch', (url: string, init: RequestInit = {}) => {
    const headers = JSON.stringify(init.headers ?? {});
    log.push(init.body ? `${init.method} ${url} ${String(init.body)} ${headers}` : `GET ${url} ${headers}`);
    return new Promise((resolve, reject) => {
      const drop = (): void => { reject(new DOMException('거둠', 'AbortError')); };
      init.signal?.addEventListener('abort', drop);
      answer(url, init).then(resolve, reject);
    });
  });
}

function watchWindow(log: string[]): void {
  vi.spyOn(window.location, 'href', 'set').mockImplementation((url) => { log.push(`옮김 ${url}`); });
  vi.spyOn(window.location, 'reload').mockImplementation(() => { log.push('새로 읽음'); });
  vi.spyOn(HTMLFormElement.prototype, 'submit').mockImplementation(function submit(this: HTMLFormElement) { log.push(`조회 ${this.isConnected}`); });
  vi.spyOn(console, 'error').mockImplementation((...told: unknown[]) => {
    log.push(`오류 ${told.map((part) => (part instanceof Error ? part.name : String(part))).join(' ')}`);
  });
  window.alert = (text?: unknown) => { log.push(`알림 ${String(text)}`); };
  window.addEventListener('click', (event) => {
    const link = event.target instanceof Element && event.target.closest('a');
    if (!link) return;
    if (!event.defaultPrevented) log.push(`링크 ${link.getAttribute('href')}`);
    event.preventDefault();
  });
}

export interface Options {
  ids?: readonly number[];
  search?: string;
  confirm?: boolean;
  bootstrap?: boolean;
  /** 스크립트를 싣기 바로 전에 화면을 고친다. */
  before?: (main: HTMLElement) => void;
  /** 옛 스크립트를 싣는 일과 새 엔트리를 싣는 일. 주지 않으면 목록 화면의 것만 싣는다. */
  runs?: readonly [Run, Run];
  /** 서버가 그린 화면. */
  page?: (ids: readonly number[], fresh: boolean) => string;
}

export class Tab {
  readonly log: string[] = [];
  readonly server: Server;
  readonly main = document.createElement('div');

  /** `fresh` 면 새 템플릿으로 그린다. 스위치를 바꾼 탭은 중간에 바꾼다. */
  constructor(readonly run: Run, private readonly options: Options, public fresh = run === runNew) {
    closeTab();
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    window.history.replaceState(null, '', HOME + (options.search ?? ''));
    this.server = startServer();
    this.server.on('GET /erp/api/users', () => () => new Response(JSON.stringify(USERS)));
    watchFetch(this.log);
    rememberListeners(document);
    rememberListeners(window);
    watchWindow(this.log);
    window.confirm = (text) => { this.log.push(`물음 ${text}`); return options.confirm ?? true; };
    if (options.bootstrap ?? true) (window as unknown as Record<string, unknown>).bootstrap = fakeBootstrap(this.log);
    this.main.id = 'main-content';
    document.body.append(this.main);
  }

  fillMain(html: string): void {
    this.main.innerHTML = html;
    wireInline(this.main);
  }

  showList(ids: readonly number[] = this.options.ids ?? [1, 2, 3]): void {
    this.fillMain((this.options.page ?? listHtml)(ids, this.fresh));
    this.options.before?.(this.main);
  }

  /** 셸이 화면을 갈아 끼웠다고 알린다. 이때 새로 온 화면의 스크립트는 아직 돌지 않았다. */
  announce(): void { document.dispatchEvent(new Event('foms:erp-shell-fragment-swapped')); }

  /** 다른 화면에서 목록으로 온다. */
  async enterList(ids?: readonly number[]): Promise<void> {
    this.showList(ids);
    this.announce();
    if (!RUN_ONCE.has(this.run)) await this.run();
  }

  /** 목록에서 다른 화면으로 간다. */
  leaveList(): void {
    this.fillMain('<p>다른 화면</p>');
    this.announce();
  }

  click(selector: string): void { need(this.main, selector).click(); }

  /** 누르고 답이 모두 올 때까지 기다린다. */
  async press(selector: string): Promise<void> {
    this.click(selector);
    await answered();
  }

  check(selector: string, checked = true): void {
    const input = need<HTMLInputElement>(this.main, selector);
    input.checked = checked;
    input.dispatchEvent(new Event('change', { bubbles: true }));
  }

  key(selector: string, key: string): void {
    const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true });
    need(this.main, selector).dispatchEvent(event);
    this.log.push(`글쇠 ${event.defaultPrevented ? '막음' : '둠'}`);
  }

  /** 지금까지 적은 것을 꺼내고 비운다. */
  take(): string[] { return this.log.splice(0); }
}

export async function answered(): Promise<void> {
  for (let turn = 0; turn < 8; turn += 1) await nextTurn();
}

/** 일부러 바꾼 자리. 태그에 적던 모양은 CSS 로, onclick 은 data-* 로 옮겼다. */
const MOVED = / (?:onclick|onchange|data-dw-(?:stay|pick|pick-all|pick-none|assign-picked|assign-order))="[^"]*"| style="(?:position: sticky; top: 70px; z-index: 100;|width: 40px;|cursor: ?pointer;|font-size: ?1\.6rem;)"|<!--[\s\S]*?-->/g;

/** 문서에 붙은 막대와 창까지 넣은 화면의 글과 켜 둔 칸. */
function look(): unknown {
  const checked = Array.from(document.querySelectorAll('input'), (input) => input.checked);
  return { html: document.body.innerHTML.replace(MOVED, '').replace(/\s+/g, ' '), checked };
}

/** 같은 일을 옛 스크립트와 새 엔트리에 시키고, 일어난 일과 남은 화면이 같은지 본다. 화면은 새 엔트리의 것이 남는다. */
export async function same(scenario: (tab: Tab) => unknown, options: Options = {}): Promise<{ tab: Tab; log: string[] }> {
  onTestFinished(() => {
    vi.restoreAllMocks();
    closeTab();
    vi.useRealTimers();
  });
  const results: unknown[] = [];
  let last: { tab: Tab; log: string[] } | null = null;
  for (const [turn, run] of (options.runs ?? [runOld, runNew]).entries()) {
    vi.restoreAllMocks();
    const tab = new Tab(run, options, turn === 1);
    tab.showList();
    await run();
    await scenario(tab);
    await answered();
    last = { tab, log: [...tab.log] };
    results.push({ log: last.log, look: look() });
  }
  expect(results[1]).toEqual(results[0]);
  return last!;
}
