/** 제품 취소 창 · 도면 한 장 빼기 창 · 주문 화면 제품 지우기 가로채기. 같은 시험을 옛 스크립트와 새 엔트리에 함께 건다. */
import { readFileSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';
import cancelModal from '../../../templates/drawing_base/workbench_item_cancel_modal.html?raw';
import { need, plainHtml, settled, textOf } from '../support/screen';
import { cut, delayed, json, page as htmlPage, startServer } from '../support/server';
import { choose, dialog, fill, isHidden, open, openPageWith, type Page, useBootstrap, write } from './customer-screen';

/** 주문 화면이 전역에 두는 이름. */
const orderPage = window as unknown as {
  erpResolveCurrentOrderId?: () => number;
  __erpLastStructuredData?: { drawing_status?: string; items?: unknown } | null;
  __erpLastMutationVersion?: number;
};

const CANCEL_URL = 'POST /api/orders/7/items/item-a/cancel';
const REMOVE_URL = 'POST /api/orders/7/drawing/files/remove';
const KEY = '11111111-2222-4333-8444-555555555555';
const drawing = (key: string, uids: string): string => `<input type="checkbox" value="${key}" data-item-cancel-dw data-item-uids="${uids}">`;
const REMOVE_BUTTON = '<button data-dw-remove-one data-order-id="7" data-key="k/1.png" data-filename="거실.png"><i>빼기</i></button>';

const OLD = ['item-cancel', 'remove-one'].map((name) => readFileSync(`static/js/foms/drawing-${name}.js`, 'utf8'));

function press(element: HTMLElement): void {
  element.click();
}

async function runOld(): Promise<void> {
  await Promise.resolve();
  OLD.forEach((source) => { (new Function(source) as () => void)(); });
}

async function runNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/drawing_base/items/main');
}

/** 보낸 머리글을 차례대로 적는다. 서버 흉내는 머리글을 적지 않는다. */
function watchHeaders(): Record<string, string>[] {
  const seen: Record<string, string>[] = [];
  const send = window.fetch;
  vi.stubGlobal('fetch', (url: string, init: RequestInit) => {
    seen.push(init.headers as Record<string, string>);
    return send(url, init);
  });
  return seen;
}

