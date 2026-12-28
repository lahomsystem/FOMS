import { expect, onTestFinished, test, vi } from 'vitest';
import template from '../../../templates/partner_portal/statement_view.html?raw';
import { need, plainHtml, press, settled, textOf, textsOf } from '../support/screen';
import { cut, delayed, json, page, startServer } from '../support/server';
import type { Reply, Server } from '../support/server';

const ACK = 'POST /ack';
const ASK = 'POST /ask';
const STATUS = '[data-pp-statement-status]';
const QUESTIONS = '[data-pp-statement-questions]';
const TRY_LATER = '보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.';
const OFFLINE = '보내지 못했습니다. 인터넷 연결을 확인해 주세요.';

/** 제품 묶음 하나. 제품 줄과 품목 줄이 있다. */
const group = (name: string) => `<tbody><tr class="psf-lines__group"><th>${name}</th></tr><tr><td>몸통</td></tr></tbody>`;

async function openView({ groups = '', narrow = false, remove = '' } = {}): Promise<{ root: HTMLElement; server: Server }> {
  const box = document.createElement('div');
  box.innerHTML = plainHtml(template).replace(/<(script|link)\b[^>]*>(<\/script>)?/g, '');
  document.body.append(box);
  onTestFinished(() => { box.remove(); vi.unstubAllGlobals(); });
  const root = need(box, '[data-pp-statement]');
  root.setAttribute('data-ack-url', '/ack');
  root.setAttribute('data-ask-url', '/ask');
  need(root, '[data-pp-copy]').setAttribute('data-pp-copy', '은행 123');
  need(root, '.pp-sv__sheet').insertAdjacentHTML('beforeend', `<table class="psf-lines">${groups}</table>`);
  if (remove) root.querySelectorAll(remove).forEach((node) => node.remove());
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: narrow && query === '(max-width: 600px)' }));
  const server = startServer();
  vi.resetModules();
  await import('../../../frontend/partner_portal/statement/main');
  return { root, server };
}

async function ask(root: HTMLElement, text: string): Promise<void> {
  need<HTMLTextAreaElement>(root, 'textarea').value = text;
  need(root, 'form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
  await settled();
}

test('명세서를 확인하면 단추가 확인했다는 글로 바뀐다', async () => {
  const { root, server } = await openView();
  const waiting = delayed();
  server.on(ACK, () => waiting.reply);
  await press(root, '[data-pp-statement-ack]');
  expect(need<HTMLButtonElement>(root, '[data-pp-statement-ack]').disabled).toBe(true);
  waiting.send(json({ success: true, data: null }));
  await settled();
  expect(root.querySelector('[data-pp-statement-ack]')).toBeNull();
  expect(textsOf(root, '.pp-sv__acked')).toContain('✓ 확인했습니다');
  expect(server.sentTo(ACK).map((sent) => sent.body)).toEqual([{}]);
});

test.each<[string, Reply, string]>([
  ['서버가 까닭을 적어 거절', () => json({ success: false, error: '취소된 명세서입니다.' }, 409), '취소된 명세서입니다.'],
  ['까닭 없이 거절', () => json({ success: false }), TRY_LATER],
  ['JSON 이 아닌 답', () => page(502), TRY_LATER],
  ['인터넷 끊김', () => cut, OFFLINE],
])('확인이 안 되면(%s) 까닭을 보이고 다시 누를 수 있다', async (_, reply, words) => {
  const { root, server } = await openView();
  server.on(ACK, reply);
  await press(root, '[data-pp-statement-ack]');
  expect(textOf(root, STATUS)).toBe(words);
  expect(need<HTMLButtonElement>(root, '[data-pp-statement-ack]').disabled).toBe(false);
});

test('문의를 보내면 칸을 비우고 받은 문의와 답을 다시 그린다', async () => {
  const { root, server } = await openView();
  need(root, 'select').innerHTML = '<option value="">명세서 전체</option><option value="1-2">몸통</option>';
  need<HTMLSelectElement>(root, 'select').value = '1-2';
  const waiting = delayed();
  server.on(ASK, () => waiting.reply);
  await ask(root, '  <b>거울</b>이 하나예요  ');
  expect(need<HTMLButtonElement>(root, 'button[type=submit]').disabled).toBe(true);
  waiting.send(json({ success: true, data: { questions: [
    { line: '몸통', asked_at: '12-24', text: '<b>거울</b>이 하나예요', answer: null },
    { line: '전체', asked_at: '12-23', text: '배송비는요?', answer: '없습니다' },
  ] } }));
  await settled();
  expect(server.sentTo(ASK)[0]!.body).toEqual({ line_ref: '1-2', text: '<b>거울</b>이 하나예요' });
  expect(textsOf(root, `${QUESTIONS} li > div`)).toEqual([
    '몸통 · 12-24', '<b>거울</b>이 하나예요', '답을 기다리는 중', '전체 · 12-23', '배송비는요?', '답: 없습니다']);
  expect(textsOf(root, `${QUESTIONS} .pp-sv__answer`)).toEqual(['답: 없습니다']);
  expect(need<HTMLTextAreaElement>(root, 'textarea').value).toBe('');
  expect(need<HTMLButtonElement>(root, 'button[type=submit]').disabled).toBe(false);
  expect(textOf(root, STATUS)).toBe('문의를 보냈습니다. 저희가 답을 달면 여기에 보입니다.');
});

test('빈 문의는 보내지 않는다', async () => {
  const { root, server } = await openView();
  await ask(root, '   ');
  expect(textOf(root, STATUS)).toBe('물어볼 내용을 적어 주세요.');
  expect(server.requests).toEqual([]);
});

test('문의를 못 보내면 적은 글을 그대로 둔다', async () => {
  const { root, server } = await openView();
  server.on(ASK, () => cut);
  await ask(root, '거울이 하나예요');
  expect(textOf(root, STATUS)).toBe(OFFLINE);
  expect(need<HTMLTextAreaElement>(root, 'textarea').value).toBe('거울이 하나예요');
  expect(need<HTMLButtonElement>(root, 'button[type=submit]').disabled).toBe(false);
});

test('휴대폰에서 제품이 둘이면 접혀 있고 누르거나 글쇠로 편다', async () => {
  const { root } = await openView({ groups: group('붙박이장') + group('신발장') + '<tbody><tr><td>합계</td></tr></tbody>', narrow: true });
  const [first, second, total] = Array.from(root.querySelectorAll('tbody'));
  const head = need(first!, 'th');
  const state = () => [first!.classList.contains('is-folded'), head.getAttribute('aria-expanded')];
  expect([head.getAttribute('role'), head.tabIndex, ...state()]).toEqual(['button', 0, true, 'false']);
  expect(total!.classList.contains('is-folded')).toBe(false);
  await press(first!, 'th');
  expect(state()).toEqual([false, 'true']);
  expect(second!.classList.contains('is-folded')).toBe(true);
  const strike = (key: string) => {
    const ev = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true });
    head.dispatchEvent(ev);
    return ev.defaultPrevented;
  };
  expect([strike('Enter'), ...state()]).toEqual([true, true, 'false']);
  expect([strike(' '), ...state()]).toEqual([true, false, 'true']);
  expect([strike('Tab'), ...state()]).toEqual([false, false, 'true']);
});

