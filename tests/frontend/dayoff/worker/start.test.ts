/** 여는 길 · 서랍의 "대기 n" · 주 달력의 "휴무" — 옛 스크립트와 같다. */
import { readFileSync } from 'node:fs';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import type { Watch } from '../../ship_board/watched';
import { useHandClock } from '../../ship_board/watched';
import { settled } from '../../support/screen';
import { cut, delayed, json, startServer } from '../../support/server';
import { DRAWER, EMPTY, HOME, NO_BUTTON, OPEN, play, read, READ } from './scenes';

useHandClock();
beforeEach(() => { vi.setSystemTime(new Date('2026-12-10T09:00:00')); });
afterEach(() => { window.history.replaceState(null, '', '/'); });

const SWAPS = ['foms:erp-shell-fragment-swapped', 'foms:main-content-swapped'];
const swap = (name: string, markup: string) => (): void => {
  const root = document.body.firstElementChild;
  if (root) root.outerHTML = markup;
  document.dispatchEvent(new CustomEvent(name));
};
const reads = (seen: { requests: { method: string }[] }): number => seen.requests.filter((sent) => sent.method === 'GET').length;

test('처음 화면에서 받아 기다리는 신청 수와 휴무 날을 표시한다', async () => {
  let late = delayed();
  const seen = await play({
    markup: HOME.replace('data-date="2026-12-17">', 'data-date="2026-12-17"><span class="fld-week__offtag">휴무</span>'),
    answers: (server) => { late = delayed(); server.on(READ, () => late.reply); },
    act: async (watch) => {
      await watch.step();
      await watch.step(() => late.send(json({ success: true, data: { off_dates: ['2026-12-18'], requests: [{ id: 1, status: 'WAITING' }, { id: 2, status: 'APPROVED' }] } })));
    },
  });
  expect(seen.steps[1]).not.toContain('대기');
  expect(seen.html).toContain('data-foms-dayoff-wait="">대기 1</span>');
  expect(seen.html.match(/fld-week__offtag/g)).toHaveLength(1);
  expect(seen.html).toContain('class="fld-week__day fld-week__day--off" data-date="2026-12-18"');
});

test.each([
  ['기다리는 신청이 없음', () => read(EMPTY)({} as never)],
  ['끊김', () => cut],
])('%s: 표시를 숨긴다', async (_name, reply) => {
  const seen = await play({ answers: (server) => server.on(READ, reply), act: (watch) => watch.step() });
  expect(seen.html).toContain('hidden="">대기 0</span>');
});

test('휴무 단추가 없는 화면에서는 받지 않는다. 단추가 있는 화면으로 옮기면 받는다', async () => {
  const seen = await play({
    markup: NO_BUTTON,
    act: async (watch) => {
      await watch.step(swap(SWAPS[1]!, NO_BUTTON));
      watch.note('단추 없는 동안 받은 횟수', watch.calls.length);
      await watch.step(swap(SWAPS[0]!, HOME));
    },
  });
  expect(seen.calls[0]).toEqual(['단추 없는 동안 받은 횟수', 0]);
  expect(reads(seen)).toBe(1);
});

test.each(SWAPS)('%s: 1분 안이면 받아 둔 것으로 새 화면에 표시하고, 1분이 지나면 다시 받는다', async (name) => {
  const seen = await play({
    act: async (watch) => {
      await watch.step(swap(name, HOME));
      watch.note('받은 횟수', watch.calls.length);
      await watch.wait(59_000);
      await watch.step(swap(name, HOME));
      watch.note('받은 횟수', watch.calls.length);
      await watch.wait(1_100);
      await watch.step(swap(name, HOME));
    },
  });
  expect(seen.steps[1]).toContain('대기 2');
  expect(seen.calls.filter(([what]) => what === '받은 횟수')).toEqual([['받은 횟수', 0], ['받은 횟수', 1]]);
  expect(reads(seen)).toBe(2);
});

test('뒤로 돌아왔을 때 받아 둔 것으로 다시 표시한다', async () => {
  const seen = await play({
    act: async (watch) => {
      document.querySelector('.fld-week__offtag')?.remove();
      await watch.step(() => window.dispatchEvent(new Event('pageshow')));
    },
  });
  expect(seen.html).toContain('fld-week__offtag');
  expect(reads(seen)).toBe(1);
});

function drawerStub(watch: { note: (...call: unknown[]) => void }, isOpen: boolean): void {
  vi.stubGlobal('bootstrap', { Offcanvas: { getInstance: (element: Element) => {
    watch.note('서랍', element.id);
    return isOpen ? { hide: () => watch.note('닫기') } : null;
  } } });
}

