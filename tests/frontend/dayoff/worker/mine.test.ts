/** 내 휴무 목록과 신청 취소 — 옛 스크립트와 같다. */
import { beforeEach, expect, test, vi } from 'vitest';
import type { Reply } from '../../support/server';
import { cut, delayed, json, page } from '../../support/server';
import { useHandClock } from '../../ship_board/watched';
import { cancelOf, EMPTY, OPEN, play, read, READ, toast } from './scenes';

useHandClock();
beforeEach(() => { vi.setSystemTime(new Date('2026-12-10T09:00:00')); });

const CANCEL = (id: number): string => `[data-fdo-cancel="${id}"]`;

test('달마다 묶고, 앞으로의 달은 이른 날부터 지난 달은 가까운 날부터 보인다', async () => {
  const seen = await play({
    act: async (watch) => { await watch.press(OPEN); await watch.press('[data-fdo-mine]'); },
  });
  const words = [...seen.html.matchAll(/class="fdo-(?:sec|dt)">([^<]*)/g)].map((found) => found[1]);
  expect(words).toEqual(['1월', '1월 3일(일)', '1월 5일(화)', '12월', '12월 5일(토)', '12월 18일(금)', '12월 22일(화)', '12월 24일(목)', '12월 30일(수)', '11월', '11월 20일(금)', '11월 3일(화)']);
  expect(seen.html).toContain('<small>출고 담당: 일이 "몰린" 날</small>');
  expect(seen.html).toContain('<small>12-08 신청 · 병원 &lt;예약&gt; &amp; 검사</small>');
  expect(seen.html).toContain('1월 3일(일)<small> 신청 · 여행</small>');
});

test('출고에서 뺀 날은 까닭과 함께 남고, 다시 신청한 날과 스스로 취소한 날은 옛 줄을 보이지 않는다', async () => {
  const removed = { status: 'CANCELED', canceled_by_shipment: true, decided_at: '2026-12-09 18:00', created_at: '2026-12-01 10:00' };
  const requests = [
    { id: 1, dates: ['2026-12-20', '2026-12-21'], ...removed }, { id: 2, dates: ['2026-12-20'], ...removed },
    { id: 3, status: 'WAITING', dates: ['2026-12-21'], created_at: '2026-12-10 08:00' },
    { id: 4, status: 'CANCELED', dates: ['2026-12-25'], created_at: '2026-12-01 10:00' },
    { id: 5, dates: ['2026-12-25'], ...removed },
  ];
  const seen = await play({
    answers: (server) => server.on(READ, read({ requests, off_dates: [] })),
    act: async (watch) => { await watch.press(OPEN); await watch.press('[data-fdo-mine]'); },
  });
  const words = [...seen.html.matchAll(/class="fdo-dt">([^<]*)/g)].map((found) => found[1]);
  expect(words).toEqual(['12월 20일(일)', '12월 21일(월)']);
  expect(seen.html).toContain('<small>출고 담당이 12-09에 취소했습니다</small>');
  expect(seen.html.match(/출고에서 취소/g)).toHaveLength(1);
});

test('같은 날을 두 번 신청했어도 차례가 같다', async () => {
  const twice = [
    { id: 1, status: 'REJECTED', dates: ['2026-11-20', '2026-12-20'], memo: '첫째' }, { id: 2, status: 'WAITING', dates: ['2026-11-20', '2026-12-20'], memo: '둘째' },
  ];
  await play({
    answers: (server) => server.on(READ, read({ requests: twice, off_dates: ['2026-11-20'] })),
    act: async (watch) => { await watch.press(OPEN); await watch.press('[data-fdo-mine]'); },
  });
});

test.each([
  ['휴무가 하나도 없으면', EMPTY, '아직 신청한 휴무가 없습니다.'],
  ['칸이 아예 없으면', { requests: undefined, off_dates: undefined }, '아직 신청한 휴무가 없습니다.'],
  ['오늘을 모르면 지난 달도 이른 날부터', { today: undefined }, '11월 3일(화)'],
])('%s', async (_name, more, text) => {
  const seen = await play({
    answers: (server) => server.on(READ, read(more)),
    act: async (watch) => { await watch.press(OPEN); await watch.press('[data-fdo-mine]'); },
  });
  expect(seen.html).toContain(text);
});

test('뒤로 닫고, 목록에서 신청 창으로 건너간다', async () => {
  const seen = await play({
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press('[data-fdo-mine]');
      await watch.press('.fdo-t');
      await watch.press('[data-fdo-new]');
      await watch.press('[data-fdo-mine]');
      await watch.press('[data-fdo-back]');
    },
  });
  const shown = seen.steps.map((step) => /data-fdo-layer="(\w+)"/.exec(step)?.[1]);
  expect(shown).toEqual([undefined, 'sheet', 'mine', 'mine', 'sheet', 'mine', undefined]);
});

