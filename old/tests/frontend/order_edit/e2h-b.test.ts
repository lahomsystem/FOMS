/** 견적 · 탭 열기 · 도면을 옛 스크립트와 새 코드로 똑같이 만져 보고, 화면 · 요청 · 알림을 견준다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import oldPage from '../../../templates/orders/edit_order.html?raw';
import { escapeHtml } from '../../../frontend/order_edit/shared/words';
import { ask } from '../../../frontend/shell/hub';
import { nextTurn } from '../support/turn';

type Which = 'old' | 'new';
type Answer = { json?: unknown; ok?: boolean; broken?: boolean };
type Answers = Record<string, Answer | undefined>;
interface Setup {
  page?: string; search?: string; answers?: Answers; before?: () => void; confirm?: boolean; noPage?: boolean;
}
type Step = () => unknown;
type Handler = (...given: unknown[]) => unknown;

const [first = '', second = ''] = [...oldPage.replace(/\r\n/g, '\n').matchAll(/<script>([\s\S]*?)<\/script>/g)].map((one) => one[1]);
const OFFERED = ['handleBlueprintSelect', 'handleBlueprintDrop', 'deleteBlueprint'];
/** 앞 절반은 e2h-a 가 견준다. 여기서는 견적부터 돌린다. */
const oldScript = `document.addEventListener('DOMContentLoaded', () => {
${first.split('// 계산기 탭: 매칭된 견적 로드')[1]}
${second}
return { ${OFFERED.join(', ')} };`;

const PAGE = `
  <div class="card" data-order-id="31" data-payment-amount="1,000원"></div>
  <button id="calculator-tab"></button><button id="blueprint-tab"></button>
  <button id="erp-order-tab"></button><button id="erp-estimate-tab"></button>
  <div id="matchedEstimatesList"></div>
  <input id="matchCustomerName" value=" 홍길동 "><button id="searchEstimatesForMatchBtn"></button>
  <div id="matchEstimatesResults" style="display: none"><div id="matchEstimatesList"></div></div>
  <div id="blueprint-preview" style="display: none"><img id="blueprint-preview-img"></div>
  <div id="blueprint-upload-area"></div><div id="blueprint-loading" style="display: none"></div>
  <div id="blueprint-upload-progress" class="d-none"><div id="blueprint-upload-progress-bar"></div></div>
  <div id="erp-order"><div class="collapse" id="fold"><input id="erp-manager"></div>
    <select id="erp-attachments-category"><option value="measurement"></option><option value="drawing"></option></select>
    <div id="erp-attachments-gallery" style="outline: red solid 1px"></div>
    <div class="collapse" id="as-fold"><div id="erp-as-drawing-panel" class="d-none"></div></div></div>`;

let log: unknown[] = [];
let oldHandlers: Record<string, Handler> = {};
let running: Which = 'old';
/** 옛 스크립트는 전역 이름으로, 새 코드는 도면 탭이 찾는 것과 같은 길로 부른다. */
const handler = (name: string): Handler | null => (running === 'old' ? oldHandlers[name] ?? null : ask<Handler>(name));

/** 견적 카드 안에서만 옛 style= 과 그 자리를 대신한 class 를 걷는다. 모양은 브라우저에서 견준다. */
function look(): string {
  const copy = document.body.cloneNode(true) as HTMLElement;
  copy.querySelectorAll('#matchedEstimatesList *, #matchEstimatesList *').forEach((one) => {
    one.removeAttribute('style');
    const names = [...one.classList].filter((name) => !name.startsWith('order-match-')).join(' ');
    if (names) one.setAttribute('class', names);
    else one.removeAttribute('class');
  });
  return copy.innerHTML.replace(/\s+/g, ' ').replace(/ ?([<>]) ?/g, '$1');
}

