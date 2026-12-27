/** 고르고 줄을 맞추고 배율을 바꾸는 일이 옛것과 같은지 본다. */
import { expect, onTestFinished, test, vi } from 'vitest';
import { drawing, everything, miniBar, sameInBoth, shown, type Hands } from './both-wizards';
import { exact, mixer } from './mixed-values';
import { runNew } from './new-wizard';
import { openWizard } from './old-wizard';

const RUNS = [{ t: '가', c: '#e03131', b: false }, { t: '나', c: '#000000', b: true }];
const ITEMS = [
  { id: 't', type: 'text', text: '글', x: 100, y: 300 },
  { id: 'u', type: 'text', text: '가나', runs: RUNS, x: 260, y: 330 },
  { id: 'g', type: 'image', key: 'k', x: 500, y: 300, w: 100, h: 80, rotation: 30 },
  { id: 'r', type: 'rect', x: 700, y: 310, w: 61, h: 40 },
  { id: 'e', type: 'ellipse', x: 820, y: 420, w: 50, h: 33 },
  { id: 'l', type: 'arrow', points: [100, 500, 200, 560] },
  { id: 'n', type: 'pen', points: [300, 500, 310, 520, 330, 505] },
  { id: 'z', type: 'rect', x: 900, y: 300, w: 60, h: 40, locked: true },
];
const IDS = ITEMS.map((one) => one.id);

/** 도면 · 막대 둘 · 알린 일까지 모두 적는다. */
function watch(hands: Hands, steps: (() => unknown)[]): unknown[] {
  const told: string[] = [];
  hands.get<Record<string, unknown[]>>('coreHandlers').render = [() => { told.push('render'); }];
  hands.get<Record<string, unknown[]>>('coreHandlers').change = [() => { told.push('change'); }];
  document.getElementById('dws-canvas')!.getBoundingClientRect = () => ({ left: 0, top: 0, right: 1478, bottom: 1040, width: 1478, height: 1040 }) as DOMRect;
  return steps.map((step) => { const answer = step(); return [answer, everything(hands), miniBar(), shown('dws-aligntoolbar'), document.getElementById('dws-logo-popup')!.hidden, told.slice()]; });
}
const choose = (hands: Hands, ids: string[]): void => { hands.set('selectedIds', ids); hands.call('applySelection'); };

test('하나 · 여럿 · 없는 것을 고르고 더하고 빼도 옛것과 같은 틀과 막대가 뜬다', async () => {
  await sameInBoth(drawing(ITEMS), (hands) => watch(hands, [
    ...IDS.map((id) => () => { hands.call('selectById', id); }),
    ...['t', 'r', 'z', 'r', '없음', 't', 'z'].map((id) => () => { hands.call('toggleInSelection', id); }),
    () => { choose(hands, ['없음', 'g', '없음2', 'r']); },
    () => { document.getElementById('dws-logo-popup')!.hidden = false; hands.call('selectSingle', '없음'); },
    () => { choose(hands, ['t']); document.getElementById('dws-logo-popup')!.hidden = false; hands.call('deselect'); },
    () => { document.getElementById('dws-logo-popup')!.hidden = false; choose(hands, []); },
    () => { hands.call('selectAllOnSheet'); return [hands.call('isMultiSelect'), hands.call('partDigitBlocked', new KeyboardEvent('keydown', { key: '1' }))]; },
    () => { hands.call('reselect', ['r', '없음', 't']); },
    () => { hands.state.sheets[0]!.objects.splice(0, 1); hands.call('rebuildAnno'); },
    () => { hands.state.sheets[0]!.objects.length = 0; hands.call('rebuildAnno'); },
    () => { hands.call('selectAllOnSheet'); },
    () => { hands.state.sheets.length = 0; hands.call('selectAllOnSheet'); hands.call('rebuildAnno'); },
  ]));
});

test('볼 수만 있는 도면에서는 옛것처럼 막대가 뜨지 않고 고치지도 못한다', async () => {
  const { loaded } = drawing(ITEMS);
  await sameInBoth({ loaded: { ...loaded, can_save: false } }, (hands) => watch(hands, [
    () => { hands.call('selectById', 'r'); }, () => { choose(hands, ['r', 't', 'g']); },
    ...['left', 'hdistribute'].map((kind) => () => { hands.call('alignSelected', kind); }),
  ]));
});

