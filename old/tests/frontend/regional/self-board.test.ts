/** 자가실측 주문판이 옛 스크립트와 같은 화면을 그리고 같은 요청을 같은 차례로 보내는지 견준다. */

import { readFileSync } from 'node:fs';
import { beforeEach, describe, expect, it, onTestFinished, vi } from 'vitest';
import { need, plainHtml } from '../support/screen';
import { cut, json, page, startServer } from '../support/server';
import type { Reply } from '../support/server';

const read = (path: string): string => readFileSync(path, 'utf8').replace(/\r\n/g, '\n');
const PAGE = read('templates/measurement/self_measurement_dashboard.html');
const SCRIPT_AT = PAGE.indexOf('<script>');
const OLD_PAGE = PAGE.slice(SCRIPT_AT + '<script>'.length, PAGE.indexOf('</script>', SCRIPT_AT));
const OLD_BUTTONS = ['complete-order', 'drawing-transfer'].map((name) => read(`static/js/measurement/${name}-btn.js`));
/** 옛 스크립트가 window 에 거는 이름. 새 코드를 돌리기 전에 지운다. */
const HUNG = [...Array.from(OLD_PAGE.matchAll(/^function (\w+)/gm), ([, name]) => name as string),
  '__FOMS_COMPLETE_ORDER_BTN_BOUND', '__FOMS_DRAWING_TRANSFER_BTN_BOUND'];

const OPTIONS = ['RECEIVED', 'MEASURED', 'SCHEDULED', 'AS_RECEIVED', 'AS_COMPLETED', 'COMPLETED']
  .map((code) => `<option value="${code}"> ${code} 상태 </option>`).join('');
let order = 0;
/** 옛 템플릿의 화면. 묶음마다 주문이 하나씩 있고 번호는 1(진행) · 2(설치 예정) · 3(AS) · 4(완료)다. */
const BOARD = plainHtml(PAGE.slice(PAGE.indexOf('<div class="erp-pro self-measurement-dashboard">'), SCRIPT_AT)
  .replace(/\{\{ assignable_status_options\(.*?\) \}\}/g, OPTIONS)
  .replace(/\{\{ drawing_transfer_control\(.*?\) \}\}/g, '<button type="button" class="js-drawing-transfer" data-order-id="{{ order.id }}">도면</button>')
  .replace(/\{\{ complete_order_control\(.*?\) \}\}/g, '<button type="button" class="js-complete-order" data-order-id="{{ order.id }}">완료</button>')
  .replace(/onclick="openBlueprintViewer\((.*?)\)"/g, 'data-regional-blueprint="$1"')
  .replace('onclick="toggleCompletedOrders()"', 'data-regional-fold')
  .replace(/\{% for order in|\{\{ order\.id \}\}/g, (found) => {
    if (!found.startsWith('{%')) return String(order);
    order += 1;
    return found;
  }));

const STATUS = 'POST /api/update_regional_status';
const FIELD = 'POST /api/update_order_field';
const MEMO = 'POST /api/update_regional_memo';
const APPROVE = 'POST /api/orders/1/quest/approve';
const yes: Reply = () => json({ success: true });
const no: Reply = () => json({ success: false, message: '고칠 수 없습니다.' });
const SAVES = { [STATUS]: yes, [FIELD]: yes, [MEMO]: yes };

let happened: unknown[];

beforeEach(() => {
  vi.useFakeTimers();
  onTestFinished(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    localStorage.clear();
    document.body.replaceChildren();
  });
});

interface Scene {
  replies?: Record<string, Reply>;
  search?: string;
  agree?: boolean;
  /** 지난번에 접거나 펼쳐 둔 묶음. */
  kept?: Record<string, string>;
  act?: () => void;
}

const log = (...line: unknown[]): void => { happened.push(line); };

