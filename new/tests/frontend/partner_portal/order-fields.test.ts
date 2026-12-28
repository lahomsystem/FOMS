import { afterEach, expect, onTestFinished, test, vi } from 'vitest';
import modalTemplate from '../../../templates/partner_portal/partials/address_modal.html?raw';
import { openProductPicker } from '../../../frontend/partner_portal/items/product-picker';
import { bindFields } from '../../../frontend/partner_portal/order_entry/fields';
import { need, press, settled, textOf, textsOf } from '../support/screen';
import { cut, json, startServer } from '../support/server';
import type { Reply } from '../support/server';

vi.mock('../../../frontend/partner_portal/items/product-picker', () => ({ openProductPicker: vi.fn() }));

const SEARCH = 'GET /address/search';
const COUNTS = 'GET /calendar';
const TRY_LATER = '주소를 찾지 못했습니다. 잠시 뒤 다시 해 주세요.';
const MODAL = '#ppAddressModal';
const QUERY = '[data-pp-address-query]';
const DETAIL = '[data-pp-address-detail]';
const RESULTS = '[data-pp-address-results]';
const STATUS = '[data-pp-address-status]';
const APPLY = '[data-pp-address-apply]';

const modal = (): string => modalTemplate.replace(/\{#[\s\S]*?#\}/g, '').replace(/\{\{ url_for[^}]*\}\}/, '/address/search');

const FORM = `<input id="ppAddress" value="강변로 1"><button data-pp-sheet-open="ppAddressModal"></button>
  <div class="erp-calc-field"><input data-k="product_name" value="신발장"><button data-pp-product-pick></button></div>`;

function open(body = FORM): HTMLElement {
  const root = document.createElement('main');
  root.innerHTML = body;
  document.body.append(root);
  // 문서에 거는 듣기는 시험이 끝나도 남으므로, 떼어 두고 다음 시험에 끼어들지 못하게 한다.
  const add = vi.spyOn(document, 'addEventListener');
  onTestFinished(() => {
    add.mock.calls.forEach(([type, listener]) => document.removeEventListener(type, listener));
    root.remove();
  });
  bindFields();
  return root;
}

function type(root: ParentNode, selector: string, value: string, event = 'input'): string {
  const input = need<HTMLInputElement>(root, selector);
  input.value = value;
  input.dispatchEvent(new Event(event, { bubbles: true }));
  return input.value;
}

const valueOf = (root: ParentNode, selector: string): string => need<HTMLInputElement>(root, selector).value;

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); vi.mocked(openProductPicker).mockReset(); });

const phones: [string, string][] = [
  ['01000000000', '010-0000-0000'], ['0200000000', '02-0000-0000'], ['0310000000', '031-000-0000'], ['0100', '0100'], ['', ''],
];

test.each(phones)('연락처 "%s" 는 "%s" 로 고쳐 적는다', (typed, shown) => {
  const root = open('<input id="tel" data-pp-phone>');
  expect(type(root, '#tel', typed)).toBe(shown);
});

test('메모가 붙은 연락처는 수동입력이 켜져 그대로 남고, 끄면 다시 고쳐 적는다', () => {
  const root = open('<input id="tel" data-pp-phone value="01000000000 (현관)"><input type="checkbox" id="telManual">');
  const manual = need<HTMLInputElement>(root, '#telManual');
  expect(manual.checked).toBe(true);
  expect(type(root, '#tel', '01000000000 (현관)', 'blur')).toBe('01000000000 (현관)');
  manual.checked = false;
  manual.dispatchEvent(new Event('change'));
  expect(valueOf(root, '#tel')).toBe('010-0000-0000');
});

test('시간은 고른 말을 그대로 넣고, 직접 입력이면 빈 글자 칸을 보인다', () => {
  const root = open(`<select data-pp-time-select="at"><option value=""></option><option>오전</option><option value="__direct__"></option></select>
    <input id="at" class="d-none">`);
  const input = need<HTMLInputElement>(root, '#at');
  type(root, 'select', '오전', 'change');
  expect([input.value, input.classList.contains('d-none')]).toEqual(['오전', true]);
  type(root, 'select', '__direct__', 'change');
  expect([input.value, input.classList.contains('d-none'), document.activeElement === input]).toEqual(['', false, true]);
});

const names = (value: unknown): string => {
  const box = document.createElement('div');
  box.setAttribute('data-pp-product-names', typeof value === 'string' ? value : JSON.stringify(value));
  return FORM + box.outerHTML;
};
const TREE = [{ label: '수납', groups: [{ label: '현관', items: ['신발장'] }] }];

test('묶음이 하나도 없으면 분류가 있어도 고를 것이 없다고 본다', () => {
  const root = open(names({ groups: [], tree: TREE }));
  need(root, '[data-pp-product-pick]').click();
  expect(openProductPicker).not.toHaveBeenCalled();
});

