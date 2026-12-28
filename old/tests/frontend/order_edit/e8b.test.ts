/** 옛 스크립트 다섯 개와 새 코드를 같은 화면에서 돌려 견준다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import driftScript from '../../../static/js/orders/as-drift-banner.js?raw';
import onlyScript from '../../../static/js/orders/erp-construction-only.js?raw';
import itemScript from '../../../static/js/orders/erp-item-construction-done.js?raw';
import measureScript from '../../../static/js/orders/erp-measure-done.js?raw';
import sameScript from '../../../static/js/orders/erp-same-customer-notice.js?raw';
import { nextTurn } from '../support/turn';

vi.mock('../../../frontend/order_edit/shared/save', async (load) => ({
  ...(await load<Record<string, unknown>>()),
  erpSaveStructured: (options: unknown) => Reflect.get(window, 'erpSaveStructured')(options),
}));
vi.mock('../../../frontend/order_edit/panels/push-confirm', () => ({
  erpHasPriorChannelPush: (kind: string) => Reflect.get(window, 'erpHasPriorChannelPush')(kind),
  erpPromptChannelPushResendNote: (kind: string) => Reflect.get(window, 'erpPromptChannelPushResendNote')(kind),
}));

const KINDS = {
  measure: { old: measureScript, load: async () => (await import('../../../frontend/order_edit/panels/measure-done')).startMeasureDone },
  item: { old: itemScript, load: async () => (await import('../../../frontend/order_edit/panels/construction-done')).startConstructionDone },
  drift: { old: driftScript, load: async () => (await import('../../../frontend/order_edit/panels/as-drift')).startAsDrift },
  same: { old: sameScript, load: async () => (await import('../../../frontend/order_edit/panels/same-customer')).startSameCustomer },
  only: { old: onlyScript, load: async () => (await import('../../../frontend/order_edit/panels/construction-only')).startConstructionOnly },
};
const MARKS = ['__FOMS_ERP_MEASURE_DONE_BOUND', '__FOMS_ITEM_DONE_BOUND', '__fomsItemDoneObserver',
  '__FOMS_AS_DRIFT_BANNER_BOUND', '__fomsErpConstructionOnly', 'FomsItemConstructionDone', 'FomsReasonSheet',
  '__ERP_ORDER_DRAFT_MODE', '__erpLastStructuredData', '_erpConstructionDatePicker', 'bootstrap'];

/** 답 하나. 글이면 JSON 이 아닌 답, null 이 아닌 객체면 JSON 답, Error 면 끊김. */
type Answer = Record<string, unknown> | string | Error | { http: number; body: unknown };

interface World {
  answers?: Record<string, Answer[]>;
  confirm?: boolean[];
  prompt?: (string | null)[];
  page?: Record<string, unknown>;
  loading?: boolean;
}

interface Desk {
  log: unknown[];
  shot: () => void;
  settle: () => Promise<void>;
  /** 본문을 새것으로 바꾸고 다시 붙인다. */
  swap: (html: string) => Promise<void>;
  ready: () => void;
}

function reply(answer: Answer): Response {
  if (answer instanceof Error) throw answer;
  if (typeof answer === 'string') return new Response(answer, { headers: { 'Content-Type': 'text/html' } });
  const coded = 'http' in answer;
  return new Response(JSON.stringify(coded ? answer.body : answer), {
    status: coded ? (answer.http as number) : 200,
    headers: { 'Content-Type': 'application/json' },
  });
}

function fakes(world: World, log: unknown[]): void {
  const answers = new Map(Object.entries(world.answers ?? {}).map(([k, v]) => [k, [...v]]));
  vi.stubGlobal('fetch', async (url: string, options: RequestInit = {}) => {
    log.push(['fetch', url, options.method, options.credentials, options.headers, options.body]);
    const queue = [...answers].find(([part]) => url.includes(part))?.[1];
    return reply(queue?.shift() ?? { success: true });
  });
  vi.stubGlobal('location', {
    origin: 'http://localhost', reload: () => log.push(['reload']),
    set href(url: string) { log.push(['go', url]); },
  });
  const say = [...world.confirm ?? []];
  const typed = [...world.prompt ?? []];
  vi.stubGlobal('confirm', (text: string) => { log.push(['confirm', text]); return say.shift() ?? true; });
  vi.stubGlobal('alert', (text: string) => { log.push(['alert', text]); });
  vi.stubGlobal('prompt', (text: string, fill: string) => { log.push(['prompt', text, fill]); return typed.shift() ?? null; });
  vi.spyOn(console, 'warn').mockImplementation((...words) => { log.push(['warn', words[0]]); });
  Object.entries(world.page ?? {}).forEach(([k, v]) => Reflect.set(window, k, v));
  if (world.loading) vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading');
}

