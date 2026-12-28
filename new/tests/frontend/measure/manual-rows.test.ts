/** 실측 표에 손으로 넣는 줄이 옛 스크립트와 같게 놓이고 · 남고 · 지워지는지 본다. */

import { readFileSync } from 'node:fs';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { startManualRows as Start } from '../../../frontend/measure/board/manual-rows';
import { need } from '../support/screen';

const OLD = readFileSync('static/js/measurement/manual-rows.js', 'utf8').replace(/\r\n/g, '\n');
const globals = window as unknown as Record<string, unknown>;
const KEY = 'erpMeasurementManualRows_v1_';
const ROW_HEIGHT = 40;

/** 옛 줄의 인라인 모양을 새 이름으로 바꿔 나머지를 글자 그대로 견준다. */
const plain = (made: string): string => made
  .replace(/class="text-center" data-label="상세" style="border-right: 1px solid #e0e0e0;"/g, 'class="text-center meas-cell-line" data-label="상세"')
  .replace(/class="([^"]*)" style="border-right: 1px solid #e0e0e0; min-width: 140px;"/g, 'class="$1 meas-cell-line meas-cell-customer"')
  .replace(/class="([^"]*)" style="border-right: 1px solid #e0e0e0;"/g, 'class="$1 meas-cell-line"');

type Hooks = { persist: () => void; recompute: () => void; resorts: () => number };

/** 줄은 위에서부터 40씩, 틈 4를 두고 놓인 것으로 친다. data-top 이 있으면 그 자리다. */
function layOut(): void {
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    if (this.tagName === 'TABLE') return { left: 10, right: 500, top: 0, bottom: 900 } as DOMRect;
    const top = Number(this.dataset.top ?? Array.from(this.parentElement?.children ?? []).indexOf(this) * (ROW_HEIGHT + 4));
    return { left: 10, right: 500, top, bottom: top + ROW_HEIGHT } as DOMRect;
  });
  Object.defineProperty(HTMLElement.prototype, 'offsetParent', {
    configurable: true, get(this: HTMLElement) { return this.dataset.shut ? null : document.body; },
  });
}

async function start(kind: string, date: string): Promise<Hooks> {
  let resorts = 0;
  const resort = (): void => { resorts += 1; };
  vi.resetModules();
  if (kind === 'old') {
    globals.applyMeasurementManagerSortAndColors = resort;
    vi.spyOn(document, 'addEventListener').mockImplementation(() => undefined);
    (0, eval)(OLD);
    return {
      persist: globals.measurementManualRowsPersist as () => void,
      recompute: globals.measurementManualRowsRecomputeAnchors as () => void, resorts: () => resorts,
    };
  }
  const code = await import('../../../frontend/measure/board/manual-rows');
  (code.startManualRows as typeof Start)(need(document, 'tbody'), date, resort);
  return { persist: code.persistManualRows, recompute: code.recomputeManualAnchors, resorts: () => resorts };
}

const main = (id: string, more = ''): string => `<tr class="measurement-row" data-order-id="${id}" ${more}><td data-field="customer">손님 ${id}</td></tr>`;
const detail = (id: string, more = ''): string => `<tr class="measurement-detail-row" data-order-id="${id}" ${more}><td><a href="#">자세히</a></td></tr>`;
const delivery = (id: string): string => `<tr class="meas-sd-row" data-ref-order-id="${id}"><td><button>전달</button></td></tr>`;
const gap = '<tr class="measurement-gap-row"><td></td></tr>';
const TABLE = main('1') + detail('1') + delivery('1') + delivery('1') + gap + main('2') + detail('3') + main('3', 'data-top="150"')
  + detail('3', 'data-shut="1"') + main('4') + main('');

const stored = (rows: unknown): string => typeof rows === 'string' ? rows : JSON.stringify(rows);
const LISTS: Record<string, unknown> = {
  없음: null,
  '깨진 글': '{아님',
  '빈 목록': [],
  '여러 줄': [
    { id: 'c', manualSeq: 7, afterAnchorOrderId: '1', fields: { customer: '<b>가&"\'</b>', phone: '', manager: '나' } },
    { id: 'a', manualSeq: 2, afterAnchorOrderId: '1', fields: { orderer: '발주', address: '주소', measTime: '3시', product: '장' } },
    { id: 'b', manualSeq: 3, afterAnchorOrderId: '' }, { id: 'd', manualSeq: 1, afterAnchorOrderId: '없는 주문', fields: {} },
    { id: 'e', manualSeq: 4, afterAnchorOrderId: '3', fields: { customer: '셋' } }, { id: 'f', manualSeq: 5, afterAnchorOrderId: '2', fields: { product: ' 앞뒤 빈칸 ' } },
  ],
};

/** 옛것과 새것에 같은 표를 주고 같은 일을 시켜, 걸음마다 표 · 남긴 글 · 다시 세운 횟수를 견준다. */
async function sameAsOld(list: string, table: string, steps: (hooks: Hooks, note: (what: unknown) => void) => void, date = '2026-12-25'): Promise<unknown[]> {
  const seen: unknown[][] = [];
  for (const kind of ['old', 'new']) {
    localStorage.clear();
    if (LISTS[list]) localStorage.setItem(KEY + (date || 'nodate'), stored(LISTS[list]));
    let made = 0;
    vi.spyOn(crypto, 'randomUUID').mockImplementation(() => `id-${String(made += 1)}` as ReturnType<typeof crypto.randomUUID>);
    document.body.innerHTML = `<div class="erp-pro" data-selected-date="${date}"><table class="measurement-table"><tbody>${table}</tbody></table></div>`;
    layOut();
    const hooks = await start(kind, date);
    const told: unknown[] = [];
    const note = (what: unknown): void => {
      told.push([what, plain(need(document, 'tbody').innerHTML), JSON.stringify(localStorage), hooks.resorts()]);
    };
    note('시작');
    steps(hooks, note);
    vi.restoreAllMocks();
    seen.push(told);
  }
  expect(seen[1]).toEqual(seen[0]);
  return seen[1] ?? [];
}