async function tellFetch(answers: Answers, url: string, options?: RequestInit): Promise<unknown> {
  const body = options?.body;
  const sent = body instanceof FormData ? [...body].map(([name, value]) => [name, (value as File).name]) : body instanceof File ? body.name : body;
  log.push(['요청', url, options?.method ?? 'GET', options?.headers, sent]);
  const answer = answers[`${options?.method ?? 'GET'} ${url}`] ?? { json: { success: false } };
  if (answer.broken) throw new Error('끊김');
  return { ok: answer.ok ?? true, json: () => Promise.resolve(answer.json) };
}

function panels(name: string): unknown {
  return { getOrCreateInstance: (one: Element, options?: unknown) => ({ show: () => log.push([name, one.id, options]) }) };
}

function dress(setup: Setup): void {
  document.body.innerHTML = `${setup.page ?? PAGE}${setup.noPage ? '' : '<div id="edit-order-page"></div>'}`;
  vi.stubGlobal('location', {
    search: setup.search ?? '', pathname: '/edit/31', origin: 'http://x',
    get href() { return 'http://x/edit/31'; }, set href(url: string) { log.push(['이동', url]); },
  });
  vi.stubGlobal('fetch', (url: string, options?: RequestInit) => tellFetch(setup.answers ?? {}, url, options));
  vi.stubGlobal('alert', (text: string) => log.push(['알림', text]));
  vi.stubGlobal('confirm', (text: string) => { log.push(['물음', text]); return setup.confirm ?? true; });
  vi.stubGlobal('bootstrap', { Tab: panels('탭'), Collapse: panels('접기') });
  vi.stubGlobal('ORDER_ID', 31);
  vi.stubGlobal('USE_DIRECT_UPLOAD', false);
  vi.stubGlobal('compressImageFile', undefined);
  vi.stubGlobal('uploadWithProgress', undefined);
  vi.stubGlobal('__erpLastStructuredData', { meta: { wdc_estimate_id: '7' } });
  setup.before?.();
}

async function turnOn(which: Which): Promise<void> {
  const ready: EventListener[] = [];
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((name: string, listener: EventListenerOrEventListenerObject) => {
    if (name === 'DOMContentLoaded' && typeof listener === 'function') ready.push(listener);
  });
  if (which === 'old') {
    oldHandlers = new Function('ORDER_ID', 'escapeHtml', oldScript)(31, escapeHtml) as Record<string, Handler>;
  } else {
    vi.resetModules();
    const parts = [
      (await import('../../../frontend/order_edit/page/matched-estimates')).startMatchedEstimates,
      (await import('../../../frontend/order_edit/page/estimate-search')).startEstimateSearch,
      (await import('../../../frontend/order_edit/page/open-tab')).startOpenTab,
      (await import('../../../frontend/order_edit/page/blueprint')).startBlueprint,
    ];
    ready.length = 0;
    parts.forEach((start) => start());
  }
  spy.mockRestore();
  ready.forEach((run) => run(new Event('DOMContentLoaded')));
}

async function settle(): Promise<void> {
  for (let turn = 0; turn < 6; turn += 1) await nextTurn();
}

async function record(which: Which, setup: Setup, steps: Step[]): Promise<string[]> {
  log = [];
  running = which;
  dress(setup);
  await turnOn(which);
  await settle();
  const seen = [JSON.stringify(log), look()];
  for (const step of steps) {
    log = [];
    await step();
    await settle();
    seen.push(JSON.stringify([log, window.__erpLastStructuredData]), look());
  }
  return seen;
}

async function same(setup: Setup, steps: Step[]): Promise<string> {
  const old = await record('old', setup, steps);
  expect(await record('new', setup, steps)).toEqual(old);
  return old.join('\n');
}