describe.each([['옛', runOld], ['새', runNew]] as const)('%s 제품 취소 창', (_, run) => {
  async function openCancel(drawings = '', button = { 'data-item-cancel-uid': 'item-a', 'data-item-cancel-name': '붙박이장' }) {
    const page = await openPageWith(plainHtml(cancelModal) + drawings, run);
    const root = dialog('dwItemCancelModal');
    fill(root, { 'data-order-id': '7', 'data-mutation-version': '12' });
    root.querySelectorAll('[data-item-cancel-dw]').forEach((box) => { box.remove(); });
    root.append(...document.querySelectorAll('body > [data-item-cancel-dw]'));
    vi.spyOn(window.crypto, 'randomUUID').mockReturnValue(KEY);
    open(root, button);
    return { page, root };
  }
  const submit = (root: Element): void => press(need(root, '[data-item-cancel-submit]'));

  it('열면 제품 이름을 적고 지난번에 적은 것을 비운다', async () => {
    const { root } = await openCancel();
    write(need<HTMLInputElement>(root, '#dw-item-cancel-note'), '지난 메모');
    choose(need<HTMLInputElement>(root, '#dw-item-cancel-other'));
    open(root, {});
    expect(textOf(root, '[data-item-cancel-title]')).toBe('제품을(를) 취소할까요?');
    expect(need<HTMLInputElement>(root, '#dw-item-cancel-note').value).toBe('');
    expect(need<HTMLInputElement>(root, '#dw-item-cancel-customer').checked).toBe(true);
    open(root, { 'data-item-cancel-uid': 'item-a', 'data-item-cancel-name': '붙박이장' });
    expect(textOf(root, '[data-item-cancel-title]')).toBe('붙박이장을(를) 취소할까요?');
  });

  it('이 제품에 이어진 도면만 미리 고르고 고른 도면을 보낸다', async () => {
    const server = startServer();
    server.on(CANCEL_URL, () => json({ success: true }));
    const { page, root } = await openCancel(drawing('k/1', 'item-b,item-a') + drawing('k/2', 'item-ab') + drawing('k/3', ''));
    const boxes = [...root.querySelectorAll<HTMLInputElement>('[data-item-cancel-dw]')];
    expect(boxes.map((box) => box.checked)).toEqual([true, false, false]);
    const last = boxes[2];
    if (last) last.checked = true;
    submit(root);
    await settled();
    expect(server.requests.map((sent) => sent.body)).toEqual([{ reason: 'customer_change', note: null, exclude_drawing_keys: ['k/1', 'k/3'] }]);
    expect(page.reload).toHaveBeenCalledTimes(1);
  });

  it('제품을 모르고 열면 도면을 고르지 않고 보내지도 않는다', async () => {
    const server = startServer();
    const { root } = await openCancel(drawing('k/3', ''), {} as never);
    expect(need<HTMLInputElement>(root, '[data-item-cancel-dw]').checked).toBe(false);
    submit(root);
    await settled();
    expect(server.requests).toEqual([]);
  });

  it('판 번호와 열쇠를 머리글에 넣고, 도면 칸이 없으면 뺄 도면을 적지 않는다', async () => {
    const server = startServer();
    const headers = watchHeaders();
    server.on(CANCEL_URL, () => json({ success: true }));
    const { page, root } = await openCancel();
    write(need<HTMLInputElement>(root, '#dw-item-cancel-note'), '  이사 취소 ');
    submit(root);
    await settled();
    expect(server.requests.map((sent) => sent.body)).toEqual([{ reason: 'customer_change', note: '이사 취소' }]);
    expect(headers).toEqual([{ 'Content-Type': 'application/json', Accept: 'application/json', 'Idempotency-Key': KEY, 'If-Match': '12' }]);
    expect(page.toasts).toEqual(['붙박이장 취소했어요']);
  });

  it('판 번호를 모르면 그 머리글을 뺀다', async () => {
    const server = startServer();
    const headers = watchHeaders();
    server.on(CANCEL_URL, () => json({ success: true }));
    const { root } = await openCancel();
    fill(root, { 'data-mutation-version': '' });
    submit(root);
    await settled();
    expect(headers).toEqual([{ 'Content-Type': 'application/json', Accept: 'application/json', 'Idempotency-Key': KEY }]);
  });

  it('기타는 메모가 있어야 보낸다', async () => {
    const server = startServer();
    server.on(CANCEL_URL, () => json({ success: true }));
    const { root } = await openCancel();
    choose(need<HTMLInputElement>(root, '#dw-item-cancel-other'));
    write(need<HTMLInputElement>(root, '#dw-item-cancel-note'), '   ');
    submit(root);
    expect(textOf(root, '[data-item-cancel-error]')).toBe("'기타' 사유는 메모를 적어 주세요.");
    expect(isHidden(root, '[data-item-cancel-error]')).toBe(false);
    expect(server.requests).toEqual([]);
    write(need<HTMLInputElement>(root, '#dw-item-cancel-note'), '현장 사정');
    submit(root);
    await settled();
    expect(server.requests.map((sent) => sent.body)).toEqual([{ reason: 'other', note: '현장 사정' }]);
  });

  it.each([
    ['까닭을 준 거절', () => json({ success: false, error: '이미 취소된 제품입니다' }, 409), '이미 취소된 제품입니다'],
    ['까닭이 없는 거절', () => json({ success: false }, 409), 'HTTP 409'],
    ['JSON 이 아닌 답', () => htmlPage(502), 'HTTP 502'],
    ['끊긴 인터넷', () => cut, 'Failed to fetch'],
  ])('%s 이면 까닭을 보이고 다시 누를 수 있다', async (_name, reply, why) => {
    const server = startServer();
    server.on(CANCEL_URL, reply);
    const { page, root } = await openCancel();
    submit(root);
    expect(need<HTMLButtonElement>(root, '[data-item-cancel-submit]').disabled).toBe(true);
    await settled();
    expect(textOf(root, '[data-item-cancel-error]')).toBe(`취소하지 못했어요 — ${why}`);
    expect(need<HTMLButtonElement>(root, '[data-item-cancel-submit]').disabled).toBe(false);
    expect(page.reload).not.toHaveBeenCalled();
    submit(root);
    expect(isHidden(root, '[data-item-cancel-error]')).toBe(true);
    await settled();
    expect(server.requests).toHaveLength(2);
  });

  it('답을 기다리는 동안에는 두 번 보내지 않는다', async () => {
    const server = startServer();
    const slow = delayed();
    server.on(CANCEL_URL, () => slow.reply);
    const { page, root } = await openCancel();
    const button = need<HTMLButtonElement>(root, '[data-item-cancel-submit]');
    submit(root);
    button.disabled = false;
    submit(root);
    slow.send(json({ success: true }));
    await settled();
    expect(server.requests).toHaveLength(1);
    expect(page.reload).toHaveBeenCalledTimes(1);
  });
});

