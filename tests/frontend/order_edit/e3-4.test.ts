/** 주문을 받아 와 채우고, 모으고, 저장하는 일이 옛 스크립트와 같은지 견준다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { SaveOptions } from '../../../frontend/order_edit/shared/save-once';
import { nextTurn } from '../support/turn';
import { alerts, asked, clean, loadNew, loadOld, reset } from './old-shared';

async function loadMine() {
  const rest = await loadNew();
  return {
    ...rest,
    ...(await import('../../../frontend/order_edit/shared/load')),
    ...(await import('../../../frontend/order_edit/shared/fill')),
    ...(await import('../../../frontend/order_edit/shared/collect')),
    ...(await import('../../../frontend/order_edit/shared/save')),
  };
}

type Api = Awaited<ReturnType<typeof loadMine>>;
type Page = Record<string, unknown>;
interface Reply { status?: number; body?: unknown }
interface Scene {
  html?: string;
  page?: Page;
  /** 서버의 답. 차례대로 하나씩 쓰고, 마지막 것은 계속 쓴다. */
  replies?: Reply[];
  confirms?: boolean[];
  referrer?: string;
  path?: string;
}
type Step = (api: Api, page: Page) => unknown;

const KEPT = ['__erpLastStructuredData', '__erpLastMutationVersion', '__erpShippingScheduledDate', '__erpAsCycle',
  '__erpStructuredLoadSucceeded', '__ERP_ORDER_DRAFT_MODE', '__erpAsReceiveTargetId'];
const EVENTS = ['erp:order-saving', 'erp:order-saved', 'foms:erp-structured-loaded', 'foms:change-reason-required'];
const went: string[] = [];
const heard: unknown[] = [];
const hear = (event: Event): void => { heard.push([event.type, event instanceof CustomEvent ? event.detail : null]); };

const TIME = (id: string) => `<select id="${id}-select"><option value=""></option><option value="오전">오전</option><option value="__direct__">직접</option></select><input id="${id}">`;
const FORM = `
  <input id="erp-attachments-input"><div id="erp-status-text"></div><button id="erp-save-btn"><i>저장</i></button>
  <div id="erp-order">
    <input id="erp-received-date"><select id="erp-received-time-select"></select><input id="erp-received-time">
    <input id="erp-customer-name"><input id="erp-customer-phone"><input type="checkbox" id="erp-manual-phone-input"><input id="erp-phone-note">
    <input type="checkbox" id="erp-orderer-direct"><select id="erp-orderer-select"><option value=""></option><option value="가나가구">가나가구</option></select><input id="erp-orderer">
    <input id="erp-manager"><div><textarea id="erp-construction-workers"></textarea></div>
    <select id="erp-workflow-stage">${['', 'RECEIVED', 'MEASURE', 'DRAWING', 'CONFIRM', 'PRODUCTION', 'CONSTRUCTION', 'CS', 'COMPLETED', 'AS_RECEIVED'].map((one) => `<option value="${one}">${one}</option>`).join('')}</select>
    <textarea id="erp-notes"></textarea><select id="erp-happy-call"><option value=""></option><option value="부재">부재</option></select>
    <input type="checkbox" id="erp-urgent-flag"><input id="erp-urgent-reason"><input type="checkbox" id="erp-factory2">
    <input type="checkbox" id="erp-self-measurement"><input type="checkbox" id="erp-regional-order">
    <div id="erp-regional-construction-type-field"><select id="erp-regional-construction-type"><option value=""></option><option value="하우드 시공">하우드</option><option value="협력사 시공">협력사</option></select></div>
    <div id="erp-partner-load-date-field"><input id="erp-partner-load-date"></div>
    <textarea id="erp-address"></textarea><input id="erp-address-note">
    <input id="erp-measurement-date">${TIME('erp-measurement-time')}<input id="erp-measurement-note">
    <input id="erp-construction-date">${TIME('erp-construction-time')}<input id="erp-construction-note">
    <div id="erp-items"></div>
    <input id="erp-deposit-amount"><input id="erp-discount-amount"><input id="erp-free-input-text"><input id="erp-free-input-amount">
    <input id="erp-cash-receipt"><input id="erp-balance-note">
  </div>`;
const ROW = (cells = '', uid = '') => `<div class="erp-item-row" ${uid ? `data-item-uid="${uid}"` : ''}>${cells}</div>`;
const SPEC = (w: string, d: string, h: string) => `<div class="erp-spec-row"><input data-erp="spec_width" value="${w}"><input data-erp="spec_depth" value="${d}"><input data-erp="spec_height" value="${h}"></div>`;

