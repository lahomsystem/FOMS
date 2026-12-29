/** 여닫는 길 · 화면이 바뀔 때 · 설정의 시공자 달력 — 옛 스크립트와 같다. */
import { readFileSync } from 'node:fs';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import type { Watch } from '../../ship_board/watched';
import { useHandClock } from '../../ship_board/watched';
import { settled } from '../../support/screen';
import { startServer } from '../../support/server';
import {
  approveButton, BAR, CELLS, DESK, NO_PLACE, OPEN, PAST, PHONE, play, POP, READ, read, reads, rejectButton, SETTINGS, textIn,
} from './scenes';

useHandClock();
beforeEach(() => { vi.setSystemTime(new Date('2026-12-10T09:00:00')); });
afterEach(() => { window.history.replaceState(null, '', '/'); });

const SWAPS = ['foms:erp-shell-fragment-swapped', 'foms:main-content-swapped'];
const swap = (name: string, markup: string) => (): void => {
  const root = document.body.firstElementChild;
  if (root) root.outerHTML = markup;
  document.dispatchEvent(new CustomEvent(name));
};
const escape = (key = 'Escape') => (): void => { document.dispatchEvent(new KeyboardEvent('keydown', { key })); };
const windowsIn = (html: string | undefined): string[] => (html?.match(/data-fdo-(?:layer="[\w-]+"|pop="")/g) ?? []);

describe('여닫기', () => {
  test('컴퓨터 창은 단추를 다시 누르거나 ✕ 나 바깥을 누르면 닫힌다. 창 안을 누르면 그대로다', async () => {
    const seen = await play({
      markup: DESK,
      act: async (watch) => {
        for (const close of [OPEN, '[data-fdo-pop-close]', '.elsewhere']) {
          await watch.press(OPEN);
          await watch.press(`${POP} .fdo-rq`);
          await watch.press(close);
        }
      },
    });
    expect(seen.steps.slice(1).map((html) => windowsIn(html).length)).toEqual([1, 1, 0, 1, 1, 0, 1, 1, 0]);
  });

  test('컴퓨터 창 위의 안 됨 창을 만져도 컴퓨터 창은 남는다', async () => {
    const seen = await play({
      markup: DESK,
      act: async (watch) => {
        await watch.press(OPEN);
        await watch.press(rejectButton(21));
        await watch.press('.fdo-label');
        await watch.press('[data-fdo-reject-close]');
      },
    });
    expect(windowsIn(seen.steps[3])).toHaveLength(2);
    expect(windowsIn(seen.html)).toEqual(['data-fdo-pop=""']);
  });

  test('Escape 는 위에 있는 창부터 하나씩 닫는다. 다른 키는 닫지 않는다', async () => {
    const seen = await play({
      markup: `<div>${PHONE}${DESK}</div>`,
      act: async (watch) => {
        await watch.press(OPEN);
        await watch.press(BAR);
        await watch.press(`[data-fdo-layer] ${rejectButton(21)}`);
        await watch.step(escape('Enter'));
        for (let i = 0; i < 4; i += 1) await watch.step(escape());
      },
    });
    expect(seen.steps.slice(4).map((html) => windowsIn(html).length)).toEqual([3, 2, 1, 0, 0]);
    expect(windowsIn(seen.steps[5])).toEqual(['data-fdo-pop=""', 'data-fdo-layer="admin-list"']);
  });

  test('휴대폰 목록은 뒤로 단추로 닫는다. 두 번 열어도 하나다', async () => {
    const seen = await play({
      markup: PHONE,
      act: async (watch) => {
        await watch.press(BAR);
        await watch.press(BAR);
        await watch.press('[data-fdo-admin-back]');
      },
    });
    expect(windowsIn(seen.steps[2])).toHaveLength(1);
    expect(windowsIn(seen.html)).toHaveLength(0);
  });

  test('컴퓨터 창은 받은 지 15초가 지났을 때만 열면서 다시 받는다', async () => {
    const seen = await play({
      markup: DESK,
      act: async (watch) => {
        await watch.wait(14_000);
        await watch.press(OPEN);
        await watch.press(OPEN);
        watch.note('받은 횟수', watch.calls.filter(([what]) => what === 'fetch').length);
        await watch.wait(1_500);
        await watch.press(OPEN);
      },
    });
    expect(reads(seen)).toHaveLength(2);
    expect(windowsIn(seen.html)).toHaveLength(1);
  });

  test('처리 단추는 휴무 창 안에서만 듣는다', async () => {
    const seen = await play({
      markup: DESK.replace('<p', '<button data-fdo-approve="21"></button><button data-fdo-past></button><p'),
      act: async (watch) => {
        await watch.press(approveButton(21));
        await watch.press(PAST);
      },
    });
    expect(seen.requests).toHaveLength(1);
  });
});

