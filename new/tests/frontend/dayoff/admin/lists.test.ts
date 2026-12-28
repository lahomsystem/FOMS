/** 휴대폰 목록 · 컴퓨터 창 · 설정 칸에 보이는 글 — 옛 스크립트와 같다. */
import { beforeEach, describe, expect, test, vi } from 'vitest';
import { useHandClock } from '../../ship_board/watched';
import { cut, delayed, json, page } from '../../support/server';
import { BAR, DESK, OPEN, PAST, PHONE, play, POP, READ, read, reads, SETTINGS, textIn, WAITING } from './scenes';

useHandClock();
beforeEach(() => { vi.setSystemTime(new Date('2026-12-10T09:00:00')); });

const LIST = '[data-fdo-admin-main]';
const card = (id: number): string => `${LIST} [data-fdo-req="${id}"]`;
const popRow = (id: number): string => `${POP} [data-fdo-req="${id}"]`;
const settingsRow = (id: number): string => `[data-fdo-admin-settings] [data-fdo-req="${id}"]`;

test('휴대폰 목록: 쉬려는 날 · 이번 달 합계 · 겹친 시공을 보인다', async () => {
  const seen = await play({ markup: PHONE, act: (watch) => watch.press(BAR) });
  expect(textIn(seen.html, card(21))).toBe(
    '홍길동기다림12월 28일(월) · 29일(화) · 1월 4일(월)12-08 신청 · 병원 <예약> & 검사이번 달 휴무: 받은 휴무 2번 + 아직 안 받은 신청 2번 + 이번 신청 1번 = 5번'
    + '12월 28일(월)에 이미 시공 3곳이 잡혀 있습니다1월 4일(월)에 이미 시공 1곳이 잡혀 있습니다안 됨받아 주기');
  expect(textIn(seen.html, card(22))).toContain('12월 30일(수) 하루12-09 신청이번 달 휴무: 받은 휴무 2번 + 이번 신청 1번 = 3번');
  expect(textIn(seen.html, card(23))).toContain('받은 휴무 0번 + 이번 신청 2번 = 4번');
  expect(textIn(seen.html, `${card(21)} .fdo-over`)).toBe('5번');
  expect(textIn(seen.html, `${card(22)} .fdo-over`)).toBeUndefined();
});

test('휴대폰 목록: 지난 신청을 펼치고 다시 접는다', async () => {
  const seen = await play({
    markup: PHONE,
    act: async (watch) => {
      await watch.press(BAR);
      await watch.press(PAST);
      await watch.press(PAST);
    },
  });
  expect(textIn(seen.steps[2], card(12))).toBe('김철수안 됨12월 20일(일) · 21일(월)12-02 신청 · 여행까닭: 일이 "몰린" 날');
  expect(textIn(seen.steps[2], card(14))).toContain('기사님이 취소');
  expect(textIn(seen.steps[2], card(15))).toContain('기사님이 취소');
  expect(textIn(seen.html, card(12))).toBeUndefined();
  expect(reads(seen)).toEqual(['WAITING', 'ALL']);
});

test('컴퓨터 창: 단추 아래에 열고, 이번 달 번수와 겹친 시공을 짧게 보인다', async () => {
  const seen = await play({ markup: DESK, act: (watch) => watch.press(OPEN) });
  expect(textIn(seen.html, popRow(21))).toBe(
    '홍길동12-08 신청 · 병원 <예약> & 검사12월 28일(월) · 29일(화) · 1월 4일(월)28일 시공 3곳 잡혀 있음, 4일 시공 1곳 잡혀 있음5번안 됨 받아 주기');
  expect(textIn(seen.html, `${POP} .fdo-h`)).toContain('기다리는 3건');
  expect(seen.html).toContain('href="/erp/shipment-settings?tab=workers&amp;x=1"');
  expect(seen.html).toContain('style="top: 8px;"');
});

test('컴퓨터 창: 화면 크기를 줄여 쓰면 자리를 배율로 나눈다', async () => {
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockReturnValue({ bottom: 65 } as DOMRect);
  const root = document.documentElement;
  root.setAttribute('data-foms-ui-zoom', '0.8');
  try {
    const seen = await play({
      markup: DESK,
      answers: () => { vi.stubGlobal('fomsUiZoom', () => 0.8); },
      act: (watch) => watch.press(OPEN),
    });
    expect(seen.html).toContain('style="top: 91px;"');
  } finally {
    root.removeAttribute('data-foms-ui-zoom');
  }
});