const order = () => ({
  success: true,
  mutation_version: 5,
  received_date: '2026-03-02',
  received_time: '09:30',
  notes: '문 앞에 두기',
  is_self_measurement: true,
  is_regional: true,
  construction_type: '협력사 시공',
  shipping_scheduled_date: '2026-03-20',
  as_cycle: { mode: 'new' },
  structured_data: {
    entity_type: 'order_structured',
    parties: { customer: { name: '홍길동', phone: '01012345678' }, orderer: { name: '가나가구' }, manager: { name: '김철수', names: ['김철수', '이영희'] } },
    site: { address_main: '서울 어느 길 1', address_full: '서울 어느 길 1 (어느 동)', address_detail: '101호' },
    schedule: { measurement: { date: '2026-03-05', time: '오전' }, construction: { date: '2026-03-21, 2026-03-22', time: '14시쯤' } },
    notes: { phone_note: '문자로', address_note: '뒷문', measurement_note: '사다리', construction_note: '주차' },
    workflow: { stage: 'MEASURE', history: [{ stage: 'RECEIVED' }] },
    flags: { urgent: true, urgent_reason: '이사', factory2: true, happy_call: '부재' },
    items: [
      { uid: 'a1', product_name: '붙박이장', spec_rows: [{ spec_width: '100', spec_depth: '60', spec_height: '200' }], spec: '100x60x200', price: 1200000, color: '흰색' },
      { uid: 'a2', product_name: '서랍', price: 300000 },
    ],
    payment: { deposit: 100000, discount: 5000, free_input: '배송 30,000', cash_receipt: '010', balance_note: '현장에서', deposit_confirmed: true, deposit_confirmed_by: '이영희', balance_method: '카드' },
    shipment: { construction_workers: ['김철수'], as_content: '문짝 흔들림' },
    assignments: { a: 1 },
    meta: { draft: true },
    estimate_preview: { manual_rows: [] },
    quests: [{ id: 1 }],
    alimtalk_share: { sent: true },
    drawing_current_files: [{ key: 'k' }],
  } as Record<string, unknown>,
});

function setUp(scene: Scene): void {
  clean();
  went.length = 0;
  heard.length = 0;
  sessionStorage.clear();
  document.body.className = '';
  Object.assign(window, { ORDER_ID: 7, ERP_ORDER_ENABLED: true }, scene.page);
  document.body.innerHTML = scene.html ?? FORM;
  const path = scene.path ?? '/edit/7';
  const place = { origin: 'http://localhost', pathname: path, search: '', hash: '', get href() { return `http://localhost${path}`; }, set href(url: string) { went.push(url); } };
  vi.stubGlobal('location', place);
  vi.stubGlobal('history', { length: 3, back: () => { went.push('뒤로'); } });
  Object.defineProperty(document, 'referrer', { configurable: true, value: scene.referrer ?? '' });
  vi.spyOn(crypto, 'randomUUID').mockReturnValue('00000000-0000-4000-8000-000000000000');
  const confirms = [...(scene.confirms ?? [])];
  vi.stubGlobal('confirm', (text: string) => { alerts.push(text); return confirms.shift() ?? true; });
  const replies = [...(scene.replies ?? [{ body: { success: true, mutation_version: 6 } }])];
  vi.stubGlobal('fetch', async (url: string, options?: RequestInit) => {
    asked.push([url, options?.method ?? 'GET', options?.headers ?? null, options?.body ?? null]);
    if (url.includes('attachments')) return new Response('{"success":true,"attachments":[]}');
    const reply = (replies.length > 1 ? replies.shift() : replies[0])!;
    return new Response(typeof reply.body === 'string' ? reply.body : JSON.stringify(reply.body), { status: reply.status ?? 200 });
  });
  for (const name of EVENTS) document.addEventListener(name, hear);
}

function tearDown(): void {
  for (const name of EVENTS) document.removeEventListener(name, hear);
  Reflect.deleteProperty(document, 'referrer');
  reset();
}

