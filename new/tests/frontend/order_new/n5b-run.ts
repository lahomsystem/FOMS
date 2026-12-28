/** 첨부, 칸 거들기, 같은 고객 안내 시험이 함께 쓰는 화면과 실행기. */
import { expect, vi } from 'vitest';
import oldAttachments from '../../../static/js/foms/wizard-attachments.js?raw';
import oldEnrich from '../../../static/js/foms/wizard-enrich.js?raw';
import oldSame from '../../../static/js/foms/wizard-same-customer.js?raw';
import { nextTurn } from '../support/turn';

export type Kind = 'old' | 'new';
export type Part = 'attachments' | 'enrich' | 'same';
export type Log = unknown[];
export type Ui = {
  log: Log;
  wait: () => Promise<void>;
  click: (selector: string) => void;
  fire: (selector: string, type: string) => void;
  type: (selector: string, value: string, type?: string) => void;
  shot: (name: string) => void;
  again: () => Promise<void>;
};

export const card = (index: number) => `
<div class="card" data-product-index="${index}">
  <input type="file" multiple data-wizard-attachment-input>
  <div data-wizard-attachment-preview data-empty="true"></div>
</div>`;

const page = () => `
<div id="foms-wizard-root" data-current-step="1">
  <button data-wizard-help>?</button>
  <input id="wiz-customer-name"><input id="wiz-phone"><input id="wiz-address">
  <button data-wizard-postcode>주소</button>
  <button data-wizard-contacts hidden>연락처</button><p id="wiz-contacts-hint" hidden></p>
  <select data-combo="time" data-combo-for="wiz-time"><option value=""></option><option value="__custom__">직접</option></select>
  <input type="hidden" id="wiz-time"><input id="wiz-time-custom" hidden>
  <select data-combo data-combo-for="wiz-color"><option value=""></option><option value="흰색">흰색</option><option value="__custom__">직접</option></select>
  <input type="hidden" id="wiz-color" value="남색"><input id="wiz-color-custom" hidden>
  <select data-combo data-combo-for="none"><option value=""></option></select>
  <textarea class="foms-wizard__autosize" id="memo"></textarea>
  <div id="foms-wizard-same-customer" class="visually-hidden" data-lookup-url="/same"></div>
  <div id="cards">${card(0)}${card(2)}</div>
</div>
<div id="erpAttachmentPreviewModal"><button id="erp-attachment-preview-delete">삭제</button></div>`;

const scripts = { attachments: oldAttachments, enrich: oldEnrich, same: oldSame };

async function starter(kind: Kind, part: Part): Promise<() => void> {
  if (kind === 'old') return () => { new Function(scripts[part])(); };
  if (part === 'attachments') return (await import('../../../frontend/order_new/send/attachments')).startWizardAttachments;
  if (part === 'enrich') return (await import('../../../frontend/order_new/send/enrich')).startWizardEnrich;
  return (await import('../../../frontend/order_new/send/same-customer')).startWizardSameCustomer;
}

export async function run(kind: Kind, part: Part, setup: () => void, step: (ui: Ui) => Promise<void>): Promise<Log> {
  for (const name of ['fomsHub', 'FomsWizardAttachments', 'compressImageFile', 'fomsOpenErpAttachmentPreviewModal', 'bootstrap',
    'daum', 'FOMSPhotoCapture', 'fomsShowToast']) Reflect.deleteProperty(window, name);
  Reflect.deleteProperty(navigator, 'contacts');
  const log: Log = [];
  vi.stubGlobal('alert', (text: string) => { log.push(['alert', text]); });
  vi.spyOn(window, 'open').mockImplementation((...args: unknown[]) => { log.push(['open', ...args]); return null; });
  vi.spyOn(console, 'warn').mockImplementation((text: unknown) => { log.push(['warn', text]); });
  document.body.innerHTML = page();
  setup();
  vi.resetModules();
  const start = await starter(kind, part);
  start();
  const wait = async () => { for (let i = 0; i < 8; i += 1) await nextTurn(); };
  const node = (selector: string) => document.querySelector<HTMLInputElement>(selector)!;
  const fire = (selector: string, type: string) => { node(selector).dispatchEvent(new Event(type, { bubbles: true })); };
  const shot = (name: string) => {
    log.push(['shot', name, document.body.innerHTML,
      [...document.querySelectorAll<HTMLInputElement>('input:not([type=file]), select, textarea')].map((f) => [f.id, f.value, f.hidden, f.style.height]),
      document.activeElement?.id]);
  };
  await wait();
  await step({
    log, wait, fire, shot,
    click: (selector) => { node(selector).click(); },
    type: (selector, value, type = 'input') => { node(selector).value = value; fire(selector, type); },
    again: async () => { document.body.innerHTML = page(); setup(); start(); await wait(); },
  });
  await wait();
  shot('end');
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  return log;
}

export async function same(part: Part, setup: () => void, step: (ui: Ui) => Promise<void>): Promise<Log> {
  const before = await run('old', part, setup, step);
  const after = await run('new', part, setup, step);
  expect(after).toEqual(before);
  return after;
}
