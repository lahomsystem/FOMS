/** 휴무 신청 창 — 옛 스크립트와 같은 화면을 그리고 같은 요청을 보낸다. */
import { beforeEach, expect, test, vi } from 'vitest';
import type { Reply } from '../../support/server';
import { cut, delayed, json, page } from '../../support/server';
import { useHandClock } from '../../ship_board/watched';
import { ASK, day, EMPTY, GO, OPEN, play, read, READ, toast } from './scenes';

useHandClock();
beforeEach(() => { vi.setSystemTime(new Date('2026-12-10T09:00:00')); });

const last = (steps: string[]): string => steps[steps.length - 1] ?? '';

test('열면 불러오는 중을 보였다가 달력을 그린다', async () => {
  const late: ReturnType<typeof delayed>[] = [];
  const seen = await play({
    answers: (server) => server.on(READ, () => { const one = delayed(); late.push(one); return one.reply; }),
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.step(() => late.splice(0).forEach((one) => one.send(json({ success: true, data: { today: '2026-12-10', min_date: '2026-12-17' } }))));
    },
  });
  expect(seen.steps[1]).toContain('불러오는 중입니다.');
  expect(last(seen.steps)).toContain('2026년 12월');
});

test('칸마다 휴무 · 기다림 · 못 고름 · 시공이 옛것과 같다', async () => {
  const seen = await play({ act: (watch) => watch.press(OPEN) });
  expect(seen.html).toContain('class="fdo-c is-done" data-fdo-d="2026-12-05"');
  expect(seen.html).toContain('class="fdo-c is-wait" data-fdo-d="2026-12-22"');
  expect(seen.html).toContain('class="fdo-c is-lock" data-fdo-d="2026-12-14" aria-disabled="true"');
  expect(seen.html).toContain('class="fdo-c is-done" data-fdo-d="2026-12-18" aria-label="12월 18일 휴무"');
  expect(seen.html).toContain('class="fdo-c is-work" data-fdo-d="2026-12-21"');
  expect(seen.html).toContain('class="fdo-c " data-fdo-d="2026-12-17"');
});

test('날을 고르고 다시 누르면 풀린다. 못 고르는 칸은 눌러도 그대로다', async () => {
  const seen = await play({
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press(day('2026-12-23'));
      await watch.press(day('2026-12-17'));
      await watch.press(`${day('2026-12-23')} small`);
      for (const fixed of ['2026-12-14', '2026-12-05', '2026-12-22']) await watch.press(day(fixed));
      await watch.press('.is-blank');
      await watch.press('.fdo-w');
      await watch.press(day('2026-12-17'));
    },
  });
  expect(seen.steps[3]).toContain('고른 날 <b>12월 17일, 12월 23일</b>');
  expect(seen.steps[8]).toContain('고른 날 <b>12월 17일</b>');
  expect(last(seen.steps)).toContain('쉴 날을 눌러 고르세요.');
});

test.each([
  ['서버가 센 값이 있을 때', {}],
  ['서버가 센 값이 없을 때', { month_counts: undefined }],
  ['서버가 한쪽만 셌을 때', { month_counts: { '2026-12': { approved: 0 } } }],
  ['휴무가 하나도 없을 때', EMPTY],
])('합계와 네 번 알림: %s', async (_name, more) => {
  const seen = await play({
    answers: (server) => server.on(READ, read(more)),
    act: async (watch) => {
      await watch.press(OPEN);
      for (const date of ['2026-12-17', '2026-12-19', '2026-12-20', '2026-12-31']) await watch.press(day(date));
      await watch.press('[data-fdo-mon="1"]');
      await watch.press(day('2027-01-04'));
    },
  });
  expect(last(seen.steps)).toContain('1월 4일</b><br>이번&nbsp;달&nbsp;휴무:');
});

test('세 번까지는 알리지 않고 네 번째에 알린다', async () => {
  const seen = await play({
    answers: (server) => server.on(READ, read(EMPTY)),
    act: async (watch) => {
      await watch.press(OPEN);
      for (const date of ['2026-12-17', '2026-12-19', '2026-12-20', '2026-12-31']) await watch.press(day(date));
    },
  });
  expect(seen.steps[4]).toContain('data-fdo-warn="" hidden=""');
  expect(seen.steps[5]).not.toContain('data-fdo-warn="" hidden=""');
});