/** 두 쪽을 같은 자리에서 시작하고, 일어난 일을 한 줄로 이어 적는다. */
function reset({ replies = SAVES, search = '', agree = true, kept = {} }: Scene): void {
  happened = [];
  document.body.innerHTML = BOARD;
  need(document, '.self-measurement-dashboard').dataset.searchQuery = search;
  window.history.replaceState(null, '', '/self_measurement_dashboard');
  localStorage.clear();
  for (const [section, state] of Object.entries(kept)) localStorage.setItem(`memo_state_${section}`, state);
  const server = startServer();
  for (const [route, reply] of Object.entries(replies)) server.on(route, reply);
  const send = globalThis.fetch;
  vi.stubGlobal('fetch', (url: string, init: RequestInit) => {
    log('요청', url, init.method, init.headers, init.body);
    return send(url, init);
  });
  vi.stubGlobal('bootstrap', { Toast: class { show(): void { log('알림 띄움', need(document, '.toast-body').textContent); } } });
  vi.stubGlobal('alert', (text: string) => log('알림', text));
  vi.stubGlobal('confirm', (text: string) => { log('물음', text); return agree; });
  vi.stubGlobal('openBlueprintViewer', (id: number) => log('도면', id));
  vi.spyOn(window.location, 'reload').mockImplementation(() => log('새로 읽기', window.location.hash));
  vi.spyOn(console, 'error').mockReset().mockImplementation(() => undefined);
  vi.spyOn(console, 'log').mockImplementation(() => undefined);
  vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(function scroll(this: Element) { log('옮겨 감', this.getAttribute('data-order-id')); });
  vi.spyOn(HTMLTextAreaElement.prototype, 'scrollHeight', 'get').mockImplementation(function tall(this: HTMLTextAreaElement) { return 20 + this.value.length * 5; });
}

function forgetOld(): void {
  for (const name of HUNG) Reflect.deleteProperty(globalThis, name);
}

/** 옛 스크립트를 돌린다. 문서에 단 것은 시험이 거둘 수 있게 신호를 붙이고, onclick 은 대신 이어 준다. */
function startOld(leaving: AbortSignal, search: string): void {
  forgetOld();
  const listen = document.addEventListener.bind(document);
  const ready: (() => void)[] = [];
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((kind: string, act: unknown) => {
    if (kind === 'DOMContentLoaded') ready.push(act as () => void);
    else listen(kind, act as EventListener, { signal: leaving });
  });
  (0, eval)(OLD_PAGE.replace("{{ (search_query or '')|tojson }}", JSON.stringify(search)));
  OLD_BUTTONS.forEach((script) => { (0, eval)(script); });
  ready.forEach((act) => { act(); });
  spy.mockRestore();
  const old = window as unknown as { toggleCompletedOrders(): void; openBlueprintViewer(id: number): void };
  need(document, '[data-regional-fold]').addEventListener('click', () => old.toggleCompletedOrders());
  document.querySelectorAll<HTMLElement>('[data-regional-blueprint]').forEach((button) => {
    button.addEventListener('click', () => old.openBlueprintViewer(Number(button.dataset.regionalBlueprint)));
  });
}

/** 셸이 화면을 갈아 끼울 때처럼 시작 파일을 처음부터 다시 읽는다. */
async function startNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/regional/self/main');
}

/** 화면을 떠난다. 새 코드는 셸이 보내는 신호를 듣고 단 것을 거둔다. */
function leave(): void {
  document.body.replaceChildren();
  document.dispatchEvent(new Event('foms:main-content-swapped'));
}

/** 표시에 나오지 않는 것까지 지금 화면을 적는다. */
function look(): unknown {
  const fields = Array.from(document.querySelectorAll<HTMLInputElement>('input, textarea, select, button'),
    (node) => [node.checked, node.value, node.disabled]);
  return structuredClone([document.body.innerHTML.replace(' data-started="true"', ''), fields, happened, window.location.hash, { ...localStorage }]);
}

const TIMES = [0, 150, 350, 500, 500, 500, 500];

/** 연 직후, 손댄 직후, 그 뒤 때마다의 화면을 차례로 적는다. */
async function watch(act: () => void): Promise<unknown[]> {
  const seen = [look()];
  act();
  seen.push(look());
  for (const time of TIMES) {
    await vi.advanceTimersByTimeAsync(time);
    seen.push(look());
  }
  return seen;
}

/** 두 코드가 같은지 보고, 새 코드에서 일어난 일을 돌려준다. */
async function sameAsOld(scene: Scene): Promise<unknown[][]> {
  const act = scene.act ?? (() => undefined);
  reset(scene);
  const leaving = new AbortController();
  startOld(leaving.signal, scene.search ?? '');
  const old = await watch(act);
  leaving.abort();
  forgetOld();

  reset(scene);
  await startNew();
  const now = await watch(act);
  expect(now).toEqual(old);
  const kept = happened as unknown[][];
  leave();
  return kept;
}