test('분류가 있으면 제품 고르기 창을 열고, 고른 이름을 칸에 넣어 알린다', () => {
  const root = open(names({ groups: [{ label: '수납', items: ['신발장'] }], tree: TREE }));
  const heard = vi.fn();
  root.addEventListener('input', heard);
  need(root, '[data-pp-product-pick]').click();
  const [options] = vi.mocked(openProductPicker).mock.calls[0]!;
  expect(options).toMatchObject({ tree: TREE, current: '신발장' });
  options.onPick('붙박이장');
  expect(valueOf(root, '[data-k="product_name"]')).toBe('붙박이장');
  expect(heard).toHaveBeenCalledTimes(1);
});

const plain: [string, unknown, object][] = [
  ['이름만 있으면 글인 것만 한 줄로', ['신발장', '', 3], { topItems: [{ value: '신발장', text: '신발장' }], groups: [] }],
  ['묶음이 있으면 묶음째', { groups: [{ label: '수납', items: ['신발장'] }, { label: '빈 묶음' }] },
    { topItems: [], groups: [{ label: '수납', items: [{ value: '신발장', text: '신발장' }] }, { label: '빈 묶음', items: [] }] }],
];

test.each(plain)('분류가 없으면 함께 쓰는 고르기 창을 연다: %s', (_, given, shown) => {
  const openSingle = vi.fn();
  vi.stubGlobal('ErpSpecPicker', { openSingle });
  const root = open(names(given));
  need(root, '[data-pp-product-pick]').click();
  expect(openSingle).toHaveBeenCalledTimes(1);
  expect(openSingle.mock.calls[0]![0]).toMatchObject({ title: '제품 선택', anchor: need(root, '.erp-calc-field'), current: '신발장', ...shown });
});

test.each([['깨진 목록', '{'], ['빈 목록', []], ['목록이 아닌 것', 3]])('%s 이면 단추가 아무 일도 안 한다', (_, given) => {
  const openSingle = vi.fn();
  vi.stubGlobal('ErpSpecPicker', { openSingle });
  need(open(names(given)), '[data-pp-product-pick]').click();
  expect(openSingle).not.toHaveBeenCalled();
});

interface Options { locale: string; onReady?(d: unknown, s: string, fp: object): void; onDayCreate?(d: unknown, s: string, fp: object, el: Element): void }

function calendar() {
  const fp = { open: vi.fn(), redraw: vi.fn(), currentYear: 2026, currentMonth: 2, formatDate: (day: string) => day };
  const make = Object.assign(vi.fn((_input: Element, _options: Options) => fp), { l10ns: { ko: {} } });
  vi.stubGlobal('flatpickr', make);
  return { fp, make };
}

test('날짜 칸에 한글 달력을 붙이고, 달력 단추로도 연다', () => {
  const { fp, make } = calendar();
  const root = open('<input id="day" data-pp-date><button data-pp-date-open="day"></button>');
  expect(make.mock.calls).toEqual([[need(root, '#day'), { dateFormat: 'Y-m-d', allowInput: true, disableMobile: true, locale: 'ko' }]]);
  need(root, 'button').click();
  expect(fp.open).toHaveBeenCalledTimes(1);
});

test('달력을 싣지 못했으면 글자 칸으로 남는다', () => {
  expect(() => open('<input id="day" data-pp-date><button data-pp-date-open="day"></button>')).not.toThrow();
});

test('희망 시공일 달력은 달마다 한 번 건수를 받아 날짜에 적는다', async () => {
  const { fp, make } = calendar();
  const server = startServer();
  server.on(COUNTS, () => json({ success: true, data: { days: { '2026-03-02': { count: 3, amount: '12만' }, '2026-03-03': { count: 0 } } } }));
  open('<input id="day" data-pp-date data-pp-date-counts="/calendar">');
  const options = make.mock.calls[0]![1];
  options.onReady!([], '', fp);
  options.onReady!([], '', fp);
  await settled();
  expect(server.sentTo(COUNTS).map(({ query }) => query)).toEqual([{ month: '2026-03' }]);
  expect(fp.redraw).toHaveBeenCalledTimes(1);
  const draw = (dateObj: string): string => {
    const cell = Object.assign(document.createElement('span'), { dateObj });
    options.onDayCreate!([], '', fp, cell);
    return cell.innerHTML;
  };
  expect(['2026-03-02', '2026-03-03', '2026-03-04'].map(draw)).toEqual(['<span class="pp-fp-count">3건 12만</span>', '', '']);
});