const q = (id: string): HTMLElement => {
  const found = document.getElementById(id);
  if (!found) throw new Error(`없는 요소: ${id}`);
  return found;
};
const opened = (id: string, event = 'shown.bs.tab') => (): void => { q(id).dispatchEvent(new Event(event)); };
const press = (selector: string) => (): void => { document.querySelector<HTMLElement>(selector)?.click(); };
const wait = (time: number) => (): void => { vi.advanceTimersByTime(time); };

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  vi.spyOn(console, 'error').mockImplementation((...told) => { log.push(['오류 기록', told[0]]); });
  vi.spyOn(console, 'log').mockImplementation(() => undefined);
  vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(function (this: Element, how) { log.push(['내려가기', this.id, how]); });
  vi.spyOn(HTMLElement.prototype, 'focus').mockImplementation(function (this: HTMLElement, how) { log.push(['짚기', this.id, how]); });
  HTMLElement.prototype.animate = function (this: HTMLElement, ...how: unknown[]) { log.push(['반짝', this.id, how]); return {} as Animation; };
});
afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

const LIST = 'GET /api/wdcalculator/order-estimates/31';
const FULL = {
  id: 7, customer_name: '홍길동 <b>', created_at: '2026-01-02', estimate_data: {
    totalBasePrice: 1000000.4, totalAdditionalPrice: 200000, totalPrice: 1, coupon_discount: 50000, shipping_cost: 30000, shipping_included: true,
    notes: ' 첫 줄 \n\n<둘째>', estimates: [
      { productName: '장 & 롱', widthMm: 2400.6, totalPrice: 900000, notes: '비고 하나\n \n비고 둘', options: [{ name: '서랍', quantity: 2, price: 5000 }, { name: '<거울>', price: 7000 }, {}] },
      { displayName: '따로 적은 것', productName: '숨는 이름', widthMm: 1, totalPrice: 100, options: [] },
    ],
  },
};
const money = (data: object): object => ({ id: 8, customer_name: '김철수', created_at: '', estimate_data: data });
const shown = (json: unknown): Setup => ({ answers: { [LIST]: { json } } });

it('다른 화면에 끼워 넣은 주문서에서는 움직이지 않는다', async () => {
  const [first, ...rest] = await record('new', { noPage: true, search: '?open=erp-order&focus=assignee' }, [
    opened('calculator-tab'), opened('blueprint-tab'), press('#searchEstimatesForMatchBtn'), wait(2000),
  ]);
  expect(first).toBe('[]');
  expect(rest.filter((one) => one.startsWith('[')).every((one) => one.startsWith('[[],'))).toBe(true);
  expect(OFFERED.map((name) => ask(name))).toEqual([null, null, null]);
});

