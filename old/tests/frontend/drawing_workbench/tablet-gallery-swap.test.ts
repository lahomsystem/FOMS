/** 셸이 화면을 갈아 끼울 때. 카드 모음의 스크립트는 문서마다 한 번만 듣고, 고르던 것은 비운다. */
import { expect, it, vi } from 'vitest';
import { cut, delayed, json } from '../support/server';
import { answered, type Run, same, Tab } from './dashboard-screen';
import {
  BAR, BULK, cardOf, galleryHtml, holdTablet, longPress, markStyled, openSheet, picked, pointer, runNewGallery, runOldGallery, sameGallery,
  SEND, tap, touch,
} from './tablet-gallery-page';

const NOTHING = { cards: [], boxes: [], bar: null };
const ONE = { cards: ['1'], boxes: ['1'], bar: '1건 선택됨' };
const POST = 'POST /api/orders/7/drawing-wizard/transfer-pending';

it('고르다가 다른 화면에 갔다 오면 고른 것을 비우고, 막대는 감춰 두었다가 다시 쓴다', async () => {
  await sameGallery(async (tab) => {
    longPress(cardOf(1));
    const bar = document.querySelector(BAR);
    tab.leaveList();
    expect(picked()).toEqual(NOTHING);
    await tab.enterList();
    expect(picked()).toEqual(NOTHING);
    touch(cardOf(2));
    expect(picked()).toEqual(NOTHING);
    longPress(cardOf(1));
    expect(picked()).toEqual(ONE);
    expect(document.querySelectorAll(BAR)).toHaveLength(1);
    expect(document.querySelector(BAR)).toBe(bar);
  });
});

it('여러 번 들어와도 한 번 누르면 한 번만 고르고 한 번만 보낸다', async () => {
  const { log } = await sameGallery(async (tab) => {
    await tab.enterList();
    await tab.enterList();
    longPress(cardOf(1));
    touch(cardOf(2));
    expect(picked().bar).toBe('2건 선택됨');
    tap(BULK);
    await answered();
    tab.server.on(POST, () => json({ success: false, message: '안 됨' }));
    openSheet('7');
    tap(SEND);
    await answered();
  });
  expect(log.filter((line) => line.startsWith('창 열림'))).toHaveLength(1);
  expect(log.slice(2).map((line) => line.split(' ')[0])).toEqual(['물음', 'POST', '알림']);
});

it('같은 화면에서 갈아 끼웠다는 알림만 와도 고른 것을 비운다', async () => {
  await sameGallery((tab) => {
    longPress(cardOf(1));
    tab.announce();
    expect(picked()).toEqual(NOTHING);
  });
});

it('본문만 바뀌었다는 알림에는 고른 것을 비우지 않는다', async () => {
  await sameGallery((tab) => {
    longPress(cardOf(1));
    tab.showList();
    document.dispatchEvent(new Event('foms:main-content-swapped'));
    expect(picked()).toEqual({ ...NOTHING, bar: '1건 선택됨' });
    touch(cardOf(1));
    expect(picked()).toEqual({ ...NOTHING, bar: '0건 선택됨' });
  });
});

it('누르는 사이 화면이 바뀌면 길게 누르기를 그만둔다', async () => {
  await sameGallery(async (tab) => {
    pointer('down', cardOf(1));
    await tab.enterList();
    vi.advanceTimersByTime(500);
    expect(picked()).toEqual(NOTHING);
  });
});

it('길게 누른 직후 화면이 바뀌면 다음 누름을 버리지 않는다', async () => {
  const { log } = await sameGallery(async (tab) => {
    pointer('down', cardOf(1));
    vi.advanceTimersByTime(500);
    await tab.enterList();
    tap(cardOf(1));
  });
  expect(log).toEqual(['링크 /erp/drawing-workbench/1']);
});

