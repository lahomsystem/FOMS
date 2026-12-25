/** 대시보드의 단추 걸기와 승인을 옛 스크립트와 같은 화면에서 돌려 견주는 도우미. */
import { expect, vi } from 'vitest';
import oldItems from '../../../static/js/foms/order-items-md.js?raw';
import oldAttachments from '../../../static/js/orders/dashboard/erp-dashboard-attachments.js?raw';
import oldCore from '../../../static/js/orders/dashboard/erp-dashboard-core.js?raw';
import oldDetail from '../../../static/js/orders/dashboard/erp-dashboard-detail-dom.js?raw';
import oldDrawing from '../../../static/js/orders/dashboard/erp-dashboard-drawing.js?raw';
import oldGateway from '../../../static/js/orders/dashboard/erp-dashboard-gateway.js?raw';
import oldQuest from '../../../static/js/orders/dashboard/erp-dashboard-quest.js?raw';
import oldEntry from '../../../static/js/orders/erp-dashboard-entry.js?raw';
import { nextTurn } from '../support/turn';

type Step = () => unknown;
/** 주소마다 돌려줄 것. 함수면 부를 때마다 묻는다. */
type Server = Record<string, unknown>;
export interface Options {
  server?: Server;
  /** 화면을 열기 전에 창에 걸어 둘 것. */
  before?: () => Record<string, unknown>;
  /** 화면을 열 때의 주소. */
  at?: string;
  /** 물음에 할 답. */
  yes?: boolean;
  /** 화면이 아직 다 열리지 않았을 때 스크립트가 먼저 돈다. */
  early?: boolean;
}

const startKeys = new Set(Object.getOwnPropertyNames(window));
/** 일어난 일을 차례대로 적는다. */
export const trace: unknown[] = [];
const heard: [EventTarget, string, EventListenerOrEventListenerObject | null][] = [];

/** 문서와 창에 건 듣기는 화면을 비워도 남으므로 적어 두었다가 뗀다. */
function watchListeners(): void {
  for (const target of [document, document.body, window]) {
    const add = target.addEventListener.bind(target) as EventTarget['addEventListener'];
    vi.spyOn(target as EventTarget, 'addEventListener').mockImplementation((type, listener, options) => {
      heard.push([target, type, listener]);
      add(type, listener, options);
    });
  }
}

/** 숫자 0을 넣으면 브라우저는 0을 보이는데 happy-dom 은 지운다. 브라우저처럼 글로 바꿔 넣는다. */
function showZero(): void {
  const write = Object.getOwnPropertyDescriptor(Element.prototype, 'textContent')?.set;
  vi.spyOn(Element.prototype, 'textContent', 'set').mockImplementation(function (this: Element, text: unknown) {
    write?.call(this, text === 0 ? '0' : text);
  });
}

function clean(): void {
  heard.splice(0).forEach(([target, type, listener]) => target.removeEventListener(type, listener));
  vi.restoreAllMocks();
  for (const key of Object.getOwnPropertyNames(window)) if (!startKeys.has(key)) Reflect.deleteProperty(window, key);
  document.body.innerHTML = '';
  localStorage.clear();
  trace.length = 0;
}

class Collapse {
  constructor(private readonly element: Element, options: unknown) { trace.push(['접는 칸', element.id, options]); }
  show() { trace.push(['펼침', this.element.id]); }
}

function hangOutside({ server = {}, before, at = '/erp/dashboard', yes = true, early = false }: Options): void {
  window.history.replaceState(null, '', at);
  watchListeners();
  showZero();
  Object.assign(window, {
    bootstrap: { Collapse, Modal: { getOrCreateInstance: (element: Element) => ({ show: () => trace.push(['창 열기', element.id]) }) } },
    fetch: async (url: string, init: RequestInit = {}) => {
      trace.push(['요청', url, init.method, init.headers, init.body]);
      const found = server[url];
      const given: unknown = await (typeof found === 'function' ? (found as () => unknown)() : found);
      if (given instanceof Error) throw given;
      return given instanceof Response ? given.clone() : Response.json(given ?? { success: false });
    },
    alert: (text: string) => { trace.push(['알림', text]); },
    confirm: (text: string) => { trace.push(['물음', text]); return yes; },
    scrollTo: (options: unknown) => { trace.push(['화면 옮김', options]); },
    ...before?.(),
  });
  vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(function (this: Element, options) { trace.push(['줄로 옮김', this.className, options]); });
  vi.spyOn(window.location, 'href', 'set').mockImplementation((to) => { trace.push(['이동', to]); });
  vi.spyOn(window.location, 'reload').mockImplementation(() => { trace.push(['새로고침']); });
  vi.spyOn(console, 'error').mockImplementation((first: unknown) => { trace.push(['잘못', first]); });
  if (early) vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading');
}