test.each([['열린', true], ['연 적 없는', false]])('%s 서랍에서 누르면 서랍을 닫고 창을 연다', async (_name, isOpen) => {
  const seen = await play({
    act: async (watch: Watch) => {
      drawerStub(watch, isOpen);
      const click = new MouseEvent('click', { bubbles: true, cancelable: true });
      await watch.step(() => watch.find(`${OPEN} span`).dispatchEvent(click));
      watch.note('막음', click.defaultPrevented);
    },
  });
  expect(seen.calls).toContainEqual(['서랍', 'erp-mobile-menu-drawer']);
  expect(seen.calls.some(([what]) => what === '닫기')).toBe(isOpen);
  expect(seen.calls).toContainEqual(['막음', true]);
  expect(seen.html).toContain('data-fdo-layer="sheet"');
});

test('다른 곳을 누르면 아무 일도 없다', async () => {
  const seen = await play({
    act: async (watch) => {
      const click = new MouseEvent('click', { bubbles: true, cancelable: true });
      await watch.step(() => watch.find('.fld-week').dispatchEvent(click));
      watch.note('막음', click.defaultPrevented);
    },
  });
  expect(seen.calls).toEqual([['막음', false]]);
});

describe('알림에서 온 주소', () => {
  const visit = (address: string) => (): void => window.history.replaceState({ from: '알림' }, '', address);

  test.each([
    ['/m?dayoff=mine&tab=1#top', 'mine', '/m?tab=1#top'],
    ['/m?dayoff=other', 'sheet', '/m'],
    ['/m?dayoff=', undefined, '/m?dayoff='],
    ['/m?tab=1', undefined, '/m?tab=1'],
  ])('%s', async (address, opened, left) => {
    const seen = await play({
      answers: visit(address),
      act: async (watch) => { watch.note(window.location.pathname + window.location.search + window.location.hash, window.history.state); },
    });
    expect(/data-fdo-layer="(\w+)"/.exec(seen.html)?.[1]).toBe(opened);
    expect(seen.calls).toEqual([[left, { from: '알림' }]]);
    expect(reads(seen)).toBe(opened ? 2 : 1);
  });

  test('휴무 단추가 없는 화면이면 열지도 지우지도 않는다', async () => {
    const seen = await play({
      markup: NO_BUTTON,
      answers: visit('/m?dayoff=mine'),
      act: async (watch) => { watch.note(window.location.search); },
    });
    expect(seen.calls).toEqual([['?dayoff=mine']]);
    expect(seen.html).not.toContain('data-fdo-layer');
  });

  test('주소를 고치지 못해도 창은 연다', async () => {
    const seen = await play({
      answers: () => {
        visit('/m?dayoff=mine')();
        vi.spyOn(window.history, 'replaceState').mockImplementationOnce(() => { throw new Error('막힘'); });
      },
      act: (watch) => watch.step(),
    });
    expect(seen.html).toContain('data-fdo-layer="mine"');
  });
});

describe('시작 파일', () => {
  const OLD_NAMES = ['__FOMS_DAYOFF_SHEET_BOUND', '__FOMS_DAYOFF_MINE_BOUND', 'FomsDayoff', 'fomsHub'];
  const runOld = (): void => ['sheet', 'mine'].forEach((name) => {
    window.eval(readFileSync(`static/js/construction/dayoff-${name}.js`, 'utf8'));
  });

  beforeEach(() => {
    vi.resetModules();
    document.body.innerHTML = `<div>${DRAWER}</div>`;
  });
  afterEach(() => { OLD_NAMES.forEach((name) => Reflect.deleteProperty(window, name)); });

  test('나중에 옛 스크립트가 실려도 창은 하나만 열린다', async () => {
    startServer().on(READ, read());
    const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => undefined);
    await import('../../../../frontend/dayoff/worker');
    runOld();
    document.querySelector<HTMLElement>(OPEN)?.click();
    await settled();
    expect(document.querySelectorAll('[data-fdo-layer]')).toHaveLength(1);
    expect('FomsDayoff' in window).toBe(false);
    expect(reload).not.toHaveBeenCalled();
  });

  test('옛 스크립트가 남은 탭이면 화면을 새로 읽고 시작하지 않는다', async () => {
    const server = startServer();
    server.on(READ, read());
    const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => undefined);
    runOld();
    await settled();
    await import('../../../../frontend/dayoff/worker');
    await settled();
    expect(reload).toHaveBeenCalledTimes(1);
    expect(server.requests).toHaveLength(1);
  });
});