test('설정 칸: 받으면 바로 보이고, 지난 신청 표를 아래에 펼친다', async () => {
  const seen = await play({ markup: SETTINGS, act: (watch) => watch.press(PAST) });
  expect(textIn(seen.steps[0], settingsRow(21))).toBe(
    '홍길동12월 28일(월) · 29일(화) · 1월 4일(월)병원 <예약> & 검사받은 휴무 2번 + 안 받은 신청 2번 + 이번 1번 = 5번28일 3곳, 4일 1곳안 됨 받아 주기');
  expect(textIn(seen.steps[0], settingsRow(22))).toBe('김철수12월 30일(수)—받은 휴무 2번 + 이번 1번 = 3번없음안 됨 받아 주기');
  expect(textIn(seen.html, settingsRow(12))).toBe('김철수12월 20일(일) · 21일(월)여행12-02 신청 · 여행일이 "몰린" 날안 됨');
  expect(textIn(seen.html, settingsRow(14))).toContain('남은 글기사님이 취소');
  expect(seen.html).not.toContain('data-fdo-admin-settings="" hidden');
});

describe('신청이 하나도 없을 때', () => {
  test.each([['휴대폰', PHONE, BAR], ['컴퓨터', DESK, OPEN], ['설정', SETTINGS, PAST]])('%s', async (_name, markup, open) => {
    const seen = await play({
      markup,
      answers: (server) => server.on(READ, () => json({ success: true, data: {} })),
      act: async (watch) => {
        await watch.press(open);
        if (markup === PHONE) await watch.press(PAST);
      },
    });
    expect(seen.html).toContain('기다리는 신청이 없습니다.');
    expect(seen.html.includes('지난 신청이 없습니다.')).toBe(markup !== DESK);
  });
});

test.each([
  ['끊김', () => cut],
  ['로그인 화면', () => page(200)],
  ['권한 없음', () => json({ success: false, error: '권한이 없습니다.' }, 403)],
  ['빈 답', () => json(null)],
])('신청을 못 받음: %s — 여는 단추와 설정 칸을 숨긴 채 둔다', async (_name, reply) => {
  for (const markup of [PHONE, DESK, SETTINGS]) {
    const seen = await play({ markup, answers: (server) => server.on(READ, reply), act: () => Promise.resolve() });
    expect(seen.html).toMatch(/data-fdo-admin-(bar|open|settings)=""[^>]* hidden=""/);
  }
});

test('지난 신청만 못 받으면 빈 목록으로 보인다', async () => {
  const seen = await play({
    markup: PHONE,
    answers: (server) => server.on(READ, (sent) => (sent.query.status === 'ALL' ? json({ success: false }, 500) : read()(sent))),
    act: async (watch) => {
      await watch.press(BAR);
      await watch.press(PAST);
    },
  });
  expect(textIn(seen.html, LIST)).toContain('지난 신청이 없습니다.');
});

test.each([
  ['센 값이 오면 그 값', { waiting_count: 7 }, '7'],
  ['0 이나 빈 값이면 받은 신청 수', { waiting_count: 0 }, '3'],
])('기다리는 수: %s', async (_name, more, count) => {
  const seen = await play({ markup: DESK, answers: (server) => server.on(READ, read(WAITING, more)), act: () => Promise.resolve() });
  expect(textIn(seen.html, '[data-fdo-admin-count]')).toBe(count);
});

test('답이 오기 전에 연 목록은 답이 오면 채운다', async () => {
  let late = delayed();
  const seen = await play({
    markup: PHONE,
    answers: (server) => { late = delayed(); server.on(READ, () => late.reply); },
    act: async (watch) => {
      await watch.press(BAR);
      await watch.step(() => late.send(json({ success: true, data: { requests: WAITING } })));
    },
  });
  expect(seen.steps[1]).toContain('기다리는 신청이 없습니다.');
  expect(textIn(seen.html, card(21))).toContain('홍길동');
});