/** 표 안을 누른다. 표의 다른 일(글 고치기)까지 갔는지와 막았는지를 돌려준다. */
function click(on: Element, x: number, y: number): unknown[] {
  let reached = false;
  const body = need(document, 'tbody');
  const mark = (): void => { reached = true; };
  body.addEventListener('click', mark);
  const event = new MouseEvent('click', { bubbles: true, cancelable: true, clientX: x, clientY: y });
  on.dispatchEvent(event);
  body.removeEventListener('click', mark);
  return [reached, event.defaultPrevented];
}

beforeEach(() => localStorage.clear());
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
  Reflect.deleteProperty(HTMLElement.prototype, 'offsetParent');
  document.body.replaceChildren();
});

describe('손 줄 되살리기', () => {
  it.each(Object.keys(LISTS).flatMap((list) => ['2026-12-25', ''].map((date) => [list, date] as const)))('%s / 날짜 "%s"', async (list, date) => {
    const seen = await sameAsOld(list, TABLE, (hooks, note) => {
      hooks.recompute();
      note('위 주문 다시 적기');
      hooks.persist();
      note('남기기');
    }, date);
    expect(JSON.stringify(seen).includes('measurement-row-manual')).toBe(list === '여러 줄');
  });

  it('주문이 하나도 없는 표', async () => {
    await sameAsOld('여러 줄', '', (hooks, note) => { hooks.recompute(); hooks.persist(); note('남기기'); });
  });
});

describe('줄 사이를 눌러 넣기', () => {
  it('높이마다 옛것과 같은 자리에 넣거나 넣지 않는다', async () => {
    let put = 0;
    for (let y = 30; y < 460; y += 3) {
      const seen = await sameAsOld('없음', TABLE, (_, note) => { note(click(need(document, 'td'), 100, y)); });
      if (JSON.stringify(seen).includes('measurement-row-manual')) put += 1;
    }
    expect(put).toBeGreaterThan(20);
    expect(put).toBeLessThan(140);
  });

  it.each([[9, '왼쪽 밖'], [10, '왼쪽 끝'], [500, '오른쪽 끝'], [501, '오른쪽 밖']])('가로 %i (%s)', async (x) => {
    const seen = await sameAsOld('없음', main('1') + main('2'), (_, note) => { note(click(need(document, 'td'), x, 42)); });
    expect(JSON.stringify(seen).includes('measurement-row-manual')).toBe(x === 10 || x === 500);
  });

  it('줄이 하나면 넣지 않고, 손 줄 아래에는 그 줄의 위 주문을 잇는다', async () => {
    await sameAsOld('없음', main('1'), (_, note) => { note(click(need(document, 'td'), 100, 42)); });
    const seen = await sameAsOld('여러 줄', main('1') + main('2'), (_, note) => {
      for (const y of [42, 86, 130, 174, 218]) note(click(need(document, 'td'), 100, y));
    });
    expect(JSON.stringify(seen)).toMatch(/data-manual-seq=\W+8\W/);
  });

  it('단추 · 링크를 누르면 넣지 않는다', async () => {
    await sameAsOld('없음', TABLE, (_, note) => {
      for (const find of ['a', 'button']) note(click(need(document, find), 100, 86));
      note(click(need(document, 'td'), 100, 86));
    });
  });
});

describe('손 줄 지우기', () => {
  it.each([[true], [false]])('묻는 창에 %s', async (yes) => {
    const asked: unknown[] = [];
    const seen = await sameAsOld('여러 줄', TABLE, (_, note) => {
      vi.stubGlobal('confirm', (text: string) => { asked.push(text); return yes; });
      note(click(need(document, '.measurement-manual-delete i'), 100, 86));
    });
    expect(asked).toEqual(Array(2).fill('이 수동 행을 삭제할까요?'));
    const count = JSON.stringify(seen[1]).split('measurement-manual-delete').length - 1;
    expect(count).toBe(yes ? 5 : 6);
  });

  it('손 줄이 아닌 곳의 지우기 단추는 아무 일도 하지 않는다', async () => {
    await sameAsOld('없음', '<tr class="measurement-row" data-order-id="1"><td><button class="measurement-manual-delete">x</button></td></tr>', (_, note) => {
      note(click(need(document, 'button'), 100, 5));
    });
  });
});

it('브라우저에 남기지 못하면 알리고 표는 그대로 둔다', async () => {
  for (const kind of ['old', 'new']) {
    document.body.innerHTML = `<div class="erp-pro" data-selected-date="d"><table class="measurement-table"><tbody>${TABLE}</tbody></table></div>`;
    const hooks = await start(kind, 'd');
    const warned = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    vi.stubGlobal('localStorage', { setItem: () => { throw new Error('꽉 참'); } });
    expect(hooks.persist).not.toThrow();
    expect(warned).toHaveBeenCalledWith('수동 행 로컬 저장 실패:', expect.any(Error));
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  }
});