describe.each([['옛', runOld], ['새', runNew]] as const)('%s 제품 지우기 가로채기', (_, run) => {
  type Order = typeof orderPage.__erpLastStructuredData;
  const ITEMS = [{ uid: 'item-a', product_name: ' 붙박이장 ' }, { uid: 'item-b', name: '책장' }, { uid: 'item-c' }, { uid: 'item-d', cancel: { reason: 'other' } }];
  const confirmed = (items: unknown = ITEMS): Order => ({ drawing_status: 'CONFIRMED', items });

  async function tryRemove(order: Order, uid: string | null = 'item-a', html = '<div id="dwItemCancelModal" data-order-id="7" data-mutation-version="1"></div>') {
    await openPageWith(`<div id="row"></div><button id="x"></button>${html}`, run);
    const shown: unknown[] = [];
    const said: string[] = [];
    vi.stubGlobal('alert', (text: string) => { said.push(text); });
    orderPage.erpResolveCurrentOrderId = () => 7;
    orderPage.__erpLastStructuredData = order;
    Object.assign(window, { bootstrap: { Modal: { getOrCreateInstance: (root: Element) => ({ show: (by: Element) => { shown.push([root.id, by.id]); } }) } } });
    const row = need<HTMLElement>(document, '#row');
    if (uid !== null) row.dataset.itemUid = uid;
    const names = window as unknown as { fomsConfirmedItemRemoveIntercept(row: Element | null, opener: Element): boolean };
    const call = (target: Element | null = row): boolean => names.fomsConfirmedItemRemoveIntercept(target, need(document, '#x'));
    return { call, shown, said, opener: need(document, '#x') };
  }

  it.each([
    ['주문을 아직 안 읽음', null, 'item-a'],
    ['도면이 확정되지 않음', { drawing_status: 'TRANSFERRED', items: ITEMS }, 'item-a'],
    ['새로 넣은 줄', confirmed(), ''],
    ['표시가 없는 줄', confirmed(), null],
    ['모르는 제품', confirmed(), 'item-z'],
    ['이미 취소된 줄', confirmed(), 'item-d'],
    ['제품 목록이 없음', confirmed(null), 'item-a'],
  ])('%s: 가로채지 않는다', async (_name, order, uid) => {
    const { call, shown, said } = await tryRemove(order, uid);
    expect([call(), shown, said]).toEqual([false, [], []]);
  });

  it('줄이 없으면 가로채지 않는다', async () => {
    const { call } = await tryRemove(confirmed());
    expect(call(null)).toBe(false);
  });

  it('남은 제품이 하나면 주문 취소로 하라고 알린다', async () => {
    const { call, shown, said } = await tryRemove(confirmed([ITEMS[0], ITEMS[3], null, '글']));
    expect([call(), shown]).toEqual([true, []]);
    expect(said).toEqual(['도면이 확정된 주문의 마지막 제품이에요. 제품을 지우지 말고 주문 취소로 처리해 주세요.']);
  });

  it.each([['창이 없음', ''], ['다른 주문의 창뿐', '<div id="dwItemCancelModal" data-order-id="8"></div>']])('%s: 부탁할 곳을 알린다', async (_name, html) => {
    const { call, shown, said } = await tryRemove(confirmed(), 'item-a', html);
    expect([call(), shown]).toEqual([true, []]);
    expect(said).toEqual(['도면이 확정된 주문이라 제품을 바로 지울 수 없어요. 제품 취소 권한이 있는 분(CS · 영업 · 도면팀)에게 부탁해 주세요.']);
  });

  it('부트스트랩이나 주문 번호를 모르면 부탁할 곳을 알린다', async () => {
    const { call, said } = await tryRemove(confirmed());
    delete orderPage.erpResolveCurrentOrderId;
    expect(call()).toBe(true);
    orderPage.erpResolveCurrentOrderId = () => 7;
    delete (window as { bootstrap?: unknown }).bootstrap;
    expect(call()).toBe(true);
    expect(said).toHaveLength(2);
  });

  it.each([['item-a', '붙박이장'], ['item-b', '책장'], ['item-c', '제품']])('%s: 취소 창을 연다', async (uid, name) => {
    const { call, shown, said, opener } = await tryRemove(confirmed(), uid);
    orderPage.__erpLastMutationVersion = 0;
    expect([call(), shown, said]).toEqual([true, [['dwItemCancelModal', 'x']], []]);
    expect([opener.getAttribute('data-item-cancel-uid'), opener.getAttribute('data-item-cancel-name')]).toEqual([uid, name]);
    expect(dialog('dwItemCancelModal').getAttribute('data-mutation-version')).toBe('0');
  });

  it('판 번호를 모르면 창에 적힌 번호를 그대로 둔다', async () => {
    const { call } = await tryRemove(confirmed());
    call();
    expect(dialog('dwItemCancelModal').getAttribute('data-mutation-version')).toBe('1');
  });
});

