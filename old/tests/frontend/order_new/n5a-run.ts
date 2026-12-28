/** 안내 보내는 창 시험이 함께 쓰는 화면과 실행기. */
import { expect, vi } from 'vitest';
import oldScript from '../../../static/js/foms/wizard-send.js?raw';

export type Kind = 'old' | 'new';
export type Plan = { status?: number; body?: unknown; broken?: boolean; down?: boolean };
export type Setup = {
  draftKey?: string;
  exitHref?: string | null;
  flush?: 'ok' | 'no' | 'throw' | 'none';
  submit?: 'ok' | 'invalid' | 'refused' | 'down' | 'none';
  submitOnly?: boolean;
  replies?: Plan[];
};
export type Step = (ui: Ui) => Promise<void>;
type Ui = {
  click: (selector: string) => Promise<boolean>;
  push: (selector: string) => void;
  note: (value: string) => void;
  call: (name: string, given?: unknown) => Promise<unknown>;
  wait: (ms?: number) => Promise<void>;
  again: () => Promise<void>;
  shot: (name: string) => void;
  tell: (name: string, value: unknown) => void;
};

export const ALIM = '[data-wizard-send="alimtalk"]';
export const OK = '#foms-wizard-send-confirm';
export const NOTE = '#foms-wizard-send-sheet-note';
export const ONLY = '#foms-wizard-register-only';

const page = (setup: Setup) => `
<div id="foms-wizard-root" data-draft-key="${setup.draftKey ?? 'd 1&x'}"${setup.exitHref == null ? '' : ` data-exit-href="${setup.exitHref}"`}>
  <button id="foms-wizard-alimtalk-btn" data-wizard-send="alimtalk"><span id="inner">알림톡</span></button>
  <button id="chan" data-wizard-send="channel">실측</button>
  <button id="odd" data-wizard-send="sms">없는 종류</button>
  <p id="foms-wizard-send-status"></p>
  <button id="foms-wizard-register-only" data-wizard-register-only hidden>주문만 등록</button>
  <p data-wizard-send-trace="channel" hidden></p>
  <p data-wizard-send-trace="alimtalk" hidden></p>
  <div id="foms-wizard-send-sheet">
    <div id="backdrop" data-wizard-send-close></div>
    <h3 id="foms-wizard-send-sheet-title">발송 확인</h3>
    <p id="foms-wizard-send-sheet-notice" hidden></p>
    <pre id="foms-wizard-send-sheet-preview"></pre>
    <p id="foms-wizard-send-sheet-meta" hidden></p>
    <label id="foms-wizard-send-sheet-note-wrap" hidden><input id="foms-wizard-send-sheet-note"></label>
    <button id="foms-wizard-send-cancel" data-wizard-send-close>취소</button>
    <button id="foms-wizard-send-confirm">발송</button>
    <button id="foms-wizard-send-register-only" data-wizard-register-only hidden>주문만 등록</button>
  </div>
  <button id="foms-wizard-next">등록</button>
</div>`;

export const good = (data: object = {}): Plan => ({ status: 200, body: { success: true, data: { configured: true, eligible: true, text: '홍길동님 안내', files_count: '2', ...data } } });
export const sent = (last: object | null = { sent_at: '2026-01-02T03:04:05' }): Plan => ({ status: 200, body: { success: true, data: { sent: true, last } } });

