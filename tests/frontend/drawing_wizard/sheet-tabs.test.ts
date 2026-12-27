/** 시트 탭 · 이름 짓기 · 이름 바꾸기 · 베끼기 · 지우기 · 되살리기가 옛것과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import type { Sheet } from '../../../frontend/drawing_wizard/core/types';
import { json } from '../support/server';
import { mixer } from './mixed-values';
import { API, type Options } from './old-wizard';
import { image, look, sameSaving, settle, sheets, text, type SaveHands, type SheetSeed } from './save-kit';

const tabs = (): HTMLElement[] => [...document.querySelectorAll<HTMLElement>('#dws-tabbar .dws-tab')];
const press = (target: Element | null | undefined, type = 'click'): unknown => target?.dispatchEvent(new MouseEvent(type, { bubbles: true, cancelable: true }));
const undoButtons = (): Element[] => [...document.querySelectorAll('.dws-toast-undo-btn')];
/** 시트마다의 되돌리기 기록과 지운 시트의 이름까지 본다. */
const deep = (hands: SaveHands): unknown[] => [look(hands), hands.get('sheetHistories'), hands.get('sheetUndoName')];

function many(count: number, seed: (index: number) => SheetSeed = () => ({})): Options {
  return sheets(...Array.from({ length: count }, (_, index) => seed(index)));
}

test.each([[true, 'v1'], [false, 'v1'], [true, 'v2']] as const)('탭을 그리고 눌러 옮긴다(저장 권한 %s, %s)', async (canSave, ui) => {
  for (const count of [0, 1, 3, 9, 10]) {
    const options: Options = { ui, ...many(count, (index) => ({ name: index % 2 ? '<b>거실</b>' : `시트 ${index}`, form: index === 1 ? { v2_layout: 'hero' } : {} })) };
    Object.assign(options.loaded!, { can_save: canSave, products: count % 2 ? [{ index: 0, name: '장', spec: '', price: null }] : [] });
    if (!count) options.loaded!.state = null;
    await sameSaving(options, async (hands) => {
      const looks = [look(hands)];
      for (const at of [1, 1, 2, 0, 1, 99]) {
        document.querySelector<HTMLElement>('#dws-form [data-dws-form-key]')?.focus();
        press(tabs()[at]);
        looks.push(look(hands));
      }
      for (const at of [-1, 99, 0]) { hands.call('switchSheet', at); looks.push(look(hands)); }
      press(document.querySelector('.dws-tab-add'));
      hands.call('addSheet');
      await settle();
      return [...looks, look(hands)];
    });
  }
});

test('시트를 옮기기 전에 적던 칸에서 먼저 나온다', async () => {
  const seen = await sameSaving(sheets({}, {}), async (hands) => {
    const cell = document.querySelector<HTMLElement>('#dws-form [data-dws-form-key]')!, left: unknown[] = [];
    cell.tabIndex = 0;
    cell.addEventListener('blur', () => { left.push(hands.get('current')); });
    cell.focus();
    hands.call('switchSheet', 1);
    return [left, look(hands)];
  });
  expect(seen[0]).toBe('[0]');
});

test('새 시트 이름은 시트 · 전달본 · 지운 시트의 이름을 피한다', async () => {
  const wants = [undefined, null, '', '  ', '도면', '거실', ' 거실 ', '거실 2', '가'.repeat(60), '가'.repeat(50), '나'.repeat(48), '도면 4', 0 as unknown as string, '안방'];
  const names = ['거실', '거실 2', '도면 4', '가'.repeat(50), '나'.repeat(48), '', '안방', ' 도면 5 ', '도면 7'];
  const options = sheets(...names.map((name) => ({ name })));
  const seen = await sameSaving(options, async (hands) => {
    const before = wants.map((want) => hands.call('uniqueSheetName', want));
    hands.call('deleteSheet', 6);
    const waiting = wants.map((want) => hands.call('uniqueSheetName', want));
    Object.assign(hands.state.sheets[0]!, { name: null });
    return [before, waiting, wants.map((want) => hands.call('uniqueSheetName', want))];
  }, (page) => {
    page.server.on(`GET ${API}/pending`, () => json({ success: true, data: { pending: [{ key: 'k', sheet_name: ' 도면 10 ' }, { key: 'k2', filename: '도면' }] } }));
  });
  expect(String(seen[0])).toContain('도면 11');
});

test('시트를 베끼면 첨부 · 제품과 끊기고 id 가 새로 생긴다', async () => {
  const seeds: SheetSeed[] = [{ name: '가'.repeat(50), product_index: 0, objects: [image('a', { part: { label: '사진', src: 'user' } }), text('t')] }, { name: '거실' }, { name: '' }];
  const seen = await sameSaving(sheets(...seeds), async (hands) => {
    hands.state.sheets[0]!.attachment_id = 77;
    const looks: unknown[] = [];
    for (const at of [0, 0, 2, 99, 1, 1, 1, 1, 1, 1]) { hands.call('duplicateSheet', at); looks.push(deep(hands)); }
    press(document.querySelector('.dws-tab-dup'));
    return [...looks, deep(hands)];
  });
  expect(String(seen[0])).not.toContain('"attachment_id":77,"objects":[{"id":"o-');
  await sameSaving({ loaded: { ...sheets(...seeds).loaded, can_save: false } }, async (hands) => {
    ['duplicateSheet', 'deleteSheet', 'removeSheetAt'].forEach((name) => { hands.call(name, 0); });
    hands.call('addSheet');
    return deep(hands);
  });
});

