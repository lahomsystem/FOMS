/** 서버가 빼고 보낸 휴대폰 화면이 필요해지면 셸로 한 번, 그래도 없으면 새로 읽기로 한 번 되돌린다. */
import { afterAll, beforeEach, expect, test } from 'vitest';
import { clear, MINUTE, page, put, words, type Player, type Script } from './runtime_player';
import { sameShellDay, useShellClock } from './whole_shell';

beforeEach(useShellClock);
afterAll(clear);

const HIDDEN = '((min-width: 992px) and (orientation: landscape)), ((min-width: 992px) and (pointer: fine)), ((min-width: 992px) and (pointer: none))';
const MARK = '<template data-foms-mobile-surface-omitted></template>';
const NOTE = 'foms_mobile_surface_reload';

interface Setup { hidden?: boolean; main?: boolean; more?: () => void }

function open({ hidden = false, main = true, more }: Setup = {}): Script {
  return (player) => {
    player.readyState = 'loading';
    document.body.innerHTML = main ? `<main id="main-content">${MARK}</main>` : MARK;
    page.__reply = MARK;
    if (hidden) player.media.add(HIDDEN);
    page.__fomsViewportHintSync = () => player.note('쿠키 맞춤');
    more?.();
  };
}

const swapped = (player: Player): void => player.fire(document, 'foms:erp-shell-fragment-swapped');
const soon = (player: Player): Promise<void> => player.pass(10);

test('셸로 한 번 다시 받고, 그래도 없으면 한 번 새로 읽고, 그래도 없으면 알리고 멈춘다', async () => {
  const log = await sameShellDay(async (player) => {
    await soon(player);
    swapped(player);
  }, open());
  expect(words(log)).toEqual(['쿠키 맞춤', '요청', '쿠키 맞춤', '새로 읽음', '쿠키 맞춤', 'warn', '남은 표식']);
});

test('1분이 지나면 다시 새로 읽는다', async () => {
  const log = await sameShellDay(async (player) => {
    await soon(player);
    await player.pass(MINUTE - 20);
    swapped(player);
    await player.pass(20);
    swapped(player);
  }, open());
  expect(words(log).filter((word) => word === '새로 읽음')).toHaveLength(2);
});

test('휴대폰 화면이 오면 표식을 지우고 처음으로 돌아간다', async () => {
  const log = await sameShellDay(async (player) => {
    await soon(player);
    player.note('표식', player.mark());
    document.getElementById('main-content')!.innerHTML = MARK;
    swapped(player);
  }, open({ more: () => { page.__reply = '<p>휴대폰 화면</p>'; window.sessionStorage.setItem(NOTE, 'x|1'); } }));
  expect(words(log)).toEqual(['쿠키 맞춤', '요청', '표식', '쿠키 맞춤', '요청', '남은 표식']);
  expect(log[2]![2]).not.toHaveProperty(NOTE);
});

test('본문 자리가 없으면 바로 새로 읽는다', async () => {
  expect(words(await sameShellDay(soon, open({ main: false })))).toEqual(['쿠키 맞춤', '새로 읽음', '남은 표식']);
});

test('조각으로 못 바꾸는 주소면 바로 새로 읽는다', async () => {
  expect(words(await sameShellDay(soon, open(), '/erp/orders/3/edit'))).toEqual(['쿠키 맞춤', '새로 읽음', '남은 표식']);
});

test('쿠키를 맞추는 함수가 없어도 되돌린다', async () => {
  const log = await sameShellDay(soon, open({ more: () => { delete page.__fomsViewportHintSync; } }));
  expect(words(log)).toEqual(['요청', '새로 읽음', '남은 표식']);
});

test('저장소를 못 쓰면 한 번 알리고 새로 읽지 않는다', async () => {
  const empty = { clear: () => {} };
  const noStore = (): void => put(window, 'sessionStorage', () => { throw new Error('막힘'); });
  const log = await sameShellDay(async (player) => {
    await soon(player);
    swapped(player);
    page.sessionStorage = empty;
  }, open({ main: false, more: noStore }));
  expect(words(log)).toEqual(['쿠키 맞춤', 'warn', '쿠키 맞춤', '남은 표식']);
});

test('넓은 창에서는 두었다가, 좁아지면 받아 둔 화면을 버리고 다시 받는다', async () => {
  const log = await sameShellDay(async (player) => {
    page.FOMS_ERP_SHELL.prefetchShellFragment(`${window.location.origin}/erp/dashboard`);
    await soon(player);
    player.setMedia(HIDDEN, false);
    player.note('좁아짐');
    await soon(player);
    page.FOMS_ERP_SHELL.prefetchShellFragment(`${window.location.origin}/erp/dashboard`);
    await soon(player);
    player.setMedia(HIDDEN, true);
    player.note('넓어짐');
    await soon(player);
  }, open({ hidden: true }));
  expect(words(log)).toEqual(['요청', '좁아짐', '쿠키 맞춤', '요청', '쿠키 맞춤', '새로 읽음', '요청', '넓어짐', '남은 표식']);
});

test('뒤로 가기로 되살아난 문서도 본다', async () => {
  const log = await sameShellDay((player) => {
    player.media.delete(HIDDEN);
    player.fire(window, 'pageshow', { persisted: false });
    player.note('되살아남');
    player.fire(window, 'pageshow', { persisted: true });
  }, open({ hidden: true }));
  expect(log[0]![1]).toBe('되살아남');
  expect(words(log)).toContain('쿠키 맞춤');
});