async function record(step: Step, api: Api, page: Page) {
  let result: unknown;
  try {
    result = await step(api, page);
  } catch (error) {
    result = `터짐: ${error instanceof Error ? error.name : String(error)}`;
  }
  return {
    // 글자까지 견주어야 칸의 차례가 달라진 것도 드러난다.
    result: JSON.stringify(result),
    kept: JSON.stringify(KEPT.map((key) => page[key] ?? null)),
    html: document.body.innerHTML,
    cells: [...document.querySelectorAll<HTMLInputElement>('input, select, textarea')].map((cell) => [cell.id || cell.dataset.erp, cell.value, cell.checked, cell.disabled]),
    focus: document.activeElement?.id ?? '',
    asked: [...asked],
    alerts: [...alerts],
    went: [...went],
    heard: [...heard],
    stored: JSON.stringify(sessionStorage),
  };
}

/** 같은 화면 · 같은 서버 답으로 옛것과 새것을 돌려 견주고 새것의 결과를 준다. */
async function same(scene: Scene, step: Step) {
  setUp(scene);
  const names = Object.keys(await loadMine());
  setUp(scene);
  const old = loadOld(names);
  const before = await record(step, old.api as Api, new Proxy(old.page, { get: (own, key: string) => (key in own ? own[key] : Reflect.get(window, key)) }));
  tearDown();
  setUp(scene);
  const after = await record(step, await loadMine(), window as unknown as Page);
  tearDown();
  expect(after).toEqual(before);
  return after;
}

const set = (id: string, value: string): void => { document.querySelector<HTMLInputElement>(`#${id}`)!.value = value; };
const check = (id: string, on = true): void => { document.querySelector<HTMLInputElement>(`#${id}`)!.checked = on; };
/** 저장할 수 있게 채워 둔 주문서에서 시작한다. */
const save = (options: SaveOptions = {}, change: (page: Page) => void = () => {}): Step => async (api, page) => {
  await api.erpLoadStructured(order(), { deferAttachments: true });
  change(page);
  return api.erpSaveStructured(options);
};
/** 저장하려고 보낸 것만 뽑는다. */
const put = (run: { asked: unknown[] }) => (run.asked as [string, string, Record<string, string>, string][])
  .filter(([url, method]) => method === 'PUT' && url.endsWith('/structured'))
  .map(([url, , headers, body]) => ({ url, headers, body }));

afterEach(() => { vi.useRealTimers(); tearDown(); });

