/** 표 머리를 끌어 칸 너비를 바꾸고, 다음에 열 때 그 너비로 그린다. */
import { afterEach, describe, expect, test, vi } from 'vitest';
import { startColumns } from '../../../../frontend/ship_board/board/columns';
import type { Seen, Watch } from '../watched';
import { useHandClock, watched } from '../watched';

useHandClock();

const STORAGE = 'foms.shipmentDashboard.columnWidths.v2';
const KEYS = ['detail', 'customer', 'orderer', 'product', 'spec', 'load', 'address', 'construction_time', 'ready', 'drawing_managers', 'construction_workers', 'manager', 'memo'];
const TABLE = `<table id="shipment-dashboard-table"><colgroup>${KEYS.map((key) => `<col data-col-key="${key}">`).join('')}</colgroup>
  <thead><tr>${KEYS.map((key) => `<th data-col-key="${key}">${key}<button class="col-resize-handle"></button></th>`).join('')}</tr></thead></table>`;
const screen = (table = TABLE): string => `<button id="btn-reset-column-widths">처음 너비로</button><div id="place">${table}</div>`;

/** 옛것이 '이미 걸었다'고 화면에 남기는 표시. 새것은 화면에 적지 않는다. */
const withoutMarks = (html: string): string => html.replace(/ data-(ship-resize|foms-ship-reset)-bound="1"/g, '');

interface Scene {
  markup?: string;
  kept?: string;
  wide?: number;
  act?: (watch: Watch) => Promise<void>;
}

async function play({ markup = screen(), kept, wide = 1400, act }: Scene): Promise<Seen> {
  vi.stubGlobal('innerWidth', wide);
  const { before, after } = await watched({
    markup,
    oldScripts: ['static/js/shipment/dashboard-columns.js'],
    start: startColumns,
    answers: () => { if (kept !== undefined) localStorage.setItem(STORAGE, kept); },
    act: async (watch) => {
      await act?.(watch);
      watch.note('kept', localStorage.getItem(STORAGE));
    },
  });
  const seen = (one: Seen): Seen => ({ ...one, html: withoutMarks(one.html), steps: one.steps.map(withoutMarks) });
  expect(seen(after)).toEqual(seen(before));
  return after;
}

const widthOf = (key: string): string => document.querySelector<HTMLElement>(`col[data-col-key="${key}"]`)?.style.width ?? '';
const mouse = (name: string, clientX: number): MouseEvent => new MouseEvent(name, { bubbles: true, cancelable: true, clientX });

async function drag(watch: Watch, key: string, by: number): Promise<void> {
  const down = mouse('mousedown', 100);
  await watch.step(() => watch.find(`th[data-col-key="${key}"] .col-resize-handle`).dispatchEvent(down));
  watch.note('막음', down.defaultPrevented);
  await watch.step(() => document.dispatchEvent(mouse('mousemove', 100 + by)));
  await watch.step(() => document.dispatchEvent(mouse('mouseup', 100 + by)));
  await watch.step(() => document.dispatchEvent(mouse('mousemove', 900)));
  watch.note(key, widthOf(key));
}

afterEach(() => localStorage.clear());

