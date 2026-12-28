/** 서버가 빼고 보낸 화면이 필요해지면 셸로 한 번, 그래도 없으면 새로 읽기로 한 번 되돌린다. */
import { afterAll, beforeEach, expect, test } from 'vitest';
import { clear, MINUTE, page, put, sameLog, useFakeClock, widePair, words, type Player, type Script } from './runtime_player';

beforeEach(useFakeClock);
afterAll(clear);

const WIDE = '(min-width: 992px)';
const COARSE = '(pointer: coarse)';
const ANY_COARSE = '(any-pointer: coarse)';
const WIDE_MARK = '<template data-foms-wide-surface-omitted></template>';
const WRITE_MARK = '<template data-foms-write-omitted></template>';
const MAIN = '<main id="main-content"></main>';
const NOTE = 'foms_wide_surface_reload';

interface Setup {
  html?: string;
  media?: string[];
  /** 셸이 조각으로 바꿀 수 있는 주소인지. 적지 않으면 셸이 없는 화면이다. */
  shell?: boolean;
  more?: (player: Player) => void;
}

function open({ html = WIDE_MARK + MAIN, media = [WIDE], shell, more }: Setup = {}): Script {
  return (player) => {
    document.body.innerHTML = html;
    media.forEach((query) => player.media.add(query));
    page.__fomsViewportHintSync = () => player.note('쿠키 맞춤');
    if (shell !== undefined) page.FOMS_ERP_SHELL = makeShell(player, shell);
    more?.(player);
  };
}

function makeShell(player: Player, swaps: boolean): object {
  return {
    getCacheKey: (url: string) => `key|${url}`,
    isShellFragmentSwapUrl: () => swaps,
    invalidateFragmentCache: (...urls: unknown[]) => player.note('캐시 버림', ...urls),
    navigateByShell: (...args: unknown[]) => player.note('셸로 받음', ...args),
  };
}

const swapped = (player: Player): void => player.fire(document, 'foms:erp-shell-fragment-swapped');
const wait = (player: Player): Promise<void> => player.pass(1);

test('셸로 한 번 다시 받고, 그래도 없으면 한 번 새로 읽고, 그래도 없으면 알리고 멈춘다', async () => {
  const log = await sameLog(widePair, open({ shell: true }), async (player) => {
    player.fire(window, 'pageshow', { persisted: true });
    swapped(player);
    swapped(player);
    await player.pass(MINUTE);
    swapped(player);
  });
  expect(words(log)).toEqual(['쿠키 맞춤', '캐시 버림', '셸로 받음', '쿠키 맞춤', '새로 읽음', '쿠키 맞춤', 'warn', '쿠키 맞춤', '새로 읽음', '남은 표식']);
  expect(log[2]!.slice(2)).toEqual([window.location.href, { bypassCache: true, replaceHistory: true }]);
});

test('다시 받은 화면에 넓은 창 화면이 있으면 표식을 지우고 처음으로 돌아간다', async () => {
  const more = (): void => window.sessionStorage.setItem(NOTE, 'x|1');
  const log = await sameLog(widePair, open({ shell: true, more }), (player) => {
    document.body.innerHTML = MAIN;
    swapped(player);
    player.note('표식', player.mark());
    document.body.innerHTML = MAIN + WIDE_MARK;
    swapped(player);
  });
  expect(words(log)).toEqual(['쿠키 맞춤', '캐시 버림', '셸로 받음', '표식', '쿠키 맞춤', '캐시 버림', '셸로 받음', '남은 표식']);
  expect(log[3]![2]).toEqual({});
});

test.each<[string, Setup]>([
  ['셸이 없으면', {}],
  ['조각으로 못 바꾸는 주소면', { shell: false }],
  ['본문 자리가 없으면', { shell: true, html: WIDE_MARK }],
  ['쿠키를 맞추는 함수가 없어도', { more: () => { delete page.__fomsViewportHintSync; } }],
])('%s 바로 새로 읽는다', async (_name, setup) => {
  expect(words(await sameLog(widePair, open(setup), wait))).toContain('새로 읽음');
});

