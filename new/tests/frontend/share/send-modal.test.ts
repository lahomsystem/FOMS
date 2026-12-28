import { expect, onTestFinished, test, vi } from 'vitest';
import { need, settled, textOf, textsOf } from '../support/screen';
import { cut, delayed, json } from '../support/server';
import { LINK, bad, click, good, loadScript, notice, start } from './send-support';

const kind = (value: string) => need<HTMLInputElement>(document, `#erp-share-kind-${value}`);
const address = () => need<HTMLInputElement>(document, '#erp-share-url').value;
const isHidden = (selector: string) => need(document, selector).classList.contains('d-none');

test('창을 열면 도면을 고르고 보낸 목록을 받은 뒤에 띄운다', async () => {
  const { server, shown } = await start();
  kind('drawing').checked = false;
  const list = delayed();
  server.on('GET /api/share/list/77', () => list.reply);
  await click('#open');
  expect([kind('drawing').checked, shown.mock.calls.length]).toEqual([true, 0]);
  list.send(json({ success: true, data: { items: [] } }));
  await settled();
  expect([shown.mock.calls.length, textOf(document, '#erp-share-list')]).toEqual([1, '발급된 링크가 없습니다.']);
});

test('이미 고른 종류는 다시 열어도 그대로다', async () => {
  const { server } = await start();
  kind('estimate').checked = true;
  await click('#open');
  expect(kind('estimate').checked).toBe(true);
  await click('#erp-share-create-btn');
  expect(server.sentTo('POST /api/share/create/77').map(({ body }) => body)).toEqual([{ kind: 'estimate' }]);
});

test('주문 번호가 없으면 창을 열지 않는다', async () => {
  const { server, shown } = await start({ orderId: 0 });
  await click('#open');
  await click('#erp-share-create-btn');
  expect([server.requests.length, shown.mock.calls.length, notice()]).toEqual([0, 0, '저장 후 공유할 수 있습니다.']);
});

test('태블릿 실측 화면의 단추는 건드리지 않는다', async () => {
  const { server } = await start();
  await click('#tablet');
  expect(server.requests).toEqual([]);
});

test('목록을 받지 못해도 창은 뜬다', async () => {
  const { server, shown } = await start();
  server.on('GET /api/share/list/77', () => cut);
  await click('#open');
  expect([shown.mock.calls.length, notice()]).toEqual([1, '이력을 불러오지 못했습니다 — 네트워크 오류가 발생했습니다']);
});

test('보낸 목록을 한국 시각과 상태로 보인다', async () => {
  const { server } = await start();
  server.on('GET /api/share/list/77', good({ items: [
    { share_id: 1, kind: 'drawing', status: 'active', created_at: '2026-12-15 16:05:00', view_count: 2 },
    { share_id: 2, kind: 'estimate', status: 'expired', created_at: '2026-12-16T09:00:00+09:00' },
    { share_id: 3, kind: 'bundle', status: 'revoked', created_at: '모르는 시각' },
    { share_id: 4, kind: '<b>', status: 'odd', created_at: null }] }));
  need(document, '#erp-share-history').textContent = '펴 둔 기록';
  await click('#open');
  expect(textsOf(document, '#erp-share-list li > .small')).toEqual([
    '도면 · 2026-12-16 01:05 · 열람 2회', '견적서 · 2026-12-16 09:00 · 열람 0회', '도면·계약서 · 모르는 시각 · 열람 0회', '<b> · · 열람 0회']);
  expect(textsOf(document, '#erp-share-list .badge')).toEqual(['활성', '만료', '회수됨', 'odd']);
  const numbers = (name: string) => Array.from(document.querySelectorAll(`[${name}]`), (button) => button.getAttribute(name));
  expect([numbers('data-share-revoke'), numbers('data-share-history')]).toEqual([['1'], ['2', '3']]);
  expect(need(document, '#erp-share-history').textContent).toBe('');
});

test('컴퓨터의 시간대가 한국이어도 시간대 없는 서버 시각은 세계 표준시로 읽는다', async () => {
  vi.stubEnv('TZ', 'Asia/Seoul');
  onTestFinished(() => { vi.unstubAllEnvs(); });
  expect(new Date('2026-12-15T16:05:00').toISOString()).toBe('2026-12-15T07:05:00.000Z');
  const { server } = await start();
  server.on('GET /api/share/list/77', good({ items: [{ share_id: 1, kind: 'drawing', status: 'active', created_at: '2026-12-15 16:05:00' }] }));
  await click('#open');
  expect(textsOf(document, '#erp-share-list li > .small')).toEqual(['도면 · 2026-12-16 01:05 · 열람 0회']);
});

