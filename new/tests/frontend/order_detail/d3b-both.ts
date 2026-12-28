/** 주문 상세 그리기 · 수정 요청 · 담당 정하기를 옛 스크립트와 같은 화면에서 돌려 견주는 도우미. */
import { expect, vi } from 'vitest';
import oldItems from '../../../static/js/foms/order-items-md.js?raw';
import oldAttachments from '../../../static/js/orders/dashboard/erp-dashboard-attachments.js?raw';
import oldCore from '../../../static/js/orders/dashboard/erp-dashboard-core.js?raw';
import oldDetail from '../../../static/js/orders/dashboard/erp-dashboard-detail-dom.js?raw';
import oldDrawing from '../../../static/js/orders/dashboard/erp-dashboard-drawing.js?raw';
import oldGateway from '../../../static/js/orders/dashboard/erp-dashboard-gateway.js?raw';
import oldFragment from '../../../static/js/orders/order-detail-fragment.js?raw';
import { nextTurn } from '../support/turn';

type Call = (...args: unknown[]) => unknown;
export interface Page {
  /** 창에 걸린 이름으로 부른다. */
  call(name: string, ...args: unknown[]): unknown;
  /** 다른 화면으로 갔다가 온 것처럼 화면 요소를 새것으로 바꾼다. */
  swap(html: string): void;
}
export type Step = (page: Page, shot: () => void) => unknown;
/** 주소마다 돌려줄 것. 함수를 적으면 부를 때마다 몇 번째인지 알려 주고 묻는다. */
export type Server = Record<string, unknown>;

const startKeys = new Set(Object.getOwnPropertyNames(window));
const seen: unknown[] = [];
let answers: Server = {};

/** JSON 이 아니거나 실패한 답. */
export class Reply {
  constructor(readonly body: string, readonly status = 200, readonly type = 'application/json') {}
}

function clean(): void {
  for (const key of Object.getOwnPropertyNames(window)) {
    if (!startKeys.has(key)) Reflect.deleteProperty(window, key);
  }
  document.body.innerHTML = '';
  localStorage.clear();
  seen.length = 0;
}

async function bodyOf(body: unknown): Promise<unknown> {
  if (body instanceof FormData) return [...body.entries()].map(([key, value]) => [key, value instanceof File ? value.name : value]);
  if (body instanceof File) return ['파일', body.name, await body.text()];
  return body;
}

async function answer(url: string, init: RequestInit = {}): Promise<Response> {
  seen.push(['요청', url, init.method, init.headers, await bodyOf(init.body)]);
  const times = seen.filter((one) => Array.isArray(one) && one[0] === '요청' && one[1] === url).length;
  const found = answers[url];
  const given: unknown = await (typeof found === 'function' ? (found as Call)(times) : found);
  if (given instanceof Error) throw given;
  const { body, status, type } = given instanceof Reply ? given : new Reply(JSON.stringify(given ?? { success: false, message: '없음' }));
  return new Response(body, { status, headers: { 'content-type': type } });
}

/** 두 쪽이 똑같이 쓰는 바깥 것. 무엇으로 불렀는지 적어 둔다. */
function hangOutside(): void {
  class Modal {
    constructor(private readonly element: Element) {}
    static getOrCreateInstance(element: Element) { return new Modal(element); }
    static getInstance(element: Element) { return new Modal(element); }
    show() { seen.push(['창 열기', this.element.id]); }
    hide() { seen.push(['창 닫기', this.element.id]); }
  }
  Object.assign(window, {
    // 문서에 거는 클릭 듣기는 이 시험이 보지 않는다. 옛것과 새것을 번갈아 여는 동안 쌓이지 않게 한다.
    __FOMS_MAIN_ATTACH_STRIP_BOUND: true,
    __drawingGatewayImageGroups: {},
    bootstrap: { Modal },
    fetch: answer,
    alert: (text: string) => seen.push(['알림', text]),
    confirm: (text: string) => { seen.push(['물음', text]); return true; },
  });
  vi.spyOn(window.location, 'reload').mockImplementation(() => { seen.push(['새로고침']); });
  vi.spyOn(performance, 'mark').mockImplementation((name) => { seen.push(['시간 표시', name]); return {} as PerformanceMark; });
  vi.spyOn(performance, 'measure').mockImplementation((name) => { seen.push(['시간 재기', name]); return {} as PerformanceMeasure; });
  for (const level of ['error', 'warn'] as const) {
    vi.spyOn(console, level).mockImplementation((...said: unknown[]) => { seen.push([level, ...said.map(String)]); });
  }
}

const draw = (html: string): void => { document.body.innerHTML = `<main id="screen">${html}</main>`; };
const run = (source: string): void => { (0, eval)(source.replace(/\r\n/g, '\n')); };

function pageOf(afterSwap: () => void): Page {
  return {
    call(name, ...args) {
      const found: unknown = Reflect.get(window, name);
      if (typeof found !== 'function') throw new Error(`${name} 이 없다`);
      return (found as Call)(...args);
    },
    swap(html) {
      const screen = document.getElementById('screen');
      if (screen) screen.innerHTML = html;
      afterSwap();
    },
  };
}

/** 상세를 그리는 파일의 뒤쪽은 대시보드를 시작하는 코드라 여기서는 돌리지 않는다. */
const oldDetailOnly = oldDetail.slice(0, oldDetail.indexOf('function initErpDashboardBoundaryResize'));