const row = (id: number): HTMLElement => need(document, `tr[data-order-id="${id}"], tr:has([data-order-id="${id}"])`);
const field = <T extends HTMLElement>(id: number, name: string): T => need<T>(row(id), `[data-field="${name}"]`);
const memo = (id: number): HTMLTextAreaElement => need(row(id), '.self-measurement-memo');
const check = (id: number, name: string): void => field<HTMLInputElement>(id, name).click();

function type(node: HTMLTextAreaElement | HTMLInputElement, value: string): void {
  node.value = value;
  node.dispatchEvent(new Event('input'));
}

const blur = (node: HTMLElement): boolean => node.dispatchEvent(new Event('blur'));

function pick(id: number, value: string, select = field<HTMLSelectElement>(id, 'status')): void {
  select.dispatchEvent(new Event('focus'));
  select.value = value;
  select.dispatchEvent(new Event('change'));
  blur(select);
}

/** 보낸 값만 차례대로. */
const sent = (lines: unknown[][]): unknown[] => lines.filter(([kind]) => kind === '요청').map((line) => JSON.parse(line[4] as string));
const said = (lines: unknown[][]): string[] => lines.filter(([kind]) => kind !== '요청').map((line) => line.join(' ').trim());

const REFUSED: [string, Reply][] = [
  ['거절', no],
  ['끊김', () => cut],
  ['JSON 이 아닌 답', () => page(500)],
];

describe('체크 칸', () => {
  it('하나라도 비면 실측으로 옮기고 새로 읽는다', async () => {
    const lines = await sameAsOld({ act: () => check(1, 'regional_order_upload') });
    expect(sent(lines)).toEqual([
      { order_id: '1', field: 'regional_order_upload', value: false },
      { order_id: '1', field_name: 'status', new_value: 'MEASURED' },
    ]);
    expect(said(lines)).toEqual(["알림 띄움 자가실측 #1의 '발주 업로드' 상태가 성공적으로 업데이트되었습니다.", '새로 읽기']);
  });

  it('모두 차면 설치 예정으로 옮긴다', async () => {
    const lines = await sameAsOld({ act: () => { check(2, 'measurement_completed'); check(2, 'measurement_completed'); } });
    expect(sent(lines)).toContainEqual({ order_id: '2', field_name: 'status', new_value: 'SCHEDULED' });
  });

  it.each(REFUSED)('저장하지 못하면 알리고 체크를 되돌린다: %s', async (_name, reply) => {
    const lines = await sameAsOld({ replies: { [STATUS]: reply }, act: () => check(1, 'measurement_completed') });
    expect(sent(lines)).toHaveLength(1);
    expect(said(lines)).toHaveLength(1);
  });

  it.each(REFUSED)('상태를 옮기지 못하면 알리고 새로 읽지 않는다: %s', async (_name, reply) => {
    const lines = await sameAsOld({ replies: { [STATUS]: yes, [FIELD]: reply }, act: () => check(1, 'measurement_completed') });
    expect(said(lines).pop()).toMatch(/^알림 상태 업데이트/);
  });
});

describe('메모와 글 칸', () => {
  it('멈춘 뒤 1초가 지나면 마지막 글만 저장한다', async () => {
    const lines = await sameAsOld({ act: () => { const box = field<HTMLTextAreaElement>(1, 'manager_name'); type(box, '가'); type(box, '가나다라마바사'); } });
    expect(sent(lines)).toEqual([{ order_id: '1', field_name: 'manager_name', new_value: '가나다라마바사' }]);
  });

  it('칸을 떠나면 바로 한 번만 저장한다', async () => {
    const lines = await sameAsOld({ act: () => { const box = field<HTMLTextAreaElement>(4, 'manager_name'); type(box, '가'); blur(box); } });
    expect(sent(lines)).toHaveLength(1);
  });

  it('메모는 메모 저장 다음에 칸 이름 없는 저장도 보낸다', async () => {
    const both = [{ order_id: '1', memo: '전화' }, { order_id: '1', new_value: '전화' }];
    expect(sent(await sameAsOld({ act: () => type(memo(1), '전화') }))).toEqual(both);
    expect(sent(await sameAsOld({ act: () => { type(memo(1), '전화'); blur(memo(1)); } }))).toEqual(both);
  });

  it.each(REFUSED)('저장하지 못해도 화면에는 아무 말이 없다: %s', async (_name, reply) => {
    const lines = await sameAsOld({ replies: { [MEMO]: reply, [FIELD]: reply }, act: () => { blur(memo(3)); blur(field(3, 'manager_name')); } });
    expect(sent(lines)).toHaveLength(3);
    expect(said(lines)).toEqual([]);
    expect(console.error).toHaveBeenCalledTimes(3);
  });

  it('글이 길어지거나 칸에 들어가면 높이를 맞춘다', async () => {
    await sameAsOld({ act: () => { type(memo(1), '아주 긴 메모 글입니다'); memo(2).dispatchEvent(new Event('focus')); } });
  });
});