describe('매칭된 견적', () => {
  it('모든 줄이 있는 견적', async () => {
    const seen = await same(shown({ success: true, estimates: [FULL, money({})], order_payment: { amount: '300,000', label: '받은 돈 <b>' } }), [opened('calculator-tab')]);
    for (const text of ['견적서 #7', '× 2 = 총10,000원', '배송비:', '1,180,000원', '최종 금액에 포함됨', '880,000원', '견적 상세 내역이 없습니다.']) expect(seen).toContain(text);
  });
  it.each([
    { totalBasePrice: 500, shipping_cost: 40 }, { totalBasePrice: 5000, shipping_cost: 40, shipping_included: false, notes: 'ㄱ' }, { totalBasePrice: 5000, totalAdditionalPrice: 5 },
  ])('배송비 · 쿠폰이 있고 없고 %j', async (data) => {
    await same(shown({ success: true, estimates: [money(data)] }), [opened('calculator-tab')]);
  });
  it.each([
    { order_payment: { amount: 0, payment_amount: '2천 500' } }, { order_payment: { deposit_amount: 700 } }, { order_payment: { amount: 9, deposit_amount: 700 } },
    { order_payment: { amount: { raw: '88원' } } }, { order_payment: '6,000' }, { order_payment: 77 }, { order_payment_amount: 66, order_payment_label: '계약금' },
    { order_payment: { label: '이름만' } }, {},
  ])('이미 낸 돈 %j', async (payment) => {
    await same(shown({ success: true, estimates: [money({ totalBasePrice: 3000 })], ...payment }), [opened('calculator-tab')]);
  });
  it('낸 돈이 어디에도 없으면 줄이 빠진다', async () => {
    const page = '<button id="calculator-tab"></button><div id="matchedEstimatesList"></div>';
    await same({ page, ...shown({ success: true, estimates: [money({}), money({ totalBasePrice: 5 })] }) }, [opened('calculator-tab')]);
  });
  it.each<Answer>([{ json: { success: true } }, { json: { success: true, estimates: [] } }, { json: { success: false } }, { broken: true }])('견적이 없거나 못 불러온다 %j', async (answer) => {
    await same({ answers: { [LIST]: answer } }, [opened('calculator-tab')]);
  });
  it('수정하러 간다', async () => {
    const seen = await same(shown({ success: true, estimates: [FULL] }), [opened('calculator-tab'), press('.edit-estimate-from-order-btn')]);
    expect(seen).toContain('/wdcalculator?estimate_id=7&order_id=31');
  });
  it('번호 없는 단추', async () => {
    const strip = (): void => { document.querySelectorAll('#matchedEstimatesList [data-estimate-id]').forEach((one) => one.removeAttribute('data-estimate-id')); };
    const seen = await same(shown({ success: true, estimates: [FULL] }), [opened('calculator-tab'), strip, press('.edit-estimate-from-order-btn'), press('.unmatch-estimate-from-order-btn')]);
    expect(seen.split('견적 ID를 찾을 수 없습니다.')).toHaveLength(3);
  });
  const UNMATCH = 'POST /api/wdcalculator/unmatch-order';
  it.each<[Answer, boolean, string | undefined]>([
    [{ json: { success: true } }, true, '7'], [{ json: { success: true } }, true, '9'], [{ json: { success: true } }, true, undefined], [{ json: { success: true } }, false, '7'],
    [{ json: { success: false } }, true, '7'], [{ json: { success: false, message: '안 됨' } }, true, '7'], [{ broken: true }, true, '7'],
  ])('매칭을 푼다 %j %s %s', async (answer, confirm, held) => {
    const before = (): void => { vi.stubGlobal('__erpLastStructuredData', held ? { meta: { wdc_estimate_id: held } } : undefined); };
    const seen = await same({ confirm, before, answers: { [LIST]: { json: { success: true, estimates: [FULL] } }, [UNMATCH]: answer } }, [opened('calculator-tab'), press('.unmatch-estimate-from-order-btn')]);
    expect(seen).toContain('매칭을 해제할까요');
  });
});

describe('견적 찾아 매칭하기', () => {
  const SEARCH = `GET /api/wdcalculator/search-estimates?customer_name=${encodeURIComponent('홍길동')}`;
  const MATCH = 'POST /api/wdcalculator/match-order';
  it.each<Answer>([
    { json: { success: true, estimates: [FULL, money({ totalPrice: 1234 })] } }, { json: { success: true, estimates: [] } }, { json: { success: false } }, { json: { success: false, message: '안 됨' } }, { broken: true },
  ])('찾은 답 %j', async (answer) => {
    await same({ answers: { [SEARCH]: answer } }, [press('#searchEstimatesForMatchBtn')]);
  });
  it('이름을 비우면 찾지 않는다', async () => {
    const empty = (): void => { (q('matchCustomerName') as HTMLInputElement).value = '  '; };
    expect(await same({ before: empty }, [press('#searchEstimatesForMatchBtn')])).toContain('고객명을 입력해주세요.');
  });
  it.each<Answer>([{ json: { success: true } }, { json: { success: false } }, { json: { success: false, message: '안 됨' } }, { broken: true }])('매칭한 답 %j', async (answer) => {
    const answers = { [SEARCH]: { json: { success: true, estimates: [FULL] } }, [MATCH]: answer, [LIST]: { json: { success: true, estimates: [FULL] } } };
    const seen = await same({ answers }, [press('#searchEstimatesForMatchBtn'), press('.match-estimate-to-order-btn')]);
    expect(seen).toContain('match-order');
  });
});