test.each([
  [11, '같이 신청한 12월 24일, 12월 22일이 모두 취소됩니다. 취소할까요?'],
  [16, '1월 5일 휴무 신청을 취소할까요?'],
])('신청 %i 을 취소하면 묻고 보낸 뒤 다시 그린다', async (id, question) => {
  let isCanceled = false;
  const seen = await play({
    answers: (server) => {
      isCanceled = false;
      server.on(READ, (sent) => read(isCanceled ? { requests: [] } : {})(sent));
      server.on(cancelOf(id), () => { isCanceled = true; return json({ success: true }); });
    },
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press('[data-fdo-mine]');
      await watch.press(CANCEL(id));
      await watch.wait(2300);
    },
  });
  expect(seen.calls).toContainEqual(['confirm', question]);
  expect(seen.requests.filter((sent) => sent.method === 'POST')).toMatchObject([{ path: `/api/construction/dayoff/${id}/cancel`, body: {} }]);
  expect(toast(seen.steps[3] ?? '')).toBe('휴무 신청을 취소했습니다.');
  expect(seen.html).not.toContain('data-fdo-cancel');
});

test('목록을 그린 뒤 신청이 사라졌으면 "이 날" 로 묻는다', async () => {
  let isGone = false;
  const seen = await play({
    answers: (server) => {
      isGone = false;
      server.on(READ, (sent) => read(isGone ? { requests: [] } : {})(sent));
      server.on(cancelOf(16), () => json({ success: false, error: '이미 처리된 신청입니다.' }, 409));
    },
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press('[data-fdo-mine]');
      isGone = true;
      await watch.wait(61_000);
      await watch.step(() => document.dispatchEvent(new CustomEvent('foms:main-content-swapped')));
      await watch.press(CANCEL(16));
    },
  });
  expect(seen.calls).toContainEqual(['confirm', '이 날 휴무 신청을 취소할까요?']);
  expect(toast(seen.html)).toBe('이미 처리된 신청입니다.');
});

test('묻는 창에서 아니오를 고르면 보내지 않는다', async () => {
  const seen = await play({
    confirms: false,
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press('[data-fdo-mine]');
      await watch.press(CANCEL(11));
    },
  });
  expect(seen.calls.filter(([name]) => name === 'confirm')).toHaveLength(1);
  expect(seen.requests.some((sent) => sent.method === 'POST')).toBe(false);
});

const REFUSALS: [string, Reply, string][] = [
  ['거절', () => json({ success: false, error: '이미 받은 휴무입니다.' }, 409), '이미 받은 휴무입니다.'],
  ['까닭 없는 거절', () => json({ success: false }, 500), '처리하지 못했습니다. 잠시 뒤 다시 해 주세요.'],
  ['끊김', () => cut, '연결이 끊겼습니다. 잠시 뒤 다시 해 주세요.'],
  ['서버 오류 화면', () => page(502), '연결이 끊겼습니다. 잠시 뒤 다시 해 주세요.'],
];

test.each(REFUSALS)('취소 실패: %s — 까닭을 알리고 다시 누를 수 있다', async (_name, refusal, reason) => {
  const seen = await play({
    answers: (server) => server.on(cancelOf(16), refusal),
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press('[data-fdo-mine]');
      await watch.press(CANCEL(16));
      await watch.wait(3900);
      await watch.wait(200);
      await watch.press(CANCEL(16));
    },
  });
  expect(toast(seen.steps[3] ?? '')).toBe(reason);
  expect(seen.steps[5]).not.toContain('data-fdo-toast');
  expect(seen.requests.filter((sent) => sent.method === 'POST')).toHaveLength(2);
});

test('취소를 기다리는 동안 또 눌러도 한 번만 묻고 보낸다', async () => {
  let late = delayed();
  const seen = await play({
    answers: (server) => { late = delayed(); server.on(cancelOf(16), () => late.reply); },
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press('[data-fdo-mine]');
      await watch.press(CANCEL(16));
      await watch.step(() => watch.find(CANCEL(16)).dispatchEvent(new MouseEvent('click', { bubbles: true })));
      await watch.step(() => late.send(json({ success: true })));
    },
  });
  expect(seen.calls.filter(([name]) => name === 'confirm')).toHaveLength(1);
  expect(seen.requests.filter((sent) => sent.method === 'POST')).toHaveLength(1);
});
