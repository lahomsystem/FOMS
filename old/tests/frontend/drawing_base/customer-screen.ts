/** 고객에게 보내기 · 고객 확인 창을 진짜 템플릿으로 띄우고, 직원이 여닫고 누르는 일을 대신한다. */

import { type Mock, onTestFinished, vi } from 'vitest';
import sendModal from '../../../templates/drawing_base/customer_send_modal.html?raw';
import modals from '../../../templates/drawing_base/workbench_customer_send_modals.html?raw';
import { need, plainHtml } from '../support/screen';

const MARKS = ['SEND', 'SELF_SMS', 'OK'].map((name) => `__FOMS_DRAWING_CUSTOMER_${name}_BOUND`)
  .concat('__FOMS_DRAWING_OK_SCOPE_BOUND', '__FOMS_DRAWING_REVISION_EDIT_BOUND', '__FOMS_DRAWING_URGENT_PC_BOUND',
    '__FOMS_DRAWING_ITEM_CANCEL_BOUND', '__FOMS_DRAWING_REMOVE_ONE_BOUND');
const NAMES = ['FOMSCustomerDialog', 'FomsCustomerSend', 'fomsDrawingOkScope', 'fomsDrawingRevisionExtras', 'fomsDrawingCancelWarn',
  'fomsDrawingUploadRevisionFiles', 'fomsUrgentCall', 'bootstrap', 'fomsShowToast',
  'fomsConfirmedItemRemoveIntercept', '__erpLastStructuredData', '__erpLastMutationVersion', 'erpResolveCurrentOrderId'];

export interface Page {
  /** 화면을 새로 읽은 횟수를 센다. */
  reload: Mock;
  /** 옮겨 간 주소. */
  moves: string[];
  /** 화면 위 알림 글. */
  toasts: string[];
}

type Values = Record<string, string>;

export function dialog(id: string): HTMLElement {
  return need(document, `#${id}`);
}

/** 서버가 창에 적어 두는 값을 채운다. */
export function fill(element: Element, values: Values): void {
  Object.entries(values).forEach(([name, value]) => element.setAttribute(name, value));
}

function forget(): void {
  const names = window as unknown as Record<string, unknown>;
  [...MARKS, ...NAMES].forEach((name) => { delete names[name]; });
}

export const openPage = (): Promise<Page> => openPageWith(plainHtml(sendModal) + plainHtml(modals), load);

/** 창들을 문서에 붙이고 스크립트를 싣는다. 시험이 끝나면 문서에 건 것을 모두 거둔다. */
export async function openPageWith(html: string, start: () => Promise<unknown>): Promise<Page> {
  const moves: string[] = [];
  const toasts: string[] = [];
  forget();
  document.body.innerHTML = html;
  const listeners: Parameters<Document['removeEventListener']>[] = [];
  const add = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((...args: Parameters<Document['addEventListener']>) => {
    listeners.push(args);
    add(...args);
  });
  const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => undefined) as unknown as Mock;
  vi.spyOn(window.location, 'href', 'set').mockImplementation((url) => { moves.push(url); });
  window.fomsShowToast = (message: string) => { toasts.push(message); };
  onTestFinished(() => {
    listeners.forEach((args) => document.removeEventListener(...args));
    vi.restoreAllMocks();
    vi.useRealTimers();
    document.body.innerHTML = '';
    forget();
  });
  await start();
  return { reload, moves, toasts };
}

/** 엔트리를 처음부터 다시 싣는다. */
export async function load(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/drawing_base/customer/main');
}

/** 부트스트랩이 창을 열 때처럼 알린다. `button` 은 창을 연 단추의 값이다. */
export function open(root: Element, button: Values = {}): void {
  const opener = document.createElement('button');
  fill(opener, button);
  root.dispatchEvent(Object.assign(new Event('show.bs.modal', { bubbles: true }), { relatedTarget: opener }));
}

export function close(root: Element): void {
  root.dispatchEvent(new Event('hidden.bs.modal', { bubbles: true }));
}

/** 칸에 적거나 고른다. */
export function write(input: HTMLInputElement | HTMLTextAreaElement, value: string): void {
  input.value = value;
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

export function choose(input: HTMLInputElement, isOn = true): void {
  input.checked = isOn;
  // happy-dom 은 `:checked` 로 찾은 답을 속성이 바뀔 때까지 다시 쓴다. 이름이 같은 칸 모두의 속성을 바꿔 새로 찾게 한다.
  document.querySelectorAll(`input[name="${input.name}"]`).forEach((each) => { each.toggleAttribute('data-test-chosen'); });
  input.dispatchEvent(new Event('change', { bubbles: true }));
}

export function isHidden(root: ParentNode, selector: string): boolean {
  return need(root, selector).classList.contains('d-none');
}

/** 창을 여닫는 부트스트랩 흉내. 여닫은 차례를 적는다. */
export function useBootstrap(): string[] {
  const steps: string[] = [];
  const instanceOf = (root: Element) => ({ show: () => { steps.push(`열기 ${root.id}`); }, hide: () => { steps.push(`닫기 ${root.id}`); } });
  Object.assign(window, { bootstrap: { Modal: { getOrCreateInstance: instanceOf, getInstance: instanceOf } } });
  return steps;
}

/** 이 화면을 빌려 쓰는 쪽. 끝났다는 신호를 받아 제가 맡는다. */
export function takeFinished(): unknown[] {
  const taken: unknown[] = [];
  document.addEventListener('foms:drawing-customer-done', (event) => {
    event.preventDefault();
    taken.push((event as CustomEvent).detail);
  });
  return taken;
}
