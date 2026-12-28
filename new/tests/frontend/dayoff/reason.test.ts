/** 서버 오류 때는 까닭이 글이 아니라 묶음(code · message)으로 온다. 옛 코드는 이것을 [object Object] 로 보였다. */
import { afterEach, expect, test, vi } from 'vitest';
import { send } from '../../../frontend/dayoff/send';
import { DayoffBook } from '../../../frontend/dayoff/worker/data';

const answerWith = (error: unknown) => {
  vi.stubGlobal('fetch', () => Promise.resolve(new Response(JSON.stringify({ success: false, error }), { status: 500 })));
};

afterEach(() => { vi.unstubAllGlobals(); });

test.each([
  ['묶음', { code: 'INTERNAL', message: '오류' }, '오류'],
  ['글', '이미 처리한 신청입니다.', '이미 처리한 신청입니다.'],
  ['글이 없는 묶음', { code: 'INTERNAL' }, '처리하지 못했습니다. 잠시 뒤 다시 해 주세요.'],
])('보내기: %s', async (_name, error, reason) => {
  answerWith(error);
  expect(await send('/api/shipment/dayoff', {})).toBe(reason);
});

test.each([
  ['묶음', { code: 'INTERNAL', message: '오류' }, '오류'],
  ['글이 없는 묶음', { code: 'INTERNAL' }, '휴무 정보를 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.'],
])('받기: %s', async (_name, error, reason) => {
  answerWith(error);
  const book = new DayoffBook(() => undefined);
  await book.load();
  expect(book.problem).toBe(reason);
});