describe('화면이 바뀔 때', () => {
  test('휴무를 처리하는 자리가 없으면 받지 않는다. 있는 화면으로 옮기면 받는다', async () => {
    const seen = await play({
      markup: NO_PLACE,
      act: async (watch) => {
        await watch.step(swap(SWAPS[1]!, NO_PLACE));
        watch.note('자리 없는 동안 끝');
        await watch.step(swap(SWAPS[0]!, PHONE));
      },
    });
    expect(seen.calls[0]).toEqual(['자리 없는 동안 끝']);
    expect(reads(seen)).toEqual(['WAITING']);
  });

  test.each(SWAPS)('%s: 컴퓨터 창을 닫고, 1분 안이면 받아 둔 것으로 칠하고 1분이 지나면 다시 받는다', async (name) => {
    const seen = await play({
      markup: DESK,
      act: async (watch) => {
        await watch.press(OPEN);
        await watch.step(swap(name, DESK));
        await watch.wait(58_000);
        await watch.step(swap(name, SETTINGS));
        watch.note('1분 안');
        await watch.wait(3_000);
        await watch.step(swap(name, DESK));
      },
    });
    expect(windowsIn(seen.steps[2])).toHaveLength(0);
    expect(textIn(seen.steps[2], '[data-fdo-admin-count]')).toBe('3');
    expect(textIn(seen.steps[4], '[data-fdo-admin-settings]')).toContain('기다림 3');
    const order = seen.calls.map(([what]) => what);
    expect(order).toEqual(['1분 안', 'fetch']);
  });

  test('펼쳐 둔 지난 신청은 화면을 옮겨도 펼친 채다', async () => {
    const seen = await play({
      markup: PHONE,
      act: async (watch) => {
        await watch.press(BAR);
        await watch.press(PAST);
        await watch.press('[data-fdo-admin-back]');
        await watch.step(swap(SWAPS[1]!, SETTINGS));
      },
    });
    expect(textIn(seen.html, '[data-fdo-admin-settings]')).toContain('까닭지난 신청');
  });
});

describe('휴무 취소 알림에서 온 주소', () => {
  test.each([['/s?dayoff=past', PHONE, 1], ['/s?tab=workers&dayoff=past', SETTINGS, 0], ['/s?dayoff=mine', PHONE, 0]])(
    '%s', async (address, markup, lists) => {
      const seen = await play({
        markup: NO_PLACE,
        act: async (watch) => {
          window.history.replaceState(null, '', address);
          await watch.step(swap(SWAPS[0]!, markup));
        },
      });
      expect(windowsIn(seen.html)).toHaveLength(lists);
      expect(seen.calls.filter(([what]) => what === 'scroll')).toHaveLength(lists);
      const opened = !address.includes('mine');
      expect(reads(seen)).toEqual(opened ? ['WAITING', 'ALL'] : ['WAITING']);
      if (opened) expect(textIn(seen.html, lists ? '[data-fdo-layer]' : '[data-fdo-admin-settings]')).toContain('기사님이 취소');
    });
});

describe('설정의 시공자 탭', () => {
  const stubTab = (shown: (id: string) => void): void => {
    vi.stubGlobal('bootstrap', { Tab: { getOrCreateInstance: (tab: Element) => ({ show: () => shown(tab.id) }) } });
  };

  test.each([['/s?tab=workers', SETTINGS, 2], ['/s?tab=cars', SETTINGS, 0], ['/s', SETTINGS, 0], ['/s?tab=workers', DESK, 0]])(
    '%s', async (address, markup, times) => {
      const seen = await play({
        markup,
        answers: () => { window.history.replaceState(null, '', address); },
        act: async (watch: Watch) => {
          await watch.step(() => window.dispatchEvent(new Event('load')));
          stubTab((id) => watch.note('탭', id));
          await watch.step(() => window.dispatchEvent(new Event('load')));
          await watch.step(() => document.dispatchEvent(new CustomEvent(SWAPS[0]!)));
        },
      });
      expect(seen.calls.filter(([what]) => what === '탭')).toHaveLength(times);
    });

  test('화면이 처음 켜질 때 바로 연다', async () => {
    const shown: string[] = [];
    await play({
      markup: SETTINGS,
      answers: () => {
        window.history.replaceState(null, '', '/s?tab=workers');
        stubTab((id) => shown.push(id));
      },
      act: () => Promise.resolve(),
    });
    expect(shown).toEqual(['tab-workers', 'tab-workers']);
  });
});