let heard: [string, EventListenerOrEventListenerObject][] = [];

function clear(): void {
  heard.forEach(([type, fn]) => document.removeEventListener(type, fn));
  heard = [];
  MARKS.forEach((name) => Reflect.deleteProperty(window, name));
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  document.body.innerHTML = '';
}

async function play(kind: keyof typeof KINDS, side: 'old' | 'new', html: string, world: World, steps: (desk: Desk) => unknown) {
  clear();
  const log: unknown[] = [];
  const add = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((type: string, fn: EventListenerOrEventListenerObject) => {
    heard.push([type, fn]);
    add(type, fn);
  });
  vi.useFakeTimers({ now: new Date(2026, 2, 5, 9, 0, 0), toFake: ['Date'] });
  fakes(world, log);
  document.body.innerHTML = html;
  vi.resetModules();
  const start = side === 'old' ? new Function(KINDS[kind].old) as () => void : await KINDS[kind].load();
  start();
  const settle = async () => { for (let i = 0; i < 8; i += 1) await nextTurn(); };
  const shot = () => {
    const values = [...document.querySelectorAll<HTMLInputElement>('input, select, textarea')].map((el) => [el.id, el.value]);
    log.push(['shot', document.body.innerHTML, values]);
  };
  await settle();
  shot();
  await steps({
    log, shot, settle,
    swap: async (next) => { document.body.innerHTML = next; start(); await settle(); },
    ready: () => { document.dispatchEvent(new Event('DOMContentLoaded')); },
  });
  await settle();
  shot();
  return log;
}

async function same(kind: keyof typeof KINDS, html: string, world: World, steps: (desk: Desk) => unknown) {
  const before = await play(kind, 'old', html, world, steps);
  const after = await play(kind, 'new', html, world, steps);
  expect(after).toEqual(before);
  return after;
}

const q = <T extends Element = HTMLElement>(selector: string) => document.querySelector(selector) as T;
const click = (selector: string) => q(selector).click();
const count = (log: unknown[], name: string) => log.filter((row) => (row as unknown[])[0] === name).length;
const type = (selector: string, value: string, event = 'change') => {
  q<HTMLInputElement>(selector).value = value;
  q(selector).dispatchEvent(new Event(event));
};

afterEach(clear);