test('시트 이름을 탭 자리에서 바꾼다', async () => {
  const keys: [string, KeyboardEventInit][][] = [
    [['keydown', { key: 'Escape' }]], [['keydown', { key: 'Enter' }]], [['keydown', { key: 'Enter', isComposing: true }], ['keyup', { key: 'Enter' }]],
    [['keydown', { key: 'Process', keyCode: 229 } as KeyboardEventInit], ['keyup', { key: 'a' }]], [['keydown', { key: 'Escape', isComposing: true }]], [['keydown', { key: 's', ctrlKey: true }]], [['keydown', { key: 's', metaKey: true }]],
  ];
  await sameSaving(sheets({ name: '거실' }, { name: '안방' }), async (hands) => {
    const looks: unknown[] = [];
    let leaked = 0;
    document.body.addEventListener('keydown', (event) => { leaked += 1; event.stopPropagation(); });   // 단축키를 거는 조각까지는 보내지 않는다
    for (const value of ['주방', '', '   ', '  서재  ', '가'.repeat(70), '서재']) {
      for (const steps of keys) {
        press(tabs()[1], 'dblclick');
        const input = document.querySelector<HTMLInputElement>('.dws-sheet-rename')!;
        const start = [input.outerHTML, input.value, input.maxLength, input.size, document.activeElement === input];
        input.value = value;
        const stopped = steps.map(([type, init]) => input.dispatchEvent(new KeyboardEvent(type, { bubbles: true, cancelable: true, ...init })));
        const middle = look(hands);
        input.dispatchEvent(new FocusEvent('blur'));
        input.dispatchEvent(new KeyboardEvent('keyup', { key: 'Enter' }));
        looks.push([start, stopped, leaked, middle, look(hands)]);
      }
    }
    return looks;
  });
});

test('시트를 지우고 되살리면 보던 시트와 되돌리기 기록까지 돌아온다', async () => {
  for (const [current, target] of [[0, 0], [2, 2], [2, 0], [0, 2], [1, 1], [1, 0]] as const) {
    await sameSaving(sheets({ name: '첫째' }, { name: '둘째' }, { name: '' }, { name: '넷째' }), async (hands) => {
      hands.call('switchSheet', target);
      hands.call('recordUndo');
      hands.state.sheets[target]!.form.color = '흰색';
      hands.call('switchSheet', current);
      const looks: unknown[] = [];
      hands.confirms.push(false);
      press(tabs()[target]!.querySelector('.dws-tab-x'));
      looks.push(deep(hands));
      press(tabs()[target]!.querySelector('.dws-tab-x'));
      looks.push(deep(hands));
      vi.advanceTimersByTime(20);
      looks.push(deep(hands));
      press(undoButtons()[0]);
      looks.push(deep(hands));
      vi.advanceTimersByTime(300);
      return [...looks, deep(hands)];
    });
  }
});

test('되돌리기는 10초 동안만, 마지막에 지운 것만 된다', async () => {
  const seen = await sameSaving(sheets({}, {}, {}, {}), async (hands) => {
    const looks: unknown[] = [];
    hands.call('deleteSheet', 0);
    vi.advanceTimersByTime(9000);
    looks.push(deep(hands));
    hands.call('deleteSheet', 1);
    vi.advanceTimersByTime(100);
    looks.push([undoButtons().length, deep(hands)]);
    press(undoButtons()[0]);   // 사라지는 중인 앞의 알림도 눌린다
    looks.push(deep(hands));
    hands.call('deleteSheet', 0);
    vi.advanceTimersByTime(9999);
    looks.push(deep(hands));
    vi.advanceTimersByTime(1);
    looks.push(deep(hands));
    vi.advanceTimersByTime(240);
    looks.push(deep(hands));
    while (hands.state.sheets.length > 1) hands.call('removeSheetAt', 0);
    ['deleteSheet', 'removeSheetAt'].forEach((name) => { hands.call(name, 0); looks.push(deep(hands)); });
    hands.call('hideSheetUndoBar');
    hands.call('hideSheetUndoBar');
    return [...looks, deep(hands)];
  });
  expect(String(seen[0])).toContain('되돌리기');
});

test('되살릴 자리가 없거나 그림이 다른 시트에 있으면 옛것처럼 알린다', async () => {
  await sameSaving(many(10), async (hands) => {
    hands.call('deleteSheet', 9);
    hands.call('addSheet');
    press(undoButtons()[0]);
    return deep(hands);
  });
  await sameSaving(sheets({}, {}), async (hands) => {   // 글은 id 가 다른 시트의 그림과 같아도 되살린다
    hands.state.sheets[1]!.objects = [text('a')] as Sheet['objects'];
    hands.call('deleteSheet', 1);
    hands.state.sheets[0]!.objects = [image('a')] as Sheet['objects'];
    press(undoButtons()[0]);
    return deep(hands);
  });
  const mix = mixer(3);
  for (let turn = 0; turn < 12; turn += 1) {
    const objects = (): object[] => mix.many(4, () => mix.pick(['a', 'b', 'c', 'd'])).filter((id, at, all) => all.indexOf(id) === at).map((id) => (mix.pick([1, 1, 0]) ? image(id) : text(id)));
    const [mine, others, target] = [objects(), objects(), mix.pick([0, 1, 2])];
    await sameSaving(sheets({}, {}, {}), async (hands) => {
      hands.state.sheets[target]!.objects = structuredClone(mine) as Sheet['objects'];
      hands.call('switchSheet', target);
      hands.call('recordUndo');
      hands.call('deleteSheet', target);
      hands.state.sheets[0]!.objects = structuredClone(others) as Sheet['objects'];
      hands.set('current', turn % 2);
      press(undoButtons()[0]);
      return deep(hands);
    });
  }
});