describe('주소에 적힌 탭 열기', () => {
  const ON = [wait(300), opened('erp-order-tab'), wait(200), wait(280), wait(170), wait(1400), wait(7000)];
  it.each(['', '?open=calculator', '?open=erp-estimate&focus=assignee', '?open=erp-order', '?open=erp-order&focus=other', '?open=erp-order&focus=%20assignee%20',
    '?open=erp-order&focus=attachments', '?open=erp-order&focus=attachments&category=Drawing', '?open=erp-order&focus=attachments&category=as&x=1', '?open=erp-order&focus=attachments&category=none',
    '?open=erp-order&focus=as-drawing'])('%s', async (search) => {
    await same({ search }, ON);
  });
  it.each(['active', 'show', ''])('탭이 열렸다는 알림이 없을 때 %s', async (name) => {
    const before = (): void => { if (name) q('erp-order').classList.add(name); };
    const seen = await same({ search: '?open=erp-order&focus=assignee', before }, [wait(649), wait(1), wait(280)]);
    expect(seen.includes('반짝')).toBe(name !== '');
  });
  it('이미 편 자리의 담당자 칸과 새 담당자 칸', async () => {
    const search = '?open=erp-order&focus=assignee';
    await same({ search, before: () => q('fold').classList.add('show') }, ON);
    await same({ search, before: () => { q('erp-order').insertAdjacentHTML('beforeend', '<button id="erp-manager-entry"></button>'); } }, ON);
    await same({ search, before: () => q('erp-manager').remove() }, ON);
  });
  it('사진 자리가 없으면 다음 자리로 간다', async () => {
    const search = '?open=erp-order&focus=attachments&category=drawing';
    await same({ search, before: () => q('erp-attachments-gallery').remove() }, ON);
    await same({ search, before: () => { q('erp-attachments-gallery').remove(); q('erp-attachments-category').remove(); } }, ON);
  });
  it('AS 도면은 보일 때까지 기다리고, 접힌 자리를 펴고 내려간다', async () => {
    const show = (): void => { q('erp-as-drawing-panel').classList.remove('d-none'); };
    const fold = (): void => { q('as-fold').classList.add('show'); opened('as-fold', 'shown.bs.collapse')(); };
    const search = '?open=erp-order&focus=as-drawing';
    expect(await same({ search }, [wait(299), wait(1), wait(400), show, wait(200), fold, wait(200)])).toContain('is-notif-focus');
    await same({ search, before: () => q('as-fold').classList.add('show') }, [wait(300 + 200 * 28), show, wait(200), wait(200)]);
    await same({ search }, [wait(300 + 200 * 29), show, wait(9000)]);
  });
  it('탭이나 화면 도구가 없어도 멈추지 않는다', async () => {
    await same({ search: '?open=erp-order', before: () => { vi.stubGlobal('bootstrap', undefined); } }, ON);
    await same({ search: '?open=erp-order', before: () => q('erp-order-tab').remove() }, [wait(7000)]);
    await same({ search: '?open=erp-order&focus=assignee', before: () => { vi.stubGlobal('bootstrap', { Tab: panels('탭') }); } }, ON);
  });
});

