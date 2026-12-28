/** 옛 주문 스크립트를 통째로 돌린 화면과 새 코드로 연 화면을 견주는 도우미. */
import { expect, vi } from 'vitest';
import confirmScript from '../../../static/js/orders/erp-channel-push-confirm.js?raw';
import oldScript from '../../../static/js/orders/erp-order-shared.js?raw';
import { nextTurn } from '../support/turn';
import { alerts, asked, clean, reset } from './old-shared';

type Answer = Record<string, unknown> | null | (() => Promise<unknown>);

/** 가짜 서버와 다른 스크립트. 답은 주소에 든 글로 고르고, 여러 개면 차례대로 준다. */
export interface World {
  answers?: Record<string, Answer | Answer[]>;
  /** 묻는 창에 하는 답. */
  say?: boolean[];
  /** 문서를 아직 읽는 중에 스크립트가 돈다. */
  loading?: boolean;
  /** 다른 스크립트가 window 에 걸어 둔 것. */
  page?: Record<string, unknown>;
}

export interface Desk {
  shot: (name: string) => void;
  /** 문서를 다 읽었다고 알린다. */
  ready: () => void;
  /** 본문만 새것으로 바꾸고 스크립트를 다시 싣는다. */
  swap: (html: string) => Promise<void>;
  /** 밀린 일을 마친다. 시계는 그만큼만 간다. */
  settle: (ms?: number) => Promise<void>;
}
type Step = (desk: Desk) => unknown;

const PLAIN = { success: true };

function fetchFrom(answers: World['answers'] = {}) {
  const left = Object.entries(answers).map(([part, given]) => [part, Array.isArray(given) ? [...given] : [given]] as const);
  return async (url: string, options?: RequestInit) => {
    asked.push(['fetch', String(url), options?.method ?? 'GET', options?.credentials, options?.body]);
    const found = left.find(([part]) => String(url).includes(part))?.[1];
    const next = !found ? PLAIN : found.length > 1 ? found.shift() : found[0];
    const told = typeof next === 'function' ? await next() ?? next : next;
    return new Response(JSON.stringify(told ?? null));
  };
}

/** 달력은 무엇을 받았는지 적고, 시험이 그 안의 일을 부를 수 있게 요소에 남긴다. */
export type FakeCalendar = { options: Record<string, (...given: unknown[]) => void> | undefined };
export const calendarOf = (id: string) => Reflect.get(document.getElementById(id) ?? {}, '_flatpickr') as FakeCalendar & Record<string, unknown>;

function fakeCalendars() {
  return {
    attach: (input: HTMLElement, options?: FakeCalendar['options']) => {
      asked.push(['달력', input.id || input.className, Object.keys(options ?? {}).sort()]);
      const picker = {
        options, selectedDates: [], currentYear: 2026, currentMonth: 2,
        open: () => { asked.push(['달력 엶', input.id]); }, setDate: () => undefined, clear: () => undefined,
        redraw: () => { asked.push(['다시 그림', input.id]); },
        formatDate: (date: Date) => `${date.getFullYear()}-0${date.getMonth() + 1}-0${date.getDate()}`,
      };
      Reflect.set(input, '_flatpickr', picker);
      return picker;
    },
  };
}

/** 부트스트랩 창. 닫으면 닫혔다고 알린다. */
const modalOf = (el: Element) => ({
  show: () => { asked.push(['창 띄움', el.id]); },
  hide: () => { asked.push(['창 닫음', el.id]); el.dispatchEvent(new Event('hidden.bs.modal')); },
});

function fakes(world: World): void {
  vi.useFakeTimers({
    now: new Date(2026, 2, 5, 9, 20, 7),
    toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'requestAnimationFrame', 'cancelAnimationFrame', 'Date'],
  });
  for (const name of ['warn', 'error'] as const) {
    vi.spyOn(console, name).mockImplementation((...words) => { asked.push([name, ...words.map(String)]); });
  }
  const say = [...world.say ?? []];
  window.confirm = (text) => { const yes = say.shift() ?? true; asked.push(['물음', text, yes]); return yes; };
  vi.stubGlobal('fetch', fetchFrom(world.answers));
  vi.spyOn(document, 'readyState', 'get').mockReturnValue(world.loading ? 'loading' : 'interactive');
  Element.prototype.scrollIntoView = function scrolled() { asked.push(['보이게 옮김', this.className]); };
  const page = {
    flatpickr: () => undefined, ErpDateMulti: fakeCalendars(),
    bootstrap: { Modal: Object.assign(function Modal(el: Element) { return modalOf(el); }, { getInstance: modalOf, getOrCreateInstance: modalOf }) },
    ...world.page,
  };
  for (const [name, value] of Object.entries(page)) Reflect.set(window, name, value);
}