const mouse = (type: string, x: number, y: number, keys: object = {}): MouseEvent => new MouseEvent(type, { clientX: x, clientY: y, cancelable: true, bubbles: true, ...keys });

test.each([{}, { shiftKey: true }, { ctrlKey: true }, { metaKey: true }])('빈 데를 끌면(%o) 옛것과 같은 것을 고른다', async (keys) => {
  const drags = [[90, 290, 520, 340], [980, 620, 80, 280], [705, 320, 710, 330], [10, 10, 60, 60], [100, 100, 103, 103], [100, 100, 104, 100], [100, 100, 100, 96], [761, 350, 790, 380], [640, 300, 700, 340]] as const;
  await sameInBoth(drawing(ITEMS), (hands) => drags.flatMap(([x, y, toX, toY]) => {
    const down = mouse('mousedown', x, y, keys);
    const half = mouse('mousemove', (x + toX) / 2, (y + toY) / 2), end = mouse('mousemove', toX, toY);
    return watch(hands, [
      () => { choose(hands, ['e', 'r']); hands.call('startMarqueeSelect', { evt: down }); },
      () => { window.dispatchEvent(half); return [down.defaultPrevented, half.defaultPrevented]; },
      () => { window.dispatchEvent(end); return [down.defaultPrevented, end.defaultPrevented]; },
      () => { window.dispatchEvent(mouse('mouseup', toX, toY)); },
      () => { window.dispatchEvent(mouse('mousemove', 0, 0)); window.dispatchEvent(mouse('mouseup', 0, 0)); },
    ]);
  }));
});

test('조금만 움직였으면 옛것처럼 고른 것을 풀고 밑의 양식 칸으로 넘긴다', async () => {
  const seen = await sameInBoth(drawing(ITEMS), (hands) => {
    const cell = document.querySelector('#dws-form [data-dws-form-key="customer_name"]')!;
    Object.assign(document, { elementFromPoint: () => cell });
    return [100, 103, 104].map((toX) => {
      (document.activeElement as HTMLElement | null)?.blur();
      choose(hands, ['r']);
      hands.call('startMarqueeSelect', { evt: mouse('mousedown', 100, 100) });
      window.dispatchEvent(mouse('mousemove', toX, 100));
      window.dispatchEvent(mouse('mouseup', toX, 100));
      return [document.activeElement === cell, hands.get('selectedIds')];
    });
  });
  expect(seen).toEqual(['[true,[]]', '[true,[]]', '[false,[]]']);
});

const KINDS = ['left', 'hcenter', 'right', 'top', 'vcenter', 'bottom', 'hdistribute', 'vdistribute', '모름', null];

test('무엇을 몇 개 골라 줄을 맞추든 옛것과 같은 자리로 간다', async () => {
  const mix = mixer(3);
  const picks = Array.from({ length: 60 }, () => ({ kind: mix.pick(KINDS), ids: [...new Set(mix.many(6, () => mix.pick([...IDS, '없음'])))] }));
  await sameInBoth(drawing(ITEMS), (hands) => picks.flatMap(({ kind, ids }) => watch(hands, [
    () => { hands.set('selectedIds', ids); hands.call('alignSelected', kind); },
    () => { hands.call('applySelection'); },
  ])));
});

test('시트의 것을 옮기면 노드도 옛것처럼 함께 간다', async () => {
  await sameInBoth(drawing(ITEMS), (hands) => watch(hands, [
    ...IDS.map((id) => () => { hands.call('moveObjectBy', hands.call('findObj', id), 7, -3.5); }),
    () => { const loose = { ...ITEMS[3]!, id: '새것' }; hands.call('moveObjectBy', loose, 5, 5); return loose; },
  ]));
});

/** 폭이 1000, 높이가 600 인 도면 칸. */
function giveCanvasSize(width = 1000): void {
  const canvas = document.getElementById('dws-canvas')!;
  Object.defineProperties(canvas, { clientWidth: { configurable: true, value: width }, clientHeight: { configurable: true, value: 600 } });
}
const zoomed = (hands: Hands): string => exact([
  hands.get('zoom'), ['dws-stage', 'dws-stage-wrap'].map((id) => document.getElementById(id)!.style.cssText), document.getElementById('dws-zoom-label')!.textContent,
  document.querySelector<HTMLInputElement>('#dws-zoom-range')!.value, document.getElementById('dws-canvas')!.scrollLeft, document.getElementById('dws-canvas')!.scrollTop, document.getElementById('dws-minitoolbar')!.style.cssText,
]);