describe('도면', () => {
  const PATH = '/api/orders/31/blueprint';
  const HAS: Answers = { [`GET ${PATH}`]: { json: { success: true, url: 'http://x/a.png' } } };
  const file = (type = 'image/png', size = 3): File => {
    const made = new File(['abc'], '도면.png', { type });
    Object.defineProperty(made, 'size', { value: size });
    return made;
  };
  const call = (name: string, ...given: unknown[]): unknown => handler(name)?.(...given);
  const choose = (one?: File) => (): unknown => call('handleBlueprintSelect', { target: { files: one ? [one] : [] } });
  const drop = (one?: File) => (): unknown => call('handleBlueprintDrop', {
    preventDefault: () => log.push('막음'), stopPropagation: () => log.push('멈춤'), currentTarget: q('blueprint-upload-area'), dataTransfer: { files: one ? [one] : [] },
  });

  it.each<Answer>([{ json: { success: true, url: 'http://x/a.png' } }, { json: { success: true } }, { json: { success: false, url: 'http://x/b.png' } }, { broken: true }])('불러오기 %j', async (answer) => {
    await same({ answers: { [`GET ${PATH}`]: answer } }, [opened('blueprint-tab')]);
  });
  it('고르거나 끌어다 놓는다', async () => {
    const answers = { ...HAS, [`POST ${PATH}`]: { json: { success: true } } };
    expect(await same({ answers }, [choose(file()), choose(), drop(file()), drop(), drop(file('text/plain')), choose(file('image/png', 50 * 1024 * 1024 + 1)), choose(file('image/png', 50 * 1024 * 1024))])).toContain('도면이 업로드되었습니다.');
  });
  it.each<Answer>([{ json: { success: false } }, { json: { success: false, message: '안 됨' } }, { broken: true }])('올리기에 실패한다 %j', async (answer) => {
    expect(await same({ answers: { ...HAS, [`POST ${PATH}`]: answer } }, [choose(file())])).toContain('도면 업로드');
  });
  it.each(['줄인다', '못 줄인다'])('올리기 전에 %s', async (how) => {
    const before = (): void => {
      vi.stubGlobal('compressImageFile', async (one: File, options: unknown) => {
        log.push(['줄이기', one.name, options]);
        if (how === '못 줄인다') throw new Error();
        return new File(['a'], '작은.jpg', { type: 'image/jpeg' });
      });
    };
    await same({ before, answers: { [`POST ${PATH}`]: { json: { success: true } } } }, [choose(file())]);
  });
  it('얼마나 올렸는지 보여 준다', async () => {
    let finish: (reply: unknown) => void = () => undefined;
    const before = (): void => {
      vi.stubGlobal('uploadWithProgress', (url: string, form: FormData, { onProgress }: { onProgress: (percent: number) => void }) => {
        log.push([url, (form.get('file') as File).name]);
        onProgress(40);
        return new Promise((resolve) => { finish = resolve; });
      });
    };
    expect(await same({ before }, [choose(file()), () => finish({ success: true })])).toContain('40%');
  });
  const SESSION = 'POST /api/upload/session';
  const ready = { json: { success: true, upload_url: 'http://store/put', key: 'k1' } };
  it.each<Answers>([
    { [SESSION]: ready, 'PUT http://store/put': {}, [`POST ${PATH}/complete`]: { json: { success: true } } },
    { [SESSION]: ready, 'PUT http://store/put': {}, [`POST ${PATH}/complete`]: { json: { success: false, message: '안 됨' } } },
    { [SESSION]: ready, 'PUT http://store/put': { ok: false } }, { [SESSION]: ready, 'PUT http://store/put': { broken: true } },
    { [SESSION]: { ok: false, json: ready.json } }, { [SESSION]: { json: { success: true } } }, { [SESSION]: { json: { success: false } } }, { [SESSION]: { broken: true } },
  ])('저장소로 바로 올린다 %j', async (answers) => {
    const before = (): void => { vi.stubGlobal('USE_DIRECT_UPLOAD', true); };
    await same({ before, answers: { ...HAS, [`POST ${PATH}`]: { json: { success: true } }, ...answers } }, [choose(file()), choose(file(''))]);
  });
  it.each<[Answer, boolean]>([[{ json: { success: true } }, true], [{ json: { success: true } }, false], [{ json: { success: false } }, true], [{ json: { success: false, message: '안 됨' } }, true], [{ broken: true }, true]])('지운다 %j %s', async (answer, confirm) => {
    expect(await same({ confirm, answers: { ...HAS, [`DELETE ${PATH}`]: answer } }, [() => call('deleteBlueprint', 31)])).toContain('도면을 삭제하시겠습니까?');
  });
});
