/** 한 주문을 이어서 저장하는 일. 서버는 진짜처럼 저장마다 판 번호를 하나씩 올리고, 화면이 옛 번호를 보내면 409 로 거절한다. */
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { need, settled } from '../support/screen';
import type { Server } from '../support/server';
import { delayed, json, startServer } from '../support/server';

const SAVE = 'POST /api/erp/shipment/update/1';
const PEOPLE = JSON.stringify(['김철수', '이영희'].map((name, index) => ({ name, count: 0, units: 0, capacity: null, over: false, color_index: index + 1 })));

const load = `<button type="button" id="load" aria-pressed="false" data-load-pick data-order-id="1" data-load-ref="a" data-load-val="1">1</button>
  <button type="button" aria-pressed="true" data-load-pick data-order-id="1" data-load-ref="a" data-load-val="2">2</button>`;
const worker = '<button type="button" id="worker" class="foms-tablet-shipgrid__wbtn" data-ship-worker-cell data-units="1" data-label="홍길동" data-workers="[]">칸</button>';

const PC = `<div class="erp-dashboard-shipment"><a href="/erp/shipment?date=2026-12-17">다음 날</a><a href="/erp/as">AS</a>
  <div id="shipment-dashboard-config" data-can-edit="true" data-selected-date="2026-12-16"></div>
  <div class="shipment-table-wrapper" data-ship-people='${PEOPLE}' data-ship-can-assign="true"><table class="shipment-table" id="shipment-dashboard-table"><tbody>
  <tr class="shipment-row" data-order-id="1" data-version="7" data-load-places="2" data-load-n="1" data-foms-sheet-url="/drawer/1"><td id="open-1">줄</td><td>
    <ul class="shipment-edit-list" data-order-id="1" data-field="construction_time" data-list-key="construction_time" data-storage-key="construction_time" data-single="true">
      <li class="shipment-text-row has-value"><span class="shipment-text-view">9시</span><div class="shipment-text-edit">
      <input type="text" id="time" class="shipment-text-input" data-order-id="1" data-field="construction_time" value="9시"></div></li></ul></td>
    <td><div class="shipment-load-list" data-load-mode="instant" data-order-id="1" data-version="7"><span class="ship-load" data-load-size="pc">${load}</span></div></td>
    <td class="shipment-worker-cell">${worker}</td>
    <td><ul class="shipment-edit-list" data-order-id="1" data-field="construction_workers" data-list-key="construction_workers" data-storage-key="construction_workers">
      <li class="shipment-text-row has-value"><span class="shipment-text-view">글</span><div class="shipment-text-edit">
      <input type="text" id="names" class="shipment-text-input" data-order-id="1" data-field="construction_workers" value=""></div></li></ul></td></tr>
  <tr class="shipment-row" data-order-id="2" data-version="3" data-foms-sheet-url="/drawer/2"><td id="open-2">줄</td></tr></tbody></table></div></div>`;

/** PC 옆 창에 들어가는 세부. */
const drawer = (order: number, time: string): string => `<div class="foms-ship-sheet" data-order-id="${order}"><input id="drawer-time" data-tablet-assign-time value="${time}">
  <div class="foms-ship-sheet__foot"><button type="button" id="drawer-save" data-tablet-sheet-action="shipment-save" data-order-id="${order}">저장</button></div></div>`;

const PHONE = `<div class="erp-dashboard-shipment"><div data-ship-ph data-ship-people='${PEOPLE}' data-ship-can-assign="true">
  <button type="button" id="row" data-ship-ph-row="1" data-ship-ph-sheet="/sheet/1">홍길동</button>
  <section data-ship-ph-drawer aria-hidden="true"><div data-ship-ph-body></div></section></div>
  <div id="packing" data-foms-packing-sheet></div><div id="other-sheet"></div></div>`;

const sheet = (version: number): string => `<div class="ship-ph-sheet" data-order-id="1" data-version="${version}"><div class="ship-ph-sheet__scroll">
  <button type="button" data-ship-ph-close>닫기</button>${worker}<section class="ship-ph-load" data-order-id="1" data-version="${version}" data-load-mode="staged">
  <span class="ship-load" data-load-size="phone">${load}</span><button type="button" data-load-save>저장</button></section></div></div>`;

export type Line = (orderId: string, send: (isEarly: boolean) => Promise<unknown>, isWorkers?: boolean) => Promise<unknown>;

export interface Screens {
  /** 출고 화면의 스크립트를 켠다. */
  start: (root: HTMLElement) => void;
  line: () => Line;
  /** 배포 전에 받아 둔 화면처럼 줄 세우는 도우미 없이 켠다. 새 화면은 한 묶음이라 이런 일이 없다. */
  startWithoutHelper?: (root: HTMLElement) => void;
}