/** 문서와 창에 건 듣기는 다음 판에 남지 않게 적어 두었다가 뗀다. */
function watchListeners(): () => void {
  const bound: [EventTarget, Parameters<EventTarget['addEventListener']>][] = [];
  for (const target of [document, window] as EventTarget[]) {
    const real = target.addEventListener.bind(target);
    vi.spyOn(target, 'addEventListener').mockImplementation((...given: Parameters<EventTarget['addEventListener']>) => {
      bound.push([target, given]);
      real(...given);
    });
  }
  return () => { for (const [target, [kind, heard, options]] of bound) target.removeEventListener(kind, heard, options); };
}

function look(name: string) {
  const cells = [...document.querySelectorAll<HTMLInputElement>('input, select, textarea, button')];
  return {
    name,
    html: document.body.innerHTML,
    cells: cells.map((cell) => [cell.id, cell.value, cell.checked, cell.disabled]),
    focused: [document.activeElement?.id, document.activeElement?.className],
    body: document.body.className,
    asked: [...asked],
    alerts: [...alerts],
    seen: Reflect.get(window, '__erpLastStructuredData') as unknown,
    version: Reflect.get(window, '__erpLastMutationVersion') as unknown,
  };
}

function draw(html: string): void {
  document.body.innerHTML = html;
  for (const option of document.querySelectorAll<HTMLOptionElement>('option[selected]')) {
    const select = option.closest('select');
    if (select) select.value = option.value;
  }
}

/** 옛 스크립트 안의 함수를 이름으로 꺼낸다. 꺼내려고 돌릴 때 문서에 걸린 일은 뗀다. 안 떼면 다음 시험에서 옛것과 새것이 함께 돈다. */
export function oldParts(names: string[]) {
  const unbind = watchListeners();
  const parts = new Function(`${oldScript}\n;return { ${names.join(', ')} };`)() as Record<string, (...given: unknown[]) => unknown>;
  unbind();
  vi.restoreAllMocks();
  return parts;
}

const runOld = () => { new Function(`${confirmScript}\n;${oldScript}`)(); };

/** 시작 파일은 화면을 갈아 끼워도 처음 돈 묶음을 이어 쓴다. */
async function openNew(): Promise<() => void> {
  vi.resetModules();
  const { startPushConfirm } = await import('../../../frontend/order_edit/panels/push-confirm');
  const { startErpOrderShared } = await import('../../../frontend/order_edit/shared/start');
  return () => { startPushConfirm(); startErpOrderShared(); };
}

async function run(html: string, step: Step, world: World, kind: 'old' | 'new') {
  clean();
  document.body.className = '';
  fakes(world);
  const unbind = watchListeners();
  const before = new Set(Object.getOwnPropertyNames(window));
  draw(html);
  const start = kind === 'old' ? runOld : await openNew();
  const shots: ReturnType<typeof look>[] = [];
  const settle = async (ms = 100) => {
    for (let turn = 0; turn < 4; turn += 1) await nextTurn();
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 4; turn += 1) await nextTurn();
  };
  const desk: Desk = {
    shot: (name) => { shots.push(structuredClone(look(name))); },
    ready: () => { document.dispatchEvent(new Event('DOMContentLoaded')); },
    swap: async (next) => {
      draw(next);
      start();
      document.dispatchEvent(new Event('foms:main-content-swapped'));
      await settle();
    },
    settle,
  };
  try {
    start();
    desk.shot('실음');
    await step(desk);
    await settle();
    desk.shot('끝');
    const names = Object.getOwnPropertyNames(window).filter((name) => !before.has(name)).sort();
    return { shots, names };
  } finally {
    unbind();
    vi.clearAllTimers();
    vi.useRealTimers();
    reset();
  }
}

/** 새것만 돌린다. 옛것은 스크립트가 실리는 빠르기에 따라 달라져 견줄 수 없을 때 쓴다. */
export async function alone(html: string, step: Step, world: World = {}) {
  return (await run(html, step, world, 'new')).shots;
}

/** 같은 화면에서 옛것과 새것을 차례로 돌려 견주고 새것의 결과를 준다. */
export async function same(html: string, step: Step, world: World = {}) {
  const before = await run(html, step, world, 'old');
  const after = await run(html, step, world, 'new');
  expect(after.shots).toEqual(before.shots);
  return { ...after, oldNames: before.names, text: JSON.stringify(after.shots) };
}

