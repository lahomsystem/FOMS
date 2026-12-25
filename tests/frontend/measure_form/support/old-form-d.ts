/** 저장 · 사진 · 탭을 옛 양식과 새 양식에서 똑같이 해 보고, 보낸 요청과 바뀐 화면을 차례대로 적는다. */

import { vi } from 'vitest';
import type { OpenOrder } from '../../../../frontend/measure_form/model';
import { setState } from '../../../../frontend/measure_form/state';
import { startServer } from '../../support/server';
import type { Reply } from '../../support/server';
import { oldForm } from './old-form-a';
import { FULL_ORDER, openOrder } from './old-form-c';

type Call = (...given: unknown[]) => unknown;

/** 옛 양식이나 새 양식 하나. */
export interface Side {
  isNew: boolean;
  order: OpenOrder;
  run(name: string, ...given: unknown[]): unknown;
  open(next: OpenOrder | null): void;
}

export interface Work {
  order?: Partial<OpenOrder>;
  replies: Record<string, Reply>;
  act(side: Side): unknown;
}

const SCREEN = `
  <div class="foms-tablet-measure-detail" data-orderer-options='["가나가구"]'>
    <button type="button" data-foms-tmf-tab="order"></button><button type="button" data-foms-tmf-tab="calc"></button>
    <button type="button" data-foms-tmf-tab="estimate"></button><button type="button" data-foms-tablet-measure-complete></button>
    <span data-foms-tmf-autosave hidden><i data-foms-tmf-autosave-text></i></span>
    <p data-foms-tablet-measure-status></p>
    <div data-foms-tablet-measure-detail><div data-foms-tmf>
      <p data-tmf-banner hidden></p><select data-tmf-field="construction_type"><option></option></select>
      <select data-tmf-photo-cat><option value="site">현장</option></select><div data-tmf-photos></div>
    </div></div>
  </div>`;

/** 묶어 보낸 파일은 이름과 값을 차례대로 펼쳐 적는다. */
function shown(init: RequestInit = {}): unknown {
  if (!(init.body instanceof FormData)) return init;
  const parts = [...init.body.entries()].map(([name, value]) => [name, value instanceof File ? value.name : value]);
  return { ...init, body: parts };
}

export const wait = (ms = 20): Promise<unknown> => vi.advanceTimersByTimeAsync(ms);

async function watch(work: Work, isNew: boolean, form: Record<string, Call>, open: Side['open']): Promise<unknown[]> {
  document.body.innerHTML = SCREEN;
  const happened: unknown[] = [];
  const note = (what: string) => (...given: unknown[]): void => { happened.push([what, ...given]); };
  const server = startServer();
  for (const [route, reply] of Object.entries(work.replies)) server.on(route, reply);
  const serve = globalThis.fetch;
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => { note('요청')(url, shown(init)); return serve(url, init); });
  const status = document.querySelector('[data-foms-tablet-measure-status]') as HTMLElement;
  Object.defineProperty(status, 'textContent', {
    configurable: true, get: () => status.innerHTML, set: (text: string) => { note('안내')(text); status.innerHTML = text; },
  });
  const asked = note('까닭');
  const heard = (event: Event): void => { asked((event as CustomEvent).detail); };
  document.addEventListener('foms:change-reason-required', heard);
  const order = openOrder(FULL_ORDER, {}, { activeTab: 'order', ...work.order });
  open(order);
  const run: Side['run'] = (name, ...given) => {
    const found = form[name];
    if (!found) throw new Error(`양식에서 ${name} 을 꺼내지 않았습니다.`);
    return found(...given);
  };
  await work.act({ isNew, order, run, open });
  await wait(5000);
  document.removeEventListener('foms:change-reason-required', heard);
  open(null);
  const focused = document.activeElement;
  return structuredClone([...happened, ['주문', JSON.stringify(order, (key, value) => (key === 'saveTimer' ? undefined : value))],
    ['화면', document.body.innerHTML], ['초점', focused === document.body ? '' : focused?.outerHTML]]);
}

/** 옛것과 새것에 같은 일을 시켜 일어난 일을 둘 다 돌려준다. `names` 는 옛 파일 속 함수 이름이다. */
export async function both(names: string[], now: object, work: Work): Promise<{ before: unknown[]; after: unknown[] }> {
  const old = oldForm(names);
  const before = await watch(work, false, old, old.setState);
  const after = await watch(work, true, now as Record<string, Call>, (next) => { setState(next as OpenOrder); });
  return { before, after };
}

export type { Reply };
