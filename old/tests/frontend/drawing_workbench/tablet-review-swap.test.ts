/** 길게 누르기 안내 띠와, 셸이 화면을 갈아 끼울 때. 이 스크립트는 문서마다 한 번만 듣고 띠도 한 번만 붙인다. */
import { describe, expect, it, vi } from 'vitest';
import { delayed, json } from '../support/server';
import { answered, type Run, Tab } from './dashboard-screen';
import { cardOf, tap } from './tablet-gallery-page';
import {
  act, BAR, confirmUrl, HINT, HINT_KEY, imageOf, note, press, returnUrl, reviewPage, type ReviewOptions, runNewReview, runOldReview, sameReview, shown, thumb,
} from './tablet-review-page';

const CLOSE = `${HINT} button`;
const hints = (): number => document.querySelectorAll(HINT).length;

describe('안내 띠', () => {
  it('처음 온 기기에서 카드 모음 바로 앞에 붙고, 닫으면 기억한다', async () => {
    await sameReview(() => {
      const hint = document.querySelector<HTMLElement>(HINT)!;
      expect(hint.nextElementSibling!.className).toBe('foms-drawing-gallery');
      expect([hint.textContent, window.localStorage.getItem(HINT_KEY)]).toEqual(['카드를 길게 누르면 여러 건을 선택할 수 있습니다×', null]);
      tap(CLOSE);
      expect([hints(), window.localStorage.getItem(HINT_KEY)]).toEqual([0, '1']);
    }, { seen: '' });
  });

  const blocked = (): never => { throw new DOMException('막힘', 'SecurityError'); };
  /** 저장소의 한 가지 일만 막아 둔 브라우저. */
  const withStorage = (name: 'getItem' | 'setItem'): (() => void) => () => {
    vi.spyOn(window, 'localStorage', 'get').mockReturnValue({ getItem: () => null, setItem: () => undefined, [name]: blocked } as unknown as Storage);
  };
  const emptyValue = (): void => { window.localStorage.setItem(HINT_KEY, ''); };

  it.each<[string, ReviewOptions]>([
    ['닫은 적이 있으면', { seen: '1' }], ['모르는 값이 남아 있으면', { seen: '{깨짐' }], ['거짓이라는 글이 남아 있어도', { seen: 'false' }],
    ['저장소가 막혀 있으면', { seen: '', prepare: withStorage('getItem') }], ['태블릿이 아니면', { seen: '', isTablet: false }],
    ['카드가 없으면', { seen: '', ids: [] }], ['카드 모음이 없으면', { seen: '', before: (main) => { main.replaceChildren(); } }],
  ])('%s 붙지 않는다', async (_, options) => {
    const { log } = await sameReview(() => { expect(hints()).toBe(0); }, options);
    expect(log).toEqual([]);
  });

  it.each([['값이 비어 있으면', emptyValue], ['저장소에 적을 수 없어도', withStorage('setItem')]])('%s 붙는다', async (_, prepare) => {
    await sameReview(() => { expect(hints()).toBe(1); }, { seen: '', prepare });
  });

  it('닫은 것을 기억하지 못하면 까닭만 남기고 띠는 닫는다', async () => {
    const { log } = await sameReview(() => {
      tap(CLOSE);
      expect(hints()).toBe(0);
    }, { seen: '', prepare: withStorage('setItem') });
    expect(log).toEqual(['오류 경고 [foms-drawing-review] 힌트 확인 저장 실패 — 다음에 다시 표시됨 SecurityError']);
  });

  it('닫지 않고 다른 화면에 갔다 오면 같은 문서에서는 다시 붙지 않는다', async () => {
    await sameReview(async (tab) => {
      expect(hints()).toBe(1);
      tab.leaveList();
      await tab.enterList();
      expect([hints(), window.localStorage.getItem(HINT_KEY)]).toEqual([0, null]);
    }, { seen: '' });
  });
});

it('여러 번 들어와도 한 번 누르면 창이 한 번 뜨고 한 번만 보낸다', async () => {
  const { log } = await sameReview(async (tab) => {
    tab.server.on(confirmUrl(1), () => json({ success: false, message: '안 됨' }));
    await tab.enterList();
    await tab.enterList();
    const open = vi.spyOn(window.GlobalImageViewer!, 'open');
    await press(thumb(1));
    expect([open.mock.calls.length, document.querySelectorAll(BAR).length]).toEqual([1, 1]);
    await press(act('confirm'));
  });
  expect(log.map((line) => line.split(' ')[0])).toEqual(['POST', '알림']);
});

it('창이 열린 채 다른 화면으로 가도 막대가 남아 있고, 누르면 보낸 뒤 창을 닫는다', async () => {
  const { log } = await sameReview(async (tab) => {
    tab.server.on(confirmUrl(1), () => json({ success: true, message: '됨' }));
    await press(thumb(1));
    tab.leaveList();
    expect(shown()).toMatchObject({ image: imageOf(1), counter: '이 목록 확정 대기 1 / 3' });
    await press(act('confirm'));
    expect(shown()).toBeNull();
  });
  expect(log.slice(1)).toEqual(['알림 토스트 이 목록의 확정 대기 도면을 모두 검토했습니다 — 다음 페이지에서 계속하세요', '알림 토스트 됨']);
});

it('까닭을 적던 창을 연 채 목록을 새로 받아도 적던 글이 남고, 새 목록의 카드로 넘어간다', async () => {
  const { log } = await sameReview(async (tab) => {
    tab.server.on(returnUrl(1), () => json({ success: true, message: '됨' }));
    await press(thumb(1));
    await press(act('revise'));
    note().value = '적던 글';
    tab.leaveList();
    await tab.enterList();
    expect(note().value).toBe('적던 글');
    await press(act('send'));
    expect(document.querySelector(cardOf(1))!.getAttribute('data-foms-drawing-status')).toBe('TRANSFERRED');
    expect(shown()?.status).toBe('됨');
  });
  expect(log[0]).toContain('"note":"적던 글"');
});

it('보내는 사이 다른 화면에 갔다 와도 답이 오면 창을 닫고 알린다. 새 목록의 카드는 그대로다', async () => {
  await sameReview(async (tab) => {
    const slow = delayed();
    tab.server.on(confirmUrl(3), () => slow.reply);
    await press(thumb(3));
    tap(act('confirm'));
    tab.leaveList();
    await tab.enterList();
    slow.send(json({ success: true, message: '됨' }));
    await answered();
    expect(document.querySelector(cardOf(3))).not.toBeNull();
    expect(shown()?.status ?? null).toBe('됨');
  });
});

it.each<[string, Run, Run]>([
  ['옛 스크립트가 남은 탭에 새 화면이', runOldReview, runNewReview], ['새 스크립트가 남은 탭에 옛 화면이', runNewReview, runOldReview],
])('%s 와도 한 번만 일한다', async (_, first, second) => {
  await sameReview(() => undefined);
  const tab = new Tab(first, reviewPage());
  tab.showList();
  await first();
  tab.leaveList();
  tab.showList();
  tab.announce();
  await second();
  tab.server.on(confirmUrl(1), () => json({ success: false, message: '안 됨' }));
  const open = vi.spyOn(window.GlobalImageViewer!, 'open');
  await press(thumb(1));
  await press(act('confirm'));
  expect([open.mock.calls.length, document.querySelectorAll(BAR).length]).toEqual([1, 1]);
  expect(tab.take().map((line) => line.split(' ')[0])).toEqual(['POST', '알림']);
});