export async function run(kind: Kind, setup: Setup, step: Step) {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] });
  vi.setSystemTime(new Date('2026-03-04T05:06:07Z'));
  for (const name of ['fomsHub', '__FOMS_WIZARD_SEND_BOUND', 'FomsWizardSendReasonLabel', 'FomsWizardRegisterWithPush',
    'FomsWizardHasPendingSend', 'fomsWizardDraftClient', 'FomsWizardSubmitOnly']) Reflect.deleteProperty(window, name);
  const log: unknown[] = [];
  const replies = [...(setup.replies ?? [])];
  vi.stubGlobal('fetch', vi.fn((url: string, init?: RequestInit) => {
    log.push(['fetch', url, init]);
    const plan = replies.shift() ?? { down: true };
    if (plan.down) return Promise.reject(new Error('down'));
    return Promise.resolve({ status: plan.status ?? 200, json: () => (plan.broken ? Promise.reject(new Error('x')) : Promise.resolve(plan.body ?? null)) });
  }));
  vi.stubGlobal('alert', (text: string) => { log.push(['alert', text]); });
  vi.spyOn(window.location, 'replace').mockImplementation((href: string | URL) => { log.push(['replace', String(href)]); });
  const flush = setup.flush ?? 'ok';
  const submit = setup.submit ?? 'ok';
  const client: Record<string, unknown> = {};
  if (flush !== 'none') {
    client.flush = () => { log.push(['flush']); return flush === 'throw' ? Promise.reject(new Error('x')) : Promise.resolve(flush === 'ok'); };
  }
  if (submit !== 'none') {
    client.submitOrder = () => {
      log.push(['submit']);
      if (submit === 'down') return Promise.reject(new Error('x'));
      if (submit === 'invalid') return Promise.resolve({ data: { success: false, error: 'VALIDATION', fields: ['이름', '주소'] } });
      if (submit === 'refused') return Promise.resolve(null);
      return Promise.resolve({ data: { success: true, data: { order_id: 'a/7' } } });
    };
  }
  Reflect.set(window, 'fomsWizardDraftClient', client);
  if (setup.submitOnly !== false) Reflect.set(window, 'FomsWizardSubmitOnly', () => { log.push(['submitOnly']); });
  document.body.innerHTML = page(setup);
  const bound: [string, EventListenerOrEventListenerObject][] = [];
  const real = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((name: string, heard: EventListenerOrEventListenerObject) => {
    bound.push([name, heard]);
    real(name, heard);
  });
  vi.resetModules();
  const start = kind === 'old'
    ? () => { new Function(oldScript)(); }
    : (await import('../../../frontend/order_new/send/send')).startWizardSend;
  start();
  const wait = async (ms = 0) => { await vi.advanceTimersByTimeAsync(ms); };
  const click = (selector: string) => {
    const event = new Event('click', { bubbles: true, cancelable: true });
    document.querySelector(selector)!.dispatchEvent(event);
    return event.defaultPrevented;
  };
  const shot = (name: string) => {
    log.push(['shot', name, document.body.innerHTML,
      [...document.querySelectorAll('button')].map((b) => b.disabled),
      document.querySelector<HTMLInputElement>(NOTE)?.value,
      (Reflect.get(window, 'FomsWizardHasPendingSend') as () => boolean)()]);
  };
  await step({
    click: async (selector) => { const stopped = click(selector); log.push(['clicked', selector, stopped]); await wait(); return stopped; },
    push: (selector) => { log.push(['pushed', selector, click(selector)]); },
    note: (value) => { document.querySelector<HTMLInputElement>(NOTE)!.value = value; },
    call: async (name, given) => { const out = (Reflect.get(window, name) as (g: unknown) => unknown)(given); await wait(); return out; },
    wait,
    again: async () => { document.body.innerHTML = page(setup); start(); await wait(); },
    shot,
    tell: (name, value) => { log.push(['tell', name, value]); },
  });
  shot('end');
  log.push(['bound', Reflect.get(window, '__FOMS_WIZARD_SEND_BOUND'), bound.map(([name]) => name)]);
  for (const [name, heard] of bound) document.removeEventListener(name, heard);
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  return log as unknown[][];
}

export async function same(setup: Setup, step: Step) {
  const before = await run('old', setup, step);
  const after = await run('new', setup, step);
  expect(after).toEqual(before);
  return after;
}
export const count = (log: unknown[][], name: string) => log.filter((entry) => entry[0] === name).length;