describe('실측 끝', () => {
  const html = `<div id="erp-items">
    <div class="erp-item-row"><input data-erp="product_name" value="붙박이장"><input data-erp="spec_width" value=""></div>
    <div class="erp-item-row"><input data-erp="product_name" value="신발장"><input data-erp="spec_width" value="900"></div>
    <div class="erp-item-row"><input data-erp="product_name" value="장롱"></div>
    <div class="erp-item-row"><input data-erp="product_name" value=" "></div></div>
    <button data-erp-action-fold-toggle aria-controls="fold" aria-expanded="false"><span data-erp-action-fold-count></span></button>
    <div id="fold" data-erp-action-fold-body hidden><div data-erp-send-trace="fold"></div></div>
    <button data-erp-measure-done data-order-id="12"><b id="in">끝</b></button>`;
  const page = (more: Record<string, unknown> = {}) => ({
    erpAppendFocusOrderParam: (url: string, id: string) => `${url}?focus_order=${id}`,
    erpSaveStructured: async () => ({ success: true }),
    erpHasPriorChannelPush: () => false,
    erpPromptChannelPushResendNote: async () => null,
    erpRunChannelPush: async (_btn: unknown, kind: string, state: unknown) => { document.title = JSON.stringify([kind, state]); return true; },
    erpSendTraceModel: () => ({ chips: [0, 0, ...document.querySelectorAll('[data-erp-send-trace] i')] }),
    ...more,
  });
  const ok = { '/quest/approve': [{ success: true, auto_transitioned: true }] };
  const run = async (desk: Desk) => { click('#in'); await desk.settle(); desk.log.push(['title', document.title]); document.title = ''; };

  it('접고 펴고 발송 수를 센다', async () => {
    const log = await same('measure', html, { page: page() }, async (desk) => {
      click('[data-erp-action-fold-toggle]');
      desk.shot();
      click('[data-erp-action-fold-toggle]');
      q('[data-erp-send-trace="fold"]').appendChild(document.createElement('i'));
    });
    expect(JSON.stringify(log)).toContain('발송 3');
    expect(JSON.stringify(log)).toContain('발송 2');
  });
  it('세는 일이 안 되면 숫자를 감추고, 문서를 읽는 중이면 다 읽은 뒤에 센다', async () => {
    await same('measure', html, { page: page({ erpSendTraceModel: () => { throw new Error('x'); } }) }, () => undefined);
    await same('measure', html, { page: page({ erpSendTraceModel: () => null }) }, () => undefined);
    await same('measure', html, { page: page(), loading: true }, (desk) => { desk.shot(); desk.ready(); });
  });
  it('저장하고 넘기고 보낸 뒤 대시보드로 간다', async () => {
    const log = await same('measure', html, { page: page(), answers: ok }, run);
    expect(JSON.stringify(log)).toContain('/erp/dashboard?focus_order=12');
    await same('measure', html, { page: page({ erpRunChannelPush: async () => undefined }), answers: ok }, run);
    await same('measure', html, { page: page({ erpRunChannelPush: undefined }), answers: ok }, run);
  });
  it('묻는 창에서 그만두거나 저장이 안 되면 넘기지 않는다', async () => {
    await same('measure', html, { page: page(), confirm: [false] }, run);
    await same('measure', html, { page: page({ erpSaveStructured: async () => null }) }, run);
  });
  it('보낸 적이 있으면 바뀐 내용을 먼저 묻는다', async () => {
    await same('measure', html, { page: page({ erpHasPriorChannelPush: () => true }) }, run);
    await same('measure', html, { page: page({ erpHasPriorChannelPush: () => true, erpPromptChannelPushResendNote: async () => '치수 변경' }), answers: ok }, run);
  });
  it.each<[string, Answer]>([
    ['거절', { success: false, message: '권한 없음', code: 'NO' }],
    ['까닭 없는 거절', { success: false }],
    ['단계가 안 넘어감', { success: true }],
    ['로그인 끝남', { http: 401, body: undefined }],
    ['못 읽는 답', '<html>'],
  ])('넘기기가 실패하면 알리고 멈춘다: %s', async (_name, answer) => {
    const log = await same('measure', html, { page: page(), answers: { '/quest/approve': [answer] } }, run);
    expect(count(log, 'alert')).toBe(1);
  });
});

