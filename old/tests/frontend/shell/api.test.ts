/** 서버 답을 가리는 공용 함수. */

import { expect, it, onTestFinished, vi } from 'vitest';
import { getData, getReply, getWhole, postData, reasonOf, reasonOrStatus, Refused, withQuery } from '../../../frontend/shell/api';
import type { RefusalText } from '../../../frontend/shell/api';
import { cut, json, page, startServer } from '../support/server';

const refusalText: RefusalText = (response, body) => reasonOrStatus(body?.error, response);

it('자료를 받으면 data 만 돌려준다', async () => {
  const server = startServer();
  server.on('GET /api/x', () => json({ success: true, data: { count: 3 } }));

  expect(await getData('/api/x', refusalText)).toEqual({ count: 3 });
});

it('거절당하면 부르는 쪽이 정한 글과 상태 번호를 던진다', async () => {
  const server = startServer();
  server.on('GET /api/x', () => json({ success: false, error: '권한이 없습니다' }, 403));

  await expect(getData('/api/x', refusalText)).rejects.toMatchObject({ message: '권한이 없습니다', status: 403 });
});

it('받을 자료가 비었거나 답이 JSON 이 아니면 거절로 본다', async () => {
  const server = startServer();
  server.on('GET /api/empty', () => json({ success: true, data: null }));
  server.on('GET /api/page', () => page(502));

  await expect(getData('/api/empty', refusalText)).rejects.toBeInstanceOf(Refused);
  await expect(getData('/api/page', refusalText)).rejects.toMatchObject({ message: '서버 응답 오류 (HTTP 502)', status: 502 });
});

it('저장은 본문을 JSON 으로 보내고, 돌려줄 자료가 없어도 된 것으로 본다', async () => {
  const server = startServer();
  server.on('POST /api/x', () => json({ success: true }));

  expect(await postData('/api/x', { paid: true }, refusalText)).toBeNull();
  expect(server.requests).toEqual([{ method: 'POST', path: '/api/x', query: {}, body: { paid: true } }]);
});

it('저장을 거절당하면 던진다', async () => {
  const server = startServer();
  server.on('POST /api/x', () => json({ success: false, error: '이미 마감했습니다' }, 409));

  await expect(postData('/api/x', {}, refusalText)).rejects.toMatchObject({ message: '이미 마감했습니다', status: 409 });
});

it.each([
  ['상태는 200 인데 success 가 false 면', false, 200],
  ['success 는 true 인데 상태가 500 이면', true, 500],
])('%s 자료가 있어도 거절로 본다', async (_name, success, status) => {
  const server = startServer();
  server.on('GET /api/x', () => json({ success, data: [1] }, status));
  server.on('POST /api/x', () => json({ success, data: [1] }, status));

  await expect(getData('/api/x', refusalText)).rejects.toMatchObject({ status });
  await expect(postData('/api/x', {}, refusalText)).rejects.toMatchObject({ status });
});

it('getWhole 은 바깥 칸에 늘어놓은 답을 통째로 돌려준다', async () => {
  const server = startServer();
  server.on('GET /api/named', () => json({ success: true, orders: [1], total: 1 }));
  server.on('GET /api/bare', () => json({ orders: [] }));

  expect(await getWhole('/api/named', refusalText)).toEqual({ success: true, orders: [1], total: 1 });
  expect(await getWhole('/api/bare', refusalText)).toEqual({ orders: [] });
});

it.each([
  ['success 가 false 면', () => json({ success: false, error: '없는 주문입니다' }), 200],
  ['상태가 500 이면', () => json({ orders: [1] }, 500), 500],
  ['JSON 이 아니면', () => page(200), 200],
])('getWhole 도 %s 거절로 본다', async (_name, answer, status) => {
  const server = startServer();
  server.on('GET /api/x', answer);

  await expect(getWhole('/api/x', refusalText)).rejects.toMatchObject({ status });
});

it('서버가 까닭을 빈 글로 보내면 상태 번호를 적는다', () => {
  expect(reasonOrStatus('', new Response(null, { status: 500 }))).toBe('서버 응답 오류 (HTTP 500)');
});

it('getReply 는 거절과 끊김을 던지지 않고 답으로 돌려준다', async () => {
  const server = startServer();
  server.on('GET /api/good', () => json({ success: true, data: [1] }));
  server.on('GET /api/no', () => json({ error: '없는 주문입니다' }, 404));
  server.on('GET /api/cut', () => cut);

  expect(await getReply('/api/good', refusalText, '끊겼습니다')).toEqual({ ok: true, data: [1] });
  expect(await getReply('/api/no', refusalText, '끊겼습니다')).toEqual({ ok: false, status: 404, message: '없는 주문입니다' });
  expect(await getReply('/api/cut', refusalText, '끊겼습니다')).toEqual({ ok: false, status: 0, message: '끊겼습니다' });
});

it('거절이 아닌 오류에는 끊겼다는 글을 쓴다', () => {
  expect(reasonOf(new Refused('까닭', 400), '끊겼습니다')).toBe('까닭');
  expect(reasonOf(new TypeError('Failed to fetch'), '끊겼습니다')).toBe('끊겼습니다');
});

it('주소에 조건을 붙인다', () => {
  expect(withQuery('/api/x', { month: '2026-12', name: '김 수&' })).toBe('/api/x?month=2026-12&name=%EA%B9%80%20%EC%88%98%26');
  expect(withQuery('/api/x?tab=1', { page: 2 })).toBe('/api/x?tab=1&page=2');
});

it('로그인한 표를 함께 보내고, 저장할 때는 본문이 JSON 이라고 적는다', async () => {
  const fetch = vi.fn(async () => json({ success: true, data: 1 })());
  vi.stubGlobal('fetch', fetch);
  onTestFinished(() => { vi.unstubAllGlobals(); });

  await getData('/api/x', refusalText);
  await postData('/api/x', { paid: true }, refusalText);

  expect(fetch.mock.calls).toEqual([
    ['/api/x', { credentials: 'same-origin', headers: { Accept: 'application/json' } }],
    ['/api/x', {
      credentials: 'same-origin',
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: '{"paid":true}',
    }],
  ]);
});

it.each([
  ['글', '권한이 없습니다', '권한이 없습니다'],
  ['묶음', { code: 'INTERNAL_ERROR', message: '잠시 후 다시 시도해 주세요.', request_id: 'x' }, '잠시 후 다시 시도해 주세요.'],
  ['글이 없는 묶음', { code: 'INTERNAL_ERROR' }, '서버 응답 오류 (HTTP 500)'],
])('까닭을 직원이 읽을 글로 바꾼다: %s', async (_shape, error, message) => {
  const server = startServer();
  server.on('GET /api/x', () => json({ success: false, error }, 500));

  await expect(getData('/api/x', refusalText)).rejects.toMatchObject({ message });
});