/** 옛 화면과 새 화면에 똑같이 시킨다. */
export function savesInARow({ start, line, startWithoutHelper }: Screens): void {
  let server: Server;
  /** 서버에 적힌 지금 판 번호. 남이 저장하면 시험이 직접 올린다. */
  let version = 7;
  let answers: number[] = [];
  let forgotten: string[] = [];
  let heard: [EventTarget, Parameters<EventTarget['addEventListener']>][] = [];
  let names = new Set<string>();

  const saveOnServer = (body: unknown) => {
    const { settings_version: seen, item_load: loads } = body as { settings_version?: number; item_load?: object };
    const isStale = seen !== undefined && seen !== version;
    answers.push(isStale ? 409 : 200);
    if (isStale) return json({ success: false, message: '다른 사람이 먼저 고쳤습니다' }, 409);
    version += 1;
    return json({ success: true, data: { version, base_version: version - 1, ...(loads && { item_load: loads, load_places: [1] }) } });
  };

  const open = async (markup: string, turnOn = start): Promise<void> => {
    document.body.innerHTML = `<main id="main-content">${markup}</main>`;
    turnOn(need(document, '.erp-dashboard-shipment'));
    await settled();
  };
  const press = async (selector: string): Promise<void> => { need(document, selector).click(); await settled(); };
  const chooseWorker = async (): Promise<void> => { await press('#worker'); await press('.foms-ship-names [data-ship-name]'); };
  /** 이름판이 열려 있으면 바깥을 처음 누를 때는 판만 닫힌다. */
  const closeNames = (): Promise<void> => press('#main-content');
  const write = async (selector: string, text: string): Promise<void> => {
    const input = need<HTMLInputElement>(document, selector);
    input.focus();
    input.value = text;
    input.blur();
    await settled();
  };
  const writeTime = (text: string): Promise<void> => write('#time', text);
  const closeSheet = async (selector: string): Promise<void> => {
    need(document, selector).dispatchEvent(new Event('hidden.bs.offcanvas', { bubbles: true }));
    await settled();
  };
  const sentVersions = (): unknown[] => server.sentTo(SAVE).map(({ body }) => (body as { settings_version?: number }).settings_version);

  beforeEach(() => {
    names = new Set(Object.getOwnPropertyNames(window));
    [version, answers, forgotten, heard] = [7, [], [], []];
    server = startServer();
    server.on('GET /api/erp/shipment-settings', () => json({ success: true, settings: {} }));
    server.on('GET /sheet/1', () => () => new Response(sheet(version), { headers: { 'Content-Type': 'text/html' } }));
    for (const [order, time] of [[1, '10시'], [2, '15시']] as const) {
      server.on(`GET /drawer/${order}`, () => () => new Response(drawer(order, time), { headers: { 'Content-Type': 'text/html' } }));
    }
    server.on(SAVE, ({ body }) => saveOnServer(body));
    vi.stubGlobal('FOMS_ERP_SHELL', { invalidateFragmentCache: (url: string) => {
      const { pathname, search } = new URL(url, window.location.href);
      forgotten.push(pathname + search);
    } });
    vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener: () => undefined }));
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
    for (const target of [document, window]) {
      const add = target.addEventListener.bind(target) as EventTarget['addEventListener'];
      vi.spyOn(target, 'addEventListener').mockImplementation((...call: Parameters<EventTarget['addEventListener']>) => { heard.push([target, call]); add(...call); });
    }
  });

  afterEach(() => {
    for (const [target, [type, listener, options]] of heard) target.removeEventListener(type, listener, options);
    document.body.innerHTML = '';
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    for (const name of Object.getOwnPropertyNames(window)) if (!names.has(name)) Reflect.deleteProperty(window, name);
  });

  test('번호 없이 저장하는 칸(시간)을 고친 뒤 시공자와 상차를 이어서 골라도 거절되지 않는다', async () => {
    await open(PC);
    await writeTime('10시');
    await chooseWorker();
    await closeNames();
    await writeTime('11시');
    await press('#load');
    expect(answers).toEqual([200, 200, 200, 200]);
    expect(sentVersions()).toEqual([undefined, 8, undefined, 10]);
  });

  test('앞 저장의 답이 늦으면 기다렸다가 새 번호로 보낸다', async () => {
    const slow = delayed();
    await open(PC);
    server.on(SAVE, () => slow.reply);
    await writeTime('10시');
    server.on(SAVE, ({ body }) => saveOnServer(body));
    await chooseWorker();
    expect(server.sentTo(SAVE)).toHaveLength(1);
    slow.send(saveOnServer({}));
    await settled();
    expect(answers).toEqual([200, 200]);
    expect(sentVersions()).toEqual([undefined, 8]);
  });

  test('앞 저장이 실패해도 다음 저장은 나간다', async () => {
    await open(PC);
    server.on(SAVE, () => json({ success: false }, 500));
    await writeTime('10시');
    server.on(SAVE, ({ body }) => saveOnServer(body));
    await chooseWorker();
    expect(answers).toEqual([200]);
    expect(sentVersions()).toEqual([undefined, 7]);
  });

  test('화면을 연 뒤 다른 사람이 먼저 저장했으면, 시간을 고친 뒤에도 시공자 저장은 거절된다', async () => {
    await open(PC);
    version += 1;
    await writeTime('10시');
    await chooseWorker();
    expect(answers).toEqual([200, 409]);
    expect(sentVersions()).toEqual([undefined, 7]);
  });

  test('내가 저장한 뒤 다른 사람이 저장했으면 다음 저장은 거절된다', async () => {
    await open(PC);
    await writeTime('10시');
    version += 1;
    await chooseWorker();
    expect(answers).toEqual([200, 409]);
  });

  test.each([['시간', () => writeTime('10시')], ['상차', () => press('#load')], ['시공자', chooseWorker]])(
    '%s 저장은 셸이 기억하는 출고 화면을 버린다', async (_name, save) => {
      await open(PC);
      expect(forgotten).toEqual([]);
      await save();
      expect(new Set(forgotten)).toEqual(new Set(['/', '/erp/shipment', '/erp/shipment?date=2026-12-17']));
    });

  test('휴대폰에서 패킹 창을 닫으면 세부를 새로 받아, 이어서 시공자를 골라도 거절되지 않는다', async () => {
    await open(PHONE);
    await press('#row');
    version += 1; // 패킹 체크도 주문의 판 번호를 올린다.
    await closeSheet('#other-sheet');
    expect(server.sentTo('GET /sheet/1')).toHaveLength(1);
    await closeSheet('#packing');
    await chooseWorker();
    expect(answers).toEqual([200]);
    expect(sentVersions()).toEqual([8]);
  });

  test('고르다 만 상차가 있으면 패킹 창을 닫아도 세부를 그대로 둔다', async () => {
    await open(PHONE);
    await press('#row');
    await press('#load');
    version += 1;
    await closeSheet('#packing');
    expect(need(document, '#load').getAttribute('aria-pressed')).toBe('true');
    expect(need(document, '.ship-ph-load').dataset.version).toBe('7');
  });

  test('저장은 고른 차례대로 하나씩 보내고, 앞 시공자 저장이 끝나기 전에 고른 시공자는 따로 알린다', async () => {
    await open(PC);
    const slow = delayed();
    const sent: [string, boolean][] = [];
    const add = (name: string, reply?: Promise<unknown>) => (isEarly: boolean): Promise<unknown> => { sent.push([name, isEarly]); return reply ?? Promise.resolve(); };
    void line()('1', add('첫 이름', slow.reply), true);
    void line()('1', add('둘째 이름'), true);
    void line()('1', add('상차'));
    void line()('2', add('다른 주문'));
    await settled();
    expect(sent).toEqual([['첫 이름', false], ['다른 주문', false]]);
    slow.send(json({}));
    await settled();
    expect(sent.slice(2)).toEqual([['둘째 이름', true], ['상차', false]]);
  });

  test.each([['되면', 200], ['안 되면', 500]])('기다리던 시공자 저장이 있는데 이름판을 다시 열어 또 고르면, 앞 저장이 %s 뒤의 것은 거절된다', async (_name, status) => {
    const slow = delayed();
    await open(PC);
    server.on(SAVE, () => slow.reply);
    await writeTime('10시');
    server.on(SAVE, ({ body }) => saveOnServer(body));
    await press('#worker');
    await press('[data-ship-name="김철수"]');
    await closeNames();
    await press('#worker');
    await press('[data-ship-name="이영희"]');
    slow.send(status === 200 ? saveOnServer({}) : json({ success: false }, 500));
    await settled();
    expect(answers).toEqual(status === 200 ? [200, 200, 409] : [200, 409]);
  });

  test('옆 창의 시공시간은 누를 때의 값으로 저장한다. 기다리는 사이 창을 닫거나 다른 줄을 열어도 바뀌지 않는다', async () => {
    const slow = delayed();
    await open(PC);
    server.on(SAVE, () => slow.reply);
    await press('#load');
    await press('#open-1');
    await write('#drawer-time', '11시');
    await press('#drawer-save');
    expect(need<HTMLButtonElement>(document, '#drawer-save').disabled).toBe(true);
    await press('#open-2');
    expect(need<HTMLInputElement>(document, '#drawer-time').value).toBe('15시');
    server.on(SAVE, ({ body }) => saveOnServer(body));
    slow.send(saveOnServer({ item_load: { a: 1 } }));
    await settled();
    expect(server.sentTo(SAVE).map(({ body }) => (body as { construction_time?: string }).construction_time)).toEqual([undefined, '11시']);
  });

  test('글로 시공자를 적은 뒤 상차를 골라도, 옛 이름이 남은 이름판은 그대로 거절된다', async () => {
    await open(PC);
    await write('#names', '이영희');
    await press('#load');
    await press('#worker');
    await press('[data-ship-name="김철수"]');
    expect(answers).toEqual([200, 200, 409]);
  });

  test.runIf(startWithoutHelper)('줄 세우는 도우미가 없는 화면에서도 저장은 나간다', async () => {
    await open(PC, startWithoutHelper);
    await press('#load');
    await chooseWorker();
    await closeNames();
    await press('#open-1');
    await press('#drawer-save');
    expect(answers).toEqual([200, 200, 200]);
  });
}
