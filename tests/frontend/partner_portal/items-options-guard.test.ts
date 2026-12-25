import { expect, onTestFinished, test, vi } from 'vitest';
import { bindOptions } from '../../../frontend/partner_portal/items/options';
import { need, press, settled, textOf } from '../support/screen';
import { cut, json, page, startServer } from '../support/server';
import type { Reply, Server } from '../support/server';

const CATALOG = JSON.stringify([{ label: '조명', items: [{ key: 'L1', name: '센서등' }] }]);
const SAVED = JSON.stringify({
  full: { state: 'chosen', lines: [{ key: 'L1', name: '센서등', qty: '2', memo: '' }], customs: [] },
  none: { state: 'none' },
  later: { state: 'later' },
  blank: { state: 'chosen', lines: [{ key: 'L1', name: '센서등', qty: '1', memo: '' }], customs: [{ text: ' ' }] },
});
const APPROVE = 'POST /orders/7/approve-drawing';
const DONE = '저장 코드가 돌았다';

/** 옵션 칸이 든 카드. `uid` 는 저장해 둔 옵션의 이름이고, 없으면 아직 고르지 않은 칸이다. */
const cardHtml = (uid: string, { product = '붙박이장', no = '' } = {}): string => `
  <div class="pp-item" data-pp-uid="${uid}" ${no && `data-pp-item-no="${no}"`}>
    <input data-k="product_name" value="${product}"><div data-pp-optfield></div>
  </div>`;

interface Screen { ran: string[]; confirmed: ReturnType<typeof vi.fn>; scrolled: ReturnType<typeof vi.fn> }

/** 저장 · 승인 코드가 먼저 묶인 화면에서 옵션을 켠다. 그래도 옵션 검사가 먼저 돌아야 한다. */
function openScreen({ items = '', confirm = '', wide = true, answer = true }): Screen {
  const listening = vi.spyOn(document, 'addEventListener');
  const root = document.body.appendChild(document.createElement('div'));
  root.innerHTML = `
    <div id="ppStatus"></div>
    <div data-pp-option-catalog='${CATALOG}' data-pp-item-options='${SAVED}'></div>
    <div data-pp-rail-list><button class="rail-item">1</button><button class="rail-item">2</button></div>
    <form id="ppNewOrder"><div data-pp-items>${items}</div></form>
    <form id="other"></form>
    <button data-pp-items-url="/items"><i>항목 저장</i></button>
    <div data-pp-confirm-options>${confirm}</div>
    <button id="ok" data-pp-approve-url="/orders/7/approve-drawing">이대로 만들어 주세요</button>
    <button id="received" data-pp-approve-url="/orders/7/receive-drawing">도면 확인했어요</button>`;
  const ran: string[] = [];
  const note = (): void => { ran.push(DONE); };
  root.querySelectorAll('form').forEach((form) => form.addEventListener('submit', note));
  root.querySelectorAll('[data-pp-items-url], [data-pp-approve-url]').forEach((button) => button.addEventListener('click', note));
  root.querySelectorAll('.rail-item').forEach((item) => item.addEventListener('click', () => ran.push(`목록 ${item.textContent}`)));
  const confirmed = vi.fn(() => answer);
  const scrolled = vi.fn();
  vi.stubGlobal('confirm', confirmed);
  vi.stubGlobal('matchMedia', () => ({ matches: wide }));
  vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(scrolled);
  bindOptions();
  onTestFinished(() => {
    for (const [type, listener, options] of listening.mock.calls) document.removeEventListener(type, listener, options);
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    root.remove();
  });
  return { ran, confirmed, scrolled };
}

/** 폼을 보내고, 브라우저가 그대로 보내려 했는지 돌려준다. */
function submit(selector: string): boolean {
  return need(document, selector).dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
}

const status = (): string => textOf(document, '#ppStatus');
const errorsAt = (): boolean[] => Array.from(document.querySelectorAll('.pp-optbox'), (box) => box.classList.contains('is-error'));

test('새 주문은 옵션이 빠져 있으면 먼저 묶인 저장 코드도 돌지 않는다', () => {
  const { ran, scrolled } = openScreen({ items: cardHtml('full') + cardHtml('') });
  expect(submit('#ppNewOrder')).toBe(false);
  expect(ran).toEqual(['목록 2']);
  expect(errorsAt()).toEqual([false, true]);
  expect(scrolled).toHaveBeenCalledWith({ block: 'center', behavior: 'smooth' });
  expect(status()).toBe('항목 2 옵션을 골라 주세요. 없으면 "옵션 없음"을 고르세요.');
  expect(need(document, '#ppStatus').classList.contains('pp-status--error')).toBe(true);
});

test('항목 저장은 단추 안의 글을 눌러도 옵션부터 본다', async () => {
  const { ran } = openScreen({ items: cardHtml('') });
  await press(document, '[data-pp-items-url] i');
  expect(ran).toEqual(['목록 1']);
});

test('휴대폰에서는 왼쪽 목록을 누르지 않는다', () => {
  const { ran } = openScreen({ items: cardHtml(''), wide: false });
  submit('#ppNewOrder');
  expect(ran).toEqual([]);
  expect(errorsAt()).toEqual([true]);
});

test('커스텀 내용을 비워 두면 내용을 적으라고 알린다', () => {
  openScreen({ items: cardHtml('blank', { no: '5' }) });
  submit('#ppNewOrder');
  expect(status()).toBe('항목 5 커스텀 칸에 내용을 적어 주세요.');
});

