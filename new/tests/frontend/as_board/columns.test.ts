/** PC 표의 열 너비. */
import { describe, expect, it, vi } from 'vitest';

import { runOld, type Note } from './confirm-kit';
import { board } from './pieces';
import { expectSame, type Options, type Stage } from './support';

const OLD = 'static/js/cs/as-dashboard-columns.js';
const KEY = 'foms.asDashboard.columnWidths.v1';
const RESET = '#as-btn-reset-column-widths';
const KEYS = ['order', 'address', 'content', 'etc'];
const TABLE = `<table id="as-dashboard-table"><colgroup>${KEYS.map((key) => `<col data-col-key="${key}">`).join('')}</colgroup>
  <thead><tr>${KEYS.map((key) => `<th data-col-key="${key}">${key}<button type="button" class="col-resize-handle"></button></th>`).join('')}
  <th data-col-key="gone"><button type="button" class="col-resize-handle"></button></th></tr></thead></table>`;
const BUTTON = '<button type="button" id="as-btn-reset-column-widths"><i>되돌리기</i></button>';
const SCREEN = board(BUTTON + TABLE);
const PHONE = board(`${BUTTON}<div id="slot"></div>`);
const handle = (key: string) => `th[data-col-key="${key}"] .col-resize-handle`;
const SAVED = JSON.stringify({ order: 70, address: 300, content: -5, etc: '90' });

let note: Note = () => undefined;
const stored = (): void => note('저장된 것', localStorage.getItem(KEY));
const pointer = (name: string, x = 0, button = 0): Event => new MouseEvent(name, { bubbles: true, cancelable: true, clientX: x, button });

/** 저장과 지우기를 적는 저장소. `blocked` 면 쓰기와 지우기를 거절한다. */
function fakeStorage(saved: string | null, blocked: boolean): object {
  const kept = new Map<string, string>(saved === null ? [] : [[KEY, saved]]);
  const refuse = (): void => { if (blocked) throw new Error('막힘'); };
  return {
    getItem: (name: string) => kept.get(name) ?? null,
    setItem: (name: string, value: string) => {
      refuse();
      if (name === KEY) note('저장', value);
      kept.set(name, value);
    },
    removeItem: (name: string) => {
      refuse();
      if (name === KEY) note('지움');
      kept.delete(name);
    },
    clear: () => kept.clear(),
  };
}

/** 그려진 너비는 적힌 너비(없으면 100)로 치고, 그려진 너비는 적힌 너비(없으면 100)로 친다. */
function setup(saved: string | null = null, more: Partial<Options> = {}, blocked = false): Options {
  return {
    html: SCREEN,
    scripts: [OLD],
    tools: (given) => { note = given; return { localStorage: fakeStorage(saved, blocked) }; },
    ...more,
    before: () => {
      vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function rect(this: HTMLElement) {
        return { width: parseFloat(this.style.width) || 100.4 } as DOMRect;
      });
      more.before?.();
    },
  };
}

async function dragBy({ send }: Stage, key: string, by: number, end = 'pointerup'): Promise<void> {
  note('누름 막힘', !(await send(handle(key), pointer('pointerdown', 500))));
  note('끄는 중', [document.body.className, document.querySelector('table')?.className]);
  await send(handle(key), pointer('pointermove', 500 + by));
  await send(handle(key), pointer(end));
  await send(handle(key), pointer('pointermove', 900));
}

/** 셸은 화면을 갈아 끼운 뒤 조각 신호도 보낸다. */
async function shellSwap({ swap }: Stage, html: string): Promise<void> {
  await swap(html);
  document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped'));
}

const count = (log: unknown[], what: string) => log.filter((one) => (one as unknown[])[0] === what).length;