describe('메모 접고 펴기', () => {
  const press = (section: string) => (): void => need(document, `.memo-toggle-btn[data-section="${section}"]`).click();
  const LONG = '긴 메모 '.repeat(10);

  it.each(['pending', 'scheduled', 'as', 'completed'])('단추로 펴고 다시 접는다: %s', async (section) => {
    await sameAsOld({ act: press(section) });
    await sameAsOld({ act: () => { for (const id of [1, 2, 3, 4]) memo(id).value = LONG; press(section)(); press(section)(); } });
  });

  it('지난번에 펼쳐 둔 묶음을 다시 펼친다', async () => {
    await sameAsOld({ kept: { pending: 'expanded', completed: 'expanded', scheduled: 'collapsed' } });
  });

  it('접힌 메모를 누르면 그 묶음이 펼쳐진다', async () => {
    await sameAsOld({ act: () => { for (const id of [1, 2, 3, 4]) { memo(id).value = LONG; memo(id).click(); memo(id).click(); } } });
  });
});

describe('날짜 칸', () => {
  const change = (id: number, name: string) => (): void => {
    const box = field<HTMLInputElement>(id, name);
    box.value = '2030-02-01';
    box.dispatchEvent(new Event('change'));
  };

  it.each([[1, 'scheduled_date'], [3, 'as_received_date'], [3, 'as_completed_date'], [4, 'completion_date']] as const)('저장하면 초록으로 칠했다가 되돌린다: %s %s', async (id, name) => {
    const lines = await sameAsOld({ act: change(id, name) });
    expect(sent(lines)).toEqual([{ order_id: String(id), field_name: name, new_value: '2030-02-01' }]);
    expect(said(lines)).toEqual([]);
  });

  it.each(REFUSED)('저장하지 못하면 까닭을 알린다: %s', async (_name, reply) => {
    expect(said(await sameAsOld({ replies: { [FIELD]: reply }, act: change(1, 'scheduled_date') }))).toHaveLength(1);
  });
});

describe('상태 고르는 칸', () => {
  it.each([['AS_RECEIVED', '#as-section'], ['AS_COMPLETED', '#completed-orders-title'], ['COMPLETED', '#completed-orders-title'], ['SCHEDULED', '']])(
    '묻고 저장한 뒤 옮겨 간 묶음을 보여 준다: %s', async (value, hash) => {
      const lines = await sameAsOld({ act: () => pick(1, value) });
      expect(sent(lines)).toEqual([{ order_id: '1', field_name: 'status', new_value: value }]);
      expect(said(lines)).toEqual([`물음 상태를 "${value} 상태"(으)로 변경할까요?`, `새로 읽기 ${hash}`.trim()]);
    });

  it('묶음이 그대로면 새로 읽지 않는다', async () => {
    expect(said(await sameAsOld({ act: () => pick(1, 'MEASURED') }))).toHaveLength(1);
  });

  it('그만두거나 같은 값이면 보내지 않는다', async () => {
    expect(sent(await sameAsOld({ agree: false, act: () => pick(1, 'COMPLETED') }))).toEqual([]);
    expect(said(await sameAsOld({ act: () => pick(1, 'RECEIVED') }))).toEqual([]);
  });

  it.each<[string, Reply]>([
    ...REFUSED,
    ['둘째 칸의 까닭', () => json({ success: false, error: '둘째' }, 409)],
    ['까닭 없음', () => json({ success: false }, 409)],
    ['빈 답', () => json(null)],
  ])('저장하지 못하면 알리고 고르기 전으로 되돌린다: %s', async (_name, reply) => {
    const lines = await sameAsOld({ replies: { [FIELD]: reply }, act: () => pick(1, 'COMPLETED') });
    expect(sent(lines)).toHaveLength(1);
    expect(said(lines)).toHaveLength(2);
  });

  it('고르지 않고 값이 바뀐 채 떠나거나 Enter 를 누르면 묻지 않고 저장한다', async () => {
    const lines = await sameAsOld({ act: () => {
      const select = field<HTMLSelectElement>(1, 'status');
      select.focus();
      select.value = 'MEASURED';
      select.dispatchEvent(new KeyboardEvent('keypress', { key: 'Enter' }));
    } });
    expect(sent(lines)).toHaveLength(1);
    expect(said(lines)).toEqual([]);
  });

  it('상태가 아닌 칸은 묻지 않고, 저장하지 못해도 되돌리지 않는다', async () => {
    const lines = await sameAsOld({ replies: { [FIELD]: no }, act: () => {
      const select = field<HTMLSelectElement>(1, 'status');
      select.dataset.field = 'manager_name';
      pick(1, 'COMPLETED', select);
    } });
    expect(said(lines)).toEqual(['알림 고칠 수 없습니다.']);
  });
});