export const el = <T extends HTMLElement = HTMLInputElement>(selector: string): T => {
  const found = document.querySelector<T>(selector);
  if (!found) throw new Error(`${selector} 이 없다`);
  return found;
};
export const press = (selector: string) => el(selector).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
export const tell = (selector: string, kind: string) => el(selector).dispatchEvent(new Event(kind, { bubbles: true, cancelable: true }));
export function put(selector: string, value: string, kind = 'input'): void {
  el(selector).value = value;
  tell(selector, kind);
}
/** 체크 칸을 누른 것처럼 값을 바꾸고 알린다. */
export function tick(selector: string, on: boolean): void {
  el(selector).checked = on;
  tell(selector, 'change');
}

const box = (id: string, value = '') => `<input id="${id}" value="${value}">`;
export interface Paper { id?: number; draft?: boolean; enabled?: boolean; tab?: 'active' | ''; items?: string; more?: string }

/** 주문서 화면. 이 몫이 만지는 칸을 모두 둔다. */
export const paper = ({ id = 7, draft = false, enabled = true, tab = 'active', items = '', more = '' }: Paper = {}) => `
<div id="erp-order-config" data-order-id="${id}" data-erp-order-enabled="${enabled}" data-erp-order-draft-mode="${draft}"></div>
<button id="erp-order-tab" class="${tab}"></button>
<div id="erp-order">
  ${['customer-name', 'customer-phone', 'phone-note', 'address', 'address-note', 'manager', 'measurement-date', 'measurement-note',
    'construction-date', 'construction-note', 'deposit-amount', 'discount-amount', 'balance-note', 'cash-receipt', 'orderer', 'received-date', 'partner-load-date'].map((name) => box(`erp-${name}`)).join('')}
  ${['received', 'measurement', 'construction'].map((name) => `${box(`erp-${name}-time`)}<select id="erp-${name}-time-select"><option value=""></option><option value="09:00">09:00</option><option value="09:30">09:30</option></select>`).join('')}
  <button id="erp-measurement-date-open"></button><button id="erp-construction-date-open"></button>
  <input type="checkbox" id="erp-orderer-direct"><select id="erp-orderer-select"><option value=""></option><option value="라홈">라홈</option><option value="다른곳">다른곳</option></select>
  <select id="erp-workflow-stage"><option value=""></option><option value="RECEIVED">접수</option><option value="HAPPYCALL">해피콜</option><option value="MEASURE">실측</option></select>
  <input type="checkbox" id="erp-factory2"><input type="checkbox" id="erp-regional-order"><input type="checkbox" id="erp-urgent-flag"><input id="erp-urgent-reason">
  <div id="erp-regional-construction-type-field"><select id="erp-regional-construction-type"><option value=""></option><option value="하우드 시공">하우드 시공</option><option value="협력사 시공">협력사 시공</option></select></div>
  <textarea id="erp-construction-workers"></textarea><textarea id="erp-free-input"></textarea>
  <div id="erp-items">${items}</div><button id="erp-add-item-btn"></button><button id="erp-save-btn"></button><button id="erp-load-btn"></button>
  <span id="erp-status-text"></span><div id="erp-attachments-list"></div>
  <input type="file" id="erp-attachments-input"><input type="file" id="erp-attachments-gallery-input"><button id="erp-attachments-upload-btn"></button>
  <button id="erp-gen-text-btn"></button><textarea id="erp-conversion-text"></textarea><button id="erp-copy-text-btn"></button>
  <button id="erp-channeltalk-push-btn" class="btn btn-primary">영발</button><button id="erp-channeltalk-push-drawing-btn" class="btn btn-warning">발주</button>
  <button id="erp-channeltalk-push-as-btn" class="foms-btn foms-btn--secondary">AS</button><button id="erp-channeltalk-push-measure-btn" class="btn">실측방</button>
  <button id="erp-channeltalk-push-picker-btn" class="erp-mobile-push-btn--pastel">PUSH</button>
  <div id="erp-order-measurement-panel"></div>
</div>
<div id="erpChannelPushResendModal"><b id="erp-channel-push-resend-title"></b><textarea id="erp-channel-push-resend-note"></textarea><button id="erp-channel-push-resend-send-btn"></button></div>
<div id="erpChannelPushPickerModal"><button data-erp-push-kind="drawing"></button><button data-erp-push-kind="as"></button></div>${more}`;