test('배율을 바꾸면 옛것과 같은 크기로 같은 데를 본다', async () => {
  await sameInBoth(drawing(ITEMS), (hands) => {
    hands.call('selectById', 'r');
    const seen = [0, 30, 48, 500, 1000, 5000].map((width) => { giveCanvasSize(width); hands.call('fitZoom'); return zoomed(hands); });
    giveCanvasSize();
    hands.call('setZoom', 1);
    const canvas = document.getElementById('dws-canvas')!;
    canvas.scrollLeft = 120; canvas.scrollTop = 80;
    return [...seen, ...[0.1, 0.1, 0.004, -0.3, -9, -1, 0.25, 9, 1].map((step) => { hands.call('zoomByStep', step); return zoomed(hands); }),
      ...[0.2, 5].map((z) => { hands.call('setZoom', z); return zoomed(hands); })];
  });
});

test('메뉴 · 도움말 · 크게 보기를 여닫는 모습이 옛것과 같다', async () => {
  const layers = (): unknown => [['dws-preset-menu', 'dws-shape-menu', 'dws-export-menu', 'dws-tools-menu', 'dws-mt-preset-menu', 'dws-help', 'dws-lightbox'].map((id) => document.getElementById(id)?.hidden), document.activeElement?.id, shown('dws-lightbox')];
  await sameInBoth(drawing([]), (hands) => {
    const menu = (id: string) => () => { hands.call('toggleMenu', document.getElementById(id)); };
    document.getElementById('dws-btn-save')!.focus();
    return [
      menu('dws-shape-menu'), menu('dws-export-menu'), menu('dws-export-menu'), menu('dws-tools-menu'), () => { hands.call('closeMenus'); },
      () => { hands.call('openHelp'); return hands.call('isHelpOpen'); }, () => { hands.call('closeHelp'); return hands.call('isHelpOpen'); }, () => { (document.activeElement as HTMLElement).blur(); hands.call('closeHelp'); },
      () => { hands.call('openLightbox', '', '없음'); }, () => { hands.call('openLightbox', '도면/가 나.png'); }, () => { hands.call('closeLightbox'); }, () => { hands.call('openLightbox', 'k', '설명'); },
    ].map((step) => [step(), layers()]);
  });
});

test('뒤를 막는 창이 열렸을 때만 단축키를 막고, 가릴 수 없으면 막는다', async () => {
  const add = (matches: () => boolean): void => { const one = document.createElement('dialog'); one.setAttribute('open', ''); Object.assign(one, { matches }); document.body.append(one); };
  const seen = await sameInBoth(drawing([]), (hands) => [
    () => undefined, () => { add(() => false); }, () => { add(() => { throw new Error('모르는 선택자'); }); },
  ].map((step) => { step(); return hands.call('modalDialogOpen'); }));
  expect(seen).toEqual(['false', 'false', 'true']);
});

test('다시 그릴 때마다 자재표 계산 칸과 종류 딱지를 맞춘다', async () => {
  await openWizard(drawing(ITEMS));
  const told: string[] = [];
  const put = (name: string) => () => { told.push(name); };
  vi.doMock('../../../frontend/drawing_wizard/bom/panel', async (actual) => ({ ...await actual<object>(), sync: put('계산 칸') }));
  vi.doMock('../../../frontend/drawing_wizard/part/badges', async (actual) => ({ ...await actual<object>(), refresh: put('딱지') }));
  onTestFinished(() => { vi.doUnmock('../../../frontend/drawing_wizard/bom/panel'); vi.doUnmock('../../../frontend/drawing_wizard/part/badges'); });
  await runNew();
  told.length = 0;
  (await import('../../../frontend/drawing_wizard/core/selection')).rebuildAnno();
  expect(told).toEqual(['계산 칸', '딱지']);
});

test('그림 판을 만들기 전에는 다시 그리거나 골라도 멈추지 않는다', async () => {
  await openWizard(drawing(ITEMS));
  (await import('../../../frontend/drawing_wizard/core/els')).cacheDom();
  const { applySelection, deselect, rebuildAnno, nodeById } = await import('../../../frontend/drawing_wizard/core/selection');
  rebuildAnno(); applySelection(); deselect();
  expect(nodeById).toEqual({});
});
