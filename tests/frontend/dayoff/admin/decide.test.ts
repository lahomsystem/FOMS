/** 받아 주기와 안 됨 — 보내는 것과 알리는 글이 옛 스크립트와 같다. */
import { beforeEach, describe, expect, test, vi } from 'vitest';
import { useHandClock } from '../../ship_board/watched';
import type { Reply } from '../../support/server';
import { cut, delayed, json, page } from '../../support/server';
import {
  approveButton, approveOf, BAR, DESK, OPEN, PAST, PHONE, play, READ, read, reads, REASON, rejectButton, rejectOf, SEND, sends,
  SETTINGS, textIn, toast, WAITING,
} from './scenes';

useHandClock();
beforeEach(() => { vi.setSystemTime(new Date('2026-12-10T09:00:00')); });

const done: Reply = () => json({ success: true, data: {} });
const FAILURES: [string, Reply, string][] = [
  ['이미 처리됨', () => json({ success: false, error: '이미 처리된 신청입니다.' }, 409), '이미 처리된 신청입니다.'],
  ['까닭 없는 실패', () => json({ success: false }, 500), '처리하지 못했습니다. 잠시 뒤 다시 해 주세요.'],
  ['글자가 아닌 까닭', () => json({ success: false, error: { code: 'INTERNAL', message: '오류' } }, 500), '[object Object]'],
  ['빈 답', () => json(null), '처리하지 못했습니다. 잠시 뒤 다시 해 주세요.'],
  ['로그인 화면', () => page(200), '연결이 끊겼습니다. 잠시 뒤 다시 해 주세요.'],
  ['끊김', () => cut, '연결이 끊겼습니다. 잠시 뒤 다시 해 주세요.'],
];

describe('받아 주기', () => {
  test.each([['휴대폰', PHONE, BAR], ['컴퓨터', DESK, OPEN]])('%s: 보내고 알린 뒤 목록을 다시 받는다', async (_name, markup, open) => {
    let isDone = false;
    const seen = await play({
      markup,
      answers: (server) => {
        isDone = false;
        server.on(READ, (sent) => read(isDone ? WAITING.slice(1) : WAITING)(sent));
        server.on(approveOf('21'), (sent) => { isDone = true; return done(sent); });
      },
      act: async (watch) => {
        await watch.press(open);
        await watch.press(approveButton(21));
        await watch.wait(2300);
      },
    });
    expect(sends(seen)).toEqual([['/api/shipment/dayoff/21/approve', {}]]);
    expect(toast(seen.steps[2])).toBe('받아 주었습니다. 기사님 달력에 휴무가 들어갑니다.');
    expect(seen.html).not.toContain('role="status"');
    expect(seen.html).not.toContain('data-fdo-req="21"');
    expect(textIn(seen.html, '[data-fdo-admin-count]')).toBe('2');
    expect(seen.calls.some(([what]) => what === 'reload')).toBe(false);
  });

  test('설정 화면에서는 다시 받지 않고 잠깐 뒤 화면을 새로 읽는다', async () => {
    const seen = await play({
      markup: SETTINGS,
      answers: (server) => server.on(approveOf('21'), done),
      act: async (watch) => {
        await watch.press(approveButton(21));
        await watch.wait(800);
        watch.note('800ms 까지');
        await watch.wait(200);
      },
    });
    expect(seen.calls.slice(-2)).toEqual([['800ms 까지'], ['reload']]);
    expect(reads(seen)).toEqual(['WAITING']);
    expect(seen.html).toMatch(/data-fdo-approve="21" disabled=""/);
  });

  test('답을 기다리는 동안 또 눌러도 한 번만 보낸다', async () => {
    let late = delayed();
    const seen = await play({
      markup: PHONE,
      answers: (server) => { late = delayed(); server.on(approveOf('21'), () => late.reply); },
      act: async (watch) => {
        await watch.press(BAR);
        await watch.press(approveButton(21));
        await watch.step(() => watch.find(approveButton(21)).dispatchEvent(new MouseEvent('click', { bubbles: true })));
        await watch.step(() => late.send(json({ success: true })));
      },
    });
    expect(sends(seen)).toHaveLength(1);
  });

  test.each(FAILURES)('실패: %s — 까닭을 4초 알리고 다시 누를 수 있다', async (_name, reply, reason) => {
    const seen = await play({
      markup: PHONE,
      answers: (server) => server.on(approveOf('21'), reply),
      act: async (watch) => {
        await watch.press(BAR);
        await watch.press(approveButton(21));
        await watch.wait(3800);
        await watch.press(approveButton(21));
        await watch.wait(4100);
      },
    });
    expect(toast(seen.steps[2])).toBe(reason);
    expect(toast(seen.steps[3])).toBe(reason);
    expect(seen.steps[4]?.match(/role="status"/g)).toHaveLength(1);
    expect(seen.html).not.toContain('role="status"');
    expect(sends(seen)).toHaveLength(2);
    expect(reads(seen)).toEqual(['WAITING']);
  });

  test('지난 신청을 펼쳐 두었으면 그것도 다시 받는다', async () => {
    const seen = await play({
      markup: PHONE,
      answers: (server) => server.on(approveOf('22'), done),
      act: async (watch) => {
        await watch.press(BAR);
        await watch.press(PAST);
        await watch.press(approveButton(22));
      },
    });
    expect(reads(seen)).toEqual(['WAITING', 'ALL', 'WAITING', 'ALL']);
  });
});