test.each([
  ['PC', group('붙박이장') + group('신발장'), false],
  ['제품이 하나인 휴대폰', group('붙박이장'), true],
])('%s 에서는 접지 않는다', async (_, groups, narrow) => {
  const { root } = await openView({ groups, narrow });
  expect(root.querySelector('.is-folded, [role=button]')).toBeNull();
});

test.each<[string, unknown, string]>([
  ['복사되면 알린다', { writeText: () => Promise.resolve() }, '계좌를 복사했습니다.'],
  ['복사가 막히면 계좌를 보인다', { writeText: () => Promise.reject(new Error('막힘')) }, '은행 123'],
  ['복사 기능이 없으면 계좌를 보인다', undefined, '은행 123'],
])('계좌 복사: %s', async (_, clipboard, words) => {
  const { root } = await openView();
  vi.stubGlobal('navigator', { clipboard });
  await press(root, '[data-pp-copy] i');
  expect(textOf(root, STATUS)).toBe(words);
});

test('확인 단추와 묻는 칸이 없는 명세서에서도 계좌는 복사된다', async () => {
  const { root } = await openView({ remove: '[data-pp-statement-ack], form' });
  const writeText = vi.fn(() => Promise.resolve());
  vi.stubGlobal('navigator', { clipboard: { writeText } });
  await press(root, '.pp-sv__h');
  expect(writeText).not.toHaveBeenCalled();
  await press(root, '[data-pp-copy]');
  expect(writeText).toHaveBeenCalledWith('은행 123');
});

test('인쇄 화면은 인쇄 단추를 눌렀을 때만 인쇄 창을 연다', async () => {
  const print = vi.fn();
  vi.stubGlobal('print', print);
  document.body.innerHTML = '<p>글</p><button data-psf-print><i></i></button>';
  onTestFinished(() => { document.body.textContent = ''; vi.unstubAllGlobals(); });
  await import('../../../frontend/partner_portal/statement/print');
  await press(document.body, 'p');
  expect(print).not.toHaveBeenCalled();
  await press(document.body, 'i');
  expect(print).toHaveBeenCalledTimes(1);
});
