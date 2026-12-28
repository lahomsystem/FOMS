/** 알림톡 보내기 시험이 함께 쓰는 도우미: 옛 스크립트와 새 스크립트에 같은 일을 시켜, 일어난 일을 차례대로 적는다. */

import { readFileSync } from 'node:fs';
import { expect, vi } from 'vitest';
import { need, plainHtml } from '../support/screen';
import { nextTurn } from '../support/turn';

const read = (path: string): string => readFileSync(path, 'utf8').replace(/\r\n/g, '\n');
const OLD_SCRIPT = read('static/js/orders/erp-alimtalk-send.js');
const WINDOWS = plainHtml(read('templates/alimtalk/send_modal.html') + read('templates/alimtalk/picker_modal.html'));

export const PREVIEW = '/api/kakao/alimtalk/preview/7';
export const SEND = '/api/kakao/alimtalk/send-manual/7';
const FLAGS = ['__FOMS_ALIMTALK_BOUND', '__ERP_ALIMTALK_PICKER_BOUND'];
const NAMES = ['erpOpenAlimtalkModal', 'erpOpenAlimtalkPicker', 'erpMountAlimtalkPickerModal', 'fomsErpEnsureSavedForSend', 'erpAlimtalkReasonLabel'];

/** 옛 전역 이름으로 부르는 것들. 공유 링크 스크립트가 부르는 꼴과 같다. */
export interface Names {
  erpOpenAlimtalkModal(): Promise<void>;
  erpOpenAlimtalkPicker(): void;
  erpMountAlimtalkPickerModal(): void;
  fomsErpEnsureSavedForSend(say?: unknown): Promise<boolean>;
  erpAlimtalkReasonLabel(code: unknown): string;
}

export type Body = unknown;
export interface Situation {
  orderId?: unknown;
  /** 저장하지 않은 내용이 있는지. 안 적으면 자동 저장이 없는 화면이다. */
  dirty?: boolean;
  draft?: boolean;
  /** 저장 함수의 답. 안 적으면 저장 함수가 없는 화면이다. */
  save?: () => unknown;
  /** 주소마다 돌려줄 답. 함수이면 부를 때 답한다. */
  replies?: Record<string, Body | (() => Body)>;
  /** 상태 줄이 보이는지. 휴대폰에는 상태 줄이 없다. */
  statusLine?: 'shown' | 'hidden' | 'none';
  toast?: boolean;
  bootstrap?: boolean;
  windows?: boolean;
  confirm?: boolean;
}

export interface Page {
  log: unknown[];
  names: Names;
  click(selector: string): Promise<void>;
  /** 밀린 일이 다 끝날 때까지 기다린다. */
  settle(): Promise<void>;
}
export type Act = (page: Page) => Promise<unknown>;

const globals = window as unknown as Record<string, unknown>;

async function settle(): Promise<void> {
  for (let turn = 0; turn < 8; turn += 1) await nextTurn();
}

/** 창을 여닫은 일을 적는 bootstrap 흉내. 닫으면 곧바로 다 닫혔다고 알린다. */
function fakeBootstrap(log: unknown[]): unknown {
  const made = new Map<Element, unknown>();
  const getOrCreateInstance = (el: Element): unknown => {
    if (!made.has(el)) {
      made.set(el, {
        show: () => { el.classList.add('show'); log.push(['창 열기', el.id]); },
        hide: () => { el.classList.remove('show'); log.push(['창 닫기', el.id]); el.dispatchEvent(new Event('hidden.bs.modal')); },
      });
    }
    return made.get(el);
  };
  return { Modal: { getOrCreateInstance, getInstance: (el: Element) => made.get(el) ?? null } };
}

/** happy-dom 은 그리지 않으므로, 감춘 칸과 열리지 않은 창의 것만 안 보이는 것으로 친다. */
function rects(this: Element): unknown[] {
  const modal = this.closest('.modal');
  return this.closest('.d-none, [hidden]') || (modal && !modal.classList.contains('show')) ? [] : [{}];
}

function fakeFetch(log: unknown[], replies: Situation['replies'] = {}): typeof fetch {
  return (async (url: string, options: unknown) => {
    log.push(['요청', url, options]);
    if (!(url in replies)) throw new TypeError('Failed to fetch');
    const reply = replies[url];
    const body = await (typeof reply === 'function' ? (reply as () => Body)() : reply);
    return { json: async () => { if (body === undefined) throw new SyntaxError('JSON 이 아니다'); return body; } };
  }) as unknown as typeof fetch;
}