test.each<[string, Setup, boolean]>([
  ['좁은 창', { media: [] }, false],
  ['표식이 없는 넓은 창', { html: MAIN }, false],
  ['마우스 기기의 쓰기 표식', { html: WRITE_MARK }, false],
  ['터치 기기의 쓰기 표식', { html: WRITE_MARK, media: [COARSE] }, true],
  ['좁은 터치 기기의 넓은 창 표식', { media: [COARSE] }, false],
  ['머리 스크립트가 터치로 본 기기', { html: WRITE_MARK, more: () => { page.__fomsPointerHint = () => 'coarse'; } }, true],
  ['머리 스크립트가 마우스로 본 기기', { html: WRITE_MARK, media: [COARSE], more: () => { page.__fomsPointerHint = () => 'fine'; } }, false],
])('%s', async (_name, setup, reloads) => {
  expect(words(await sameLog(widePair, open(setup), wait)).includes('새로 읽음')).toBe(reloads);
});

test('창이 넓어지면 받아 둔 화면을 버리고 다시 받고, 좁아지면 버리지 않는다', async () => {
  const log = await sameLog(widePair, open({ media: [], shell: true }), async (player) => {
    for (const on of [true, false, true]) {
      player.setMedia(WIDE, on);
      player.note(on ? '넓어짐' : '좁아짐');
      await wait(player);
    }
  });
  const again = ['캐시 버림', '넓어짐', '쿠키 맞춤', '캐시 버림', '셸로 받음'];
  expect(words(log)).toEqual([...again, '좁아짐', ...again, '남은 표식']);
  expect(log[0]).toHaveLength(2);
});

test('받는 중에 창이 또 바뀌면 다시 본다', async () => {
  const log = await sameLog(widePair, open({ shell: true }), async (player) => {
    player.setMedia(WIDE, true);
    await wait(player);
  });
  expect(words(log)).toContain('새로 읽음');
});

test.each([COARSE, ANY_COARSE])('%s 가 바뀌면 다시 본다', async (query) => {
  const log = await sameLog(widePair, open({ html: WRITE_MARK, media: [] }), async (player) => {
    page.__fomsPointerHint = () => 'coarse';
    player.setMedia(query, true);
    player.note('바뀜');
    await wait(player);
  });
  expect(words(log)).toEqual(['바뀜', '쿠키 맞춤', '새로 읽음', '남은 표식']);
});

test('처음 여는 문서에서는 다 실린 뒤에 본다', async () => {
  const more = (player: Player): void => { player.readyState = 'interactive'; };
  const log = await sameLog(widePair, open({ more }), (player) => {
    player.note('실림');
    page.FOMS_ERP_SHELL = makeShell(player, true);
    player.fire(document, 'DOMContentLoaded');
    player.fire(window, 'load');
    player.fire(window, 'pageshow', { persisted: false });
  });
  expect(words(log)).toEqual(['실림', '쿠키 맞춤', '캐시 버림', '셸로 받음', '남은 표식']);
  for (const type of ['DOMContentLoaded', 'load']) {
    const one = await sameLog(widePair, open({ more }), (player) => player.fire(type === 'load' ? window : document, type));
    expect(words(one)).toContain('새로 읽음');
  }
});

test.each([
  ['같은 주소를 1분 안에', () => `${window.location.href}|${Date.now() - MINUTE + 1}`, false],
  ['같은 주소를 1분 전에', () => `${window.location.href}|${Date.now() - MINUTE}`, true],
  ['다른 주소를 방금', () => `/other|${Date.now()}`, true],
  ['깨진 표식', () => '깨짐', true],
])('%s 새로 읽었을 때', async (_name, text, reloads) => {
  const log = await sameLog(widePair, open({ more: () => window.sessionStorage.setItem(NOTE, text()) }), wait);
  expect(words(log).includes('새로 읽음')).toBe(reloads);
});

test('저장소를 못 쓰면 한 번만 알리고 새로 읽지 않는다', async () => {
  const fail = (): never => { throw new Error('막힘'); };
  for (const store of [{ getItem: fail }, { getItem: () => null, setItem: fail }]) {
    const more = (player: Player): void => { player.mark = () => ''; put(window, 'sessionStorage', () => store); };
    const log = await sameLog(widePair, open({ more }), swapped);
    expect(words(log)).toEqual(['쿠키 맞춤', 'warn', '쿠키 맞춤', '남은 표식']);
  }
});

test('한 문서에서 한 번만 돈다', async () => {
  const log = await sameLog(widePair, open({ more: () => { page.__FOMS_WIDE_SURFACE_RECOVER_BOUND = true; } }), swapped);
  expect(words(log)).toEqual(['남은 표식']);
  await sameLog(widePair, open(), (player) => player.note('표시', page.__FOMS_WIDE_SURFACE_RECOVER_BOUND));
});