function openOld(html: string): Page {
  draw(html);
  for (const source of [oldItems, oldCore, oldGateway, oldAttachments, oldDrawing, oldFragment, oldDetailOnly]) run(source);
  return pageOf(() => undefined);
}

export async function openNew(html: string): Promise<Page> {
  vi.resetModules();
  const core = await import('../../../frontend/order_detail/panel/core');
  const gateway = await import('../../../frontend/order_detail/panel/gateway');
  const attachments = await import('../../../frontend/order_detail/panel/attachments');
  const drawing = await import('../../../frontend/order_detail/panel/drawing');
  const detail = await import('../../../frontend/order_detail/panel/detail');
  expect(Reflect.get(window, 'openRevisionRequestModal'), '불러오기만 하면 아무 일도 하지 않는다').toBeUndefined();
  draw(html);
  run(oldItems);
  const start = (): void => {
    core.startDashboardCore();
    gateway.startDashboardGateway();
    attachments.startDashboardAttachments();
    drawing.startDashboardDrawing();
  };
  start();
  // 이 두 이름은 대시보드를 시작하는 쪽이 내놓는다.
  Object.assign(window, { loadOrderDetail: detail.loadOrderDetail, safeJsonFetch: detail.safeJsonFetch });
  run(oldFragment);
  return pageOf(start);
}

/** 줄 바꿈과 들여쓰기는 보지 않는다. 글자 사이의 빈칸은 하나로 줄여 본다. */
const tidy = (html: string): string => html.replace(/\s+/g, ' ').replace(/ ?(<\/?(?:div|h5|p|main|label|textarea)\b[^>]*>) ?/g, '$1');

function look() {
  const cells = [...document.querySelectorAll<HTMLInputElement>('input, select, textarea')];
  const files: unknown = Reflect.get(window, '__attachmentsCache');
  return {
    html: tidy(document.body.innerHTML),
    cells: cells.map((cell) => [cell.id, cell.value, cell.checked]),
    files: structuredClone(files),
    filesKept: Object.keys((Reflect.get(window, '__attachmentsCacheAt') ?? {}) as object),
    groups: structuredClone([Reflect.get(window, '__orderDetailImageGroups'), Reflect.get(window, '__drawingGatewayImageGroups')]),
    direct: Reflect.get(window, 'USE_DIRECT_UPLOAD') as unknown,
    seen: structuredClone(seen),
  };
}
export type Look = ReturnType<typeof look>;

async function record(page: Page, step: Step) {
  const shots: Look[] = [];
  let broke = '';
  try {
    await step(page, () => { shots.push(look()); });
  } catch (error) {
    broke = `터짐: ${String(error)}`;
  }
  return { broke, shots, ...look() };
}

export interface Options {
  server?: Server;
  /** 화면을 열기 전에 창에 걸어 둘 것. */
  before?: Record<string, unknown>;
}

/** 같은 화면에서 옛것과 새것을 차례로 돌려 견주고 새것의 결과를 준다. */
export async function same(html: string, step: Step, { server = {}, before = {} }: Options = {}) {
  answers = server;
  const ready = (): void => {
    clean();
    hangOutside();
    Object.assign(window, before);
  };
  ready();
  const old = await record(openOld(html), step);
  ready();
  const made = await record(await openNew(html), step);
  expect(made).toEqual(old);
  expect(made.broke).toBe('');
  return made;
}

/** 보낸 요청의 주소만 차례로. */
export const asked = ({ seen: all }: { seen: unknown[] }): unknown[] =>
  all.filter((one): one is unknown[] => Array.isArray(one) && one[0] === '요청').map((one) => one[1]);

const REVISION = `<div id="erpDrawingRevisionModal"><div id="drawing-revision-target-cards"></div>
  <select id="drawing-revision-target-key"><option value="">선택</option></select><div id="drawing-revision-target-help"></div>
  <textarea id="drawing-revision-note">먼저 적은 글</textarea><input type="file" id="drawing-revision-files" multiple></div>`;
const PEOPLE = '<div id="erpDraftsmanAssignModal"><div id="erp-draftsman-list"><i>받는 중</i></div></div>';
/** 수정 요청 창과 담당 창이 있는 화면. */
export const drawingScreen = (config = '<div id="erp-dashboard-config" data-use-direct-upload="true"></div>'): string =>
  `<div class="erp-dashboard" data-can-edit-erp="true" data-user-team="SALES" data-user-name="홍길동" data-user-role="STAFF"></div>${config}
   <div id="order-detail-content-7"></div><div id="order-detail-content-8"></div>${REVISION}${PEOPLE}`;

/** 이어진 요청 여럿이 끝날 만큼 기다린다. */
export const settle = async (): Promise<void> => { for (let i = 0; i < 8; i += 1) await nextTurn(); };

/** 요청 몸을 풀어 본다. */
export const bodies = ({ seen }: { seen: unknown[] }, url: string): unknown[] =>
  seen.filter((one): one is unknown[] => Array.isArray(one) && one[1] === url).map((one) => JSON.parse(String(one[4])) as unknown);

/** 도면이 이만큼 있는 주문의 상세. */
export const detailWith = (files: unknown[]) => ({ success: true, structured_data: { drawing_current_files: files }, attachments: [] });
