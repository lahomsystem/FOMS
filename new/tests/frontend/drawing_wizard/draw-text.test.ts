/** 글을 제자리에서 고치는 일과 문구 메뉴가 옛것과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import { json, type Sent } from '../support/server';
import { drawing, sameInBoth, type Hands } from './both-wizards';
import { giveColors, giveCommands, look, watch } from './draw-kit';
import { mixer } from './mixed-values';
import { answered, PRESETS_API } from './old-wizard';

const RUNS = [{ t: '가\n\n', c: '#e03131', b: false }, { t: '나 다', c: '#000000', b: true }];
const ITEMS = [
  { id: 't', type: 'text', text: '글\n둘째\n', x: 100.5, y: 300, w: 130, color: '#1c62d6', align: 'center', bold: true, size: 28 },
  { id: 'u', type: 'text', text: '가\n\n나 다', runs: RUNS, x: 260, y: 330, w: 90, autoWidth: false },
  { id: 's', type: 'text', text: '[SR]\n', x: 400, y: 52 },
  { id: 'r', type: 'rect', x: 700, y: 310, w: 61, h: 40, stroke: '#e03131', strokeWidth: 3 },
];
const TEXTS = ['t', 'u', 's'];
const ways = (can: boolean, items: object[] = ITEMS): Parameters<typeof sameInBoth>[0] => ({ loaded: { ...drawing(items).loaded, can_save: can } });
const node = (hands: Hands, id: string): unknown => hands.get<Record<string, unknown>>('nodeById')[id];
const area = (): HTMLElement => [...document.querySelectorAll<HTMLElement>('.dws-text-overlay')].slice(-1)[0]!;
const commit = (hands: Hands): void => { hands.get<(() => void) | null>('commitActiveEdit')?.(); };

function place(): void {
  document.getElementById('dws-anno')!.getBoundingClientRect = () => ({ left: 13, top: 7 }) as DOMRect;
  giveColors();
  giveCommands();
}

test.each([true, false])('글을 열면 칸의 자리 · 모양 · 글 · 커서가 옛것과 같다(고칠 수 있음: %s)', async (can) => {
  await sameInBoth(ways(can), (hands) => {
    place();
    return watch(hands, [1, 0.63].flatMap((zoom) => TEXTS.flatMap((id) => [[], [true], [false, true]].flatMap((given) => [
      () => { hands.call('setZoom', zoom); hands.call('selectById', 'r'); hands.call('startEditText', node(hands, id), ...given); return hands.get<number>('textJustOpenedUntil') - Date.now(); },
      () => { area()?.dispatchEvent(new Event('input')); hands.call('selectById', id); commit(hands); },
    ])).concat(() => { hands.call('startEditText', undefined, true); })));
  });
});

test('어떤 글로 고쳐도 시트에 적히는 글과 모양이 옛것과 같다', async () => {
  const mix = mixer(41);
  const piece = (): string => mix.pick(['<br>', '가', ' ', '<span style="color:#e03131;font-weight:700">빨강</span>', '<span style="color:#000000;font-weight:400">검정</span>', '<div>문단</div>', '<div><br></div>', '<b style="font-weight:700">굵게</b>', '나\n다']);
  const typed = ['', '   ', '<br>', '\n', ...Array.from({ length: 90 }, () => mix.many(5, piece).join(''))];
  const aligns = typed.map(() => mix.pick(['left', 'center']));
  const seen = await sameInBoth(ways(true), (hands) => {
    place();
    return watch(hands, typed.flatMap((text, index) => [
      () => {
        hands.state.sheets[0]!.objects = structuredClone(ITEMS) as never;
        hands.call('rebuildAnno');
        hands.call('selectById', index % 3 ? 't' : 'r');
        hands.call('startEditText', node(hands, index % 2 ? 't' : 'u'), index % 5 === 0);
        area().innerHTML = text;
      },
      () => { hands.call('setEditFontSize', index % 2 ? 40 : 15); hands.call('setEditAlign', aligns[index]); },
      () => { commit(hands); return hands.state.sheets[0]!.objects; },
    ]));
  });
  expect(seen.length).toBe(typed.length * 3);
}, 300000);

test('빈 데를 눌러 새 글을 적고, 적지 않으면 옛것처럼 사라진다', async () => {
  await sameInBoth(ways(true), (hands) => {
    place();
    return watch(hands, [
      () => { hands.call('createTextAt', 10.4, 20.6); }, () => { area().textContent = '새 글'; commit(hands); },
      () => { hands.call('createTextAt', 30, 40); }, () => { commit(hands); },
      () => { hands.call('createTextAt', 30, 40); area().textContent = '남음'; hands.call('createTextAt', 90, 90); },   // 고치다 다른 글을 연다
      () => { hands.state.sheets[0]!.objects.length = 0; area().textContent = '갈 데 없음'; commit(hands); },
      () => { hands.state.sheets.length = 0; hands.call('createTextAt', 1, 1); },
    ]);
  });
});

test('고치는 칸이 움직이면 도구 줄이 옛것처럼 따라가고, 마치면 열린 메뉴까지 닫힌다', async () => {
  const picture = { id: 'g', type: 'image', key: 'a.png', x: 500, y: 500, w: 100, h: 80, natural_w: 200, natural_h: 160 };
  await sameInBoth(ways(true, [...ITEMS, picture]), (hands) => {
    place();
    const said = giveCommands();
    const moveTo = (left: number, top: number): void => { area().getBoundingClientRect = () => ({ left, top, bottom: top + 30 }) as DOMRect; };
    return watch(hands, [
      () => { hands.call('setZoom', 0.63); hands.call('selectById', 'g'); }, () => { hands.call('startEditText', node(hands, 't')); },
      () => { moveTo(300, 400); area().dispatchEvent(new Event('input')); }, () => { moveTo(320, 440); hands.call('setEditFontSize', 40); },
      () => { window.getSelection()!.collapse(area(), 0); hands.call('applyEditBold'); return [said.slice(), String(window.getSelection())]; },
      () => { document.getElementById('dws-mt-preset-menu')!.hidden = false; commit(hands); return document.getElementById('dws-mt-preset-menu')!.hidden; },
      () => { hands.call('startEditText', node(hands, 't')); hands.state.sheets[0]!.objects.length = 0; commit(hands); },   // 고치는 사이 글이 사라졌다
    ]);
  });
});

test('글을 고치다 누른 글쇠와 빠진 초점에 옛것처럼 답한다', async () => {
  const keys = [
    { key: 'Escape' }, { key: 'Delete' }, { key: 'Enter' }, { key: 'Enter', shiftKey: true }, { key: 'Enter', isComposing: true }, { key: 'Enter', keyCode: 229 }, { key: 'a' },
  ];
  await sameInBoth(ways(true), (hands) => {
    place();
    const press = (init: KeyboardEventInit): unknown => {
      const evt = new KeyboardEvent('keydown', { cancelable: true, bubbles: true, ...init });
      if ('keyCode' in init) Object.defineProperty(evt, 'keyCode', { value: init.keyCode });
      area().dispatchEvent(evt);
      return [evt.defaultPrevented, area() === undefined];
    };
    const open = (id: string, isNew = false): void => { commit(hands); hands.state.sheets[0]!.objects = structuredClone(ITEMS) as never; hands.call('rebuildAnno'); hands.call('startEditText', node(hands, id), isNew, true); };
    const leave = (to: Element | null): void => { area().dispatchEvent(new FocusEvent('blur', { relatedTarget: to })); };
    return watch(hands, [
      ...keys.flatMap((init) => TEXTS.map((id) => () => { open(id); return press(init); })),
      () => { open('s', true); return press({ key: 'Delete' }); },
      () => { open('s'); area().append('더'); return press({ key: 'Delete' }); },
      () => { open('t'); leave(document.getElementById('dws-mt-size')); }, () => { leave(document.getElementById('dws-canvas')); }, () => { open('t'); leave(null); },
      () => { open('t'); const old = area(); open('u'); old.dispatchEvent(new FocusEvent('blur')); },   // 닫힌 칸에서 늦게 온 것
    ]);
  });
});

test.each([false, true])('고치는 동안 도구 줄이 하는 말과 모습이 옛것과 같다(말을 모르는 브라우저: %s)', async (fails) => {
  await sameInBoth(ways(true), (hands) => {
    place();
    const said = giveCommands(fails);
    const pickSome = (): void => { if (!area()) return; const range = document.createRange(); range.setStart(area().firstChild!, 0); range.setEnd(area().firstChild!, 1); const sel = window.getSelection()!; sel.removeAllRanges(); sel.addRange(range); };
    const steps = [
      () => { hands.call('applyEditBold'); }, () => { hands.call('applyEditColor', '#e03131'); }, () => { pickSome(); hands.call('applyEditBold'); }, () => { pickSome(); hands.call('applyEditColor', '#1c62d6'); },
      ...[14, 40, 15].map((size) => () => { hands.call('setEditFontSize', size); }), ...['center', 'left', '모름'].map((align) => () => { hands.call('setEditAlign', align); }),
    ].map((step) => () => { step(); return said.slice(); });
    return watch(hands, [...steps, () => { document.querySelectorAll('#dws-mt-text .dws-swatch').forEach((one) => { one.classList.add('dws-active'); }); hands.call('startEditText', node(hands, 't')); }, ...steps, () => { commit(hands); }]);
  });
});

test('고른 글의 모양을 바꾸면 옛것처럼 색과 굵기에서만 조각을 푼다', async () => {
  const patches = [{ size: 40 }, { align: 'center' }, { color: '#1c62d6' }, { bold: true }, { bold: false, size: 14 }];
  await sameInBoth(ways(true), (hands) => watch(hands, ['u', 't', 'r', '없음'].flatMap((id) => patches.map((patch) => () => {
    hands.state.sheets[0]!.objects = structuredClone(ITEMS) as never;
    hands.call('rebuildAnno'); hands.call('selectById', id); hands.call('updateSelectedText', patch);
  }))));
});

/* ---- 문구 메뉴 ---- */