describe('설정의 시공자 달력', () => {
  const ROW = '#list-construction_workers li:nth-child(1)';
  const yellow = (html: string | undefined, row = ROW): string[] => {
    const page = new DOMParser().parseFromString(html ?? '', 'text/html');
    return Array.from(page.querySelectorAll(`${row} .fdo-cell-wait`), (cell) => cell.getAttribute('data-date') ?? '');
  };

  test('기다리는 날만 표시한다. 이미 쉬는 날과 다른 달은 세지 않는다', async () => {
    const seen = await play({ markup: SETTINGS, act: () => Promise.resolve() });
    expect(yellow(seen.html)).toEqual(['2026-12-28']);
    expect(yellow(seen.html, '#list-construction_workers li:nth-child(2)')).toEqual(['2026-12-30']);
    expect(textIn(seen.html, `${ROW} .worker-off-count`)).toBe('휴무 1일 · 기다림 1일');
    expect(textIn(seen.html, '#list-construction_workers li:nth-child(3) .worker-off-count')).toBe('휴무 0일');
  });

  test('이름이 같은 신청이 둘이면 날을 모두 표시한다', async () => {
    const [first, second] = [{ id: 1, dates: ['2026-12-27'] }, { id: 2, dates: ['2026-12-30'] }]
      .map((request) => ({ ...request, status: 'WAITING', worker_name: '홍길동 ' }));
    const seen = await play({ markup: SETTINGS, answers: (server) => server.on(READ, read([first!, second!])), act: () => Promise.resolve() });
    expect(yellow(seen.html)).toEqual(['2026-12-27', '2026-12-30']);
  });

  test('달력을 다시 그리면 다시 표시하고, 보이는 달에 맞춰 센다', async () => {
    const seen = await play({
      markup: SETTINGS,
      act: async (watch) => {
        await watch.step(() => { watch.find(`${ROW} .worker-cal`).innerHTML = CELLS; });
        await watch.wait(50);
        await watch.step(() => {
          watch.find(`${ROW} .worker-cal-label`).textContent = '2027-01';
          watch.find(`${ROW} .worker-cal`).innerHTML = '<span class="worker-cal-cell" data-date="2027-01-04">4</span>';
        });
        await new Promise((resolve) => { window.requestAnimationFrame(resolve); });
        await watch.wait(50);
      },
    });
    expect(yellow(seen.html)).toEqual(['2027-01-04']);
    expect(textIn(seen.html, `${ROW} .worker-off-count`)).toBe('휴무 1일 · 기다림 1일');
  });
});

describe('시작 파일', () => {
  const OLD_NAMES = ['__FOMS_DAYOFF_ADMIN_BOUND', 'FomsDayoffViews', 'fomsHub'];
  const runOld = (): void => ['-views', ''].forEach((name) => {
    window.eval(readFileSync(`static/js/shipment/dayoff-admin${name}.js`, 'utf8'));
  });

  beforeEach(() => {
    vi.resetModules();
    document.body.innerHTML = DESK;
  });
  afterEach(() => { OLD_NAMES.forEach((name) => Reflect.deleteProperty(window, name)); });

  test('나중에 옛 스크립트가 실려도 누름 하나에 한 번만 일한다', async () => {
    const server = startServer();
    server.on(READ, read());
    const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => undefined);
    await import('../../../../frontend/dayoff/admin');
    runOld();
    await settled();
    document.querySelector<HTMLElement>(OPEN)?.click();
    await settled();
    expect(document.querySelectorAll(POP)).toHaveLength(1);
    expect(server.requests).toHaveLength(1);
    expect(reload).not.toHaveBeenCalled();
  });

  test('옛 스크립트가 남은 탭이면 화면을 새로 읽고 시작하지 않는다', async () => {
    const server = startServer();
    server.on(READ, read());
    const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => undefined);
    runOld();
    await settled();
    await import('../../../../frontend/dayoff/admin');
    await settled();
    expect(reload).toHaveBeenCalledTimes(1);
    expect(server.requests).toHaveLength(1);
  });
});