describe('받아 와 채우기', () => {
  it('받아 온 주문으로 칸을 모두 채운다', async () => {
    const run = await same({}, (api) => api.erpFillOrderForm(order()));
    expect(run.cells).toContainEqual(['erp-customer-name', '홍길동', false, false]);
    expect(run.cells).toContainEqual(['erp-received-time-select', '09:30', undefined, false]);
    await same({}, (api) => { api.erpFillOrderForm(order()); api.erpFillOrderForm({}); });
    // 지방주문이 아니면 시공 구분이 적혀 와도 비운다.
    await same({}, (api) => api.erpFillOrderForm({ ...order(), is_regional: false }));
  });

  it('전화 · 발주사 · 주소 · 시각의 모양마다 같게 채운다', async () => {
    const shapes: Record<string, unknown>[] = [
      { parties: { customer: { phone: '010-1234-5678 부인' }, orderer: { name: '목록에 없는 곳' } } },
      { parties: { customer: { phone: '01012345678\n01087654321' }, manager: '김철수' } },
      { parties: { customer: { phone: 1012345678 } }, site: { address_full: '부산' }, shipment: { construction_time: '오전', item_workers: { a1: ['이영희'] } } },
      { payment: { free_input: '30000', discounts: [{ label: '할인', amount: 1000 }] }, items: 'x' },
    ];
    for (const structured_data of shapes) {
      await same({}, (api) => api.erpFillOrderForm({ structured_data }));
      await same({ html: FORM.replace('<input id="erp-customer-phone">', '<textarea id="erp-customer-phone"></textarea>') }, (api) => api.erpFillOrderForm({ structured_data }));
    }
  });

  it('없어도 되는 칸은 넘어가고 늘 있는 칸이 없으면 멈춘다', async () => {
    for (const id of ['erp-received-date', 'erp-construction-workers', 'erp-notes', 'erp-factory2', 'erp-balance-note', 'erp-deposit-amount', 'erp-customer-name', 'erp-urgent-flag', 'erp-items', 'erp-address']) {
      await same({}, (api) => { document.getElementById(id)!.remove(); api.erpFillOrderForm(order()); });
    }
  });

  it('달력 · 할인 줄 · 이름표를 함께 바꾼다', async () => {
    const calls: unknown[] = [];
    const picker = (name: string, picked: number) => ({ selectedDates: Array(picked), setDate: (dates: string[]) => calls.push([name, dates]), clear: (tell: boolean) => { calls.push([name, tell]); set('erp-construction-date', ''); } });
    const page = {
      _erpMeasurementDatePicker: picker('실측', 0), _erpConstructionDatePicker: picker('시공', 1),
      erpSetDiscountItems: (...given: unknown[]) => calls.push(given), FomsNameChips: { enhanceAll: () => calls.push('이름표') },
    };
    const step: Step = (api) => { calls.length = 0; api.erpFillOrderForm(order()); api.erpFillOrderForm({ structured_data: { schedule: { construction: { date: '미정' } } } }); return [...calls]; };
    const run = await same({ page }, step);
    expect(run.result).toContain('["시공",["2026-03-21","2026-03-22"]]');
    expect(run.result).toContain('["시공",false]');
    expect(run.cells).toContainEqual(['erp-construction-date', '미정', false, false]);
  });

  it('화면에 적혀 온 주문은 한 번만 읽는다', async () => {
    for (const text of [JSON.stringify(order()), '', '  ', '{', 'null', '{"success":false}', '{"notes":"성공 칸이 없음"}']) {
      const html = `${FORM}<script type="application/json" id="erp-order-bootstrap">${text}</script>`;
      await same({ html }, (api) => [api.erpConsumeBootstrap(), api.erpConsumeBootstrap()]);
    }
  });

  it('주문을 받아 화면 사본과 번호를 적어 둔다', async () => {
    const stages: string[] = [];
    const page = { FOMS_STAGE_OVERRIDE: { noteServerStage: (stage: string) => stages.push(stage) } };
    const run = await same({ page, replies: [{ body: order() }] }, async (api) => { stages.length = 0; set('erp-attachments-input', 'x'); await api.erpLoadStructured(); return [...stages]; });
    expect(run.result).toBe('["MEASURE"]');
    expect(run.kept).toContain(',5,"2026-03-20",{"mode":"new"},true,');
    await same({ replies: [{ body: { success: true, mutation_version: '5', as_cycle: 'x' } }] }, (api) => api.erpLoadStructured());
    const chosen = await same({}, (api) => { set('erp-attachments-input', '앞 주문 파일'); return api.erpLoadStructured(order(), { deferAttachments: true }); });
    expect(chosen.cells).toContainEqual(['erp-attachments-input', '', false, false]);
    for (const body of [{ success: false, message: '없는 주문' }, { success: false }, 'null']) await same({ replies: [{ body }] }, (api) => api.erpLoadStructured());
    await same({ page: { ORDER_ID: 0 } }, (api) => api.erpLoadStructured());
    await same({ page: { ERP_ORDER_ENABLED: false } }, (api) => api.erpLoadStructured());
  });

  it('AS 를 접수한 뒤 고치던 것이 없을 때만 최신 내용으로 바꾼다', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    for (const [edited, body] of [[false, order()], [true, order()], [false, { success: false }], [false, '{']] as const) {
      const calls: string[] = [];
      const page = { fomsErpAutosave: { hasUnsavedEdits: () => edited, recaptureBaseline: () => calls.push('다시 잡음') }, erpInvalidateEstimateCache: () => calls.push('견적') };
      await same({ page, replies: [{ body }] }, async (api) => { calls.length = 0; await api.erpShowLatestAfterAsRegister(7); return [...calls]; });
    }
  });
});