describe.each([['옛', runOld], ['새', runNew]] as const)('%s 도면 한 장 빼기 창', (_, run) => {
  async function openRemove(values: Record<string, string> = {}): Promise<{ page: Page; root: HTMLElement; steps: string[] }> {
    const page = await openPageWith(REMOVE_BUTTON, run);
    vi.spyOn(window.crypto, 'randomUUID').mockReturnValue(KEY);
    const steps = useBootstrap();
    fill(need(document, '[data-dw-remove-one]'), values);
    press(need(document, '[data-dw-remove-one] i'));
    return { page, root: dialog('dwRemoveOneModal'), steps };
  }
  const reasonOf = (root: Element): HTMLTextAreaElement => need(root, '#dwRemoveOneReason');
  const buttonOf = (root: Element): HTMLButtonElement => need(root, '[data-dw-remove-submit]');

  it('창을 한 번만 붙이고, 다시 열면 비운다', async () => {
    const { root, steps } = await openRemove();
    expect(textOf(root, '[data-dw-remove-name]')).toBe('거실.png');
    write(reasonOf(root), '취소된 제품');
    fill(need(document, '[data-dw-remove-one]'), { 'data-filename': '' });
    press(need(document, '[data-dw-remove-one]'));
    expect(document.querySelectorAll('#dwRemoveOneModal')).toHaveLength(1);
    expect(textOf(root, '[data-dw-remove-name]')).toBe('이');
    expect([reasonOf(root).value, buttonOf(root).disabled]).toEqual(['', true]);
    expect(steps).toEqual(['열기 dwRemoveOneModal', '열기 dwRemoveOneModal']);
  });

  it('도면 카드를 누른 것으로 새지 않는다', async () => {
    await openRemove();
    const leaked = vi.fn();
    window.addEventListener('click', leaked);
    const click = new MouseEvent('click', { bubbles: true, cancelable: true });
    need(document, '[data-dw-remove-one]').dispatchEvent(click);
    window.removeEventListener('click', leaked);
    expect([leaked.mock.calls.length, click.defaultPrevented]).toEqual([0, true]);
  });

  it('이유를 적어야 뺄 수 있다', async () => {
    const server = startServer();
    const { root } = await openRemove();
    write(reasonOf(root), '   ');
    expect(buttonOf(root).disabled).toBe(true);
    buttonOf(root).disabled = false;
    press(buttonOf(root));
    expect(textOf(root, '[data-dw-remove-error]')).toBe('뺀 이유를 적어 주세요.');
    write(reasonOf(root), '중복');
    expect(buttonOf(root).disabled).toBe(false);
    expect(server.requests).toEqual([]);
  });

  it.each([
    ['단추에 적힌 번호', { 'data-mutation-version': '5' }, 9, '5'],
    ['주문 화면이 읽은 번호', {}, 9, '9'],
    ['모름', {}, undefined, undefined],
  ])('판 번호: %s', async (_name, values, last, version) => {
    const server = startServer();
    const headers = watchHeaders();
    server.on(REMOVE_URL, () => json({ success: true }));
    const { page, root } = await openRemove(values as Record<string, string>);
    if (last !== undefined) orderPage.__erpLastMutationVersion = last;
    write(reasonOf(root), ' 중복 ');
    press(buttonOf(root));
    await settled();
    expect(server.requests.map((sent) => sent.body)).toEqual([{ key: 'k/1.png', reason: '중복' }]);
    expect(headers).toEqual([{ 'Content-Type': 'application/json', Accept: 'application/json', 'Idempotency-Key': KEY, ...(version ? { 'If-Match': version } : {}) }]);
    expect(page.toasts).toEqual(['거실.png 도면을 뺐습니다']);
    expect(page.reload).toHaveBeenCalledTimes(1);
  });

  it.each([
    ['거절', () => json({ success: false, error: '이미 확정했습니다' }, 409), '이미 확정했습니다'],
    ['JSON 이 아닌 답', () => htmlPage(502), 'HTTP 502'],
    ['끊긴 인터넷', () => cut, 'Failed to fetch'],
  ])('%s 이면 까닭을 보이고 다시 누를 수 있다', async (_name, reply, why) => {
    const server = startServer();
    server.on(REMOVE_URL, reply);
    const { page, root } = await openRemove();
    write(reasonOf(root), '중복');
    press(buttonOf(root));
    expect(buttonOf(root).disabled).toBe(true);
    await settled();
    expect(textOf(root, '[data-dw-remove-error]')).toBe(`도면을 빼지 못했습니다. ${why}`);
    expect([buttonOf(root).disabled, isHidden(root, '[data-dw-remove-error]')]).toEqual([false, false]);
    expect(page.reload).not.toHaveBeenCalled();
  });

  it('도면을 모르거나 답을 기다리는 동안에는 보내지 않는다', async () => {
    const server = startServer();
    const slow = delayed();
    server.on(REMOVE_URL, () => slow.reply);
    const { root } = await openRemove({ 'data-key': '' });
    write(reasonOf(root), '중복');
    press(buttonOf(root));
    expect(server.requests).toEqual([]);
    fill(need(document, '[data-dw-remove-one]'), { 'data-key': 'k/1.png' });
    press(need(document, '[data-dw-remove-one]'));
    write(reasonOf(root), '중복');
    press(buttonOf(root));
    write(reasonOf(root), '중복 도면');
    expect(buttonOf(root).disabled).toBe(true);
    buttonOf(root).disabled = false;
    press(buttonOf(root));
    slow.send(json({ success: true }));
    await settled();
    expect(server.requests).toHaveLength(1);
  });

  it('창을 열 수 없으면 다시 읽으라고 알린다', async () => {
    await openPageWith(REMOVE_BUTTON, run);
    const said: string[] = [];
    vi.stubGlobal('alert', (text: string) => { said.push(text); });
    press(need(document, '[data-dw-remove-one]'));
    expect(said).toEqual(['창을 열지 못했습니다. 화면을 새로 읽은 뒤 다시 눌러 주세요.']);
  });
});

