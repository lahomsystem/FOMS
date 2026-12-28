/** 새 주문 화면의 칸을 옛 스크립트와 새 시작 파일로 똑같이 만져 보고, 남은 화면을 견준다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import oldPageRaw from '../../../templates/orders/add_order.html?raw';
import basic from '../../../templates/order_new/add/plain_basic.html?raw';
import options from '../../../templates/order_new/add/plain_options.html?raw';
import schedule from '../../../templates/order_new/add/plain_schedule.html?raw';
import regional from '../../../templates/order_new/add/plain_regional.html?raw';

type Which = 'old' | 'new';
type Step = () => void;
interface Setup { before?: Step; action?: string; config?: string }
type Values = Record<string, unknown>;

/** 윈도우에서 받은 파일은 줄 끝이 달라 여러 줄 칸의 값이 달라진다. */
const plain = (text: string): string => text.replace(/\r\n/g, '\n');
const oldPage = plain(oldPageRaw);
const oldScripts = [...oldPage.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((found) => found[1] ?? '');
const forms: Record<Which, string> = {
  old: /<input type="hidden" name="create_mode"[\s\S]*?(?=<footer)/.exec(oldPage)?.[0] ?? '',
  new: plain(`<input type="hidden" name="create_mode" value="LEGACY">${basic}${options}${schedule}${regional}`),
};
const GLOBALS = ['ORDER_ID', 'ERP_ORDER_ENABLED', 'USE_DIRECT_UPLOAD', '__ERP_ORDER_DRAFT_MODE', '__ERP_DRAFT_ENDPOINT'];
const START = new Date(2026, 0, 3, 4, 5);
const CONFIG = 'data-erp-order-enabled="true" data-use-direct-upload="false"';
const everywhere = (): Values => window as never;

const q = (id: string): HTMLInputElement => {
  const found = document.querySelector<HTMLInputElement>(`#${id}`);
  if (!found) throw new Error(`없는 요소: ${id}`);
  return found;
};
const type = (id: string, value: string, event = 'input'): void => {
  q(id).value = value;
  q(id).dispatchEvent(new Event(event, { bubbles: true }));
};
const pick = (id: string, value: string): void => type(id, value, 'change');
const check = (id: string, on: boolean): void => {
  q(id).checked = on;
  q(id).dispatchEvent(new Event('change', { bubbles: true }));
};
const click = (id: string): void => { q(id).dispatchEvent(new MouseEvent('click', { bubbles: true })); };
const send = (): void => { q('addOrderForm').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })); };

