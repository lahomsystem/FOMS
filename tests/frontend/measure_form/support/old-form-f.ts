/** 옛 스크립트와 새 스크립트를 같은 화면에서 눌러 보고, 화면 · 주문 · 요청에 남은 것을 적는다. */

import { readFileSync } from 'node:fs';
import { vi } from 'vitest';
import type { OpenOrder } from '../../../../frontend/measure_form/model';
import { need } from '../../support/screen';
import { startServer } from '../../support/server';
import type { Reply } from '../../support/server';
import { CS_TEAM, FACTORY2 } from './old-form-b';

/** 옛 스크립트를 돌린다. 문서에 단 듣기는 돌려주는 함수를 부르면 뗀다. */
export function runOldScript(path: string): () => void {
  const stop = new AbortController();
  const add = document.addEventListener.bind(document) as EventTarget['addEventListener'];
  const spy = vi.spyOn(document as EventTarget, 'addEventListener');
  spy.mockImplementation((type, listener, options) => {
    const given = typeof options === 'object' ? options : { capture: options === true };
    add(type, listener, { ...given, signal: stop.signal });
  });
  (0, eval)(readFileSync(path, 'utf8').replace(/\r\n/g, '\n'));
  spy.mockRestore();
  return () => { stop.abort(); };
}

/** 눌러 볼 양식. 옛것과 새것이 같은 꼴이다. */
export interface Clickable {
  open(order: OpenOrder | null): void;
  draw(): void;
}

export interface Press {
  order: OpenOrder;
  /** 차례로 누를 단추. */
  press: string[];
  /** 누르기 전에 화면에 더 넣을 것. */
  extra?: string;
  agree?: boolean;
  /** 그린 뒤에 고른 제품 번호만 바꾼다. 목록에 없는 제품을 고른 때를 본다. */
  chosen?: number;
  replies?: Record<string, Reply>;
  /** 누른 바로 뒤에 할 일. */
  after?: (form: Clickable) => void;
}

const PAGE = '<section class="foms-tablet-measure-detail" data-orderer-options=\'["가나가구"]\'><p data-foms-tablet-measure-status></p>'
  + `<div data-foms-tablet-measure-detail data-factory2-label="${FACTORY2}" data-cs-team-short="${CS_TEAM}"></div></section>`
  + '<p id="outside"><button data-tmf-add-item></button></p>';

const wait = (ms: number): Promise<unknown> => vi.advanceTimersByTimeAsync(ms);

/** 누른 다음 자동 저장까지 기다린다. 시계는 멈춰 두고 손으로 돌린다. */
export async function pressAll(form: Clickable, given: Press): Promise<Record<string, unknown>> {
  const { order, press, extra = '', agree = true, replies = {}, after } = given;
  const seen: unknown[] = [];
  vi.useFakeTimers({ now: new Date('2026-03-02T01:00:00Z') });
  document.body.innerHTML = PAGE;
  const server = startServer();
  for (const [route, reply] of Object.entries(replies)) server.on(route, reply);
  const serve = globalThis.fetch;
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => { seen.push(['요청', url, init?.method, init?.headers, init?.body]); return serve(url, init); });
  vi.stubGlobal('confirm', (text: string) => { seen.push(['물음', text]); return agree; });
  vi.stubGlobal('open', (...asked: unknown[]) => { seen.push(['새 창', ...asked]); return null; });
  const mine = structuredClone(order);
  form.open(mine);
  form.draw();
  await wait(0);
  if (given.chosen !== undefined) mine.activeItem = given.chosen;
  need(document, '[data-foms-tmf]').insertAdjacentHTML('beforeend', extra);
  for (const selector of press) {
    const click = new MouseEvent('click', { bubbles: true, cancelable: true });
    need(document, selector).dispatchEvent(click);
    seen.push(['누름', selector, click.defaultPrevented, need(document, '[data-foms-tablet-measure-status]').outerHTML,
      structuredClone(mine.structured), mine.activeItem]);
  }
  after?.(form);
  const now = document.body.innerHTML;
  await wait(3000);
  const { saveTimer: _timer, ...left } = mine;
  const result = structuredClone({ seen, now, later: document.body.innerHTML, left });
  form.open(null);
  vi.useRealTimers();
  return result;
}
