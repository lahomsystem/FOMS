import { expect, onTestFinished, test, vi } from 'vitest';
import writeText from '../../../static/js/foms/notification-write.js?raw';

type Send = (url: string, options?: RequestInit | null) => Promise<Response>;
type Page = Window & { FOMSNotificationWrite?: { fetch: Send } };
const page = window as Page;

async function loadBoth(): Promise<Send[]> {
  onTestFinished(() => { delete page.FOMSNotificationWrite; vi.unstubAllGlobals(); });
  delete page.FOMSNotificationWrite;
  new Function(writeText.replace(/\r\n/g, '\n'))();
  const old = page.FOMSNotificationWrite!.fetch;
  delete page.FOMSNotificationWrite;
  vi.resetModules();
  await import('../../../frontend/alerts/write_main');
  return [old, page.FOMSNotificationWrite!.fetch];
}

test.each<[string, RequestInit | null | undefined]>([
  ['없음', undefined],
  ['빈 값', null],
  ['보내기만', { method: 'POST' }],
  ['머리글과 내용', { method: 'POST', headers: { 'Content-Type': 'application/json', 'x-foms-notification-write': '0' }, body: '{"a":1}' }],
  ['다른 로그인 설정', { credentials: 'omit', headers: new Headers({ Accept: 'text/html' }) }],
])('표시와 로그인 정보를 옛것과 똑같이 더해 보낸다: %s', async (_, options) => {
  const sent: unknown[] = [];
  const answer = new Response('');
  const sends = await loadBoth();
  vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
    sent.push([url, { ...init, headers: [...(init.headers as Headers).entries()] }]);
    return answer;
  });
  for (const send of sends) expect(await send('/erp/api/notifications/1/read', options)).toBe(answer);
  expect(sent[1]).toEqual(sent[0]);
  expect(sent[1]).toMatchObject(['/erp/api/notifications/1/read', { credentials: 'same-origin' }]);
  expect(JSON.stringify(sent[1])).toContain('["X-FOMS-Notification-Write","1"]');
});

test('이미 있으면 바꾸지 않는다', async () => {
  await loadBoth();
  const first = { fetch: vi.fn() };
  page.FOMSNotificationWrite = first;
  vi.resetModules();
  await import('../../../frontend/alerts/write_main');
  expect(page.FOMSNotificationWrite).toBe(first);
});
