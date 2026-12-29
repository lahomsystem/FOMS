/** 받은 휴무 취소와 신청 창 달력에서 취소 — 옛 스크립트와 같다. */
import { beforeEach, expect, test, vi } from 'vitest';
import { json } from '../../support/server';
import { useHandClock } from '../../ship_board/watched';
import { cancelOf, day, EMPTY, OPEN, play, read, READ, toast } from './scenes';

useHandClock();
beforeEach(() => { vi.setSystemTime(new Date('2026-12-10T09:00:00')); });

const HINT = '신청한 날을 누르면 취소할 수 있습니다.';
const posts = (seen: { requests: { method: string; path: string }[] }): string[] =>
  seen.requests.filter((sent) => sent.method === 'POST').map((sent) => sent.path);
const confirms = (seen: { calls: unknown[][] }): unknown[][] => seen.calls.filter(([name]) => name === 'confirm');

test('내 휴무에서는 기다리는 신청과 오늘부터의 받은 휴무에만 취소가 보인다', async () => {
  const seen = await play({
    act: async (watch) => { await watch.press(OPEN); await watch.press('[data-fdo-mine]'); },
  });
  const ids = [...seen.html.matchAll(/data-fdo-cancel="(\d+)"/g)].map((found) => found[1]);
  // 12월 5일(출고 담당이 넣은 휴무)과 11월(지난 휴무 17번)에는 없다.
  expect(ids).toEqual(['16', '12', '11', '11']);
});

test.each([
  ['2026-12-18', 12, '12월 18일 휴무를 취소할까요?\n출고 일정에서도 휴무가 빠집니다.', '휴무를 취소했습니다.'],
  ['2026-12-22', 11, '같이 신청한 12월 24일, 12월 22일이 모두 취소됩니다. 취소할까요?', '휴무 신청을 취소했습니다.'],
])('달력에서 신청한 날 %s 을 누르면 묻고 취소한다. 적던 말씀은 남는다', async (date, id, question, notice) => {
  let isCanceled = false;
  const seen = await play({
    answers: (server) => {
      isCanceled = false;
      server.on(READ, (sent) => read(isCanceled ? EMPTY : {})(sent));
      server.on(cancelOf(id), () => { isCanceled = true; return json({ success: true }); });
    },
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.step(() => { watch.find<HTMLInputElement>('[data-fdo-memo]').value = '집안일'; });
      await watch.press(day(date));
      watch.note('말씀', watch.find<HTMLInputElement>('[data-fdo-memo]').value);
    },
  });
  expect(seen.calls).toContainEqual(['confirm', question]);
  expect(seen.calls).toContainEqual(['말씀', '집안일']);
  expect(posts(seen)).toEqual([`/api/construction/dayoff/${id}/cancel`]);
  expect(toast(seen.html)).toBe(notice);
  expect(seen.html).not.toContain('is-done');
  expect(seen.html).not.toContain(HINT);
});

test('받은 휴무에 지난 날이 섞였으면 남은 날만 묻는다', async () => {
  const requests = [{ id: 21, status: 'APPROVED', dates: ['2026-12-05', '2026-12-10', '2026-12-18'] }];
  const seen = await play({
    confirms: false,
    answers: (server) => server.on(READ, read({ requests, off_dates: requests[0]?.dates })),
    act: async (watch) => { await watch.press(OPEN); await watch.press(day('2026-12-05')); await watch.press(day('2026-12-18')); },
  });
  expect(confirms(seen)).toEqual([['confirm', '같이 신청한 12월 10일, 12월 18일이 모두 취소됩니다. 취소할까요?\n출고 일정에서도 휴무가 빠집니다.']]);
  expect(posts(seen)).toEqual([]);
  expect(seen.html).toContain(HINT);
});

test('출고 담당이 넣은 휴무는 취소하지 못하고 까닭을 알려 준다', async () => {
  const seen = await play({
    answers: (server) => server.on(READ, read({ ...EMPTY, off_dates: ['2026-12-20'] })),
    act: async (watch) => { await watch.press(OPEN); await watch.press(day('2026-12-20')); },
  });
  expect(toast(seen.html)).toBe('출고 담당이 넣은 휴무입니다. 바꾸시려면 출고 담당에게 말씀해 주세요.');
  expect(confirms(seen)).toEqual([]);
  expect(seen.html).not.toContain(HINT);
});