test('옵션을 모두 골랐거나 제품 이름이 없는 카드는 막지 않는다', async () => {
  const items = ['full', 'none', 'later'].map((uid) => cardHtml(uid)).join('') + cardHtml('', { product: ' ' });
  const { ran } = openScreen({ items });
  submit('#ppNewOrder');
  await press(document, '[data-pp-items-url]');
  expect(ran).toEqual([DONE, DONE]);
  expect(errorsAt()).toEqual([false, false, false, false]);
});

test('다른 폼은 옵션이 빠져 있어도 그대로 보낸다', () => {
  const { ran } = openScreen({ items: cardHtml('') });
  submit('#other');
  expect(ran).toEqual([DONE]);
});

test('빠뜨린 옵션을 고르면 빨간 테두리와 안내 글이 사라진다', async () => {
  openScreen({ items: cardHtml('') });
  vi.stubGlobal('ErpSpecPicker', { openMulti: ({ onConfirm }: { onConfirm(payloads: object[]): void }) => onConfirm([{ kind: 'none' }]) });
  submit('#ppNewOrder');
  await press(document, '.pp-optempty');
  expect(errorsAt()).toEqual([false]);
  expect(status()).toBe('');
});

test('칸을 다시 그려도 아직 고치지 않은 빨간 테두리는 남는다', async () => {
  openScreen({ items: cardHtml('blank') });
  submit('#ppNewOrder');
  await press(document, '[aria-label="센서등 수 늘리기"]');
  expect(errorsAt()).toEqual([true]);
});

function openApproval(uid: string, reply: Reply, answer = true): { server: Server; screen: Screen; reload: ReturnType<typeof vi.fn>; alerted: ReturnType<typeof vi.fn> } {
  const server = startServer();
  server.on(APPROVE, reply);
  const screen = openScreen({ confirm: cardHtml(uid, { no: '3' }), answer });
  const reload = vi.fn();
  vi.spyOn(window.location, 'reload').mockImplementation(reload);
  const alerted = vi.fn();
  vi.stubGlobal('alert', alerted);
  return { server, screen, reload, alerted };
}

const accept: Reply = () => json({ success: true, data: null });

test('도면을 승인하면 원래 승인 코드 대신 고른 옵션을 함께 보내고 화면을 새로 연다', async () => {
  const { server, screen, reload, alerted } = openApproval('full', accept);
  await press(document, '#ok');
  expect(screen.confirmed).toHaveBeenCalledWith('이 도면과 옵션대로 제작을 시작할까요? 누르면 되돌릴 수 없습니다.');
  expect(server.sentTo(APPROVE).map(({ body }) => body)).toEqual([{
    idempotency_key: expect.stringMatching(/^pp-approve-\d+-[a-z0-9]+$/),
    options: { full: { state: 'chosen', lines: [{ key: 'L1', name: '센서등', qty: '2', memo: '' }], customs: [] } },
  }]);
  expect(screen.ran).toEqual([]);
  expect(reload).toHaveBeenCalledOnce();
  expect(alerted).not.toHaveBeenCalled();
});

test('발주방에 보낸 결과가 오면 알린 뒤 화면을 새로 연다', async () => {
  const { alerted, reload } = openApproval('none', () => json({ success: true, data: { push_note: '발주방에 보냈습니다.' } }));
  await press(document, '#ok');
  expect(alerted).toHaveBeenCalledWith('발주방에 보냈습니다.');
  expect(alerted.mock.invocationCallOrder[0]!).toBeLessThan(reload.mock.invocationCallOrder[0]!);
});

test('승인할 때 옵션이 빠져 있으면 묻지도 보내지도 않는다', async () => {
  const { server, screen } = openApproval('', accept);
  await press(document, '#ok');
  expect(status()).toBe('항목 3 옵션을 골라 주세요. 없으면 "옵션 없음"을 고르세요.');
  expect(screen.confirmed).not.toHaveBeenCalled();
  expect([server.requests, screen.ran]).toEqual([[], []]);
});

test('단추에 적힌 물음으로 묻고, 아니라고 하면 보내지 않는다', async () => {
  const { server, screen } = openApproval('none', accept, false);
  need(document, '#ok').setAttribute('data-pp-approve-confirm', '만들까요?');
  await press(document, '#ok');
  expect(screen.confirmed).toHaveBeenCalledWith('만들까요?');
  expect([server.requests, screen.ran]).toEqual([[], []]);
});

test.each<[string, Reply, string]>([
  ['까닭을 적은 거절', () => json({ success: false, error: '이미 승인했습니다.' }, 409), '이미 승인했습니다.'],
  ['까닭 없는 거절', () => json({ success: false }, 500), '보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.'],
  ['JSON 이 아닌 답', () => page(502), '보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.'],
  ['끊긴 인터넷', () => cut, '보내지 못했습니다. 인터넷 연결을 확인해 주세요.'],
])('승인을 못 하면(%s) 까닭을 알리고 단추를 되살린다', async (_, reply, words) => {
  const { reload } = openApproval('none', reply);
  const button = need<HTMLButtonElement>(document, '#ok');
  button.click();
  expect(button.disabled).toBe(true);
  await settled();
  expect([status(), button.disabled]).toEqual([words, false]);
  expect(reload).not.toHaveBeenCalled();
});

test('도면 받음 단추와, 고를 옵션이 없는 승인은 원래 코드가 그대로 맡는다', async () => {
  const { screen } = openApproval('', accept);
  await press(document, '#received');
  need(document, '[data-pp-confirm-options]').innerHTML = '';
  await press(document, '#ok');
  expect(screen.ran).toEqual([DONE, DONE]);
  expect(screen.confirmed).not.toHaveBeenCalled();
});
