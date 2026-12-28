/** 실측 표의 열 너비 맞추기 · 끌기 · 되돌리기가 옛 스크립트와 같은지 본다. 손잡이 도구는 진짜 것을 쓴다. */

import { readFileSync } from 'node:fs';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { startColumns } from '../../../frontend/measure/board/columns';
import { need } from '../support/screen';

const OLD = readFileSync('static/js/measurement/dashboard-columns.js', 'utf8').replace(/\r\n/g, '\n');
const VENDOR = readFileSync('static/js/runtime/column-resizer.js', 'utf8').replace(/\r\n/g, '\n');
const KEY = 'foms.measurementDashboard.columnWidths.v2';
const COLUMNS = ['detail', 'customer', 'orderer', 'address', 'phone', 'meas_time', 'product', 'manager'];
const globals = window as unknown as Record<string, unknown>;

const tableWith = (cols: string[], heads: string[], widths: string[] = []): string => `
  <button id="btn-reset-measurement-column-widths">처음 너비로</button>
  <table id="measurement-dashboard-table" style="width: 900px; min-width: 5px;"><colgroup>${cols
    .map((key, i) => `<col data-col-key="${key}" style="width:${widths[i] ?? ''}">`).join('')}</colgroup>
  <thead><tr>${heads.map((key) => `<th data-col-key="${key}">${key}</th>`).join('')}</tr></thead>
  <tbody><tr>${heads.map(() => '<td>칸</td>').join('')}</tr></tbody></table>`;
const TABLES: Record<string, string> = {
  모두: tableWith(COLUMNS, COLUMNS),
  '열 하나가 빠짐': tableWith(COLUMNS.slice(1), COLUMNS),
  '제목 하나가 빠짐': tableWith(COLUMNS, COLUMNS.slice(0, 7), ['', '20px', '300.6px']),
  '모르는 열이 섞임': tableWith([...COLUMNS, 'extra'], [...COLUMNS, 'extra']),
  '열도 제목도 하나 없음': tableWith(COLUMNS.slice(0, 7), COLUMNS.slice(0, 7)),
  '단추 없음': tableWith(COLUMNS, COLUMNS).replace(/<button.*<\/button>/, ''),
  '표 없음': '<p>실측이 없습니다</p>',
};
const STORED: Record<string, string | null> = {
  없음: null, '깨진 글': '{아님', '객체 아님': '7', 비었음: '', '빈 값': 'null',
  '모두 좁음': JSON.stringify(Object.fromEntries(COLUMNS.map((key) => [key, 1]))),
  '좁은 것과 넓은 것': JSON.stringify({ detail: 10, customer: 333.4, product: 0, extra: 50 }),
};

type Run = { leave: () => void };

/** 창 크기 이벤트를 신호로 거두게 하고 옛 스크립트나 새 코드를 시작한다. */
function start(kind: string): Run {
  const leaving = new AbortController();
  if (kind === 'new') {
    startColumns(leaving.signal);
    return { leave: () => { leaving.abort(); } };
  }
  for (const flag of ['__FOMS_MEAS_COLUMNS_RESIZE_BOUND', '__FOMS_MEAS_COLUMNS_BOUND']) Reflect.deleteProperty(globals, flag);
  const listen = window.addEventListener.bind(window);
  let again: (() => void) | null = null;
  const onWindow = vi.spyOn(window, 'addEventListener').mockImplementationOnce((name: string, act: EventListenerOrEventListenerObject) => {
    listen(name, act, { signal: leaving.signal });
  });
  const onDocument = vi.spyOn(document, 'addEventListener').mockImplementation((_: string, act: EventListenerOrEventListenerObject) => {
    again = act as () => void;
  });
  (0, eval)(OLD);
  onDocument.mockRestore();
  onWindow.mockRestore();
  return {
    // 옛 화면은 떠날 때가 아니라 다음 화면이 들어올 때 손잡이를 뗀다.
    leave: () => { document.body.replaceChildren(); again?.(); leaving.abort(); },
  };
}

function layOut(): void {
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    return { width: (parseFloat(this.style.width) || 77.7) + 3 } as DOMRect;
  });
  const wide = { configurable: true, get(this: HTMLElement) { return Math.round(parseFloat(this.style.width) || 77.7); } };
  for (const name of ['offsetWidth', 'clientWidth']) Object.defineProperty(HTMLElement.prototype, name, wide);
}

