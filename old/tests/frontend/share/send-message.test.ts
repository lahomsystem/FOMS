import { expect, onTestFinished, test, vi } from 'vitest';
import { need, settled, textOf } from '../support/screen';
import { cut, delayed, json } from '../support/server';
import { LINK, bad, click, good, notice, start } from './send-support';

const label = (id: string) => textOf(document, `#${id}`);

/** 화면의 발송 표시가 받는 기록을 모은다. */
function traces(): unknown[] {
  const seen: unknown[] = [];
  const note = (event: Event): void => { seen.push((event as CustomEvent<unknown>).detail); };
  document.addEventListener('foms:share-trace-update', note);
  onTestFinished(() => { document.removeEventListener('foms:share-trace-update', note); });
  return seen;
}

test('만든 링크를 문자로 보내고 보낸 기록을 알린다', async () => {
  const { server } = await start();
  const seen = traces();
  await click('#erp-share-sms-btn');
  expect(notice()).toBe('먼저 링크를 발급하세요 — 문자는 발급 직후에만 보낼 수 있습니다.');
  await click('#erp-share-create-btn');
  const sent = delayed();
  server.on('POST /api/share/send-sms/9', () => sent.reply);
  const button = need<HTMLButtonElement>(document, '#erp-share-sms-btn');
  const before = label('erp-share-sms-btn');
  await click('#erp-share-sms-btn');
  expect(button.disabled).toBe(true);
  vi.useFakeTimers();
  sent.send(json({ success: true, data: { sent: true, last_share: { id: 3 } } }));
  await vi.advanceTimersByTimeAsync(0);
  expect([label('erp-share-sms-btn'), button.disabled, notice(), seen]).toEqual(['발송됨', false, '', [{ record: { id: 3 } }]]);
  await vi.advanceTimersByTimeAsync(1500);
  expect(label('erp-share-sms-btn')).toBe(before);
  expect(server.sentTo('POST /api/share/send-sms/9').map(({ body }) => body)).toEqual([{ token: LINK.token }]);
});

test('보내지 못하면 까닭을 알리고 단추를 푼다', async () => {
  const { server } = await start();
  await click('#erp-share-alimtalk-btn');
  const seen = [notice()];
  await click('#erp-share-create-btn');
  const marks = traces();
  const failed = { sent: false, error: 'balance', last_share: { id: 4 } };
  for (const reply of [bad('duplicate_send'), good(failed), good({ sent: false, last_share: null }), () => cut]) {
    server.on('POST /api/share/send-alimtalk/9', reply);
    await click('#erp-share-alimtalk-btn');
    seen.push(notice());
    expect(need<HTMLButtonElement>(document, '#erp-share-alimtalk-btn').disabled).toBe(false);
  }
  expect(seen).toEqual(['먼저 링크를 발급하세요 — 알림톡은 발급 직후에만 보낼 수 있습니다.',
    '알림톡 발송 실패 — 방금 발송을 시도했습니다 — 잠시 후 다시 시도해 주세요', '알림톡 발송 실패 — 문자 잔액이 부족합니다',
    '알림톡 발송 실패 — 네트워크 오류가 발생했습니다', '알림톡 발송 실패 — 네트워크 오류가 발생했습니다']);
  expect(marks).toEqual([{ record: { id: 4 } }]);
});

test('바로 보내기는 확인을 받고 만들어 보낸다', async () => {
  const { server, confirms } = await start();
  const button = need<HTMLButtonElement>(document, '#quick');
  const sent = delayed();
  server.on('POST /api/share/send-alimtalk/9', () => sent.reply);
  await click('#quick');
  expect(confirms).toEqual(['고객에게 도면·계약서 알림톡을 보낼까요?\n고객이 [문서 받기]를 누르면 카톡 상담으로 링크가 갑니다(카톡을 못 받으면 문자로).']);
  button.disabled = false;
  await click('#quick');
  expect(server.requests.map(({ path, body }) => [path, body])).toEqual([
    ['/api/share/create/77', { kind: 'bundle' }], ['/api/share/send-alimtalk/9', { token: LINK.token }]]);
  sent.send(json({ success: true, data: { sent: true } }));
  await settled();
  expect([label('quick'), button.disabled]).toEqual(['발송됨', false]);
});

test('바로 보내기가 막히면 까닭을 창으로 알린다', async () => {
  const { server, alerts } = await start();
  server.on('POST /api/share/create/77', bad('partner_order'));
  await click('#quick');
  server.on('POST /api/share/create/77', good(LINK));
  server.on('POST /api/share/send-alimtalk/9', bad('no_valid_phone'));
  await click('#quick');
  server.on('POST /api/share/send-alimtalk/9', () => cut);
  await click('#quick');
  expect(alerts).toEqual(['알림톡 발송 실패 — 협력사 주문 — 고객 연락은 협력사가 합니다',
    '알림톡 발송 실패 — 고객 휴대폰 번호가 올바르지 않습니다', '알림톡 발송 실패 — Failed to fetch']);
  expect(need<HTMLButtonElement>(document, '#quick').disabled).toBe(false);
});