const SAVED = [{ label: '도어', text: '도어 <백색>\n무광' }, { label: '', text: '이름 없음' }];
const menu = (id: string): Element[] => [...document.querySelectorAll(`#${id} button`)];
const click = (target: Element | undefined): void => { target!.dispatchEvent(new MouseEvent('click', { bubbles: true })); };

test.each([true, false])('문구 메뉴의 모습과 눌렀을 때 하는 일이 옛것과 같다(고칠 수 있음: %s)', async (can) => {
  await sameInBoth(ways(can), async (hands) => {
    place();
    const said = giveCommands();
    vi.stubGlobal('prompt', () => null);
    hands.page.server.on(`GET ${PRESETS_API}`, () => json({ success: true, data: { presets: SAVED, version: 3 } }));
    hands.page.server.on(`POST ${PRESETS_API}`, () => json({ success: true, data: { presets: SAVED, version: 4 } }));
    hands.call('loadUserPresets');
    await answered();
    const count = menu('dws-preset-menu').length;
    const shownMenus = (): unknown => ['dws-preset-menu', 'dws-mt-preset-menu'].map((id) => look(document.getElementById(id)));
    return watch(hands, [
      shownMenus, () => { hands.call('renderPresetMenu'); hands.call('renderEditPresetMenu'); return shownMenus(); },
      ...Array.from({ length: Math.min(count, 7) }, (_, index) => () => { document.getElementById('dws-preset-menu')!.hidden = false; click(menu('dws-preset-menu')[index]); commit(hands); return shownMenus(); }),
      () => { hands.call('startEditText', node(hands, 't')); },
      ...Array.from({ length: 7 }, (_, index) => () => { document.getElementById('dws-mt-preset-menu')!.hidden = false; click(menu('dws-mt-preset-menu')[index]); return [said.slice(), shownMenus()]; }),
      () => { commit(hands); click(menu('dws-mt-preset-menu')[0]); return said.slice(); },
    ]);
  });
});

