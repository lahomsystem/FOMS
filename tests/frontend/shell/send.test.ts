/** 저장 보내기. 공용 저장 스크립트를 진짜로 싣고 본다. */

import '../../../static/js/foms/foms-write.js';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { send } from '../../../frontend/shell/send';
import type { SendOptions } from '../../../frontend/shell/send';
import { cut, json, page } from '../support/server';

const POST: SendOptions = { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{"done":true}' };

/** 언제나 같은 답을 주는 서버. 받은 요청의 머리글과 설정을 볼 수 있다. */
function answerWith(answer: () => Response) {
  const fetch = vi.fn(async (_url: string, _options: SendOptions) => answer());
  vi.stubGlobal('fetch', fetch);
  return {
    fetch,
    headers: (index = 0) => fetch.mock.calls[index]![1].headers ?? {},
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe('되풀이 열쇠', () => {
  it('보낼 때마다 새 열쇠를 붙이고 다른 머리글은 그대로 둔다', async () => {
    const server = answerWith(json({ success: true }));

    await send('/api/x', POST);
    await send('/api/x', POST);

    const [first, second] = [server.headers(0), server.headers(1)];
    expect(first['Content-Type']).toBe('application/json');
    expect(first['Idempotency-Key']).toMatch(/^\S{8,64}$/);
    expect(second['Idempotency-Key']).not.toBe(first['Idempotency-Key']);
    expect(POST.headers).toEqual({ 'Content-Type': 'application/json' });
  });

  it('randomUUID 가 없는 옛 브라우저에서도 붙인다', async () => {
    const server = answerWith(json({ success: true }));
    vi.stubGlobal('crypto', {});

    await send('/api/x', POST);

    expect(server.headers()['Idempotency-Key']).toMatch(/^send-\d+-[0-9a-f]+$/);
  });

  it.each(['Idempotency-Key', 'idempotency-key'])('부르는 쪽이 머리글 %s 에 적은 열쇠는 바꾸지 않는다', async (name) => {
    const server = answerWith(json({ success: true }));

    await send('/api/x', { ...POST, headers: { [name]: 'mine' } });

    expect(server.headers()).toEqual({ [name]: 'mine' });
  });

  it('본문에 적은 열쇠가 있으면 머리글에 따로 붙이지 않는다', async () => {
    const server = answerWith(json({ success: true }));
    const form = new FormData();
    form.append('idempotency_key', 'mine');

    await send('/api/x', { method: 'POST', body: JSON.stringify({ idempotency_key: 'mine' }) });
    await send('/api/x', { method: 'POST', body: form });

    expect([server.headers(0), server.headers(1)]).toEqual([{}, {}]);
  });
});

/** 스크립트가 실렸을 때와 아직 안 실렸을 때 답이 같은 것. */
describe.each([['공용 저장 스크립트로', true], ['스크립트가 아직 없을 때', false]])('%s', (_name, loaded) => {
  function serve(answer: () => Response) {
    if (!loaded) vi.stubGlobal('fomsMutationFetch', undefined);
    return answerWith(answer);
  }

  it('저장하면 답 전체를 돌려준다', async () => {
    serve(json({ success: true, data: { id: 7 } }));

    expect(await send('/api/x', POST)).toEqual({ ok: true, kind: 'ok', status: 200, data: { success: true, data: { id: 7 } }, message: '' });
  });

  it('200 이어도 success 가 false 면 실패다', async () => {
    serve(json({ success: false, message: '이미 끝난 주문입니다' }));

    expect(await send('/api/x', POST)).toMatchObject({ ok: false, kind: 'error', status: 200, message: '이미 끝난 주문입니다' });
  });

  it('까닭이 묶음으로 와도 그 안의 글을 꺼낸다', async () => {
    serve(json({ success: false, error: { code: 'INTERNAL_ERROR', message: '잠시 후 다시 시도해 주세요.', request_id: 'x' } }, 500));

    expect(await send('/api/x', POST)).toMatchObject({ ok: false, status: 500, message: '잠시 후 다시 시도해 주세요.' });
  });

  it('JSON 이 아닌 답은 실패로 본다', async () => {
    serve(page(200));

    expect(await send('/api/x', POST)).toMatchObject({ ok: false, status: 200, data: {} });
  });

  it('끊기면 던지지 않고 network 로 돌려주며, 다시 보내지 않는다', async () => {
    const server = serve(cut);

    expect(await send('/api/x', POST)).toEqual({
      ok: false, kind: 'network', status: 0, data: {}, message: '네트워크 오류가 발생했습니다. 다시 시도하세요.',
    });
    expect(server.fetch).toHaveBeenCalledTimes(1);
  });
});

it('기기에 모아 두는 기능이 켜져 있어도 끊긴 저장을 모으지 않는다', async () => {
  answerWith(cut);
  const store = vi.fn(async () => undefined);
  vi.stubGlobal('fomsOfflineEnabled', () => true);
  vi.stubGlobal('fomsOfflineEnqueueRequest', store);

  expect(await send('/api/x', POST)).toMatchObject({ ok: false, kind: 'network' });
  expect(store).not.toHaveBeenCalled();
});

it.each([
  [403, '권한이 없습니다.'],
  [409, '다른 요청과 충돌했습니다. 새로고침 후 다시 시도하세요.'],
  [428, '최신 정보가 아닙니다. 새로고침 후 다시 시도하세요.'],
])('%i 로 거절당하면 번호로 가려 준다', async (status, message) => {
  answerWith(json({ success: false }, status));

  expect(await send('/api/x', POST)).toMatchObject({ ok: false, kind: String(status), status, message });
});

it('정한 시간 안에 답이 없으면 timeout 이다', async () => {
  vi.useFakeTimers();
  vi.stubGlobal('fetch', (_url: string, { signal }: RequestInit) => new Promise((_resolve, reject) => {
    signal!.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
  }));

  const sent = send('/api/x', { ...POST, timeoutMs: 500 });
  await vi.advanceTimersByTimeAsync(500);

  expect(await sent).toMatchObject({ ok: false, kind: 'timeout', status: 0 });
});
