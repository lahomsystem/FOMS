/** 다른 화면으로 옮긴 뒤에 온 답이 새로 연 실측 화면을 건드리지 않는지, 떠난 뒤에 못다 한 저장이 사라지지 않는지 본다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { requestComplete } from '../../../frontend/measure_form/complete';
import { load } from '../../../frontend/measure_form/load';
import { startSaving } from '../../../frontend/measure_form/leave';
import { saveNow, scheduleAutosave } from '../../../frontend/measure_form/save';
import { ask, offer } from '../../../frontend/shell/hub';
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

const settle = (): Promise<unknown> => vi.advanceTimersByTimeAsync(50);
const puts = (): string[] => server.requests.filter((one) => one.method === 'PUT').map((one) => one.path);

/** 첫 화면을 떠나 다음 손님이 열린 새 화면으로 옮긴다. */
function leave(): HTMLElement {
  document.body.innerHTML = SCREEN;
  need(document, '[data-foms-tablet-measure-detail]').innerHTML = NEXT_FORM;
  document.dispatchEvent(new Event(SWAPPED));
  return document.body;
}

beforeEach(async () => {
  vi.useFakeTimers();
  vi.stubGlobal('confirm', vi.fn(() => true));
  document.body.innerHTML = SCREEN;
  server = startServer();
  server.on('GET /api/orders/7/structured', () => json(ORDER));
  enterScreen(need(document, '.foms-tablet-measure-split'));
  startSaving();
  await load('7', null);
});

afterEach(async () => {
  // 떠난 화면이 지키던 주문이 다음 시험으로 넘어가지 않게 한다.
  document.body.innerHTML = '';
  setState(null as unknown as OpenOrder);
  ask<() => unknown>('measureFormHandOver')?.();
  offer('measureFormHandOver', null);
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

describe('떠난 뒤의 저장', () => {
  const OTHER_SCREEN = '<main>다른 화면</main>';

  /** 실측 화면을 다시 연다. 셸은 스크립트를 처음부터 다시 돌리므로 모듈도 새로 읽는다. */
  async function comeBack(orderId = '7'): Promise<void> {
    document.body.innerHTML = SCREEN;
    vi.resetModules();
    const [states, saving, loading] = await Promise.all([
      import('../../../frontend/measure_form/state'),
      import('../../../frontend/measure_form/leave'),
      import('../../../frontend/measure_form/load'),
    ]);
    states.enterScreen(need(document, '.foms-tablet-measure-split'));
    saving.startSaving();
    await loading.load(orderId, null);
    await settle();
  }

  function hide(): void {
    const hidden = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden');
    document.dispatchEvent(new Event('visibilitychange'));
    hidden.mockRestore();
  }

  it('고친 것을 제때 제 주문 번호로 저장하고, 끝나면 다시 보내지 않는다', async () => {
    server.on('PUT /api/orders/7/structured', () => json({ success: true, mutation_version: 4 }));
    scheduleAutosave();
    leave();
    await settle();
    expect(puts()).toEqual([]);
    await vi.advanceTimersByTimeAsync(1500);
    window.dispatchEvent(new Event('pagehide'));
    await comeBack();
    expect(puts()).toEqual(['/api/orders/7/structured']);
  });

  it('끊긴 채 고치고 떠났다가 다시 이어진 뒤 돌아오는 순간 한 번 보낸다', async () => {
    let online = false;
    server.on('PUT /api/orders/7/structured', () => (online ? json({ success: true, mutation_version: 4 }) : cut));
    state.notes = '끊긴 채 적은 글';
    scheduleAutosave();
    await vi.advanceTimersByTimeAsync(1550);
    expect(puts()).toHaveLength(1);
    document.body.innerHTML = OTHER_SCREEN;
    document.dispatchEvent(new Event(SWAPPED));
    await settle();
    expect(puts()).toHaveLength(1);

    online = true;
    server.requests.length = 0;
    await comeBack();
    expect(puts()).toEqual(['/api/orders/7/structured']);
    expect(JSON.stringify(server.requests)).toContain('끊긴 채 적은 글');
    window.dispatchEvent(new Event('pagehide'));
    hide();
    await settle();
    expect(puts()).toHaveLength(1);
  });

  it('돌아와 다른 손님을 열어도 앞 손님의 글을 앞 손님의 주문에 보낸다', async () => {
    server.on('PUT /api/orders/7/structured', () => cut);
    server.on('GET /api/orders/9/structured', () => json(ORDER));
    scheduleAutosave();
    await vi.advanceTimersByTimeAsync(1550);
    document.body.innerHTML = OTHER_SCREEN;
    await comeBack('9');
    expect(puts()).toEqual(['/api/orders/7/structured', '/api/orders/7/structured']);
  });

  it.each([['창을 닫을', () => window.dispatchEvent(new Event('pagehide'))], ['다른 앱으로 갈', hide]] as const)(
    '저장하지 못한 채 떠났으면 %s 때 한 번씩 다시 보낸다', async (_name, act) => {
      server.on('PUT /api/orders/7/structured', () => cut);
      scheduleAutosave();
      await vi.advanceTimersByTimeAsync(1550);
      document.body.innerHTML = OTHER_SCREEN;
      act();
      await settle();
      expect(puts()).toHaveLength(2);
      act();
      await settle();
      expect(puts()).toHaveLength(3);
    });

  it('저장이 가는 동안 돌아오면 같은 것을 또 보내지 않는다', async () => {
    const late = delayed();
    server.on('PUT /api/orders/7/structured', () => late.reply);
    scheduleAutosave();
    await vi.advanceTimersByTimeAsync(1550);
    document.body.innerHTML = OTHER_SCREEN;
    await comeBack();
    window.dispatchEvent(new Event('pagehide'));
    late.send(json({ success: true, mutation_version: 4 }));
    await settle();
    expect(puts()).toHaveLength(1);
  });
});