describe('제품마다 시공 끝', () => {
  const cfg = JSON.stringify({ order_id: 7, can_undo: true, records: [{ uid: 'a', name: '붙박이장', label: '3/5 시공 끝' }, { uid: 'b' }, {}] });
  const html = `<div class="card"><div id="erp-items" data-item-construction-done='${cfg}'>
    <div class="erp-item-row" data-item-uid="a"><div>머리</div><div>몸</div></div>
    <div class="erp-item-row" data-item-uid="b"></div></div></div>`;
  const undo = '[data-uid="a"]';
  const long = 'x'.repeat(201);
  const sheetPage = (givens: string[], seen: unknown[]) => ({
    FomsReasonSheet: {
      open: (options: { onSubmit: (code: string, detail: string) => void } & Record<string, unknown>) => {
        const box = q<HTMLTextAreaElement>('[data-foms-reason-detail]');
        void Promise.resolve().then(() => {
          // 앞서 적은 글은 창을 연 다음에 채운다.
          seen.push([options.title, options.actionLabel, options.reasons, options.detailLabel, options.requireDetail, box.value]);
          const given = givens.shift();
          if (given !== undefined) options.onSubmit('', given);
        });
      },
    },
  });
  const sheet = `${html}<div data-foms-reason-sheet><textarea data-foms-reason-detail></textarea></div>`;

  it('줄을 달고, 줄이 새로 생기거나 화면을 갈면 다시 단다', async () => {
    const log = await same('item', html, {}, async (desk) => {
      q('[data-item-uid="b"]').innerHTML = '<span>새 줄</span>';
      await desk.settle();
      desk.shot();
      document.body.innerHTML = html;
      document.dispatchEvent(new Event('foms:main-content-swapped'));
      await desk.settle();
      desk.shot();
      await desk.swap(html);
    });
    expect(JSON.stringify(log)).toContain('3/5 시공 끝');
    await same('item', html, { loading: true }, (desk) => { desk.shot(); desk.ready(); });
    await same('item', '<div id="erp-items" data-item-construction-done="{"></div>', {}, () => undefined);
  });
  it('사유 창으로 묻고, 길면 적은 글을 채워 다시 묻는다', async () => {
    const shown: unknown[][] = [];
    for (const side of ['old', 'new'] as const) {
      const seen: unknown[] = [];
      shown.push(seen);
      await play('item', side, sheet, { page: sheetPage([long, ' 잘못 눌렀어요 '], seen) }, async (desk) => {
        click(undo);
        await desk.settle();
        expect(seen).toHaveLength(2);
        expect(JSON.stringify(seen[1])).toContain(long);
        expect(count(desk.log, 'reload')).toBe(1);
        expect(JSON.stringify(desk.log)).toContain('잘못 눌렀어요');
        expect(count(desk.log, 'alert')).toBe(1);
      });
    }
    expect(shown[1]).toEqual(shown[0]);
    const once = async (side: 'old' | 'new') => play('item', side, sheet, { page: sheetPage(['까닭'], []) }, () => click(undo));
    expect(await once('new')).toEqual(await once('old'));
  });
  it('되돌릴 수 없게 바뀌었으면 눌러도 묻지 않는다', async () => {
    const log = await same('item', html, { prompt: ['까닭'] }, () => {
      q('#erp-items').setAttribute('data-item-construction-done', cfg.replace('"can_undo":true', '"can_undo":false'));
      click(undo);
    });
    expect(count(log, 'prompt')).toBe(0);
  });
  it.each<[string, (string | null)[]]>([
    ['그만둠', [null]], ['빈 글', ['  ']], ['길다가 그만둠', [long, null]], ['적음', [' 까닭 ']],
  ])('사유 창이 없으면 입력 창으로 묻는다: %s', async (_name, prompt) => {
    await same('item', html, { prompt }, () => click(undo));
  });
  it.each<[string, Answer]>([
    ['거절', { success: false, error: '안 됩니다' }], ['메시지', { success: false, message: '권한' }],
    ['못 읽는 답', '<html>'], ['끊김', new Error('끊김')],
  ])('되돌리기가 실패하면 단추를 되살린다: %s', async (_name, answer) => {
    await same('item', html, { prompt: ['까닭'], answers: { '/undo': [answer] } }, () => click(undo));
  });
  it('보내는 동안 다시 누르면 한 번만 보낸다', async () => {
    const log = await same('item', html, { prompt: ['까닭', '까닭'] }, () => { click(undo); q(undo).removeAttribute('disabled'); click(undo); });
    expect(count(log, 'fetch')).toBe(1);
  });
});

describe('AS 기준 일정 띠', () => {
  const html = (state: string, date: string) => `<div class="foms-as-drift-banner" data-as-order-id="31" data-ref-current-date="${date}" data-drift-state="${state}">
    <button class="js-as-banner-drift-relink">다시</button><button class="js-as-banner-drift-ack">확인</button>
    <button class="js-as-banner-drift-unlink">해제</button><span data-as-drift-banner-msg></span></div>`;
  it.each([
    ['relink', 'both_moved', '2026-03-09', true], ['relink', 'both_moved', '2026-03-09', false], ['relink', 'ref_moved', '', true],
    ['ack', 'ref_moved', '2026-03-09', true], ['unlink', 'ref_moved', '', true], ['unlink', 'ref_moved', '', false],
  ])('%s %s "%s" %s', async (which, state, date, yes) => {
    await same('drift', html(state, date), { confirm: [yes] }, () => click(`.js-as-banner-drift-${which}`));
  });
  it.each<[string, Answer]>([
    ['거절', { success: false, message: '안 됩니다' }], ['까닭 없음', { success: false }], ['로그인 화면', '<html>'],
    ['빈 답', ''], ['500', { http: 500, body: { success: true } }], ['끊김', new Error('')],
  ])('실패하면 띠에 적는다: %s', async (_name, answer) => {
    for (const part of ['update_order_field', 'schedule-link']) {
      await same('drift', html('ref_moved', '2026-03-09'), { answers: { [part]: [answer] } }, () => click('.js-as-banner-drift-relink'));
    }
  });
  it('옛 스크립트가 이미 듣고 있으면 겹쳐 듣지 않는다', async () => {
    await same('drift', html('ref_moved', ''), { page: { __FOMS_AS_DRIFT_BANNER_BOUND: true } }, () => click('.js-as-banner-drift-relink'));
  });
  it('알림 칸이 없으면 알림 창을 쓰고, 화면을 갈아도 한 번만 보낸다', async () => {
    const bare = html('ref_moved', '2026-03-09').replace('<span data-as-drift-banner-msg></span>', '');
    const log = await same('drift', bare, {}, async (desk) => { await desk.swap(bare); click('.js-as-banner-drift-relink'); });
    expect(count(log, 'fetch')).toBe(2);
  });
});

