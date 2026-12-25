/** 다른 화면으로 옮긴 뒤에 온 답이 새로 연 실측 화면을 건드리지 않는지, 떠나며 한 저장이 사라지지 않는지 본다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { requestComplete } from '../../../frontend/measure_form/complete';
import { load } from '../../../frontend/measure_form/load';
import { startSaving } from '../../../frontend/measure_form/leave';
import { saveNow, scheduleAutosave } from '../../../frontend/measure_form/save';
import type { OpenOrder } from '../../../frontend/measure_form/model';
import { requestAlimtalk } from '../../../frontend/measure_form/send';
import { requestShare } from '../../../frontend/measure_form/share-link';
import { enterScreen, setState, state } from '../../../frontend/measure_form/state';
import { need } from '../support/screen';
import { cut, delayed, json, startServer, type Server } from '../support/server';

const SCREEN = `<div class="foms-tablet-measure-split">
  <div class="foms-tablet-measure-card is-active"></div>
  <div class="foms-tablet-measure-detail">
    <button type="button" data-foms-tablet-measure-complete></button>
    <p data-foms-tablet-measure-status></p>
    <div data-foms-tablet-measure-detail></div>
  </div></div>`;
const NEXT_FORM = '<div data-foms-tmf data-order-id="8"><div data-tmf-banner hidden></div>다음 손님</div>';
const ORDER = { success: true, mutation_version: 3, structured_data: { workflow: { stage: 'MEASURE' }, items: [{ name: '붙박이장' }] } };
const SWAPPED = 'foms:erp-shell-fragment-swapped';

let server: Server;
let leaving: AbortController;

const settle = (): Promise<unknown> => vi.advanceTimersByTimeAsync(50);
const puts = (): string[] => server.requests.filter((one) => one.method === 'PUT').map((one) => one.path);

/** 첫 화면을 떠나 다음 손님이 열린 새 화면으로 옮긴다. */
function leave(): HTMLElement {
  document.body.innerHTML = SCREEN;
  need(document, '[data-foms-tablet-measure-detail]').innerHTML = NEXT_FORM;
  leaving.abort();
  document.dispatchEvent(new Event(SWAPPED));
  return document.body;
}

beforeEach(async () => {
  vi.useFakeTimers();
  vi.stubGlobal('confirm', vi.fn(() => true));
  document.body.innerHTML = SCREEN;
  server = startServer();
  server.on('GET /api/orders/7/structured', () => json(ORDER));
  leaving = new AbortController();
  enterScreen(need(document, '.foms-tablet-measure-split'));
  startSaving(leaving.signal);
  await load('7', null);
});

