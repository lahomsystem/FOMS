/** 주문 상세의 첨부 · 도면 고르기 · 칸 너비를 옛 스크립트와 같은 화면에서 돌려 견주는 도우미. */
import { expect, vi } from 'vitest';
import oldAttachments from '../../../static/js/orders/dashboard/erp-dashboard-attachments.js?raw';
import oldCore from '../../../static/js/orders/dashboard/erp-dashboard-core.js?raw';
import oldDrawing from '../../../static/js/orders/dashboard/erp-dashboard-drawing.js?raw';
import oldGateway from '../../../static/js/orders/dashboard/erp-dashboard-gateway.js?raw';

type Call = (...args: unknown[]) => unknown;
export interface Page {
  /** 창에 걸린 이름이나 모듈이 내보낸 이름으로 부른다. */
  call(name: string, ...args: unknown[]): unknown;
  /** 창에 걸린 값이나 모듈이 내보낸 값. */
  value(name: string): unknown;
  /** 다른 화면으로 갔다가 온 것처럼 화면 요소를 새것으로 바꾼다. body 에 붙은 알림은 남는다. */
  swap(html: string): void;
}
export type Step = (page: Page, shot: () => void) => unknown;

const startKeys = new Set(Object.getOwnPropertyNames(window));
export const seen: unknown[] = [];
let answers: Record<string, unknown> = {};

/** 새 코드에서 옛 이름을 줄여 부르는 것. */
const NEW_NAMES: Record<string, string> = {
  __drawingCurrentFilesByOrder: 'drawingCurrentFilesByOrder',
};

export function clean(): void {
  for (const key of Object.getOwnPropertyNames(window)) {
    if (!startKeys.has(key)) Reflect.deleteProperty(window, key);
  }
  document.body.innerHTML = '';
  document.body.removeAttribute('style');
  localStorage.clear();
  seen.length = 0;
}

/** 두 쪽이 똑같이 쓰는 바깥 것. 무엇으로 불렀는지 적어 둔다. */
function hangOutside(): void {
  class Modal {
    constructor(private readonly element: Element) {}
    static getOrCreateInstance(element: Element) { return new Modal(element); }
    show() { seen.push(['창', this.element.id]); }
  }
  Object.assign(window, {
    bootstrap: { Modal },
    GlobalImageViewer: { open: (files: unknown, index: number) => seen.push(['크게 보기', structuredClone(files), index]) },
    erpReplaceThumbnailsWithPresigned: (box: Element) => seen.push(['그림 주소 바꾸기', box.id]),
    alert: (text: string) => seen.push(['알림', text]),
    fetch: async (url: string) => {
      seen.push(['요청', url]);
      return new Response(JSON.stringify(answers[url] ?? { success: false, message: '없음' }));
    },
  });
  vi.spyOn(console, 'error').mockImplementation((text: unknown) => { seen.push(['기록', text]); });
}

const draw = (html: string): void => { document.body.innerHTML = `<main id="screen">${html}</main>`; };

function pageOf(find: (name: string) => unknown, afterSwap: () => void): Page {
  return {
    value: find,
    call(name, ...args) {
      const found = find(name);
      if (typeof found !== 'function') throw new Error(`${name} 이 없다`);
      return (found as Call)(...args);
    },
    swap(html) {
      const screen = document.getElementById('screen');
      if (screen) screen.innerHTML = html;
      afterSwap();
      (Reflect.get(window, 'fomsSyncErpDashboardUserGlobals') as Call)();
    },
  };
}

/** 옛 스크립트는 화면에 실릴 때처럼 전역에서 돌린다. 그래야 맨 위의 이름이 모두 창에 걸린다. */
function openOld(html: string): Page {
  draw(html);
  for (const source of [oldCore, oldGateway, oldAttachments, oldDrawing]) (0, eval)(source.replace(/\r\n/g, '\n'));
  return pageOf((name) => Reflect.get(window, name), () => undefined);
}

export async function openNew(html: string): Promise<Page> {
  vi.resetModules();
  const core = await import('../../../frontend/order_detail/panel/core');
  const gateway = await import('../../../frontend/order_detail/panel/gateway');
  const attachments = await import('../../../frontend/order_detail/panel/attachments');
  const drawing = await import('../../../frontend/order_detail/panel/drawing');
  const list = await import('../../../frontend/order_detail/panel/attachment-list');
  const targets = await import('../../../frontend/order_detail/panel/drawing-targets');
  expect(Object.getOwnPropertyNames(window).filter((key) => key.startsWith('__attachments')), '불러오기만 하면 아무 일도 하지 않는다').toEqual([]);
  draw(html);
  const start = (): void => {
    core.startDashboardCore();
    gateway.startDashboardGateway();
    attachments.startDashboardAttachments();
    drawing.startDashboardDrawing();
  };
  start();
  const modules: object[] = [core, gateway, attachments, list, targets];
  return pageOf((name) => {
    if (name in window) return Reflect.get(window, name);
    const own = NEW_NAMES[name] ?? name;
    return modules.map((one) => Reflect.get(one, own)).find((one) => one !== undefined);
  }, start);
}

function look() {
  const cells = [...document.querySelectorAll<HTMLInputElement>('input, select, button')];
  return {
    html: document.body.innerHTML,
    cursor: document.body.style.cursor,
    cells: cells.map((cell) => [cell.id, cell.value, cell.disabled]),
    kept: Object.fromEntries(Object.entries(localStorage)),
    seen: structuredClone(seen),
  };
}

async function record(page: Page, step: Step) {
  const shots: unknown[] = [];
  let result: unknown;
  try {
    result = await step(page, () => shots.push(look()));
  } catch (error) {
    result = `터짐: ${String(error)}`;
  }
  return { result: structuredClone(result), shots, ...look() };
}

/** 같은 화면에서 옛것과 새것을 차례로 돌려 견주고 새것의 결과를 준다. */
export async function same(html: string, step: Step, server: Record<string, unknown> = {}) {
  answers = server;
  clean();
  hangOutside();
  const before = await record(openOld(html), step);
  clean();
  hangOutside();
  const after = await record(await openNew(html), step);
  expect(after).toEqual(before);
  expect(String(after.result)).not.toContain('터짐');
  return after;
}

/** 새것만 연다. 옛것과 일부러 다르게 둔 것을 볼 때 쓴다. */
export async function onlyNew(html: string, server: Record<string, unknown>): Promise<Page> {
  answers = server;
  clean();
  hangOutside();
  return openNew(html);
}

/** 화면에 적힌 onclick 을 그대로 돌린다. 시험용 화면은 onclick 글을 읽지 않는다. */
export function press(selector: string, at = 0): void {
  const code = document.querySelectorAll(selector)[at]?.getAttribute('onclick');
  if (!code) throw new Error(`${selector} 에 onclick 이 없다`);
  new Function(code)();
}