describe('같은 손님의 진행 중 주문', () => {
  const html = (more = '') => `<div id="erp-same-customer-notice" class="visually-hidden" data-lookup-url="/find" data-order-id="5" ${more}></div>
    <input id="erp-customer-phone" value=""><input id="erp-address" value=""><div id="erpAddressSearchModal"></div><div id="other"></div>`;
  const found = {
    success: true,
    data: { more: 2, orders: [
      { order_id: 9, stage_label: '생산', construction_dates: ['2026-03-07', '모름'], address: '서울', url: '/edit/9' },
      { order_id: 10 }] },
  };
  const page = { __ERP_ORDER_DRAFT_MODE: true };
  const phone = async (desk: Desk, value = '010-0000-0000', event = 'blur') => { type('#erp-customer-phone', value, event); await desk.settle(); };
  it('같은 자리에서 다시 불러도 같은 값은 다시 묻지 않는다', async () => {
    const log = await play('same', 'new', html(), { page }, async (desk) => {
      await phone(desk);
      (await KINDS.same.load())();
      await phone(desk);
    });
    expect(count(log, 'fetch')).toBe(1);
  });
  const closed = (selector: string) => q(selector).dispatchEvent(new Event('hidden.bs.modal', { bubbles: true }));

  it('칸을 벗어나면 묻고 그린다. 같은 값은 다시 묻지 않고, 비우면 감춘다', async () => {
    const log = await same('same', html(), { page, answers: { '/find': [found] } }, async (desk) => {
      await phone(desk);
      desk.shot();
      await phone(desk, '010-0000-0000', 'change');
      await phone(desk, '');
    });
    expect(count(log, 'fetch')).toBe(1);
    expect(JSON.stringify(log)).toContain('시공 3/7, 모름');
  });
  it('주소 찾기 창이 닫힐 때와 복사로 왔을 때 본다', async () => {
    const copy = 'data-copy-arrival="true" data-copy-phone=" 010-1 " data-copy-address="부산"';
    await same('same', html(copy), { page, answers: { '/find': [found, { success: true }] } }, async (desk) => {
      q<HTMLInputElement>('#erp-address').value = '대구';
      closed('#other');
      await desk.settle();
      desk.shot();
      closed('#erpAddressSearchModal');
    });
  });
  it.each<[string, Answer]>([
    ['403', { http: 403, body: {} }], ['로그인 화면', '<html>'], ['실패', { success: false }],
    ['500', { http: 500, body: found }], ['끊김', new Error('끊김')], ['JSON 이 아니라고 적힌 답', JSON.stringify(found)],
  ])('못 받으면 감춘다: %s', async (_name, answer) => {
    await same('same', html(), { page, answers: { '/find': [found, answer, found] } }, async (desk) => {
      await phone(desk);
      await phone(desk, '1');
      desk.shot();
      await phone(desk, '2');
    });
  });
  it('등록된 주문이거나 자리가 없으면 묻지 않는다', async () => {
    await same('same', html(), {}, (desk) => phone(desk));
    await same('same', '<input id="erp-customer-phone">', { page }, (desk) => phone(desk));
    await same('same', html().replace('data-lookup-url="/find"', ''), { page }, (desk) => phone(desk));
  });
  it('화면을 갈면 처음부터 다시 본다. 창 듣기는 겹치지 않는다', async () => {
    for (const side of ['old', 'new'] as const) {
      const log = await play('same', side, html(), { page, answers: { '/find': [found, found] } }, async (desk) => {
        await phone(desk);
        await desk.swap(html());
        await phone(desk);
        type('#erp-customer-phone', '010-2');
      });
      expect(count(log, 'fetch')).toBe(3);
    }
    const log = await play('same', 'new', html(), { page }, async (desk) => {
      await desk.swap(html());
      q<HTMLInputElement>('#erp-address').value = '대전';
      closed('#erpAddressSearchModal');
    });
    expect(count(log, 'fetch')).toBe(1);
  });
  it('화면을 갈기 전에 물은 답은 새 자리에 그리지 않는다', async () => {
    let free: (value: Response) => void = () => undefined;
    await play('same', 'new', html(), { page }, async (desk) => {
      vi.stubGlobal('fetch', () => new Promise<Response>((done) => { free = done; }));
      await phone(desk);
      await desk.swap(html());
      free(reply(found));
      await desk.settle();
      expect(q('#erp-same-customer-notice').textContent).toBe('');
    });
  });
});