test('링크를 만들면 주소를 보이고 목록을 다시 받는다', async () => {
  const { server } = await start();
  await click('#open');
  expect(isHidden('#erp-share-issued')).toBe(true);
  await click('#erp-share-create-btn');
  expect([address(), isHidden('#erp-share-issued'), notice()]).toEqual([LINK.url, false, '']);
  expect(server.sentTo('GET /api/share/list/77')).toHaveLength(2);
  await click('#open');
  expect([address(), isHidden('#erp-share-issued')]).toEqual(['', true]);
});

test('만드는 동안 다시 눌러도 한 번만 만든다', async () => {
  const { server } = await start();
  const made = delayed();
  server.on('POST /api/share/create/77', () => made.reply);
  const button = need<HTMLButtonElement>(document, '#erp-share-create-btn');
  await click('#erp-share-create-btn');
  expect(button.disabled).toBe(true);
  button.disabled = false;
  await click('#erp-share-create-btn');
  await click('#own');
  expect(server.sentTo('POST /api/share/create/77')).toHaveLength(1);
  made.send(json({ success: true, data: LINK }));
  await settled();
  await click('#erp-share-create-btn');
  expect([button.disabled, server.sentTo('POST /api/share/create/77').length]).toEqual([false, 2]);
});

test('만들지 못하면 까닭을 한글로 알린다', async () => {
  const { server } = await start();
  const seen: string[] = [];
  for (const reply of [bad('partner_order'), bad('처음 보는 까닭'), () => json(null), () => cut]) {
    server.on('POST /api/share/create/77', reply);
    await click('#erp-share-create-btn');
    seen.push(notice());
  }
  expect(seen).toEqual(['발급 실패 — 협력사 주문 — 고객 연락은 협력사가 합니다', '발급 실패 — 처음 보는 까닭',
    '발급 실패 — 알 수 없는 오류', '발급 실패 — 네트워크 오류가 발생했습니다']);
  expect(isHidden('#erp-share-notice')).toBe(false);
});

test('먼저 저장하지 못하면 링크를 만들지 않는다', async () => {
  const { server } = await start();
  const save = vi.fn(async (say: (text: string) => void) => { say('저장하지 못했습니다'); return false; });
  vi.stubGlobal('fomsErpEnsureSavedForSend', save);
  await click('#erp-share-create-btn');
  expect([notice(), server.requests.length]).toEqual(['저장하지 못했습니다', 0]);
  save.mockRejectedValueOnce(new Error('끊김'));
  await click('#erp-share-create-btn');
  expect(server.requests).toEqual([]);
  save.mockResolvedValueOnce(true);
  await click('#erp-share-create-btn');
  expect(address()).toBe(LINK.url);
});

test('카카오톡 단추는 열쇠와 링크가 모두 있어야 눌린다', async () => {
  await start();
  const button = need<HTMLButtonElement>(document, '#erp-share-kakao-btn');
  await click('#open');
  expect([button.disabled, button.title]).toEqual([true, '카카오 공유 미설정 — 관리자에게 문의하세요']);
  need(document, '#erpShareModal').setAttribute('data-kakao-js-key', 'qa');
  await click('#open');
  expect([button.disabled, button.title]).toEqual([true, '먼저 링크를 발급하세요']);
  await click('#erp-share-create-btn');
  expect([button.disabled, button.title]).toEqual([false, '']);
});

test('주소를 복사하고 막히면 옛 방법으로 복사한다', async () => {
  await start();
  const write = vi.fn(async () => undefined);
  vi.stubGlobal('navigator', { clipboard: { writeText: write }, userAgent: '' });
  const old = vi.fn(() => true);
  document.execCommand = old;
  onTestFinished(() => { Reflect.deleteProperty(document, 'execCommand'); });
  await click('#erp-share-copy-btn');
  expect(write).not.toHaveBeenCalled();
  await click('#erp-share-create-btn');
  vi.useFakeTimers();
  const label = () => textOf(document, '#erp-share-copy-btn');
  const before = label();
  const copy = async () => { need(document, '#erp-share-copy-btn').click(); await vi.advanceTimersByTimeAsync(0); };
  await copy();
  expect([write.mock.calls, label()]).toEqual([[[LINK.url]], '복사됨']);
  await vi.advanceTimersByTimeAsync(1500);
  expect(label()).toBe(before);
  write.mockRejectedValue(new Error('막힘'));
  await copy();
  expect([old.mock.calls, label()]).toEqual([[['copy']], '복사됨']);
  await vi.advanceTimersByTimeAsync(1500);
  old.mockReturnValue(false);
  await copy();
  expect([notice(), label()]).toEqual(['복사에 실패했습니다 — 주소를 길게 눌러 복사하세요.', before]);
});