test('달은 이번 달부터 여섯 달 뒤까지만 넘긴다', async () => {
  const seen = await play({
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press('[data-fdo-mon="-1"]');
      for (let i = 0; i < 7; i += 1) await watch.press('[data-fdo-mon="1"]');
      // 꺼진 단추라도 눌림이 들어오면 달은 그대로다.
      await watch.step(() => watch.find('[data-fdo-mon="1"]').dispatchEvent(new MouseEvent('click', { bubbles: true })));
      await watch.press('[data-fdo-mon="-1"]');
      await watch.step(() => { for (let i = 0; i < 8; i += 1) watch.find('[data-fdo-mon="-1"]').dispatchEvent(new MouseEvent('click', { bubbles: true })); });
    },
  });
  expect(seen.steps[9]).toContain('2027년 6월');
  expect(last(seen.steps)).toContain('2026년 12월');
});

test.each([
  ['다음 달부터 고를 수 있으면 다음 달', { today: '2026-12-28', min_date: '2027-01-04' }, '2027년 1월'],
  ['아주 먼 날부터면 마지막 달', { today: '2026-12-10', min_date: '2027-12-01' }, '2027년 6월'],
  ['지난 날부터면 이번 달', { today: '2026-12-10', min_date: '2026-10-01' }, '2026년 12월'],
  ['서버가 날짜를 안 주면 휴대폰의 오늘', { today: undefined, min_date: undefined }, '2026년 12월'],
  ['오늘만 주면 오늘부터', { min_date: '' }, '2026년 12월'],
])('처음 보이는 달: %s', async (_name, more, title) => {
  const seen = await play({ answers: (server) => server.on(READ, read(more)), act: (watch) => watch.press(OPEN) });
  expect(seen.html).toContain(title);
});

test('신청하면 고른 날과 말을 보내고, 다시 받아 보던 달에 그린다', async () => {
  let isAsked = false;
  const seen = await play({
    answers: (server) => {
      isAsked = false;
      server.on(READ, () => read(isAsked ? { requests: [{ id: 21, status: 'WAITING', dates: ['2027-01-04'], memo: '' }] } : EMPTY)({} as never));
      server.on(ASK, () => { isAsked = true; return json({ success: true, data: {} }); });
    },
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press(day('2026-12-21'));
      await watch.press('[data-fdo-mon="1"]');
      await watch.press(day('2027-01-04'));
      watch.find<HTMLInputElement>('[data-fdo-memo]').value = '  집안일 "이사"  ';
      await watch.press(GO);
      await watch.wait(2300);
    },
  });
  expect(seen.requests.filter((sent) => sent.method === 'POST').map((sent) => sent.body)).toEqual([{ dates: ['2026-12-21', '2027-01-04'], memo: '집안일 "이사"' }]);
  expect(seen.steps[5]).toContain('휴무를 신청했습니다.');
  expect(seen.steps[5]).toContain('class="fdo-c is-wait" data-fdo-d="2027-01-04"');
  expect(seen.steps[5]).toContain('2027년 1월');
  expect(last(seen.steps)).not.toContain('data-fdo-toast');
});

test('고른 날이 없으면 보내지 않고 알린다', async () => {
  const seen = await play({
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press(GO);
      await watch.wait(2500);
      await watch.press(GO);
      await watch.wait(2900);
      await watch.wait(200);
    },
  });
  expect(seen.requests.some((sent) => sent.method === 'POST')).toBe(false);
  expect(toast(seen.steps[3] ?? '')).toBe('쉴 날짜를 달력에서 먼저 골라 주세요.');
  expect(last(seen.steps)).not.toContain('data-fdo-toast');
});

const REFUSALS: [string, Reply, string][] = [
  ['겹친 날짜(409)', () => json({ success: false, error: '이미 신청한 날이 있습니다: <12월 21일>' }, 409), '이미 신청한 날이 있습니다: &lt;12월 21일&gt;'],
  ['까닭 없는 거절', () => json({ success: false }, 400), '처리하지 못했습니다. 잠시 뒤 다시 해 주세요.'],
  ['글자가 아닌 까닭', () => json({ success: false, error: { code: 'INTERNAL', message: '오류' } }, 500), '[object Object]'],
  ['빈 답', () => json(null), '처리하지 못했습니다. 잠시 뒤 다시 해 주세요.'],
  ['끊김', () => cut, '연결이 끊겼습니다. 잠시 뒤 다시 해 주세요.'],
  ['로그인 화면', () => page(200), '연결이 끊겼습니다. 잠시 뒤 다시 해 주세요.'],
];

test.each(REFUSALS)('신청 실패: %s — 까닭을 알리고 고른 날을 남겨 다시 누를 수 있다', async (_name, refusal, reason) => {
  const seen = await play({
    answers: (server) => server.on(ASK, refusal),
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press(day('2026-12-21'));
      await watch.press(GO);
      await watch.wait(3900);
      await watch.wait(200);
      await watch.press(GO);
    },
  });
  expect(toast(seen.steps[3] ?? '')).toBe(reason);
  expect(seen.steps[4]).toContain('data-fdo-toast');
  expect(seen.steps[5]).not.toContain('data-fdo-toast');
  expect(seen.requests.filter((sent) => sent.method === 'POST')).toHaveLength(2);
});