test('문구를 저장하고 지울 때 보내는 글과 알림이 옛것과 같다', async () => {
  const ok = (data: unknown): object => ({ success: true, data });
  const replies = [
    json(ok({ presets: [...SAVED, { label: '셋', text: '셋' }], version: 8 })), json(ok({ presets: SAVED })), json(ok(null)), json(ok({ presets: null, version: null })),
    json({ success: false, code: 'REVISION_CONFLICT', message: '겹침' }, 409), json({ success: false, message: '막힘' }, 403), json({ success: false, error: { message: '까닭' } }, 500), json({}, 200), json({ success: true, data: { presets: [] } }, 201),
  ];
  const seen = await sameInBoth(ways(true), async (hands) => {
    const { server } = hands.page;
    const list = { presets: SAVED, version: 5 };
    let answers: (string | null)[] = [];
    const asked: unknown[] = [];
    vi.stubGlobal('prompt', (...given: unknown[]) => { asked.push(given); return answers.shift() ?? null; });
    server.on(`GET ${PRESETS_API}`, () => json(ok(list)));
    const act = async (step: () => void): Promise<unknown> => {
      const before = server.requests.length;
      step();
      await answered();
      return [server.requests.slice(before).map((one: Sent) => [one.method, one.path, one.body]), asked.splice(0), hands.get('userPresets'), look(document.getElementById('dws-preset-menu'))];
    };
    const save = (id: string, ...typed: (string | null)[]) => () => act(() => { hands.call('selectById', id); answers = typed; click(menu('dws-preset-menu').slice(-1)[0]); });
    const load = (): Promise<unknown> => act(() => { hands.call('loadUserPresets'); });
    return watch(hands, [
      load,
      () => act(() => { server.on(`POST ${PRESETS_API}`, () => json(ok(null))); click([...document.querySelectorAll('#dws-preset-menu .dws-preset-del')].slice(-1)[0]); }), load,
      ...replies.flatMap((reply) => [
        async () => { server.on(`POST ${PRESETS_API}`, () => reply); await load(); return save('t', '이름')(); },
        () => act(() => { const del = document.querySelectorAll('#dws-preset-menu .dws-preset-del')[0]; if (del) click(del); }), save('t', '한 번 더'),
      ]),
      save('t', '  '), save('t', null), save('r', ' 직접 적음\n둘째 ', null), save('r', null), save('r', '  '), save('r', '가'.repeat(30), ''),
      async () => { server.on(`GET ${PRESETS_API}`, () => json({ success: false }, 500)); return load(); }, save('t', '뒤'),
      async () => { server.on(`GET ${PRESETS_API}`, () => json(ok({ presets: null, version: null }))); return load(); }, save('t', '뒤'),
    ]);
  });
  expect(seen[1]).toContain('settings_version');
});