function screenSize(width: number, mouse = true): void {
  vi.stubGlobal('innerWidth', width);
  vi.stubGlobal('matchMedia', () => ({ matches: mouse }));
}

type Step = (note: (what: unknown) => void) => void;

/** 옛것과 새것에 같은 표와 기록을 주고 걸음마다 표 모양 · 남긴 너비를 견준다. */
function sameAsOld(table: string, stored: string, width: number, steps: Step): unknown[] {
  const seen = ['old', 'new'].map((kind) => {
    vi.useFakeTimers();
    localStorage.clear();
    const raw = STORED[stored];
    if (raw != null) localStorage.setItem(KEY, raw);
    sessionStorage.setItem('measurement-dashboard-table', '도구가 남긴 것');
    document.head.querySelectorAll('style').forEach((made) => { made.remove(); });
    document.body.innerHTML = TABLES[table] ?? '';
    layOut();
    screenSize(width);
    if (!globals.ColumnResizer) globals.ColumnResizer = (0, eval)(`(() => { const module = { exports: {} }, exports = module.exports; ${VENDOR}; return module.exports; })()`);
    const told: unknown[] = [];
    const note = (what: unknown): void => {
      told.push([what, document.body.innerHTML.replace(/ data-bound="1"/, ''), localStorage.getItem(KEY), sessionStorage.length]);
    };
    const run = start(kind);
    note('시작');
    steps(note);
    run.leave();
    vi.restoreAllMocks();
    vi.useRealTimers();
    return told;
  });
  expect(seen[1]).toEqual(seen[0]);
  return seen[1] ?? [];
}

function resize(width: number, mouse = true): void {
  screenSize(width, mouse);
  window.dispatchEvent(new Event('resize'));
}

function drag(index: number, by: number): void {
  const grip = document.querySelectorAll('.measurement-col-resizer-grip')[index];
  grip?.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, clientX: 100 }));
  document.dispatchEvent(new MouseEvent('mousemove', { bubbles: true, clientX: 100 + by }));
  document.dispatchEvent(new MouseEvent('mouseup', { bubbles: true, clientX: 100 + by }));
}

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  Reflect.deleteProperty(globals, 'ColumnResizer');
  for (const name of ['offsetWidth', 'clientWidth']) Reflect.deleteProperty(HTMLElement.prototype, name);
  localStorage.clear();
  sessionStorage.clear();
  document.body.replaceChildren();
});

const CASES = Object.keys(TABLES).flatMap((table) => Object.keys(STORED).flatMap((stored) => [992, 993].map((width) => [table, stored, width] as const)));

describe('열 너비', () => {
  it.each(CASES)('%s / 기록 %s / 창 %i', (table, stored, width) => {
    const seen = sameAsOld(table, stored, width, (note) => {
      document.getElementById('btn-reset-measurement-column-widths')?.click();
      note('되돌리기');
      drag(1, 60);
      note('넓히기');
      drag(0, -60);
      note('좁히기');
    });
    expect(JSON.stringify(seen).includes('measurement-col-resizer-grip')).toBe(width === 993 && table !== '표 없음');
  });

  it('창 크기를 바꾸면 잠시 뒤 손잡이를 붙이거나 뗀다', () => {
    const seen = sameAsOld('모두', '좁은 것과 넓은 것', 1400, (note) => {
      for (const [width, mouse, wait] of [[800, true, 119], [0, true, 1], [700, true, 200], [1300, false, 200], [1300, true, 60], [1300, true, 119], [0, true, 1], [1500, true, 300]] as const) {
        // 폭 0 은 창을 그대로 두고 시간만 보낸다는 뜻이다.
        if (width) resize(width, mouse);
        vi.advanceTimersByTime(wait);
        note([width, mouse, wait]);
        drag(2, 33);
        note('끌기');
      }
    });
    const grips = seen.map((one) => JSON.stringify(one).includes('measurement-col-resizer-grip'));
    expect(new Set(grips).size).toBe(2);
  });

  it('마우스를 알아볼 수 없는 브라우저는 넓이만 본다', () => {
    sameAsOld('모두', '없음', 1400, (note) => {
      resize(600);
      vi.advanceTimersByTime(200);
      vi.stubGlobal('innerWidth', 1400);
      vi.stubGlobal('matchMedia', undefined);
      window.dispatchEvent(new Event('resize'));
      vi.advanceTimersByTime(200);
      note('넓힘');
    });
  });
});