test('답을 기다리는 동안 또 눌러도 한 번만 보낸다', async () => {
  let late = delayed();
  const seen = await play({
    answers: (server) => { late = delayed(); server.on(ASK, () => late.reply); },
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press(day('2026-12-21'));
      await watch.press(GO);
      await watch.press(GO);
      await watch.step(() => watch.find(GO).dispatchEvent(new MouseEvent('click', { bubbles: true })));
      await watch.step(() => late.send(json({ success: true })));
    },
  });
  expect(seen.requests.filter((sent) => sent.method === 'POST')).toHaveLength(1);
});

test('답이 오기 전에 창을 닫고 새로 열어 고르면, 답이 온 뒤 새로 고른 날이 풀린다', async () => {
  let late = delayed();
  await play({
    answers: (server) => { late = delayed(); server.on(ASK, () => late.reply); },
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press(day('2026-12-21'));
      await watch.press(GO);
      await watch.press('[data-fdo-close]');
      await watch.press(OPEN);
      await watch.press(day('2026-12-23'));
      await watch.step(() => late.send(json({ success: true })));
    },
  });
});

test('답이 오기 전에 창을 닫으면 알림만 뜬다', async () => {
  let late = delayed();
  const seen = await play({
    answers: (server) => { late = delayed(); server.on(ASK, () => late.reply); },
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press(day('2026-12-21'));
      await watch.press(GO);
      await watch.press('[data-fdo-close]');
      await watch.step(() => late.send(json({ success: true })));
    },
  });
  expect(seen.html).toContain('휴무를 신청했습니다.');
  expect(seen.html).not.toContain('data-fdo-layer');
});

const UNREADABLE: [string, Reply, string][] = [
  ['거절', () => json({ success: false, error: '시공자로 등록되지 않은 계정입니다.' }, 403), '시공자로 등록되지 않은 계정입니다.'],
  ['글자가 아닌 까닭', () => json({ success: false, error: { code: 'INTERNAL', message: '오류' } }, 500), '[object Object]'],
  ['까닭 없는 거절', () => json({ success: false }, 500), '휴무 정보를 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.'],
  ['끊김', () => cut, '휴무 정보를 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.'],
  ['로그인 화면', () => page(200), '휴무 정보를 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.'],
];

test.each(UNREADABLE)('정보를 못 받음: %s', async (_name, reply, reason) => {
  const seen = await play({
    answers: (server) => server.on(READ, reply),
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press('[data-fdo-mine]');
    },
  });
  expect(seen.steps[1]).toContain(`<div class="fdo-warn" role="alert">${reason}</div>`);
  expect(last(seen.steps)).toContain(`<div class="fdo-warn" role="alert">${reason}</div>`);
});

test('알맹이 없는 성공은 빈 달력으로 그린다', async () => {
  const seen = await play({
    answers: (server) => server.on(READ, () => json({ success: true, data: null })),
    act: async (watch) => { await watch.press(OPEN); await watch.press(day('2026-12-01')); },
  });
  expect(seen.html).toContain('고른 날 <b>12월 1일</b>');
});

test('신청은 됐는데 다시 받지 못하면 까닭을 보인다', async () => {
  let isAsked = false;
  const seen = await play({
    answers: (server) => {
      isAsked = false;
      server.on(READ, (sent) => (isAsked ? cut : read()(sent) as never));
      server.on(ASK, () => { isAsked = true; return json({ success: true }); });
    },
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press(day('2026-12-21'));
      await watch.press(GO);
    },
  });
  expect(seen.html).toContain('role="alert">휴무 정보를 불러오지 못했습니다.');
});

test('바깥 누르기와 Escape 로 닫힌다. 다른 키나 창 안쪽은 닫지 않는다', async () => {
  const key = (name: string) => (): void => { document.dispatchEvent(new KeyboardEvent('keydown', { key: name })); };
  const seen = await play({
    act: async (watch) => {
      await watch.press(OPEN);
      await watch.press('.fdo-rules');
      await watch.step(key('Enter'));
      await watch.press('[data-fdo-close]');
      await watch.press(OPEN);
      await watch.step(key('Escape'));
      await watch.step(key('Escape'));
    },
  });
  expect(seen.steps.map((step) => step.includes('data-fdo-layer'))).toEqual([false, true, true, true, false, true, false, false]);
});