function draw(which: Which, { action = '/add', config = CONFIG }: Setup): void {
  const form = forms[which].replace(/\{#[\s\S]*?#\}|\{%[\s\S]*?%\}/g, '')
    .replace('{{ current_company().default_orderer }}', '라홈').replace(/\{\{[\s\S]*?\}\}/g, '');
  document.body.innerHTML = `<button id="erp-order-tab"></button><form id="addOrderForm" action="${action}">${form}</form>
    <input id="erp-received-date"><input id="erp-received-time"><div id="erp-order-config" ${config}></div>`;
}

/** 숨기는 방법(스타일 · 클래스)이 아니라 숨었는지만 적는다. */
const isHidden = (one: HTMLElement): boolean => one.style.display === 'none' || one.classList.contains('d-none');
const classes = (one: Element): string => [...one.classList].filter((name) => name !== 'd-none').join(' ');

function look(): string {
  const all = [...document.body.querySelectorAll<HTMLElement>('*')].map((one) => {
    const { name, value, checked } = one as HTMLInputElement;
    return [one.tagName, one.id, classes(one), isHidden(one), one.style.height, name, value, checked];
  });
  return JSON.stringify([all, GLOBALS.map((name) => everywhere()[name])]);
}

async function turnOn(which: Which): Promise<void> {
  const ready: EventListener[] = [];
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((name: string, listener: EventListenerOrEventListenerObject) => {
    if (name === 'DOMContentLoaded' && typeof listener === 'function') ready.push(listener);
  });
  if (which === 'old') {
    oldScripts.forEach((script) => { (0, eval)(script); });
  } else {
    vi.resetModules();
    await import('../../../frontend/order_new/add-main');
  }
  spy.mockRestore();
  expect(ready).toHaveLength(which === 'old' ? 2 : 1);
  ready.forEach((run) => run(new Event('DOMContentLoaded')));
}

/** 켜자마자와 할 일마다, 요소마다 이름 · 값 · 보임 · 높이를 적는다. */
async function record(which: Which, setup: Setup, steps: Step[]): Promise<string[]> {
  vi.setSystemTime(START);
  GLOBALS.forEach((name) => { everywhere()[name] = '아직'; });
  draw(which, setup);
  setup.before?.();
  await turnOn(which);
  const seen = [look()];
  for (const step of steps) {
    step();
    seen.push(look());
  }
  return seen;
}

async function same(setup: Setup, steps: Step[]): Promise<string[]> {
  const old = await record('old', setup, steps);
  const made = await record('new', setup, steps);
  made.forEach((seen, at) => expect(seen, `${at}번째`).toBe(old[at]));
  expect(made).toHaveLength(steps.length + 1);
  return old;
}
/** 옛것과 견준 뒤, 할 일마다 정말 무언가 바뀌었는지도 본다. */
async function sameAndMoves(setup: Setup, steps: Step[]): Promise<void> {
  expect(new Set(await same(setup, steps)).size).toBe(steps.length + 1);
}

beforeEach(() => {
  vi.useFakeTimers({ now: START });
  vi.spyOn(HTMLElement.prototype, 'scrollHeight', 'get').mockImplementation(function (this: HTMLElement) {
    return 20 + (this as HTMLTextAreaElement).value.length;
  });
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  window.history.replaceState(null, '', '/');
});

it('처음 열면 접수일과 시각을 쓰는 사람의 시계로 채운다', async () => {
  await same({ before: () => { q('received_date').value = '2020-01-01'; } }, []);
  expect([q('received_date').value, q('received_time').value]).toEqual(['2026-01-03', '04:05']);
  expect(isHidden(q('options_direct_group'))).toBe(true);
  expect(isHidden(q('regional_fields'))).toBe(true);
});

it('칸을 고치면 온라인 옵션 글의 제 줄만 바뀐다', async () => {
  await sameAndMoves({}, [
    () => type('customer_name', '홍길동'),
    () => type('phone', '010-0000-0000'),
    () => type('address', ' 서울 어딘가 1 \n2층'),
    () => type('measurement_date', '2026-02-03'),
    () => type('measurement_date', ''),
    () => type('scheduled_date', '2026-11-30'),
    () => { type('scheduled_date', ''); type('phone', '010-1111-1111'); },
    () => pick('measurement_time_select', '오전'),
    () => pick('measurement_time_select', '__direct__'),
    () => type('measurement_time', '14:30'),
    () => pick('measurement_time_select', '종일'),
    () => type('customer_name', ''),
  ]);
});

it.each([
  '고객명 : 하나\n고객명: 둘\n연락처:1\n주   소:2\n시간:3\n실측일:', '아무 줄도 없음', '', ' 고객명 : 앞에 빈칸', '고객명 없음\n고객명:셋:넷',
])('옵션 글을 사람이 고쳐도 같다 — %j', async (text) => {
  await same({ before: () => { q('options_online').value = text; } }, [
    () => type('customer_name', '이영희'), () => type('phone', '1'), () => type('address', '\n둘째 줄'),
    () => pick('measurement_time_select', '오후'), () => type('measurement_date', '2026-02-03'), () => type('scheduled_date', ''),
  ]);
});

describe('옵션 적는 방식', () => {
  it.each(['online', 'direct'])('%s 로 열고 바꾼다', async (way) => {
    const seen = await same({ before: () => { q('option_type').value = way; q('notes').value = '비고'; } }, [
      () => pick('option_type', 'direct'),
      () => { q('direct_quote').value = '긴 견적'; q('direct_color').value = '흰색'; q('notes').value = '비고를 더 적음'; },
      () => pick('option_type', 'online'),
      () => { q('direct_color').value = '검정'; q('direct_quote').value = '고침'; },
      () => pick('option_type', 'direct'),
      () => click('restore_direct_options_btn'),
    ]);
    expect(seen[seen.length - 1]).toContain('"direct_color","흰색"');
  });

  it.each([true, false])('모두 지울지 묻고 되돌린다(%s)', async (yes) => {
    const ask = vi.fn(() => yes);
    vi.stubGlobal('confirm', ask);
    await same({ before: () => { q('direct_quote').value = '견적'; q('direct_misc').value = '기타'; } }, [
      () => click('restore_direct_options_btn'),
      () => click('clear_direct_options_btn'),
      () => click('restore_direct_options_btn'),
    ]);
    expect(ask.mock.calls).toEqual([['직접 입력된 모든 옵션 내용을 지우시겠습니까?'], ['직접 입력된 모든 옵션 내용을 지우시겠습니까?']]);
  });
});

it('결제금액에 쉼표를 찍는다', async () => {
  await same({}, ['1234567', '0012', '가1나2,345원', '원', '', '0'].map((value) => () => type('payment_amount', value)));
});

it.each(['/add', '/add_order'])('저장을 누를 때 실측시간과 결제금액 — 양식 주소 %s', async (action) => {
  const seen = await same({ action }, [
    () => type('payment_amount', '1234567'),
    () => pick('measurement_time_select', '오전'), send, send,
    () => pick('measurement_time_select', '__direct__'), () => type('measurement_time', '14:30'), send,
  ]);
  expect(seen[3]?.includes('measurement_time_hidden_for_submit')).toBe(action === '/add_order');
});

it('지방 주문 칸을 펼치고, 협력사 시공이면 발송 확인을 보여 준다', async () => {
  await sameAndMoves({}, [
    () => check('is_regional', true),
    () => pick('construction_type', '협력사 시공'),
    () => { check('regional_cargo_sent', true); check('regional_construction_info_sent', true); },
    () => pick('construction_type', '하우드 시공'),
    () => { pick('construction_type', '협력사 시공'); check('regional_cargo_sent', true); check('measurement_completed', true); },
    () => check('is_regional', false),
  ]);
});

describe('주문서 탭', () => {
  it('누르고 0.1초 뒤 빈칸만 채운다', async () => {
    await same({}, [
      () => click('erp-order-tab'), () => vi.advanceTimersByTime(99), () => vi.advanceTimersByTime(1),
      () => { q('erp-received-date').value = '2025-12-31'; q('erp-received-time').value = ''; },
      () => { vi.advanceTimersByTime(60_000); click('erp-order-tab'); vi.advanceTimersByTime(100); },
    ]);
    expect(q('erp-received-date').value).toBe('2025-12-31');
    expect(q('erp-received-time').value).toBe('04:06');
  });

  it.each([['?open=erp-order', 1], ['?open=erp', 0], ['', 0]])('주소 "%s" 로 열면 탭을 여는 횟수는 %i', async (query, times) => {
    const shown: string[] = [];
    vi.stubGlobal('bootstrap', { Tab: class { constructor(private readonly button: Element) {} show(): void { shown.push(this.button.id); } } });
    window.history.replaceState(null, '', `/add${query}`);
    await same({}, []);
    expect(shown).toEqual(Array(times * 2).fill('erp-order-tab'));
  });

  it.each([
    'data-erp-order-enabled="true" data-use-direct-upload="true"', 'data-erp-order-enabled="false" data-use-direct-upload="false"',
    'data-erp-order-enabled="" data-use-direct-upload=""', 'data-erp-order-enabled="{" data-use-direct-upload="null"', '',
  ])('주문서 스크립트가 읽는 값 — %s', async (config) => {
    await same({ config }, []);
    expect(everywhere()).toMatchObject({ ORDER_ID: 0, __ERP_ORDER_DRAFT_MODE: true, __ERP_DRAFT_ENDPOINT: '/api/orders/erp/draft' });
  });
});