describe('모으기', () => {
  it('채운 주문을 그대로 모으면 글자까지 같다', async () => {
    const run = await same({}, async (api) => { await api.erpLoadStructured(order(), { deferAttachments: true }); return api.erpCollectStructured(); });
    const keys = Object.keys(JSON.parse(run.result));
    expect(keys).toEqual(['entity_type', 'totals', 'parties', 'site', 'schedule', 'notes', 'workflow', 'flags', 'payment', 'items', 'shipment', 'assignments', 'meta', 'estimate_preview']);
    await same({}, (api) => api.erpCollectStructured());
    await same({ html: '<div id="erp-items"></div>' }, (api) => api.erpCollectStructured());
    await same({ html: '' }, (api) => api.erpCollectStructured());
  });

  it('품목의 규격 · 금액 · 표시 칸을 같은 차례로 모은다', async () => {
    const spec = (value: string, derived = '') => `<input data-erp="spec" value="${value}" ${derived && 'data-erp-spec-derived="1"'}>`;
    const rows = [
      ROW(`<input data-erp="product_name" value="장"><input type="checkbox" data-erp="no_drawing" checked><input data-erp="price" value="1,200원">`, 'u1'),
      ROW(`${spec(' 손으로 적음 ')}${SPEC('1', ' 2 ', '')}${SPEC('', '', '')}${SPEC('3', '4', '5')}<input data-erp="price" value="미정">`),
      ROW(`${SPEC('1', '2', '3')}${spec('옛 글', '1')}`),
      ROW(`${spec('옛 글', '1')}${SPEC('', '', '')}<input data-erp="price" value="50">`),
      ROW(),
    ];
    const run = await same({ html: `<div id="erp-items">${rows.join('')}</div>` }, (api) => api.erpCollectStructured());
    expect(run.result).toContain('"items_total":1250');
  });

  it('계산해 둔 값은 합계를 낸 뒤 품목에 담는다', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const collectPricing = (_row: HTMLElement, item: Page) => { if (item.product_name === '터짐') throw new Error('x'); item.pricing = { sum: 1 }; item.price = 9; };
    const html = `<div id="erp-items">${ROW('<input data-erp="price" value="100">')}${ROW('<input data-erp="product_name" value="터짐">')}</div>`;
    const run = await same({ html, page: { ERP_SPEC_PICKER_ENABLED: true, ErpSpecCalc: { collectPricing } } }, (api) => api.erpCollectStructured());
    expect(run.result).toContain('"items_total":100');
    expect(run.result).toContain('"pricing":{"sum":1}');
    expect(warn).toHaveBeenCalled();
    warn.mockRestore();
    await same({ html, page: { ERP_SPEC_PICKER_ENABLED: false, ErpSpecCalc: { collectPricing } } }, (api) => api.erpCollectStructured());
    await same({ html, page: { ERP_SPEC_PICKER_ENABLED: true } }, (api) => api.erpCollectStructured());
  });

  it('단계는 한 칸 앞으로 간 것만 화면을 따른다', async () => {
    const stages = ['', 'RECEIVED', 'MEASURE', 'DRAWING', 'CS', 'AS_RECEIVED'];
    const run = await same({}, (api, page) => stages.flatMap((form) => [...stages, '실측', '도면', ' MEASURE '].map((stage) => {
      page.__erpLastStructuredData = { workflow: { stage, kept: 1 } };
      set('erp-workflow-stage', form);
      return [form, stage, api.erpCollectStructured().workflow];
    })));
    expect(run.result).toContain('["DRAWING","MEASURE",{"stage":"DRAWING","kept":1}]');
    expect(run.result).toContain('["MEASURE","DRAWING",{"stage":"DRAWING","kept":1}]');
    expect(run.result).toContain('["CS","MEASURE",{"stage":"MEASURE","kept":1}]');
  });

  it('시각 · 할인 줄 · 화면에 칸이 없는 것을 갈래마다 같게 모은다', async () => {
    const lines = [{ label: '할인', amount: 1000, expr: '500+500' }];
    await same({ page: { erpGetDiscountItems: () => lines } }, (api) => {
      set('erp-measurement-time-select', '__direct__'); set('erp-measurement-time', '세 시'); set('erp-construction-time', '안 쓰는 글');
      return api.erpCollectStructured();
    });
    const copies = [null, 'x', { workflow: [], shipment: [1], meta: null }, { workflow: 'x', shipment: 'x', meta: 0, assignments: [] }, { payments: { deposit: 5 }, estimate_preview: '' }];
    for (const copy of copies) {
      await same({}, (api, page) => { page.__erpLastStructuredData = copy; return api.erpCollectStructured(); });
      await same({}, (api, page) => { page.__erpLastStructuredData = copy; document.getElementById('erp-construction-workers')!.remove(); return api.erpCollectStructured(); });
    }
  });
});