afterEach(async () => {
  // 떠난 화면이 다시 보내려고 듣고 있던 것을 다음 시험 전에 거두게 한다.
  document.body.innerHTML = '';
  setState(null as unknown as OpenOrder);
  leaving.abort();
  document.dispatchEvent(new Event(SWAPPED));
  await settle();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe('떠난 뒤에 온 답', () => {
  it('늦게 온 주문은 새 화면에 그리지 않고 알림톡 기록도 알리지 않는다', async () => {
    const late = delayed();
    server.on('GET /api/orders/9/structured', () => late.reply);
    const heard = vi.fn();
    document.addEventListener('foms:alimtalk-trace-update', heard);
    void load('9', null);
    const before = leave().innerHTML;
    late.send(json(ORDER));
    await settle();
    document.removeEventListener('foms:alimtalk-trace-update', heard);
    expect(document.body.innerHTML).toBe(before);
    expect(heard).not.toHaveBeenCalled();
    expect(state?.orderId).not.toBe('9');
  });

  it('실측 완료의 답은 새 화면의 손님을 완료로 바꾸거나 앞 주문을 다시 열지 않는다', async () => {
    const late = delayed();
    server.on('PUT /api/orders/7/structured', () => json({ success: true, mutation_version: 4 }));
    server.on('POST /api/orders/7/quest/approve', () => late.reply);
    requestComplete();
    await settle();
    expect(server.requests.some((one) => one.path.endsWith('/quest/approve'))).toBe(true);
    const before = leave().innerHTML;
    late.send(json({ success: true }));
    await settle();
    expect(document.body.innerHTML).toBe(before);
  });

  it.each([
    ['알림톡 미리보기', requestAlimtalk, 'GET /api/kakao/alimtalk/preview/7', { configured: true, eligible: true, text: '글' }, 0],
    ['공유 주소', requestShare, 'POST /api/share/create/7', { url: '/s/1', share_id: 1, token: 't' }, 1],
  ] as const)('%s 가 늦게 오면 손님에게 보낼지 묻지 않는다', async (_name, act, route, data, asked) => {
    const late = delayed();
    server.on(route, () => late.reply);
    act();
    await settle();
    const before = leave().innerHTML;
    late.send(json({ success: true, data }));
    await settle();
    expect(document.body.innerHTML).toBe(before);
    expect(window.confirm).toHaveBeenCalledTimes(asked);
  });

  it.each([['알림톡', requestAlimtalk], ['공유', requestShare]] as const)('보내기 전 저장을 하는 동안 떠나면 %s 보내기를 이어 가지 않는다', async (_name, act) => {
    const late = delayed();
    server.on('PUT /api/orders/7/structured', () => late.reply);
    scheduleAutosave();
    act();
    leave();
    late.send(json({ success: true, mutation_version: 4 }));
    await settle();
    expect(server.requests.filter((one) => /kakao|share/.test(one.path))).toEqual([]);
  });

  it('부딪혔다는 답은 새 화면에 띠를 띄우지 않는다', async () => {
    const late = delayed();
    server.on('PUT /api/orders/7/structured', () => late.reply);
    scheduleAutosave();
    void saveNow({ explicit: true });
    const before = leave().innerHTML;
    late.send(json({ success: false }, 409));
    await settle();
    expect(document.body.innerHTML).toBe(before);
    expect(state?.conflict).toBe(true);
  });
});

describe('떠나며 하는 저장', () => {
  it('고친 것을 제 주문 번호로 저장하고, 끝나면 다시 보내지 않는다', async () => {
    server.on('PUT /api/orders/7/structured', () => json({ success: true, mutation_version: 4 }));
    scheduleAutosave();
    leave();
    await settle();
    document.dispatchEvent(new Event(SWAPPED));
    window.dispatchEvent(new Event('pagehide'));
    await settle();
    expect(puts()).toEqual(['/api/orders/7/structured']);
  });

  it('실패했으면 다음에 화면을 옮기거나 닫을 때 다시 보낸다', async () => {
    let online = false;
    server.on('PUT /api/orders/7/structured', () => (online ? json({ success: true, mutation_version: 4 }) : cut));
    scheduleAutosave();
    leave();
    document.body.innerHTML = '<main>다른 화면</main>';
    await settle();
    expect(state?.dirty).toBe(true);
    document.dispatchEvent(new Event(SWAPPED));
    await settle();
    expect(puts()).toHaveLength(2);
    online = true;
    window.dispatchEvent(new Event('pagehide'));
    await settle();
    expect(puts()).toHaveLength(3);
    expect(state?.dirty).toBe(false);
  });

  it('실측 화면이 다시 열려 있는 동안에는 보내지 않는다', async () => {
    server.on('PUT /api/orders/7/structured', () => cut);
    scheduleAutosave();
    leave();
    await settle();
    document.dispatchEvent(new Event(SWAPPED));
    window.dispatchEvent(new Event('pagehide'));
    await settle();
    expect(puts()).toHaveLength(1);
  });

  it('서버가 계속 거절하면 세 번까지만 다시 보낸다', async () => {
    server.on('PUT /api/orders/7/structured', () => json({ success: false, message: '저장할 수 없습니다' }, 400));
    scheduleAutosave();
    leave();
    document.body.innerHTML = '<main>다른 화면</main>';
    await settle();
    for (let turn = 0; turn < 6; turn += 1) {
      document.dispatchEvent(new Event(SWAPPED));
      await settle();
    }
    expect(puts()).toHaveLength(4);
  });
});
