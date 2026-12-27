/** 고른 것을 고치고 베끼고 복사해 붙여넣는 일이 옛것과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import type { TextRun } from '../../../frontend/drawing_wizard/core/types';
import { drawing, everything, miniBar, sameInBoth, type Hands } from './both-wizards';
import { mixer } from './mixed-values';

const RUNS = [{ t: '가\n', c: '#e03131', b: false }, { t: '나', c: '#000000', b: true }];
const PART = { label: '정면·도어', src: 'ai', ai: '정면·도어', conf: 0.72, arr: [500, 300, 100, 80] };
const ITEMS = [
  { id: 't', type: 'text', text: '글', x: 100, y: 300, color: '#1c62d6', align: 'center', bold: true, size: 28 },
  { id: 'u', type: 'text', text: '가\n나', runs: RUNS, x: 260, y: 330 },
  { id: 'g', type: 'image', key: 'k', x: 500, y: 300, w: 100, h: 80, part: PART, flipX: true },
  { id: 'h', type: 'image', key: 'k2', x: 620, y: 300, w: 40, h: 80 },
  { id: 'r', type: 'rect', x: 700, y: 310, w: 61, h: 40, stroke: '#e03131', strokeWidth: 4 },
  { id: 'n', type: 'pen', points: [300, 500, 310, 520, 330, 505], stroke: '#ffd43b', strokeWidth: 12, opacity: 0.4 },
  { id: 'z', type: 'rect', x: 900, y: 300, w: 60, h: 40, locked: true },
  { id: 'y', type: 'image', key: 'k3', x: 900, y: 500, w: 60, h: 40, locked: true },
];
const IDS = ITEMS.map((one) => one.id);
const EVENTS = ['render', 'change', 'added', 'removed'];

function watch(hands: Hands, steps: (() => unknown)[]): unknown[] {
  const told: unknown[] = [];
  EVENTS.forEach((name) => { hands.get<Record<string, unknown[]>>('coreHandlers')[name] = [(data: unknown) => { told.push([name, data]); }]; });
  return steps.map((step) => { const answer = step(); return [answer, everything(hands), miniBar(), document.getElementById('dws-anno')!.className, told.slice()]; });
}
const choose = (hands: Hands, ids: string[]): void => { hands.set('selectedIds', ids); hands.call('applySelection'); };

/** 종류 칸의 짧은 글과 [맞음] 단추. 단추를 잇는 조각이 만드는 것이라 여기서 대신 넣는다. */
function givePartBox(hands: Hands): HTMLElement[] {
  const made = [document.createElement('input'), document.createElement('span'), document.createElement('button')] as const;
  Object.assign(hands.get<object>('els'), { mtPart: made[0], mtPartNote: made[1], mtPartOk: made[2] });
  return [...made];
}

test('무엇을 고르든 미니 막대의 단추와 글이 옛것과 같다', async () => {
  const parts = [undefined, PART, { ...PART, src: 'user' }, { label: '미분류', src: 'ai', conf: 0.3 }];
  await sameInBoth(drawing(ITEMS), (hands) => {
    const made = givePartBox(hands);
    const box = (): unknown => made.map((one) => [one.outerHTML, (one as HTMLInputElement).value]);
    return watch(hands, [
      ...IDS.map((id) => () => { hands.call('selectById', id); return box(); }),
      ...parts.map((part) => () => { hands.call('syncImageToolbar', { ...ITEMS[2], flipX: undefined, flipY: true, part }); return box(); }),
      () => { hands.call('selectById', 'g'); hands.call('syncImageToolbar'); return box(); },
      () => { document.getElementById('dws-minitoolbar')!.style.left = '1px'; hands.call('syncImageToolbar'); },
      () => { hands.call('deselect'); hands.call('syncImageToolbar'); return box(); },
      () => { hands.call('showMiniToolbar', null); },
      () => { const node = hands.get<Record<string, unknown>>('nodeById').r; hands.state.sheets[0]!.objects.length = 0; hands.call('showMiniToolbar', node); },
    ]);
  });
});

test('비율 지키기를 켜고 끄면 옛것처럼 그림의 틀에만 먹는다', async () => {
  await sameInBoth(drawing(ITEMS), (hands) => {
    const press = (): void => {   // 옛것은 단추에 바로 걸려 이름이 없다
      let named = true;
      try { hands.get('toggleRatioLock'); } catch { named = false; }
      if (named) hands.call('toggleRatioLock'); else document.getElementById('dws-mt-ratio')!.click();
    };
    const keep = (): unknown => [hands.get('imageRatioLock'), hands.get<Konva.Transformer>('transformer').keepRatio()];
    return watch(hands, [() => { hands.call('selectById', 'g'); press(); return keep(); }, () => { press(); return keep(); },
      () => { hands.call('selectById', 'r'); press(); return keep(); }, () => { press(); return keep(); }, () => { hands.call('selectById', 'h'); return keep(); }, () => { hands.call('deselect'); press(); return keep(); }]);
  });
});

