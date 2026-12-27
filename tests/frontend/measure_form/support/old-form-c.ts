/** 글 만들기와 보내기를 옛 양식과 새 양식에서 똑같이 해 보고, 일어난 일을 차례대로 적는다. */

import { readFileSync } from 'node:fs';
import { vi } from 'vitest';
import type { Amounts, OpenOrder, OrderDoc } from '../../../../frontend/measure_form/model';
import { need } from '../../support/screen';
import { startServer } from '../../support/server';
import type { Reply } from '../../support/server';

const SOURCE = readFileSync('static/js/foms/tablet-measure-form.js', 'utf8').replace(/\r\n/g, '\n');
const LAST_LINE = SOURCE.lastIndexOf('})();');

type Call = (...args: unknown[]) => unknown;
/** 옛 양식이나 새 양식의 함수 묶음. `open` 은 주문을 열거나 바꾼다. */
export type Form = Record<string, Call> & { open: (order: OpenOrder | null) => void };

/** 옛 파일을 돌리고, 이름을 적은 속 함수를 꺼낸다. */
export function loadOldForm(names: readonly string[]): Form {
  Reflect.deleteProperty(window, '__FOMS_TABLET_MEASURE_FORM_BOUND');
  const handOut = `window.__old = { ${names.join(', ')}, open: function (order) { state = order; } };\n`;
  (0, eval)(SOURCE.slice(0, LAST_LINE) + handOut + SOURCE.slice(LAST_LINE));
  const old = Reflect.get(window, '__old') as Form;
  Reflect.deleteProperty(window, '__old');
  return old;
}

/** 이름을 적은 함수 하나를 부른다. */
export function call(form: Form, name: string, ...args: unknown[]): unknown {
  const found = form[name];
  if (!found) throw new Error(`양식에서 ${name} 을 꺼내지 않았습니다.`);
  return found(...args);
}

const TOP = { received_date: '', received_time: '', is_self_measurement: false, is_regional: false, construction_type: '' };
const NO_MONEY: Amounts = { deposit: 0, discount: 0, freeText: '', freeAmount: 0, cashReceipt: '', balanceNote: '' };

/** 갓 연 주문. 부를 때마다 새로 만든다. */
export function openOrder(structured: OrderDoc, amounts: Partial<Amounts> = {}, changed: Partial<OpenOrder> = {}): OpenOrder {
  return structuredClone({
    orderId: '7', ctx: {}, structured, notes: '', schemaVersion: 1, confidence: null, mutationVersion: 3, conflict: false,
    canToggleFlags: true, canToggleFactory2: true, topBaseline: TOP, top: TOP, amounts: { ...NO_MONEY, ...amounts },
    paymentBase: {}, ordererDirect: false, activeItem: 0, activeTab: 'info', convText: '', photos: [],
    saving: false, pendingSave: false, dirty: false, saveTimer: null, ...changed,
  });
}

export const FULL_ORDER: OrderDoc = {
  parties: {
    customer: { name: '홍길동', phone: '010-0000-0000' }, orderer: { name: '가나가구' }, manager: { name: '김철수' },
  },
  site: { address_full: '서울시 가나구 다라로 1, 101동 202호' },
  flags: { factory2: true },
  notes: { measurement_note: '주차 어려움\n\n 뒷문으로 ', construction_note: '벽 보강', address_note: '공동현관 1234', phone_note: '문자 먼저' },
  schedule: { measurement: { date: '2026-03-05', time: '오전' }, construction: { date: '2026-03-15,2026-03-16', time: '9시' } },
  items: [
    { product_name: '붙박이장', spec_width: '1', spec_rows: [{ spec_width: '3000', spec_depth: '600', spec_height: '2300' }, { w: '900', h: '2000' }],
      internal: '기본', color: '화이트 (SK) (SK)', option_detail: '거울', handle: '일자', misc: '없음', price: '1,200,000', extra_input: '걸레받이\n 몰딩' },
    { name: '신발장', spec: '1200*350*2200', price: 300000 },
  ],
};

const PAGE = '<div class="foms-tablet-measure-detail"><p data-foms-tablet-measure-status></p>'
  + '<div data-foms-tablet-measure-detail><form data-foms-tmf><p data-tmf-banner hidden></p>'
  + '<textarea data-tmf-conversion readonly></textarea></form></div></div>';

/** 직원이 고른 답. `prompts` 는 물을 때마다 하나씩 쓴다. */
export interface Case {
  order: OpenOrder | null;
  act: (form: Form) => unknown;
  replies?: Record<string, Reply>;
  agree?: (text: string) => boolean;
  prompt?: string | null;
  /** 복사하기. 없으면 복사를 못 하는 브라우저다. */
  copy?: (text: string) => Promise<void>;
}

/** 안내 글은 잠깐 떴다 바뀌므로 바뀔 때마다 적는다. */
function watchStatus(happened: unknown[]): void {
  const status = need(document, '[data-foms-tablet-measure-status]');
  for (const part of ['textContent', 'className', 'hidden']) {
    Object.defineProperty(status, part, { set: (value: unknown) => { happened.push([part, value]); } });
  }
}

/** 한 가지 일을 시키고, 보인 글 · 물은 말 · 보낸 요청(주소 · 머리글 · 본문까지)을 일어난 차례로 돌려준다. */
export async function watch(form: Form, { order, act, replies = {}, agree = () => true, prompt = null, copy }: Case): Promise<unknown[]> {
  const happened: unknown[] = [];
  document.body.innerHTML = PAGE;
  watchStatus(happened);
  const server = startServer();
  for (const [route, reply] of Object.entries(replies)) server.on(route, reply);
  const serve = globalThis.fetch;
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => { happened.push(['요청', url, init]); return serve(url, init); });
  vi.stubGlobal('confirm', (text: string) => { happened.push(['물음', text]); return agree(text); });
  vi.stubGlobal('prompt', (...asked: unknown[]) => { happened.push(['적기', ...asked]); return prompt; });
  const clipboard = copy && { writeText: (text: string) => { happened.push(['복사', text]); return copy(text); } };
  vi.stubGlobal('navigator', { clipboard });
  const heard = (event: Event): void => { happened.push(['알림', (event as CustomEvent).detail]); };
  document.addEventListener('foms:alimtalk-trace-update', heard);
  const mine = order && structuredClone(order);
  form.open(mine);
  await act(form);
  for (let turn = 0; turn < 8; turn += 1) await new Promise((done) => { setTimeout(done, 0); });
  document.removeEventListener('foms:alimtalk-trace-update', heard);
  form.open(null);
  const area = need<HTMLTextAreaElement>(document, 'textarea');
  happened.push(['끝', mine, area.value, area.readOnly, need(document, '[data-tmf-banner]').hidden]);
  return structuredClone(happened);
}
