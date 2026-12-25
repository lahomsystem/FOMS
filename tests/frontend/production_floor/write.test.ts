import { afterEach, expect, it, vi } from 'vitest';
import { OFFLINE, write } from '../../../frontend/production_floor/lib/write';

afterEach(() => { vi.unstubAllGlobals(); });

const answer = (body: string, status: number): void => { vi.stubGlobal('fetch', async () => new Response(body, { status })); };

it('답을 읽지 못하면 부른 쪽이 정한 글을 돌려준다', async () => {
  answer('<html>', 409);
  expect(await write('/api/x', {}, '서버 응답을 읽지 못했어요.')).toEqual(
    { ok: false, kind: 'malformed', status: 409, data: {}, message: '서버 응답을 읽지 못했어요.' });
});

it('저장했으면 서버가 보낸 답 전체를 준다', async () => {
  answer('{"success": true, "step": "cut"}', 200);
  expect(await write('/api/x', {})).toEqual({ ok: true, kind: 'ok', status: 200, data: { success: true, step: 'cut' }, message: '' });
});

it('끊겨도 던지지 않는다', async () => {
  vi.stubGlobal('fetch', async () => { throw new TypeError('Failed to fetch'); });
  expect(await write('/api/x', {})).toEqual({ ok: false, kind: 'network', status: 0, data: {}, message: OFFLINE });
});