async function openWithEstimate(server: Awaited<ReturnType<typeof start>>['server'], id = 9): Promise<void> {
  server.on('GET /api/share/list/77', good({ items: [{ share_id: id, kind: 'estimate', status: 'active', created_at: null }] }));
  await click('#erp-share-create-btn');
}

test('고객이 본 기록을 펴고 그때 화면을 새 탭으로 연다', async () => {
  const { server } = await start();
  await openWithEstimate(server);
  server.on('GET /api/share/history/9', good({ items: [
    { snapshot_id: 5, first_viewed_at: '2026-12-16 01:00:00', view_count: 3, source: 'stored', summary: { balance_amount: 1200000, items_count: 2 } },
    { snapshot_id: 6, first_viewed_at: '2026-12-16 02:00:00', view_count: 1, summary: null }] }));
  await click('[data-share-history]');
  expect(textOf(document, '#erp-share-history .fw-semibold')).toBe('고객이 본 계약서 기록 (2건)');
  expect(textsOf(document, '#erp-share-history li > .small')).toEqual([
    '2026-12-16 10:00 · 3회 · 발급 저장본잔금 1,200,000원 · 예약금 0원 · 품목 2개', '2026-12-16 11:00잔금 0원 · 예약금 0원 · 품목 0개']);
  const opened = vi.fn();
  vi.stubGlobal('open', opened);
  await click('[data-share-history-open]');
  expect(opened.mock.calls).toEqual([['/api/share/history/5/page', '_blank']]);
});

test('고객이 본 기록을 받지 못하면 그 자리에 알린다', async () => {
  const { server } = await start();
  await openWithEstimate(server);
  const seen: string[] = [];
  for (const reply of [good({ items: [] }), bad('share_not_found'), () => cut]) {
    server.on('GET /api/share/history/9', reply);
    await click('[data-share-history]');
    seen.push(textOf(document, '#erp-share-history'));
  }
  expect(seen).toEqual(['아직 고객이 열람한 기록이 없습니다.', '기록을 불러오지 못했습니다.', '기록을 불러오지 못했습니다 — 네트워크 오류가 발생했습니다']);
});

test('회수하면 만든 주소를 지우고 목록을 다시 받는다', async () => {
  const { server, confirms } = await start();
  await openWithEstimate(server);
  server.on('POST /api/share/revoke/9', bad('share_not_found'));
  await click('[data-share-revoke]');
  expect([notice(), address()]).toEqual(['회수 실패 — 공유 링크를 찾을 수 없습니다', LINK.url]);
  server.on('POST /api/share/revoke/9', () => cut);
  await click('[data-share-revoke]');
  expect(notice()).toBe('회수 실패 — 네트워크 오류가 발생했습니다');
  server.on('POST /api/share/revoke/9', good({}));
  await click('[data-share-revoke]');
  expect([address(), server.sentTo('GET /api/share/list/77').length]).toEqual(['', 2]);
  expect(confirms[0]).toBe('이 공유 링크를 회수할까요? 고객은 즉시 열람할 수 없게 됩니다.');
});

test('다른 링크를 회수하면 만든 주소는 그대로다', async () => {
  const { server } = await start();
  await openWithEstimate(server, 4);
  server.on('POST /api/share/revoke/4', good({}));
  await click('[data-share-revoke]');
  expect(address()).toBe(LINK.url);
});

test('회수를 물었을 때 아니라고 하면 보내지 않는다', async () => {
  const { server } = await start({ answer: false });
  await openWithEstimate(server);
  await click('[data-share-revoke]');
  expect(server.sentTo('POST /api/share/revoke/9')).toEqual([]);
});

test('옛 스크립트나 이 스크립트가 먼저 맡았으면 단추를 다시 맡지 않는다', async () => {
  await start();
  expect(Reflect.get(window, '__FOMS_SHARE_BOUND')).toBe(true);
  expect(await loadScript()).toBe(0);
});

test('창을 다시 열면 앞에 만든 링크로 보내지 않는다', async () => {
  const { server } = await start();
  await click('#open');
  await click('#erp-share-create-btn');
  expect(address()).toBe(LINK.url);
  await click('#open');
  const before = server.requests.length;
  await click('#erp-share-sms-btn');
  await click('#erp-share-alimtalk-btn');
  expect([address(), server.requests.length - before]).toEqual(['', 0]);
});

test('맡은 단추를 누르면 브라우저의 기본 동작을 막는다', async () => {
  await start();
  const press = (selector: string) => {
    const event = new MouseEvent('click', { bubbles: true, cancelable: true });
    need(document, selector).dispatchEvent(event);
    return event.defaultPrevented;
  };
  expect([press('#open'), press('#tablet')]).toEqual([true, false]);
  await settled();
});