/** 볼 수만 있는 도면에서도 고치는 일이 모두 막히는지 함께 본다. */
const ways = (can: boolean): Parameters<typeof sameInBoth>[0] => ({ loaded: { ...drawing(ITEMS).loaded, can_save: can } });
const SETS = [[], ['r'], ['z'], ['g'], ['y'], ['r', 'z'], ['g', 't', 'n', 'y'], ['u', 'h'], IDS];

test.each([true, false])('잠그고 뒤집고 지운 결과가 옛것과 같다(고칠 수 있음: %s)', async (can) => {
  for (const [name, ...given] of [['toggleLockSelected'], ['unlockAllOnSheet'], ['flipSelectedImage', 'flipX'], ['flipSelectedImage', 'flipY'], ['deleteSelected'], ['duplicateSelectedInPlace']] as const) {
    await sameInBoth(ways(can), (hands) => SETS.flatMap((ids) => watch(hands, [
      () => { choose(hands, ids.slice()); hands.call(name, ...given); }, () => { hands.call(name, ...given); }, () => { if (can) hands.call('undo'); },
    ])));
  }
});

test('층을 어떻게 옮겨도 옛것과 같은 차례가 된다', async () => {
  const mix = mixer(11);
  const moves = Array.from({ length: 120 }, () => ({ dir: mix.pick(['up', 'down', 'front', 'back']), ids: [...new Set(mix.many(4, () => mix.pick([...IDS, '없음'])))] }));
  await sameInBoth(drawing(ITEMS), (hands) => moves.flatMap(({ dir, ids }) => {
    hands.set('selectedIds', ids);
    hands.call('reorderSelected', dir);
    return [hands.state.sheets[0]!.objects.map((one) => one.id), hands.get<unknown[]>('undoStack').length, hands.get('selectedIds')];
  }));
});

test.each([true, false])('색을 가져오는 일이 옛것과 같다(고칠 수 있음: %s)', async (can) => {
  await sameInBoth(ways(can), (hands) => [...IDS, '없음'].flatMap((target) => ['t', 'u', 'g', 'r', '없음'].flatMap((source) => watch(hands, [
    () => { choose(hands, [target]); hands.call('armEyedrop'); return hands.get('eyedropArmed'); },
    () => { hands.call('pickEyedropColor', source); return hands.get('eyedropArmed'); },
    () => { hands.call('armEyedrop'); hands.call('cancelEyedrop'); hands.call('cancelEyedrop'); return hands.get('eyedropArmed'); },
  ]))));
});

test('200개를 넘기면 옛것처럼 베끼지 않고, 시트가 없으면 아무 일도 하지 않는다', async () => {
  for (const count of [198, 199]) {
    const many = Array.from({ length: count }, (_, index) => ({ id: `o${index}`, type: 'rect', x: index, y: 300, w: 10, h: 10 }));
    const seen = await sameInBoth(drawing(many), (hands) => {
      choose(hands, ['o1', 'o2']);
      hands.call('duplicateSelectedInPlace');
      return [hands.state.sheets[0]!.objects.length, everything(hands)];
    });
    expect(seen[0]).toBe(String(count === 198 ? 200 : 199));
  }
  await sameInBoth(drawing(ITEMS), (hands) => {
    hands.call('copySelectedToClip', clipboard());
    hands.state.sheets.length = 0;
    return watch(hands, ['unlockAllOnSheet', 'duplicateSelectedInPlace', 'pasteClipObjects', 'deleteSelected', 'toggleLockSelected'].map((name) => () => { hands.call(name); })
      .concat(() => { hands.call('reorderSelected', 'up'); }, () => { hands.call('pastePlainTextAsObject', '글'); }));
  });
});

/** 브라우저의 클립보드. `deaf` 면 우리 표식을 알아듣지 못한다. */
function clipboard(deaf = false): DataTransfer & { kept: Record<string, string> } {
  const kept: Record<string, string> = {};
  const only = (type: string): void => { if (deaf && type !== 'text/plain') throw new Error('모르는 종류'); };
  return { kept, setData: (type: string, value: string) => { kept[type] = value; }, getData: (type: string) => { only(type); return kept[type] ?? ''; } } as unknown as DataTransfer & { kept: Record<string, string> };
}

test.each([true, false])('복사해 붙여넣은 것과 클립보드에 남는 글이 옛것과 같다(고칠 수 있음: %s)', async (can) => {
  await sameInBoth(ways(can), (hands) => SETS.flatMap((ids) => {
    const cd = clipboard(), deaf = clipboard(true), other = clipboard();
    other.setData('text/plain', '밖에서 온 글');
    return watch(hands, [
      () => [hands.call('isOwnClip', cd), (choose(hands, ids.slice()), hands.call('copySelectedToClip', cd)), cd.kept],
      () => { Object.assign(deaf.kept, cd.kept); return [cd, deaf, other, clipboard()].map((one) => hands.call('isOwnClip', one)); },
      () => { const again = clipboard(); hands.call('copySelectedToClip', again); return [cd, again].map((one) => hands.call('isOwnClip', one)); },   // 먼저 복사한 것은 글이 같아도 옛것이다
      () => { hands.call('pasteClipObjects'); }, () => { hands.call('pasteClipObjects'); }, () => { if (can) hands.call('undo'); },
    ]);
  }));
});