describe('칸 너비', () => {
  test('기억한 것이 없으면 처음 너비로 그리고, 모르는 칸은 두고 간다', async () => {
    const seen = await play({ act: async (watch) => { watch.note(...KEYS.map(widthOf)); await watch.step(); } });
    expect(seen.calls[0]).toEqual(['60px', '90px', '110px', '100px', '106px', '78px', '278px', '150px', '132px', '170px', '170px', '95px', '']);
  });

  test.each([['{"customer":222,"memo":50}', '222px'], ['망가진 글', '90px'], ['null', '90px'], ['"글"', '90px']])('%s 를 기억하고 있으면', async (kept, width) => {
    const seen = await play({ kept, act: async (watch) => { watch.note(widthOf('customer'), widthOf('memo'), widthOf('detail')); await watch.step(); } });
    expect(seen.calls[0]).toEqual([width, '', '60px']);
  });

  test('끌면 넓어지고, 떼면 기억한다', async () => {
    const seen = await play({ act: (watch) => drag(watch, 'customer', 40) });
    expect(seen.calls).toContainEqual(['customer', '130px']);
    expect(JSON.parse(localStorage.getItem(STORAGE) ?? '')).toMatchObject({ customer: 130, detail: 60, load: 78 });
  });

  test('끄는 누름은 표 바깥으로 알리지 않고, 끌 수 없는 칸은 끄는 모양이 되지 않는다', async () => {
    const seen = await play({
      act: async (watch) => {
        watch.find('#place').addEventListener('mousedown', () => watch.note('바깥에서 들음'));
        await drag(watch, 'customer', 5);
        await drag(watch, 'load', 5);
      },
    });
    expect(seen.calls).not.toContainEqual(['바깥에서 들음']);
  });

  test.each(KEYS)('%s 칸은 정한 너비보다 좁아지지 않는다', async (key) => {
    await play({ act: (watch) => drag(watch, key, -500) });
  });

  test('화면에 보이는 너비에서부터 넓힌다', async () => {
    vi.spyOn(HTMLElement.prototype, 'offsetWidth', 'get').mockReturnValue(300);
    const seen = await play({ act: (watch) => drag(watch, 'customer', 5) });
    expect(seen.calls).toContainEqual(['customer', '305px']);
  });

  test('처음 너비로 되돌리면 기억도 지운다', async () => {
    const seen = await play({ kept: '{"customer":222}', act: async (watch) => { await watch.press('#btn-reset-column-widths'); watch.note(widthOf('customer')); } });
    expect(seen.calls).toEqual([['90px'], ['kept', null]]);
  });

  test.each([992, 993])('화면 너비가 %d 이면', async (wide) => {
    const seen = await play({ wide, kept: '{"customer":222}', act: (watch) => drag(watch, 'customer', 10) });
    expect(seen.calls).toContainEqual(['customer', wide === 992 ? '90px' : '100px']);
  });

  test('넓게 열었다가 창을 좁히면 끌어도 그대로다', async () => {
    await play({ act: async (watch) => { vi.stubGlobal('innerWidth', 800); await drag(watch, 'customer', 40); vi.stubGlobal('innerWidth', 1400); } });
  });

  test('늦게 끼운 표도 처음부터 있던 것처럼 맞추고, 알림이 또 와도 한 번만 건다', async () => {
    const loaded = (): void => { document.dispatchEvent(new CustomEvent('foms:ship-pc-table-loaded')); };
    const seen = await play({
      markup: screen(''),
      kept: '{"customer":222}',
      act: async (watch) => {
        await watch.press('#btn-reset-column-widths');
        await watch.step(() => { watch.find('#place').innerHTML = TABLE; loaded(); });
        await watch.step(loaded);
        watch.note(widthOf('customer'));
        const saving = vi.spyOn(JSON, 'stringify');
        await drag(watch, 'customer', 10);
        watch.note('기억한 횟수', saving.mock.calls.filter(([value]) => value && typeof value === 'object' && 'customer' in value).length);
        saving.mockRestore();
        await watch.press('#btn-reset-column-widths');
      },
    });
    expect(seen.calls[0]).toEqual(['222px']);
    expect(seen.calls).toContainEqual(['기억한 횟수', 1]);
  });

  test('저장소를 쓸 수 없어도 너비는 바뀐다', async () => {
    const refuse = vi.fn(() => { throw new Error('막힘'); });
    await play({
      act: async (watch) => {
        const real = localStorage;
        vi.stubGlobal('localStorage', { getItem: refuse, setItem: refuse, removeItem: refuse });
        await drag(watch, 'customer', 40);
        await watch.press('#btn-reset-column-widths');
        vi.stubGlobal('localStorage', real);
        watch.note(widthOf('customer'));
      },
    });
    expect(refuse).toHaveBeenCalledTimes(4);
  });
});