test('바로 보내기를 물었을 때 아니라고 하거나 저장하지 못하면 보내지 않는다', async () => {
  const { server } = await start({ answer: false });
  await click('#quick');
  vi.stubGlobal('confirm', () => true);
  vi.stubGlobal('fomsErpEnsureSavedForSend', async () => false);
  await click('#quick');
  expect([server.requests.length, need<HTMLButtonElement>(document, '#quick').disabled]).toEqual([0, false]);
});

/** 문자 앱을 여는 주소를 적는다. */
function watchAddress(agent: string): string[] {
  const opened: string[] = [];
  vi.stubGlobal('navigator', { userAgent: agent });
  vi.stubGlobal('location', { set href(address: string) { opened.push(address); }, get href() { return 'https://foms.test/'; } });
  return opened;
}

test('내 휴대폰으로 보내기는 문자 앱을 연다', async () => {
  const { server } = await start();
  const body = encodeURIComponent('도면입니다');
  for (const [agent, mark] of [['Android 14', '?'], ['iPhone', '&'], ['Macintosh', '&']] as const) {
    const opened = watchAddress(agent);
    await click('#own');
    expect(opened).toEqual([`sms:01000000000${mark}body=${body}`]);
  }
  server.on('POST /api/share/create/77', good({ ...LINK, sms_text: '' }));
  const opened = watchAddress('Android');
  await click('#own');
  expect(opened).toEqual([`sms:01000000000?body=${encodeURIComponent(LINK.url)}`]);
  expect(server.requests[0]?.body).toEqual({ kind: 'estimate' });
});

test('저장하지 못하면 내 휴대폰으로 보낼 링크도 만들지 않는다', async () => {
  const { server } = await start();
  const opened = watchAddress('Android');
  vi.stubGlobal('fomsErpEnsureSavedForSend', async () => false);
  await click('#own');
  expect([server.requests, opened]).toEqual([[], []]);
});

test('내 휴대폰으로 보낼 수 없으면 까닭을 창으로 알린다', async () => {
  const { server, alerts } = await start();
  const opened = watchAddress('Android');
  for (const reply of [good({ ...LINK, to_phone: null }), bad('order_not_found'), () => cut]) {
    server.on('POST /api/share/create/77', reply);
    await click('#own');
  }
  vi.stubGlobal('ORDER_ID', 0);
  await click('#own');
  expect(alerts).toEqual(['고객 휴대폰 번호가 올바르지 않습니다', '발급 실패 — 주문을 찾을 수 없습니다',
    '발급 실패 — 네트워크 오류가 발생했습니다', '저장 후 공유할 수 있습니다.']);
  expect(opened).toEqual([]);
});

test('카카오 스크립트는 누를 때 한 번만 싣는다', async () => {
  await start({ kakaoKey: 'qa' });
  await click('#erp-share-kakao-btn');
  const added: HTMLScriptElement[] = [];
  vi.spyOn(document.head, 'appendChild').mockImplementation((node) => { added.push(node as unknown as HTMLScriptElement); return node; });
  await click('#erp-share-create-btn');
  const messages: unknown[] = [];
  const init = vi.fn();
  let ready = false;
  need(document, '#erp-share-kakao-btn').click();
  vi.stubGlobal('Kakao', { isInitialized: () => ready, init: (key: string) => { ready = true; init(key); },
    Share: { sendDefault: (message: unknown) => { messages.push(message); } } });
  added[0]?.onload?.(new Event('load'));
  await settled();
  await click('#erp-share-kakao-btn');
  expect([added.map(({ src }) => src), init.mock.calls]).toEqual([['https://t1.kakaocdn.net/kakao_js_sdk/2.7.4/kakao.min.js'], [['qa']]]);
  const link = { mobileWebUrl: LINK.url, webUrl: LINK.url };
  expect(messages).toHaveLength(2);
  expect(messages[0]).toMatchObject({ objectType: 'feed', content: { title: '도면 확인', description: '도면을 확인해 주세요.', link },
    buttons: [{ title: '도면 보기', link }] });
});

test('카카오톡으로 못 보내면 단추를 잠그고 알린다', async () => {
  await start({ kakaoKey: 'qa' });
  await click('#erp-share-create-btn');
  vi.spyOn(document.head, 'appendChild').mockImplementation((node) => {
    void Promise.resolve().then(() => (node as unknown as HTMLScriptElement).onerror?.('error'));
    return node;
  });
  await click('#erp-share-kakao-btn');
  const button = need<HTMLButtonElement>(document, '#erp-share-kakao-btn');
  expect([button.disabled, button.title, notice()]).toEqual([true, '카카오 공유를 사용할 수 없습니다',
    '카카오 공유를 사용할 수 없습니다 — 링크 복사로 전달해 주세요.']);
});