test('클립보드에 쓰지 못해도 옛것처럼 이 화면 안에서는 붙여넣는다', async () => {
  vi.spyOn(console, 'warn').mockImplementation(() => undefined);
  await sameInBoth(drawing(ITEMS), (hands) => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const broken = { setData: () => { throw new Error('막힘'); } };
    return watch(hands, [() => { choose(hands, ['t', 'g']); return hands.call('copySelectedToClip', broken); }, () => { hands.call('pasteClipObjects'); }]);
  });
});

test.each([true, false])('밖에서 온 글을 올린 것이 옛것과 같다(고칠 수 있음: %s)', async (can) => {
  await sameInBoth(ways(can), (hands) => watch(hands, ['글', '가\r\n나\r다  \n\n', '   ', '', null, '<b>굵게</b>'].map((text) => () => { hands.call('pastePlainTextAsObject', text); })));
});

/** 커서 자리에 넣으라는 말을 적어 둔다. happy-dom 에는 없는 일이다. */
function giveCommands(supported: boolean, fail = false): string[] {
  const said: string[] = [];
  Object.assign(document, {
    queryCommandSupported: () => supported,
    execCommand: (name: string, _ui: boolean, value: string) => { if (fail && name === 'insertHTML') throw new Error('막힘'); said.push(`${name}:${value}`); return true; },
  });
  return said;
}

test('고치는 글에 모양까지 넣는 말이 옛것과 글자까지 같다', async () => {
  const mix = mixer(21);
  const lists: TextRun[][] = [[], ...Array.from({ length: 80 }, () => mix.many(5, () => ({ t: mix.pick(['\n', '가\n나', '\n\n', '<b>&"\'', ' 두 칸  ', '끝\n']), c: mix.pick(['#e03131', 'red', '#FFF', '']), b: mix.pick([true, false]) })))];
  await sameInBoth(drawing([]), (hands) => [false, true].flatMap((fail) => {
    const said = giveCommands(true, fail);
    lists.forEach((runs) => { hands.call('insertStyledRuns', runs); });
    ['글', '', null].forEach((text) => { hands.call('insertPlainText', text); });
    return said;
  }));
});

/** `area` 의 글을 `from` 부터 `to` 째 조각까지 고른다. */
function pickText(node: Node, from: number, to: number): void {
  const range = document.createRange();
  range.setStart(node, from); range.setEnd(node, to);
  const picked = window.getSelection()!;
  picked.removeAllRanges(); picked.addRange(range);
}

test('넣으라는 말을 모르는 브라우저에서도 옛것처럼 고른 글을 바꾸고 커서를 뒤에 둔다', async () => {
  const seen = await sameInBoth(drawing([]), (hands) => {
    giveCommands(false);
    const area = document.body.appendChild(document.createElement('div'));
    area.textContent = '가나다라';
    window.getSelection()!.removeAllRanges();
    hands.call('insertPlainText', '버림');
    pickText(area.firstChild!, 1, 3);
    hands.call('insertPlainText', '<새>');
    const { isCollapsed, rangeCount } = window.getSelection()!;
    return [area.innerHTML, isCollapsed, rangeCount];
  });
  expect(seen[0]).toBe('"가&lt;새&gt;라"');
});

test('고치다 복사한 글은 옛것처럼 색과 굵기까지 들고 있는다', async () => {
  const seen = await sameInBoth(drawing(ITEMS), (hands) => {
    const real = window.getComputedStyle.bind(window);
    vi.spyOn(window, 'getComputedStyle').mockImplementation((one) => {   // 진짜 브라우저는 색을 rgb() 로 준다
      const { color, fontWeight } = real(one), hex = /^#(..)(..)(..)$/.exec(color);
      return { color: hex ? `rgb(${hex.slice(1).map((two) => parseInt(two, 16)).join(', ')})` : color, fontWeight } as CSSStyleDeclaration;
    });
    hands.call('startEditText', hands.get<Record<string, unknown>>('nodeById').u, false);
    const { area } = hands.get<{ area: HTMLElement }>('editCtx');
    const red = area.querySelector('span')!, before = document.body.childElementCount;
    return [
      () => { pickText(area, 0, area.childNodes.length); }, () => { pickText(red.firstChild!, 0, 1); }, () => { pickText(area.lastElementChild!, 0, 1); }, () => { window.getSelection()!.removeAllRanges(); },
    ].map((step) => { step(); hands.call('rememberStyledSelection'); return [hands.get('styledClip'), document.body.childElementCount - before]; });
  });
  expect(seen[1]).toContain('"c":"#e03131"');
  expect(seen[3]).toContain('null');
});