describe('저장', () => {
  it('받아 둔 번호와 주문 내용을 옛것과 글자까지 같게 보낸다', async () => {
    const run = await same({}, save());
    expect(put(run)).toHaveLength(1);
    expect(put(run)[0]).toMatchObject({ url: '/api/orders/7/structured', headers: { 'Content-Type': 'application/json', 'If-Match': '5' } });
    expect(run.heard.map((one) => (one as unknown[])[0])).toEqual(['foms:erp-structured-loaded', 'erp:order-saving', 'erp:order-saved']);
    expect(run.kept).toContain('"quests":[{"id":1}]');
    expect(run.went).toEqual(['/erp/dashboard?focus_order=7'].map((url) => `http://localhost${url}`));
  });

  it('서버만 고치는 기록은 새 내용에 없을 때만 옮겨 담는다', async () => {
    const run = await same({}, (api) => {
      const next = { quests: [], drawing_status: null };
      api.erpCarryLocalOnlyKeys(next, { quests: [1], drawing_status: '끝', alimtalk_share: { sent: true }, blueprint: null });
      api.erpCarryLocalOnlyKeys(null, next);
      api.erpCarryLocalOnlyKeys(next, undefined);
      return next;
    });
    expect(run.result).toBe('{"quests":[],"drawing_status":null,"alimtalk_share":{"sent":true}}');
  });

  it('비운 칸과 지방주문이 아닌 저장도 같은 칸을 보낸다', async () => {
    const run = await same({}, save({ redirect: false }, (page) => {
      for (const id of ['erp-received-date', 'erp-received-time', 'erp-notes']) set(id, '');
      check('erp-regional-order', false); page.__erpLastMutationVersion = null;
    }));
    expect(put(run)[0]!.headers).toEqual({ 'Content-Type': 'application/json' });
    expect(JSON.parse(put(run)[0]!.body)).toMatchObject({ notes: '' });
    await same({}, save({ redirect: false }, () => { for (const id of ['erp-received-date', 'erp-notes', 'erp-self-measurement']) document.getElementById(id)!.remove(); }));
  });

  it('필수 칸이 비면 알리고 맨 앞 칸으로 보낸다', async () => {
    const blanks = [() => set('erp-regional-construction-type', ''), () => set('erp-customer-name', ' '), () => set('erp-customer-phone', ''), () => set('erp-address', ''),
      () => document.querySelectorAll<HTMLInputElement>('[data-erp="product_name"]').forEach((cell) => { cell.value = ''; })];
    for (let from = 0; from < blanks.length; from += 1) {
      const run = await same({}, save({}, () => blanks.slice(from).forEach((blank) => blank())));
      expect(run.alerts).toHaveLength(1);
      expect(put(run)).toHaveLength(0);
      await same({}, save({}, blanks[from]));
      await same({}, save({ _skipValidation: true, redirect: false }, blanks[from]));
    }
    await same({}, save({}, () => { document.getElementById('erp-items')!.innerHTML = ''; }));
  });

  it('다른 사람이 먼저 고쳤으면 덮어쓸지 묻는다', async () => {
    const saved = { body: { success: true, mutation_version: 10 } };
    for (const status of [409, 428]) {
      const told = { status, body: { success: false, current: { mutation_version: 9 } } };
      const silent = { status, body: { success: false } };
      const over = await same({ replies: [told, saved] }, save({ redirect: false }));
      expect(put(over)[1]!.headers['If-Match']).toBe('9');
      const kept = await same({ replies: [told], confirms: [false] }, save());
      expect(kept.result).toContain('"declined":true');
      expect(kept.alerts[0]).toContain(status === 428 ? '먼저 수정했을 수 있습니다.' : '먼저 수정했습니다.');
      await same({ replies: [silent, { body: { success: true, mutation_version: 8 } }, saved] }, save());
      await same({ replies: [told, told, saved] }, save());
      for (const body of [{ success: false }, { success: true }, '{', 'null']) {
        const run = await same({ replies: [silent, { body }] }, save());
        expect(run.html).toContain('최신 주문 상태를 확인하지 못해');
      }
    }
  });

  it('서버가 거절하거나 답을 못 읽으면 까닭을 보여 준다', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    for (const reply of [{ status: 400, body: { success: false, message: '주소가 없습니다.' } }, { status: 500, body: { success: false } }, { status: 502, body: '<html>' }, { body: 'null' }]) {
      const run = await same({ replies: [reply] }, save());
      expect(run.result).toContain('"success":false');
    }
    await same({}, save({}, () => vi.stubGlobal('fetch', () => Promise.reject(new Error('끊김')))));
    await same({}, save({}, () => vi.stubGlobal('fetch', () => Promise.reject('글자만'))));
    await same({}, save({ _skipValidation: true }, () => document.getElementById('erp-items')!.remove()));
  });

  it('AS 접수로 바꾼 주문은 저장하지 않고 접수 창을 연다', async () => {
    const run = await same({ html: `${FORM}<div id="asReceiveModal"></div>`, page: { bootstrap: { Modal: { getOrCreateInstance: () => ({ show() {} }) } } } }, async (api, page) => {
      await api.erpLoadStructured(order(), { deferAttachments: true });
      page.__erpLastStructuredData = { workflow: { stage: '' } };
      set('erp-workflow-stage', 'AS_RECEIVED');
      const first = await api.erpSaveStructured();
      page.__erpStructuredLoadSucceeded = false;
      const second = await api.erpSaveStructured({ redirect: false });
      page.__erpLastStructuredData = { workflow: { stage: 'AS_RECEIVED' } };
      return [first, second, await api.erpSaveStructured({ redirect: false })];
    });
    expect(put(run)).toHaveLength(1);
  });

  it('바뀐 까닭을 답할 때까지 화면을 옮기지 않는다', async () => {
    const replies = [{ body: { success: true, mutation_version: 6, change_reason_required: true, change_set: { price: 1 } } }];
    const calls: unknown[] = [];
    const ask = { prompt: async (detail: unknown) => { calls.push(detail, went.length); await nextTurn(); calls.push(went.length); } };
    const run = await same({ replies, page: { FomsChangeReason: ask } }, async (api, page) => { calls.length = 0; await save()(api, page); return [...calls]; });
    expect(run.result).toBe('[{"orderId":7,"changeSet":{"price":1},"mode":"full"},0,0]');
    const told = await same({ replies }, save());
    expect(JSON.stringify(told.heard)).toContain('foms:change-reason-required');
    await same({ replies, page: { FomsChangeReason: { prompt: () => { throw new Error('x'); } } } }, save());
  });

  it('나눠 시공하는 주문의 도면을 답할 때까지 화면을 옮기지 않고, 화면에 남는 저장에서는 묻지 않는다', async () => {
    const calls: unknown[] = [];
    const fomsSplitAsk = async (orderId: number) => { calls.push(orderId, went.length); await nextTurn(); calls.push(went.length); };
    const ask = (step: Step): Step => async (api, page) => { calls.length = 0; await step(api, page); return [...calls]; };
    const run = await same({ page: { fomsSplitAsk } }, ask(save()));
    expect([run.result, run.went.length]).toEqual(['[7,0,0]', 1]);
    expect((await same({ page: { fomsSplitAsk } }, ask(save({ redirect: false })))).result).toBe('[]');
  });

  it('작성 중이던 새 주문은 번호를 받아 저장하고 작성 중 표시를 푼다', async () => {
    const page = { ORDER_ID: 0, __ERP_ORDER_DRAFT_MODE: true };
    const fill: Step = async (api) => { api.erpFillOrderForm({ ...order(), is_regional: false }); return api.erpSaveStructured(); };
    const run = await same({ page, replies: [{ body: { success: true, order_id: 31 } }, { body: { success: true, mutation_version: 1 } }] }, fill);
    expect(put(run)[0]).toMatchObject({ url: '/api/orders/31/structured' });
    expect(run.kept).toContain('"draft":false');
    vi.spyOn(console, 'error').mockImplementation(() => {});
    await same({ page, replies: [{ body: { success: false } }] }, fill);
    await same({ page: { ORDER_ID: 0 } }, fill);
    await same({ replies: [{ body: { success: true, draft_cleared: true } }] }, save({}, (own) => { own.__erpLastStructuredData = { meta: 'x' }; }));
  });

  it('시공자를 바꾸지 않겠다고 하면 저장하지 않는다', async () => {
    const run = await same({ confirms: [false] }, save({}, () => set('erp-construction-workers', '이영희')));
    expect(put(run)).toHaveLength(0);
  });

  it('저장한 뒤 갈 곳을 같게 고른다', async () => {
    const back = await same({ referrer: 'http://localhost/erp/measurement' }, save());
    expect(back.went).toEqual(['http://localhost/erp/measurement?focus_order=7']);
    const same7 = 'http://localhost/erp/dashboard?focus_order=7';
    expect((await same({ referrer: same7 }, save())).went).toEqual(['뒤로']);
    for (const referrer of ['http://localhost/add?key=1', 'http://localhost/edit/7', 'https://example.com/erp/dashboard', 'http://localhost/orders?page=2', 'http://localhost/orders']) await same({ referrer }, save());
    await same({ html: `${FORM}<input name="referrer" value="/erp/dashboard?tab=2">` }, save());
    await same({}, save({ redirectUrl: ' /chat ' }));
    await same({ referrer: same7 }, save({}, () => document.body.classList.add('foms-edit-pane')));
    await same({ referrer: same7 }, (api) => ['', '/a', 'http://[', same7].map((url) => api.erpNavigateAfterStructuredSave(url)));
    await same({}, (api) => ['/erp/dashboard#x', '/orders', 'https://example.com/erp/dashboard', 'http://['].flatMap((url) => [api.erpAppendFocusOrderParam(url, 3), api.erpAppendFocusOrderParam(url, 0), api.erpIsNewOrderWizardUrl(url)]));
  });

  it('입금 확인을 저장하는 중이면 끝날 때까지, 길어도 3초만 기다린다', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval', 'Date'] });
    for (const answersAt of [500, 60_000]) {
      const run = await same({ html: `${FORM}<button id="pay" class="erp-payment-confirm-btn" data-payment-type="deposit"></button>` }, async (api) => {
        vi.setSystemTime(new Date('2026-03-02T09:00:00'));
        const loaded = order();
        loaded.structured_data.meta = {};
        await api.erpLoadStructured(loaded, { deferAttachments: true });
        let finish = (): void => {};
        const usual = fetch;
        vi.stubGlobal('fetch', (url: string, options?: RequestInit) => (url.endsWith('/structured') ? usual(url, options) : new Promise((done) => { finish = () => done(new Response('{"success":false}')); })));
        const paying = api.erpTogglePayment(document.getElementById('pay')!, 'deposit');
        await nextTurn();
        const saving = api.erpSaveStructured({ redirect: false });
        const seen: number[] = [];
        for (let at = 50; at <= 3200; at += 50) {
          if (at === answersAt) finish();
          await nextTurn();
          vi.advanceTimersByTime(50);
          await nextTurn();
          seen.push(put({ asked }).length);
        }
        finish();
        await Promise.all([paying, saving]);
        return seen.indexOf(1);
      });
      expect(Number(run.result)).toBe(answersAt === 500 ? 9 : 59);
    }
  });

  it('단추를 눌러 저장할 때 누름을 막고, 저장하는 동안 단추를 잠근다', async () => {
    const run = await same({}, async (api) => {
      await api.erpLoadStructured(order(), { deferAttachments: true });
      const click = new MouseEvent('click', { cancelable: true, bubbles: true });
      const saving = api.erpSaveStructured(click);
      const busy = document.getElementById('erp-save-btn')!.outerHTML;
      return [busy, click.defaultPrevented, await saving];
    });
    expect(run.result).toContain('aria-busy');
    expect(run.html).toContain('<button id="erp-save-btn"><i>저장</i></button>');
    await same({ page: { ERP_ORDER_ENABLED: false } }, (api) => api.erpSaveStructured());
  });

  it('저장이 끝나기 전에 화면을 갈아 끼우고 같은 칸을 고쳐도 옛것과 같다', async () => {
    let finish = (): void => {};
    const step: Step = async (api) => {
      vi.stubGlobal('fetch', slow(fetch));
      await api.erpLoadStructured(order(), { deferAttachments: true });
      const first = api.erpSaveStructured({ redirect: false });
      await nextTurn();
      document.body.innerHTML = FORM;
      await api.erpLoadStructured(order(), { deferAttachments: true });
      set('erp-notes', '돌아와서 고침');
      const joined = api.erpSaveStructured({ redirect: false });
      finish();
      const results = [await first, await joined];
      return [...results, await api.erpSaveStructured({ redirect: false })];
    };
    // 첫 저장만 붙잡아 둔다. 옛것과 새것이 저마다 새로 붙잡는다.
    const slow = (usual: typeof fetch) => {
      let held: Promise<void> | null = new Promise((done) => { finish = done; });
      return async (url: string, options?: RequestInit) => {
        const response = await usual(url, options);
        const waiting = held;
        held = null;
        await waiting;
        return response;
      };
    };
    const run = await same({ replies: [{ body: { success: true, mutation_version: 6 } }, { body: { success: true, mutation_version: 7 } }] }, step);
    expect(put(run)).toHaveLength(2);
    expect(put(run)[1]!.headers['If-Match']).toBe('6');
    expect(put(run)[1]!.body).toContain('돌아와서 고침');
  });
});