function setGlobals(log: unknown[], now: Situation): void {
  vi.stubGlobal('fetch', fakeFetch(log, now.replies));
  vi.stubGlobal('alert', (text: string) => { log.push(['확인 창', text]); });
  vi.stubGlobal('confirm', (text: string) => { log.push(['묻는 창', text]); return now.confirm ?? false; });
  vi.stubGlobal('ORDER_ID', 'orderId' in now ? now.orderId : 7);
  vi.stubGlobal('bootstrap', now.bootstrap === false ? undefined : fakeBootstrap(log));
  vi.stubGlobal('fomsErpAutosave', now.dirty === undefined ? undefined : { isDirty: () => now.dirty });
  vi.stubGlobal('erpIsDraftBackedOrder', now.draft === undefined ? undefined : () => now.draft);
  vi.stubGlobal('erpToastVisibleHere', now.toast === undefined ? undefined : () => now.toast);
  vi.stubGlobal('fomsShowToast', (text: string) => { log.push(['토스트', text]); });
  vi.stubGlobal('erpSaveStructured', now.save && (async (options: unknown) => { log.push(['저장', options]); return now.save!(); }));
}

function drawScreen({ statusLine = 'shown', windows = true }: Situation): void {
  const line = statusLine === 'none' ? '' : `<span class="erp-alimtalk-status"${statusLine === 'hidden' ? ' hidden' : ''}></span>`;
  document.body.innerHTML = `
    <button class="erp-alimtalk-send-btn" id="pc-send"><i></i></button>
    <button class="erp-alimtalk-send-btn" id="tablet-send" data-tmf-alimtalk-send></button>
    <button id="erp-alimtalk-picker-btn"><i></i></button>${line}${windows ? WINDOWS : ''}`;
}

/** 상태 줄 · 안내 줄 · 확인 단추가 바뀔 때마다 적는다. 바뀐 차례까지 견주기 위해서다. */
function watch(log: unknown[]): void {
  const text = Object.getOwnPropertyDescriptor(Node.prototype, 'textContent')!;
  const spy = vi.spyOn(Element.prototype, 'textContent', 'set');
  spy.mockImplementation(function (this: Element, value: string | null) {
    log.push(['글', this.id || this.className, value]);
    text.set!.call(this, value);
  });
}

function screenNow(): unknown {
  return Array.from(document.querySelectorAll<HTMLElement>('[id], .erp-alimtalk-status'), (el) => (
    [el.id, el.className, el.title, (el as HTMLButtonElement).disabled ?? null, { ...el.dataset }, el.children.length ? null : el.textContent]
  ));
}

async function outcome(run: () => unknown, now: Situation, act: Act): Promise<{ log: unknown[]; screen: unknown }> {
  const log: unknown[] = [];
  const bound: Array<[string, EventListener]> = [];
  [...FLAGS, ...NAMES, 'fomsHub'].forEach((name) => { delete globals[name]; });
  drawScreen(now);
  setGlobals(log, now);
  const add = document.addEventListener.bind(document);
  const listening = vi.spyOn(document, 'addEventListener').mockImplementation((type: string, listener: unknown) => {
    bound.push([type, listener as EventListener]);
    add(type, listener as EventListener);
  });
  const drawn = vi.spyOn(Element.prototype, 'getClientRects').mockImplementation(rects as never);
  const onTrace = (event: Event): void => { log.push(['기록 알림', (event as CustomEvent).detail]); };
  // 스크립트가 스스로 막은 누름만 적는다. 고르는 창이 다시 누른 것도 여기서 보인다.
  const onClick = (event: Event): void => { log.push(['누름', (event.target as Element).id, event.defaultPrevented]); };
  add('foms:alimtalk-trace-update', onTrace);
  try {
    await run();
    add('click', onClick);
    watch(log);
    const click = async (selector: string): Promise<void> => { need(document, selector).click(); await settle(); };
    log.push(['돌려준 값', await act({ log, names: globals as unknown as Names, click, settle })]);
    await settle();
    return { log, screen: [screenNow(), bound.map(([type]) => type), FLAGS.map((name) => globals[name]), NAMES.map((name) => typeof globals[name])] };
  } finally {
    bound.forEach(([type, listener]) => document.removeEventListener(type, listener));
    document.removeEventListener('foms:alimtalk-trace-update', onTrace);
    document.removeEventListener('click', onClick);
    listening.mockRestore();
    drawn.mockRestore();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  }
}

export const runOld = (): unknown => new Function(OLD_SCRIPT)();
export const runNew = async (): Promise<unknown> => {
  vi.resetModules();
  return import('../../../frontend/alimtalk/send_main');
};

/** 옛것과 새것에 같은 일을 시켜 같은지 보고, 일어난 일을 돌려준다. */
export async function same(now: Situation, act: Act): Promise<unknown[]> {
  const old = await outcome(runOld, now, act);
  expect(await outcome(runNew, now, act)).toEqual(old);
  return old.log;
}

/** 한 스크립트만, 또는 둘을 차례로 돌려 본다. */
export async function only(run: () => unknown, now: Situation, act: Act): Promise<unknown[]> {
  return (await outcome(run, now, act)).log;
}

/** 적힌 일 가운데 한 가지만 고른다. */
export const picked = (log: unknown[], kind: string): unknown[][] =>
  (log as unknown[][]).filter(([name]) => name === kind).map(([, ...rest]) => rest);

export const good = (data: object): object => ({ success: true, data, error: null });
export const READY = { text: '홍길동 님, 실측 예약 안내입니다.', configured: true, eligible: true, last: null };