const run = (source: string): void => { (0, eval)(source.replace(/\r\n/g, '\n')); };
const draw = (html: string): void => { document.body.innerHTML = `<main id="main-content">${html}</main>`; };

/** 화면을 갈아 끼우고 다 끼웠다는 신호를 보낸다. */
export function swap(html: string): void {
  const main = document.getElementById('main-content');
  if (main) main.innerHTML = html;
  document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped'));
}

function look() {
  const cells = [...document.querySelectorAll<HTMLInputElement>('input, select, button')];
  return {
    html: document.body.innerHTML.replace(/\s+/g, ' ').replace(/> </g, '><'),
    cells: cells.map((cell) => [cell.id || cell.className || cell.name, cell.value, cell.checked, cell.disabled]),
    trace: [...trace],
  };
}

/** 이어진 요청 여럿이 끝날 만큼 기다린다. */
export const settle = async (): Promise<void> => { for (let i = 0; i < 8; i += 1) await nextTurn(); };

async function record(step: Step) {
  await settle();
  await step();
  await settle();
  return look();
}

async function both(html: string, step: Step, options: Options, openOld: () => void, openNew: () => Promise<() => void>) {
  clean();
  hangOutside(options);
  draw(html);
  openOld();
  const old = await record(step);
  clean();
  const start = await openNew();
  hangOutside(options);
  draw(html);
  start();
  const made = await record(step);
  expect(made).toEqual(old);
  clean();
  return made;
}

/** 대시보드를 옛것과 새것으로 차례로 열어 견주고 새것의 결과를 준다. */
export const same = (html: string, step: Step, options: Options = {}) => both(
  html, step, options,
  // 파일 여럿이 맨 위의 `const` 를 함께 쓰므로 이어 붙여 돌린다.
  () => run([oldItems, oldCore, oldGateway, oldAttachments, oldQuest, oldDrawing, oldDetail].join('\n;\n')),
  async () => {
    vi.resetModules();
    const core = await import('../../../frontend/order_detail/panel/core');
    const gateway = await import('../../../frontend/order_detail/panel/gateway');
    const attachments = await import('../../../frontend/order_detail/panel/attachments');
    const drawing = await import('../../../frontend/order_detail/panel/drawing');
    const { startDashboardDetail } = await import('../../../frontend/order_detail/panel/start');
    expect(Reflect.get(window, 'loadOrderDetail'), '불러오기만 하면 아무 일도 하지 않는다').toBeUndefined();
    return () => {
      run(oldItems);
      core.startDashboardCore();
      gateway.startDashboardGateway();
      attachments.startDashboardAttachments();
      drawing.startDashboardDrawing();
      startDashboardDetail();
      startDashboardDetail();
    };
  },
);

/** 스크립트를 싣는 파일을 견준다. */
export const sameEntry = (html: string, step: Step, options: Options = {}) => both(html, step, options, () => run(oldEntry), async () => {
  vi.resetModules();
  const { startDashboardEntry } = await import('../../../frontend/order_detail/panel/entry');
  return () => {
    startDashboardEntry();
    startDashboardEntry();
  };
});

export function one<T extends Element = HTMLElement>(selector: string): T {
  const found = document.querySelector<T>(selector);
  if (!found) throw new Error(`${selector} 가 없다`);
  return found;
}

export const click = (selector: string): void => { one(selector).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true })); };

/** 값을 바꾸고 바뀌었다고 알린다. */
export function change(selector: string, value: string): void {
  const input = one<HTMLInputElement>(selector);
  input.value = value;
  input.dispatchEvent(new Event('change', { bubbles: true }));
}

/** 적힌 것 가운데 그 이름의 것만. */
export const only = ({ trace: all }: { trace: unknown[] }, name: string): unknown[] =>
  all.filter((step): step is unknown[] => Array.isArray(step) && step[0] === name).map((step) => (step.length > 2 ? step.slice(1) : step[1]));

/** 보낸 요청의 몸을 풀어 본다. */
export const sent = (end: { trace: unknown[] }): unknown[] =>
  only(end, '요청').map((step) => (Array.isArray(step) ? [step[0], JSON.parse(String(step[3] ?? 'null'))] : step));