describe('열 너비', () => {
  it.each([['있는 값', SAVED], ['깨진 값', '{'], ['수', '5'], ['없음(null)', 'null'], ['빈 글', '']])('열 때 저장해 둔 너비를 덮는다(%s)', async (_name, saved) => {
    await expectSame(setup(saved));
  });

  it('좁은 창에서는 덮지도 끌리지도 않는다', async () => {
    const { log } = await expectSame(setup(SAVED, { wide: false }), async (stage) => { await dragBy(stage, 'order', 30); stored(); });
    expect(count(log, '저장')).toBe(0);
  });

  it.each([['order', 30], ['order', -500], ['address', -500], ['content', -500], ['etc', -500]])('%s 열을 %i 만큼 끌면 하한을 지켜 저장한다', async (key, by) => {
    const { log } = await expectSame(setup(SAVED), async (stage) => { await dragBy(stage, key, by); });
    expect(count(log, '저장')).toBe(1);
  });

  it('포인터가 끊겨도 저장하고, 붙들 수 있으면 붙든다', async () => {
    Object.defineProperty(HTMLElement.prototype, 'setPointerCapture', { configurable: true, value: () => note('붙듦') });
    const { log } = await expectSame(setup(), async (stage) => { await dragBy(stage, 'order', 10, 'pointercancel'); });
    Reflect.deleteProperty(HTMLElement.prototype, 'setPointerCapture');
    expect(count(log, '붙듦')).toBe(1);
    expect(count(log, '저장')).toBe(1);
  });

  it('오른쪽 단추와 열이 없는 손잡이는 지나친다', async () => {
    const { log } = await expectSame(setup(), async ({ send }) => {
      note('막힘', [await send(handle('order'), pointer('pointerdown', 0, 2)), await send(handle('gone'), pointer('pointerdown'))]);
    });
    expect(count(log, '저장')).toBe(0);
  });

  it('저장소가 막혀 저장하지 못해도 너비는 바뀐다', async () => {
    const { log } = await expectSame(setup(null, {}, true), async (stage) => { await dragBy(stage, 'order', 30); });
    expect(count(log, '저장')).toBe(0);
  });

  it.each([['', false], ['(저장소가 막혀도)', true]])('되돌리기를 누르면 덮은 너비를 지운다%s', async (_name, blocked) => {
    await expectSame(setup(SAVED, {}, blocked), async ({ press }) => { await press(`${RESET} i`); stored(); });
  });

  it.each(['foms:as-pc-table-loaded', 'foms:erp-shell-fragment-swapped'])('표가 늦게 오면 %s 신호에 맞춘다', async (signal) => {
    const { log } = await expectSame(setup(SAVED, { html: PHONE }), async (stage) => {
      (document.getElementById('slot') as HTMLElement).innerHTML = TABLE;
      document.dispatchEvent(new CustomEvent(signal));
      document.dispatchEvent(new CustomEvent(signal));
      stage.keep();
      await dragBy(stage, 'order', 30);
    });
    expect(count(log, '저장')).toBe(1);
  });

  it('화면을 나갔다 와도 한 번만 지운다', async () => {
    const { log } = await expectSame(setup(SAVED), async (stage) => {
      await shellSwap(stage, '<main>다른 화면</main>');
      await shellSwap(stage, SCREEN);
      await shellSwap(stage, SCREEN);
      stage.keep();
      await stage.press(RESET);
    });
    expect(count(log, '지움')).toBe(1);
  });

  it('끄는 사이 화면이 바뀌면 옛것처럼 끄는 표시가 남는다', async () => {
    const { screens } = await expectSame(setup(), async (stage) => {
      const { send, keep } = stage;
      await send(handle('order'), pointer('pointerdown', 500));
      await shellSwap(stage, SCREEN);
      note('남은 표시', document.body.className);
      keep();
      document.body.className = '';
    });
    expect(screens[0]).not.toContain('col-resizing');
  });
});

describe('옛 스크립트와 한 문서에 있을 때', () => {
  const both = async ({ press, send }: Stage): Promise<void> => {
    await dragBy({ send } as Stage, 'order', 30);
    await press(RESET);
    document.dispatchEvent(new CustomEvent('foms:as-pc-table-loaded'));
  };

  it('옛것이 먼저 켜져 있으면 한 번씩만 움직인다', async () => {
    let drop = (): void => undefined;
    const { log } = await expectSame(setup(SAVED, { scripts: [], before: () => { drop = runOld(OLD); } }), async (stage) => {
      await both(stage);
      drop();
    });
    expect([count(log, '저장'), count(log, '지움')]).toEqual([1, 1]);
  });

  it('새 화면을 본 뒤 옛것이 켜져도 한 번씩만 움직인다', async () => {
    const { log } = await expectSame(setup(SAVED, { scripts: [] }), async (stage) => {
      const drop = runOld(OLD);
      await both(stage);
      drop();
    });
    expect([count(log, '저장'), count(log, '지움')]).toEqual([1, 1]);
  });
});