it('손잡이 도구가 없으면 너비만 맞춘다', () => {
  Reflect.deleteProperty(globals, 'ColumnResizer');
  const made = ['old', 'new'].map((kind) => {
    document.body.innerHTML = TABLES.모두 ?? '';
    layOut();
    screenSize(1400);
    const run = start(kind);
    const seen = [document.body.innerHTML.replace(' data-bound="1"', ''), localStorage.getItem(KEY)];
    run.leave();
    return seen;
  });
  expect(made[1]).toEqual(made[0]);
  expect(made[1]?.[0]).not.toContain('grip');
});

it('브라우저가 저장을 막아도 너비를 맞추고 손잡이를 붙인다', () => {
  const blocked = new Proxy({}, { get: () => () => { throw new Error('막힘'); } });
  const made = ['old', 'new'].map((kind) => {
    vi.spyOn(console, 'debug').mockImplementation(() => undefined);
    vi.stubGlobal('localStorage', blocked);
    vi.stubGlobal('sessionStorage', blocked);
    document.body.innerHTML = TABLES.모두 ?? '';
    layOut();
    screenSize(1400);
    globals.ColumnResizer = class { onResize = (): void => undefined; destroy(): void { throw new Error('이미 없음'); } };
    const run = start(kind);
    need(document, 'button').click();
    const seen = need(document, 'colgroup').outerHTML;
    expect(run.leave).not.toThrow();
    vi.unstubAllGlobals();
    return seen;
  });
  expect(made[1]).toBe(made[0]);
});

it('화면을 떠나면 창 이벤트와 손잡이를 거둔다', () => {
  vi.useFakeTimers();
  document.body.innerHTML = TABLES.모두 ?? '';
  layOut();
  screenSize(1400);
  const calls: string[] = [];
  globals.ColumnResizer = class {
    onResize = (): void => { calls.push('맞춤'); };
    constructor() { window.addEventListener('resize', this.onResize); }
    destroy(): void { calls.push('뗌'); }
  };
  const run = start('new');
  resize(1200);
  expect(calls).toEqual(['맞춤', '맞춤']);
  resize(600);
  run.leave();
  vi.advanceTimersByTime(500);
  resize(1400);
  vi.advanceTimersByTime(500);
  expect(calls).toEqual(['맞춤', '맞춤', '맞춤', '뗌']);
});

it('손잡이 도구에 옛것과 같은 설정을 준다', () => {
  const made = ['old', 'new'].map((kind) => {
    const given: string[] = [];
    document.body.innerHTML = TABLES.모두 ?? '';
    layOut();
    screenSize(1400);
    globals.ColumnResizer = class { constructor(_: unknown, options: unknown) { given.push(JSON.stringify(options)); } };
    start(kind).leave();
    return given;
  });
  expect(made[1]).toHaveLength(1);
  expect(made[1]).toEqual(made[0]);
});

it('창을 넓힌 바로 뒤에 화면을 떠나면 손잡이를 만들지 않는다', () => {
  vi.useFakeTimers();
  document.body.innerHTML = TABLES.모두 ?? '';
  layOut();
  screenSize(600);
  let made = 0;
  globals.ColumnResizer = class { constructor() { made += 1; } };
  const run = start('new');
  resize(1400);
  run.leave();
  vi.advanceTimersByTime(500);
  expect(made).toBe(0);
});

it('글꼴이 실리면 손잡이를 다시 맞추고, 그 전에 떠났으면 맞추지 않는다', async () => {
  document.body.innerHTML = TABLES.모두 ?? '';
  layOut();
  screenSize(1400);
  let synced = 0;
  globals.ColumnResizer = class { onResize = (): void => { synced += 1; }; };
  for (const [stays, more] of [[true, 1], [false, 0]] as const) {
    let loaded = (): void => {};
    Object.defineProperty(document, 'fonts', { configurable: true, value: { ready: new Promise<void>((done) => { loaded = done; }) } });
    const run = start('new');
    const before = synced;
    if (!stays) run.leave();
    loaded();
    await Promise.resolve();
    await Promise.resolve();
    expect(synced - before).toBe(more);
    run.leave();
  }
  Reflect.deleteProperty(document, 'fonts');
});