describe('출고팀의 시공일 · 시공시간', () => {
  const html = (dates: string[], attr = 'true') => `<div class="card"><div id="erp-order-config" data-erp-construction-only="${attr}" data-order-id="8" data-erp-construction-dates='${JSON.stringify(dates)}'></div>
    <input id="name"><button id="erp-save-btn">저장</button><a class="nav-link"><button id="tab">탭</button></a><div contenteditable="true">글</div>
    <input id="erp-construction-date"><div class="col-md-6"><select id="erp-construction-time-select"><option value=""></option><option value="오전">오전</option><option value="__direct__">직접</option><option value="밤">밤</option></select></div></div>`;
  const two = ['2026-03-01', '2026-03-09'];
  const save = async (desk: Desk, date: string, time = '오전') => {
    type('#erp-construction-date', date);
    q<HTMLSelectElement>('#erp-construction-time-select').value = time;
    desk.shot();
    click('#erp-construction-only-save');
    desk.shot();
    await desk.settle();
    desk.shot();
  };
  const changed = (desk: Desk) => document.addEventListener('foms:change-reason-required', (e) => desk.log.push(['event', (e as CustomEvent).detail]));

  it('다른 칸을 잠그고 저장 단추를 단다. 새로 생긴 칸도 잠근다', async () => {
    await same('only', html(two), {}, async () => { q('.card').insertAdjacentHTML('beforeend', '<div><textarea></textarea></div>'); });
    await same('only', html(['2026-03-01']), { loading: true }, (desk) => { desk.shot(); desk.ready(); });
    await same('only', html(two, 'false'), {}, () => undefined);
    await same('only', html(two), {}, (desk) => desk.swap(html(two)));
  });
  it.each<[string, string[], string, string]>([
    ['날 없음', two, '', '오전'], ['여러 날', ['2026-03-01'], '2026-03-02, 2026-03-03', '오전'],
    ['나눈 주문에서 새 날 둘', two, '2026-03-02, 2026-03-03', ''], ['새 날 하나', two, '2026-03-01, 2026-03-09, 2026-03-12', ''],
    ['한 날을 옮김', two, '2026-03-01, 2026-03-12', '종일'], ['앞 날을 옮김', two, '2026-03-09, 2026-03-12', ''], ['시간만', two, '2026-03-01, 2026-03-09', '오전'],
    ['못 고르는 시간', ['2026-03-01'], '2026-03-02', '밤'], ['지난 날뿐', ['2026-03-01', '2026-03-02'], '2026-03-04', ''],
  ])('저장할 값을 고른다: %s', async (_name, dates, date, time) => {
    await same('only', html(dates), {}, (desk) => save(desk, date, time));
  });
  it('저장한 뒤 날 목록을 다시 맞추고 바꾼 까닭을 묻게 한다', async () => {
    const done = { success: true, data: { date: '2026-03-12', time: '오전', split: true, all_construction_dates: ['2026-03-09', '2026-03-12'], change_reason_required: true, change_set: 'c1' } };
    const log = await same('only', html(two), { answers: { schedule: [done, { success: true, data: { date: '2026-03-13', all_construction_dates: ['2026-03-13'] } }] } }, async (desk) => {
      changed(desk);
      await save(desk, '2026-03-01, 2026-03-12');
      await save(desk, '2026-03-12, 2026-03-13');
    });
    expect(count(log, 'event')).toBe(1);
  });
  it('달력이 있으면 달력에 날을 넘긴다', async () => {
    const done = { success: true, data: { date: '2026-03-12', all_construction_dates: two, split: false } };
    const seen: string[] = [];
    const picker = { setDate: (dates: string[]) => { seen.push(dates.join('|')); } };
    await same('only', html(two), { page: { _erpConstructionDatePicker: picker }, answers: { schedule: [done] } }, (desk) => save(desk, '2026-03-01, 2026-03-12'));
    expect(seen).toEqual(['2026-03-01|2026-03-09', '2026-03-01|2026-03-09']);
  });
  it.each<[string, Answer]>([
    ['거절', { success: false, error: '안 됩니다' }], ['까닭 없음', { success: false }], ['못 읽는 답', '<html>'], ['끊김', new Error('x')],
  ])('저장이 안 되면 알린다: %s', async (_name, answer) => {
    await same('only', html(two), { answers: { schedule: [answer] } }, (desk) => save(desk, '2026-03-12'));
  });
});