it.each([
  ['보냈으면 알리고 새로 읽는다', json({ success: true }), ['알림 전달되었습니다.', '새로 읽음']],
  ['거절당하면 알린다', json({ success: false, message: '안 됨' }), ['알림 오류: 안 됨']],
  ['끊기면 알린다', cut, ['오류 [tablet-drawing-gallery] 시트 전달 실패 TypeError', '알림 전달 중 오류가 발생했습니다.']],
])('보내는 사이 다른 화면에 갔다 와도 %s', async (_, answer, told) => {
  const { log } = await sameGallery(async (tab) => {
    const slow = delayed();
    tab.server.on(POST, () => slow.reply);
    const sheet = openSheet('7');
    tap(SEND);
    sheet.remove();
    tab.leaveList();
    await tab.enterList();
    openSheet('7');
    slow.send(answer);
    await answered();
    expect(document.querySelector<HTMLButtonElement>(SEND)!.disabled).toBe(false);
  });
  expect(log.slice(2)).toEqual(told);
});

it('고친 도면을 보내는 사이 시트를 다시 열었으면 새 시트에는 까닭을 적지 않는다', async () => {
  await sameGallery(async (tab) => {
    const slow = delayed();
    tab.server.on('GET /api/orders/7/drawing/fix/progress', () => json({ success: true, data: { plan: {} } }));
    tab.server.on(POST, () => slow.reply);
    const sheet = openSheet('7', { fix: true });
    sheet.querySelector('textarea')!.value = '메모';
    tap(SEND);
    await answered();
    sheet.remove();
    const again = openSheet('7', { fix: true });
    slow.send(json({ success: false, error: '안 됨' }));
    await answered();
    expect(sheet.querySelector('[data-foms-drawing-fix-msg]')!.textContent).toBe('안 됨');
    expect(again.querySelector<HTMLElement>('[data-foms-drawing-fix-msg]')!.hidden).toBe(true);
  });
});

/** 스위치를 바꾼 탭. 앞의 스크립트가 남아 있는데 뒤의 화면이 온다. */
async function mixedTab(first: Run, second: Run): Promise<Tab> {
  await same(() => undefined);
  const tab = new Tab(first, { page: galleryHtml });
  holdTablet();
  tab.showList();
  await first();
  tab.leaveList();
  tab.showList();
  tab.announce();
  await second();
  return tab;
}

it.each([['옛 스크립트가 남은 탭에 새 화면이', runOldGallery, runNewGallery], ['새 스크립트가 남은 탭에 옛 화면이', runNewGallery, runOldGallery]])('%s 와도 한 번만 일한다', async (_, first, second) => {
  const tab = await mixedTab(first, second);
  longPress(cardOf(1));
  touch(cardOf(2));
  expect(picked().cards).toEqual(['1', '2']);
  expect(document.querySelectorAll(BAR)).toHaveLength(1);
  tab.server.on(POST, () => json({ success: false, message: '안 됨' }));
  openSheet('7');
  tap(SEND);
  await answered();
  expect(tab.take().map((line) => line.split(' ')[0])).toEqual(['물음', 'POST', '알림']);
  markStyled(false);
});

it('까닭이 묶음으로 오면 새것은 그 안의 글을 보인다', async () => {
  await same(() => undefined);
  const tab = new Tab(runNewGallery, { page: galleryHtml });
  holdTablet();
  await tab.enterList();
  tab.server.on(POST, () => json({ success: false, message: { code: 'NO', message: '권한이 없습니다.' }, error: { code: 'NO', message: '보낼 수 없습니다.' } }));
  tab.server.on('GET /api/orders/7/drawing/fix/progress', () => json({ success: true, data: { plan: {} } }));
  const sheet = openSheet('7');
  tap(SEND);
  await answered();
  expect(tab.take().pop()).toBe('알림 오류: 권한이 없습니다.');
  sheet.remove();
  openSheet('7', { fix: true }).querySelector('textarea')!.value = '메모';
  tap(SEND);
  await answered();
  expect(document.querySelector('[data-foms-drawing-fix-msg]')!.textContent).toBe('보낼 수 없습니다.');
  markStyled(false);
});