it('완료 묶음을 접었다가 편다', async () => {
  const fold = (): void => need(document, '[data-regional-fold]').click();
  await sameAsOld({ act: fold });
  await sameAsOld({ act: () => { fold(); fold(); } });
});

it('도면 단추는 그 주문의 도면을 연다', async () => {
  expect(said(await sameAsOld({ act: () => need(row(2), '[data-regional-blueprint] i').click() }))).toEqual(['도면 2']);
});

it('찾은 말이 든 줄을 표시하고 첫 줄로 옮겨 간다', async () => {
  expect(said(await sameAsOld({ search: '실측완료' }))).toEqual(['옮겨 감 1']);
  expect(said(await sameAsOld({ search: '없는 말' }))).toEqual([]);
});

it('도면 단계로 넘기는 단추를 잇는다', async () => {
  const replies = { [APPROVE]: () => json({ success: true, auto_transitioned: true }) };
  expect(sent(await sameAsOld({ replies, act: () => need(row(1), '.js-drawing-transfer').click() }))).toEqual([{}]);
});

it('완료 단추를 잇는다', async () => {
  const lines = await sameAsOld({ act: () => need(document, '.js-complete-order').click() });
  expect(sent(lines)).toMatchObject([{ field_name: 'status', new_value: 'COMPLETED' }]);
  expect(said(lines)).toHaveLength(2);
});

it('떠난 뒤 다시 와도 요청은 한 번만 나간다', async () => {
  const replies = { ...SAVES, [APPROVE]: () => json({ success: true, auto_transitioned: true }) };
  reset({ replies });
  await startNew();
  leave();
  reset({ replies });
  await startNew();
  // 완료 단추는 잠겼는지 보지 않아, 떠난 화면이 아직 듣고 있으면 두 번 보낸다.
  need(document, '.js-complete-order').click();
  need(row(1), '.js-drawing-transfer').click();
  check(1, 'measurement_completed');
  type(memo(2), '전화');
  pick(4, 'MEASURED');
  await vi.advanceTimersByTimeAsync(3000);
  // 완료 1 · 도면 1 · 체크 1 · 고른 상태 1 · 체크 뒤 상태 1 · 메모 2
  expect(sent(happened as unknown[][])).toHaveLength(7);
  leave();
});

it('스크립트가 두 번 실려도 한 번만 잇는다', async () => {
  reset({});
  await startNew();
  await startNew();
  check(1, 'measurement_completed');
  await vi.advanceTimersByTimeAsync(0);
  expect(sent(happened as unknown[][])).toHaveLength(2);
  leave();
});

it('옛 화면을 본 탭에서는 새로 읽어 옛 스크립트를 걷어 낸다', async () => {
  reset({});
  const leaving = new AbortController();
  startOld(leaving.signal, '');
  leaving.abort();
  await startNew();
  expect(said(happened as unknown[][])).toEqual(['새로 읽기']);
  forgetOld();
});
