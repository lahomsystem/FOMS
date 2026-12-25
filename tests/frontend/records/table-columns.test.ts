import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import { need } from '../support/screen';
import { leave, open, runNew } from './records-screens';

const KEY = 'foms.auditTable.columnWidths.security-logs';
const MARKED = 'foms-audit-table--resizable';

interface Made { table: HTMLTableElement; options: { widths?: number[]; onResize(): void } & Record<string, unknown> }

let made: Made[] = [];

class FakeResizer {
  constructor(table: HTMLTableElement, options: Made['options']) { made.push({ table, options }); }
}

function setWindow(width: number, hasMouse = true): void {
  Object.defineProperty(window, 'innerWidth', { value: width, configurable: true });
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: hasMouse && query === '(hover: hover) and (pointer: fine)' }));
}

function resizeTo(width: number): void {
  setWindow(width);
  window.dispatchEvent(new Event('resize'));
}

const later = (ms: number): Promise<void> => new Promise((resolve) => { setTimeout(resolve, ms); });

beforeEach(() => {
  made = [];
  window.localStorage.clear();
  setWindow(1280);
  vi.stubGlobal('ColumnResizer', FakeResizer);
});

afterEach(() => { vi.unstubAllGlobals(); });

describe.each(['old', 'new'] as const)('%s 스크립트', (side) => {
  test('마우스가 있는 넓은 화면에서 손잡이를 단다', async () => {
    const { main } = await open(side, 'table');
    const table = need<HTMLTableElement>(main, 'table');
    expect(made).toHaveLength(1);
    expect(made[0]?.table).toBe(table);
    expect(made[0]?.options).toEqual({
      resizeMode: 'fit', liveDrag: true, minWidth: 60, headerOnly: false, partialRefresh: true, serialize: false, onResize: expect.any(Function),
    });
    expect(table.id).toBe('audit-table-0');
    expect(table.classList.contains(MARKED)).toBe(true);
  });

  test('공용 스크립트가 default 에 담겨 있어도 단다', async () => {
    vi.stubGlobal('ColumnResizer', { default: FakeResizer });
    await open(side, 'table');
    expect(made).toHaveLength(1);
  });

  test.each([['좁은 화면', 991, true], ['터치 화면', 1280, false]])('%s 에서는 달지 않는다', async (_name, width, hasMouse) => {
    setWindow(width, hasMouse);
    const { main } = await open(side, 'table');
    expect(made).toHaveLength(0);
    expect(need(main, 'table').classList.contains(MARKED)).toBe(false);
  });

  test('경계인 992 에서는 단다', async () => {
    setWindow(992);
    await open(side, 'table');
    expect(made).toHaveLength(1);
  });

  test('공용 스크립트가 없으면 그냥 표로 둔다', async () => {
    vi.stubGlobal('ColumnResizer', undefined);
    const { main } = await open(side, 'table');
    expect(need(main, 'table').classList.contains(MARKED)).toBe(false);
  });

  test('바꾼 폭을 남긴다', async () => {
    const { main } = await open(side, 'table');
    main.querySelectorAll('th').forEach((header, index) => {
      header.getBoundingClientRect = () => ({ width: 100.4 + index * 50.2 }) as DOMRect;
    });
    made[0]?.options.onResize();
    expect(window.localStorage.getItem(KEY)).toBe('[100,151,201]');
  });

  test('저장 공간이 막혀 있어도 멈추지 않는다', async () => {
    vi.stubGlobal('localStorage', { getItem() { throw new Error('막힘'); }, setItem() { throw new Error('막힘'); }, clear() { return undefined; } });
    await open(side, 'table');
    expect(made[0]?.options.widths).toBeUndefined();
    expect(() => made[0]?.options.onResize()).not.toThrow();
  });

  test.each([
    ['남겨 둔 폭', '[60,120.5,300]', [60, 120.5, 300]], ['칸 수가 다른 폭', '[100,100]', undefined], ['너무 좁은 폭', '[59,100,100]', undefined],
    ['글이 섞인 폭', '["100",100,100]', undefined], ['빈칸이 섞인 폭', '[null,100,100]', undefined], ['깨진 글', '[100', undefined],
    ['목록이 아닌 것', '{"length":3}', undefined], ['빈 글', '', undefined],
  ])('%s', async (_name, kept, widths) => {
    window.localStorage.setItem(KEY, kept);
    await open(side, 'table');
    expect(made[0]?.options.widths).toEqual(widths);
  });

  test('좁던 창을 넓히면 그때 한 번만 단다', async () => {
    setWindow(800);
    await open(side, 'table');
    resizeTo(900);
    await later(250);
    expect(made).toHaveLength(0);
    resizeTo(1200);
    resizeTo(1210);
    expect(made).toHaveLength(0);
    await later(250);
    expect(made).toHaveLength(1);
    resizeTo(1300);
    await later(250);
    expect(made).toHaveLength(1);
  });

  test('공용 스크립트가 늦게 실리면 창 크기를 바꿀 때 단다', async () => {
    vi.stubGlobal('ColumnResizer', undefined);
    await open(side, 'table');
    vi.stubGlobal('ColumnResizer', FakeResizer);
    resizeTo(1200);
    await later(250);
    expect(made).toHaveLength(1);
  });

  test('창 크기를 이어서 바꾸는 동안에는 기다린다', async () => {
    setWindow(800);
    await open(side, 'table');
    resizeTo(1200);
    await later(150);
    resizeTo(1210);
    await later(100);
    expect(made).toHaveLength(0);
    await later(150);
    expect(made).toHaveLength(1);
  });
});

test('화면을 떠나면 창 크기를 지켜보지 않는다', async () => {
  setWindow(800);
  const { main } = await open('new', 'table');
  leave(main);
  resizeTo(1200);
  await later(250);
  expect(made).toHaveLength(0);
});

test('스크립트가 두 번 돌아도 손잡이는 하나다', async () => {
  await open('new', 'table');
  await runNew();
  expect(made).toHaveLength(1);
});