it('빼기 창의 생김새가 옛 창과 같다', async () => {
  await openPageWith(REMOVE_BUTTON, runNew);
  useBootstrap();
  press(need(document, '[data-dw-remove-one]'));
  const old = document.createElement('div');
  const written = /MODAL_HTML =([^]*?<\/div><\/div><\/div>');/.exec(OLD[1] ?? '')?.[1] ?? "''";
  old.innerHTML = (new Function(`return ${written.trim()}`) as () => string)();
  need(old, '[data-dw-remove-name]').textContent = '거실.png';
  expect(dialog('dwRemoveOneModal').innerHTML).toBe(old.innerHTML);
  expect((dialog('dwRemoveOneModal').cloneNode() as HTMLElement).outerHTML).toBe('<div class="modal fade" id="dwRemoveOneModal" tabindex="-1" aria-hidden="true" aria-labelledby="dwRemoveOneTitle"></div>');
});

it('옛 스크립트가 먼저 돌았으면 새것은 한 번 더 돌지 않는다', async () => {
  await openPageWith(REMOVE_BUTTON, async () => { await runOld(); await runNew(); });
  const steps = useBootstrap();
  press(need(document, '[data-dw-remove-one]'));
  expect(steps).toEqual(['열기 dwRemoveOneModal']);
});