describe('안 됨', () => {
  test('까닭을 적어 보내면 창을 닫고 알린 뒤 목록을 다시 받는다', async () => {
    const seen = await play({
      markup: PHONE,
      answers: (server) => server.on(rejectOf('21'), done),
      act: async (watch) => {
        await watch.press(BAR);
        await watch.press(rejectButton(21));
        watch.find<HTMLInputElement>(REASON).value = '  그날 "큰" 시공  ';
        await watch.press(SEND);
      },
    });
    expect(textIn(seen.steps[2], '.fdo-sh-t')).toBe('홍길동 · 12월 28일, 29일, 1월 4일 안 됨');
    expect(sends(seen)).toEqual([['/api/shipment/dayoff/21/reject', { reason: '그날 "큰" 시공' }]]);
    expect(toast(seen.html)).toBe('안 됨으로 보냈습니다. 기사님 화면에 까닭이 보입니다.');
    expect(seen.html).not.toContain('admin-reject');
    expect(seen.html).toContain('admin-list');
    expect(reads(seen)).toEqual(['WAITING', 'WAITING']);
  });

  test('까닭이 비었으면 보내지 않고 입력칸으로 간다. 준비된 까닭을 누르면 칸에 들어간다', async () => {
    const seen = await play({
      markup: SETTINGS,
      answers: (server) => server.on(rejectOf('22'), done),
      act: async (watch) => {
        const isInBox = (): boolean => document.activeElement === document.querySelector(REASON);
        await watch.press(rejectButton(22));
        watch.find<HTMLInputElement>(REASON).value = '   ';
        watch.note('처음', isInBox());
        await watch.press(SEND);
        watch.note('빈 까닭', isInBox());
        watch.find(REASON).blur();
        await watch.press('[data-fdo-chip]');
        watch.note('준비된 까닭', isInBox(), watch.find<HTMLInputElement>(REASON).value);
        await watch.press(SEND);
      },
    });
    expect(seen.calls).toContainEqual(['처음', false]);
    expect(seen.calls).toContainEqual(['빈 까닭', true]);
    expect(seen.calls).toContainEqual(['준비된 까닭', true, '그날 시공이 많습니다']);
    expect(sends(seen)).toEqual([['/api/shipment/dayoff/22/reject', { reason: '그날 시공이 많습니다' }]]);
    expect(seen.calls.some(([what]) => what === 'reload')).toBe(false);
  });

  test.each(FAILURES)('실패: %s — 창과 적은 까닭을 남기고 다시 누를 수 있다', async (_name, reply, reason) => {
    const seen = await play({
      markup: DESK,
      answers: (server) => server.on(rejectOf('21'), reply),
      act: async (watch) => {
        await watch.press(OPEN);
        await watch.press(rejectButton(21));
        watch.find<HTMLInputElement>(REASON).value = '바쁨';
        await watch.press(SEND);
        watch.note('남은 까닭', watch.find<HTMLInputElement>(REASON).value);
        await watch.press(SEND);
      },
    });
    expect(toast(seen.html)).toBe(reason);
    expect(seen.calls).toContainEqual(['남은 까닭', '바쁨']);
    expect(sends(seen)).toHaveLength(2);
    expect(reads(seen)).toEqual(['WAITING']);
  });

  test('답을 기다리는 동안 또 눌러도 한 번만 보낸다', async () => {
    let late = delayed();
    const seen = await play({
      markup: PHONE,
      answers: (server) => { late = delayed(); server.on(rejectOf('21'), () => late.reply); },
      act: async (watch) => {
        await watch.press(BAR);
        await watch.press(rejectButton(21));
        await watch.press('[data-fdo-chip]');
        await watch.press(SEND);
        await watch.step(() => watch.find(SEND).dispatchEvent(new MouseEvent('click', { bubbles: true })));
        await watch.step(() => late.send(json({ success: true })));
      },
    });
    expect(sends(seen)).toHaveLength(1);
  });

  test('그사이 목록에서 사라진 신청이면 창을 열지 않는다', async () => {
    const seen = await play({
      markup: PHONE,
      act: async (watch) => {
        await watch.press(BAR);
        watch.find(rejectButton(21)).setAttribute('data-fdo-reject', '999');
        await watch.press('[data-fdo-reject="999"]');
      },
    });
    expect(seen.html).not.toContain('admin-reject');
  });
});