test('건수를 받지 못한 달은 다시 볼 때 또 받는다', async () => {
  const { fp, make } = calendar();
  const server = startServer();
  server.on(COUNTS, () => cut);
  open('<input id="day" data-pp-date data-pp-date-counts="/calendar">');
  for (let i = 0; i < 2; i += 1) { make.mock.calls[0]![1].onReady!([], '', fp); await settled(); }
  expect(server.sentTo(COUNTS)).toHaveLength(2);
});

const PLACES = [{ road_address_name: '강변로 2', building_name: '가온빌딩', region_3depth_name: '가온동' }, { address_name: '가온동 3' }, {}];
const found: Reply = () => json({ success: true, results: PLACES });

/** 주소 창을 열어 찾는다. */
async function look(reply: Reply = found, query = '강변로') {
  const server = startServer();
  server.on(SEARCH, reply);
  const root = open(FORM + modal());
  const sheet = need(root, MODAL);
  sheet.hidden = false;
  need(root, '[data-pp-sheet-open]').click();
  const opened = valueOf(root, QUERY);
  await settled();
  type(root, QUERY, query);
  await press(root, '[data-pp-address-search]');
  return { root, sheet, server, opened };
}

test('주소 창은 지금 주소로 열리고, 찾은 곳을 고르면 상세주소와 함께 칸에 들어간다', async () => {
  const { root, sheet, server, opened } = await look();
  expect(opened).toBe('강변로 1');
  expect(server.requests.map(({ query }) => query)).toEqual([{ q: '강변로', size: '10' }]);
  expect(textsOf(root, `${RESULTS} button`)).toEqual(['강변로 2, 가온빌딩가온빌딩 · 가온동', '가온동 3', '-']);
  expect(textOf(root, STATUS)).toBe('3건 찾았습니다. 주소를 고르고 상세주소를 넣은 뒤 "입력"을 눌러 주세요.');
  need(root, `${RESULTS} button:nth-child(2)`).click();
  need(root, `${RESULTS} button`).click();
  expect(Array.from(root.querySelectorAll(`${RESULTS} button`), (row) => row.classList.contains('active'))).toEqual([true, false, false]);
  need<HTMLInputElement>(root, DETAIL).value = ' 101호 ';
  const heard = vi.fn();
  need(root, '#ppAddress').addEventListener('input', heard);
  need(root, APPLY).click();
  expect([valueOf(root, '#ppAddress'), sheet.hidden, heard.mock.calls.length]).toEqual(['강변로 2, 가온빌딩 101호', true, 1]);
});

test('아무것도 고르지 않으면 넣지 않고, 상세주소만 적으면 그것만 넣는다', async () => {
  const { root, sheet } = await look();
  need(root, APPLY).click();
  expect([textOf(root, STATUS), sheet.hidden]).toEqual(['주소를 고르거나 상세주소를 넣어 주세요.', false]);
  need<HTMLInputElement>(root, DETAIL).value = '뒷문';
  need(root, APPLY).click();
  expect(valueOf(root, '#ppAddress')).toBe('뒷문');
});

const misses: [string, Reply, string][] = [
  ['찾은 곳이 없음', () => json({ success: true, results: [] }), '찾은 주소가 없습니다. 검색어를 바꿔 보세요.'],
  ['까닭이 있는 거절', () => json({ success: false, message: '검색어가 짧습니다.' }), '검색어가 짧습니다.'],
  ['까닭이 없는 거절', () => json({ success: false }), TRY_LATER],
  ['끊김', () => cut, TRY_LATER],
];

test.each(misses)('주소를 못 찾으면 까닭을 적는다: %s', async (_, reply, said) => {
  const { root } = await look(reply);
  expect([textOf(root, STATUS), need(root, RESULTS).children.length]).toEqual([said, 0]);
});

test('Enter 로도 찾고, 빈 검색어로는 묻지 않으며, 다시 열면 비워지고, 바깥을 누르면 닫힌다', async () => {
  const { root, sheet, server } = await look(found, ' ');
  expect(server.requests).toHaveLength(0);
  type(root, QUERY, '강변로');
  const enter = new KeyboardEvent('keydown', { key: 'Enter', cancelable: true });
  need(root, QUERY).dispatchEvent(enter);
  await settled();
  expect([enter.defaultPrevented, server.requests.length]).toEqual([true, 1]);
  need(root, `${RESULTS} button`).click();
  await press(root, '[data-pp-sheet-open]');
  expect([valueOf(root, QUERY), textOf(root, STATUS), need(root, RESULTS).children.length]).toEqual(['강변로 1', '', 0]);
  expect(document.activeElement).toBe(need(root, QUERY));
  need(root, APPLY).click();
  expect(valueOf(root, '#ppAddress')).toBe('강변로 1');
  need(root, '.modal-body').click();
  expect(sheet.hidden).toBe(false);
  sheet.click();
  expect(sheet.hidden).toBe(true);
});
