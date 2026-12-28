/** 그림의 종류를 묻고, 사람이 고르고, 기억과 짝 규칙을 따르는 일이 옛것과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import type { PartGuess } from '../../../frontend/drawing_wizard/part/ai';
import type { ImageObject, PartLabel } from '../../../frontend/drawing_wizard/core/types';
import { drawing, sameInBoth, type Hands } from './both-wizards';
import { answered } from './old-wizard';
import { LABELS } from './part-kit';
import { beforeMinds, choose, guess, lay, objectsOf, openMinds, picture, text, watchAll, type Minds } from './side-kit';

const both = ['v1', 'v2'] as const;
const loaded = (img: HTMLImageElement): HTMLImageElement => { img.src = '/그림.png'; return img; };
const open = (ui: 'v1' | 'v2', objects: object[], more: object = {}): Parameters<typeof sameInBoth>[0] => ({ ui, loaded: { ...drawing(objects).loaded, ...more } });
type Batch = Record<string, unknown>;

/** 한꺼번에 올린 그림들을 놓고 종류를 묻는다. */
function upload(hands: Hands, ids: string[], batch: Batch | null, img: HTMLImageElement): void {
  hands.call('recordBatchUndo', batch);
  objectsOf(hands).push(...ids.map((id) => structuredClone(picture(id)) as ImageObject));
  hands.call('rebuildAnno');
  if (batch) hands.call('partProgress', ids.length, 0, true);
  ids.forEach((id) => { hands.call('classifyPlacedImage', id, img, batch); });
}

async function answer(minds: Minds, ...guesses: (PartGuess | null)[]): Promise<void> {
  guesses.forEach((one) => { minds.asked.shift()!(one); });
  await answered();
}

/** 종류를 물은 뒤에 하는 일. 여러 장이 제때 · 늦게 · 못 온 때를 모두 지난다. */
function askingSteps(hands: Hands, minds: Minds): (() => unknown)[] {
  const img = loaded(new Image());
  let batch: Batch = {};
  const start = (...ids: string[]) => (): unknown => { lay(hands, []); batch = hands.call('newPartBatch', ids.length); upload(hands, ids, batch, img); return batch; };
  const late = (): unknown => { vi.advanceTimersByTime(30001); return batch; };
  const say = (...guesses: (PartGuess | null)[]) => async (): Promise<unknown> => { await answer(minds, ...guesses); return batch; };
  const [front, door, plan] = [guess('정면·내부', { famConf: 0 }), guess('정면·도어', { ai: '서랍 단면', conf: 0.2 }), guess('평면·상판', { fam: '' as never })];
  return [
    () => { minds.cached[0]?.done(true); }, () => { upload(hands, ['혼자'], null, img); hands.call('selectById', '혼자'); }, () => { minds.warmed.shift()?.fail(); }, say(front),
    start('가', '나', '다'), () => { minds.warmed.shift()?.done(); }, say(front), say(door, null),
    start('라', '마'), late, say(plan), say(front),
    start('바', '사'), late, () => { objectsOf(hands)[0]!.x = 7; }, say(plan, front),
    start('아', '자'), late, say(null, null), start('차', '카'), say(front), late, say(door),
    start('타', '파'), () => { hands.call('setPartLabel', '타', '사진'); hands.call('removeObject', '파'); }, say(front, door),
    start('하'), say(front), start('거', '너'), () => { hands.call('finishPartBatch', batch, null); return batch; }, say(front, door), () => { hands.call('finishPartBatch', null, 'x'); },
    start('더', '러'), () => { hands.state.sheets.push({ ...structuredClone(hands.state.sheets[0]!), id: 's2', objects: [] }); hands.set('current', 1); hands.call('bindSheetHistory'); }, say(front, door),
    () => { hands.set('current', 0); hands.call('bindSheetHistory'); lay(hands, [picture('옛')]); batch = hands.call('newPartBatch', 2); upload(hands, ['머', '버'], batch, img); }, say(front, door),
    () => { hands.call('undo'); }, () => { hands.call('partProgress', -1, 0, true); hands.call('partCheckModel'); return [minds.cached.length, minds.warmed.length, minds.asked.length]; },
  ];
}

test.each(both)('종류가 제때 오든 늦게 오든 안 오든 이름표 · 배치 · 알림이 옛것과 같다(%s)', async (ui) => {
  const seen = await sameInBoth(open(ui, []), async (hands) => {
    const minds = await openMinds(hands);
    return watchAll(hands, askingSteps(hands, minds), minds.log);
  }, beforeMinds);
  if (ui === 'v1') expect(seen.join('')).toContain('종류가 늦게 와서 다시 배치했어요');
}, 300000);

test('묶음을 올리는 사이 다른 일을 하거나 시트를 옮겨도 옛것과 같다', async () => {
  const seen = await sameInBoth(open('v1', []), async (hands) => {
    const minds = await openMinds(hands), img = loaded(new Image());
    let batch: Batch = {};
    const start = (...ids: string[]): void => { hands.state.sheets.length = 1; hands.set('current', 0); hands.call('bindSheetHistory'); lay(hands, []); batch = hands.call('newPartBatch', ids.length); upload(hands, ids, batch, img); };
    const move = (): void => { hands.state.sheets.push({ ...structuredClone(hands.state.sheets[0]!), id: 's2' }); hands.set('current', 1); hands.call('bindSheetHistory'); hands.call('rebuildAnno'); };
    const late = (): void => { vi.advanceTimersByTime(30001); };
    return watchAll(hands, [
      () => { start('가', '나'); hands.call('recordBatchUndo', batch); }, () => { hands.call('recordUndo'); objectsOf(hands)[0]!.x = 3; hands.call('recordBatchUndo', batch); }, () => { hands.call('undo'); },
      () => answer(minds, null, null), () => { start('다', '라'); move(); }, () => answer(minds, guess('정면·내부'), guess('정면·도어')),
      () => { start('마', '바'); late(); move(); }, () => answer(minds, guess('정면·내부'), guess('정면·도어')), () => { hands.set('current', 0); hands.call('bindSheetHistory'); },
      () => { const ids = LABELS.slice(0, 9).map((_, at) => `작${at}`); ids.forEach((id) => { hands.get<Record<string, number>>('partTextH')[`${id}.png`] = 9; }); start(...ids); late(); return batch; },
      async () => { await answer(minds, ...Array.from({ length: 9 }, () => null)); return batch; }, () => choose('그래도'),
    ], minds.log);
  }, beforeMinds);
  expect(seen[10]).toContain('글자가 작아져요');
}, 300000);

test('모델이 있는지 모르거나 없을 때 진행 칩의 글이 옛것과 같다', async () => {
  for (const cached of ['wait', 'no', 'yes', 'fail'] as const) {
    const seen = await sameInBoth(open('v1', []), async (hands) => {
      const minds = await openMinds(hands), img = loaded(new Image());
      return watchAll(hands, [
        () => { upload(hands, ['가', '나'], hands.call('newPartBatch', 2), img); },
        () => { if (cached === 'fail') minds.cached[0]!.fail(); else if (cached !== 'wait') minds.cached[0]!.done(cached === 'yes'); },
        () => { minds.warmed[0]!.fail(); }, () => { upload(hands, ['다'], null, img); return minds.warmed.length; }, () => { minds.warmed[1]!.done(); }, () => answer(minds, null, null, null),
      ], minds.log);
    }, beforeMinds);
    expect(seen.join('').includes('모델 받는 중')).toBe(cached === 'no' || cached === 'fail');
  }
});

test.each(both)('기억이 무엇이라 답하든 이름표가 옛것과 같다(%s)', async (ui) => {
  const verdicts = [null, 'fail', 'throw', { label: '사진', sim: 0.97, n: 2, scope: 'all' }] as const;
  await sameInBoth(open(ui, []), async (hands) => {
    const minds = await openMinds(hands), img = loaded(new Image());
    return watchAll(hands, verdicts.map((verdict) => async () => {
      minds.verdict = () => verdict;
      lay(hands, []);
      upload(hands, ['가'], null, img);
      hands.call('selectById', '가');
      await answered();
      await answer(minds, guess('정면·도어'));
      return objectsOf(hands)[0];
    }).concat(async () => { upload(hands, ['없앨 것'], null, img); lay(hands, []); await answer(minds, guess('사진')); return undefined as never; }), minds.log);
  }, beforeMinds);
});

test.each(both)('사람이 이름표를 고르고 굳히고 한꺼번에 바꾸는 일이 옛것과 같다(%s)', async (ui) => {
  const objects = [
    picture('가', '정면·내부'), picture('나', '정면·내부'), picture('다'), picture('라', '사진', { part: { label: '사진', src: 'user' } }), picture('마', '미분류'), text('글', '[SR]'),
    picture('바', '입체·내부', { locked: true }),
  ];
  await sameInBoth(open(ui, objects), async (hands) => {
    const minds = await openMinds(hands);
    const pick = (id: string, label: string) => (): void => { hands.call('selectById', id); hands.call('setPartLabel', id, label); };
    minds.alike = () => [{ id: '나', sim: 0.98 }, { id: '라', sim: 0.97 }, { id: '글', sim: 0.9 }, { id: '없음', sim: 0.9 }, { id: '다', sim: 0.9 }];
    return watchAll(hands, [
      pick('가', '정면·도어'), pick('가', '정면·도어'), pick('다', '미분류'), pick('글', '사진'), pick('가', '없는 종류'), pick('마', '탑뷰'),
      () => { hands.call('undo'); }, () => { minds.alike = () => []; }, pick('나', '평면·상판'),
      () => { minds.alike = () => [{ id: '가', sim: 1 }]; hands.call('setPartLabel', '바', '사이드뷰'); hands.state.sheets.push({ ...structuredClone(hands.state.sheets[0]!), id: 's2' }); hands.set('current', 1); }, () => { hands.set('current', 0); },
      ...['가', '나', '다', '라', '마', '글', '없음'].map((id) => () => { hands.call('selectById', id); hands.call('confirmPartLabel', id); }),
      () => hands.call('setPartLabelMany', ['가', '나', '글', '없음'], '사진'), () => hands.call('setPartLabelMany', ['가', '나'], '사진'), () => hands.call('setPartLabelMany', ['글'], '사진'),
      () => hands.call('setPartLabelMany', ['가'], '없는 종류'), () => hands.call('setPartLabelMany', [], '사진'), () => { hands.call('undo'); },
      () => { const list = document.getElementById('dws-mt-part') as HTMLSelectElement; hands.call('selectById', '가'); list.value = '서랍 단면'; list.dispatchEvent(new Event('change')); },
      () => { hands.call('deselect'); document.getElementById('dws-mt-part')!.dispatchEvent(new Event('change')); document.querySelector<HTMLElement>('.dws-pbadge-ok')!.click(); },
      () => { hands.call('selectById', '바'); document.querySelector<HTMLElement>('.dws-pbadge-ok')!.click(); },
      () => [hands.call('partThreshold'), hands.call('initPartSelect'), window.localStorage.getItem('foms.drawingWizard.partLearnTip')],
      () => {
        lay(hands, [picture('가', '정면·내부'), picture('나', '정면·내부')]);
        minds.alike = () => [{ id: '나', sim: 1 }];
        hands.call('setPartLabel', '가', '사진');
        hands.state.sheets.push({ ...structuredClone(hands.state.sheets[0]!), id: 's3' }); hands.set('current', hands.state.sheets.length - 1);
      }, () => objectsOf(hands),
    ], minds.log);
  }, beforeMinds);
});

test('이름표를 읽기만 하는 사람에게는 옛것처럼 바꾸지 않고, 한 번 본 안내는 다시 띄우지 않는다', async () => {
  await sameInBoth(open('v1', [picture('가', '사진')], { can_save: false }), async (hands) => {
    const minds = await openMinds(hands);
    return watchAll(hands, [
      () => { hands.call('setPartLabel', '가', '정면·도어'); hands.call('confirmPartLabel', '가'); return hands.call('setPartLabelMany', ['가'], '정면·도어'); }, () => minds.setup,
    ], minds.log);
  }, beforeMinds);
  await sameInBoth(open('v1', [picture('가', '사진')]), async (hands) => {
    window.localStorage.setItem('foms.drawingWizard.partLearnTip', '1');
    const { setup } = await openMinds(hands);
    return watchAll(hands, [
      () => { hands.call('setPartLabel', '가', '정면·도어'); }, () => ({ ...setup, sheets: setup!.sheets().length }), () => [setup!.imageFor('가.png')?.constructor.name, setup!.imageFor('없음')],
    ]);
  }, beforeMinds);
});

test('숫자키와 Enter 를 종류로 받지 않는 때가 옛것과 같다', async () => {
  const key = (init: KeyboardEventInit & { keyCode?: number }): void => { document.dispatchEvent(new KeyboardEvent('keydown', init)); };
  await sameInBoth(open('v1', [picture('가', '사진'), picture('나', '사진'), text('글', '글')]), async (hands) => {
    await openMinds(hands);
    const blocked = (): unknown => { const evt = new KeyboardEvent('keydown', { key: '1', code: 'Digit1', cancelable: true }); return [hands.call('partTyping'), hands.call('partDigitBlocked', evt), evt.defaultPrevented]; };
    const all = (): void => { hands.set('selectedIds', ['가', '나']); hands.call('markPartSelectAll'); };
    const typed = [{ key: 'a', code: 'KeyA' }, { key: '1', code: 'Digit1' }, { key: '2', code: 'Numpad2' }, { key: 'q', ctrlKey: true }, { key: 'Enter', code: 'Enter' }, { key: 'Process' }, { key: ' ', code: 'Space' }, { key: 'q', metaKey: true }, { key: 'q', altKey: true }, { key: 'Unidentified', keyCode: 229 }];
    return watchAll(hands, [
      blocked, ...typed.flatMap((one) => [() => { vi.advanceTimersByTime(5000); key(one); return blocked(); }, () => { vi.advanceTimersByTime(700); return blocked(); }, () => { vi.advanceTimersByTime(801); return blocked(); }]),
      () => { key({ key: 'a' }); document.dispatchEvent(new Event('pointerdown')); return blocked(); }, () => { all(); return blocked(); }, blocked,
      () => { hands.set('selectedIds', ['나', '가']); return blocked(); }, () => { hands.set('selectedIds', ['가']); return blocked(); }, () => { hands.set('selectedIds', ['가', '글']); return blocked(); },
      () => { all(); return [blocked(), blocked()]; }, () => { document.dispatchEvent(new Event('pointerdown')); return blocked(); },
    ]);
  }, beforeMinds);
});

test('주방 짝 규칙으로 고친 이름표와 되돌아간 알림이 옛것과 같다', async () => {
  const products = [{ index: 0, name: '주방 상부장', spec: '', price: null }, { index: 1, name: '붙박이장', spec: '', price: null }];
  const scenes = LABELS.slice(0, 5).flatMap((label) => [[0.9, 0.1], [0.1, 0.9], [0.5, undefined]].map((hatch) => ({ label, hatch })));
  await sameInBoth(open('v1', [], { products }), async (hands) => {
    const minds = await openMinds(hands), img = loaded(new Image());
    const kitchen = (product: number, label: PartLabel, hatch: (number | undefined)[], more: object = {}) => async (): Promise<unknown> => {
      Object.assign(hands.state.sheets[0]!, { product_index: product });
      const known = hands.get<Record<string, number>>('partHatch');
      Object.keys(known).forEach((name) => { Reflect.deleteProperty(known, name); });
      hatch.forEach((one, at) => { if (one !== undefined) known[`${at ? '나' : '가'}.png`] = one; });
      lay(hands, [picture('가', '정면·도어'), picture('다', '정면·내부', { part: { label: '정면·내부', src: 'user' } }), picture('라', '정면·도어', { part: { label: '정면·도어', src: 'ai', head: 'h1.m' } }), text('글', '글')]);
      upload(hands, ['나'], null, img);
      hands.call('selectById', '가');
      await answer(minds, guess(label, more));
      return [objectsOf(hands).map((one) => (one.type === 'image' ? one.part : null)), known];
    };
    return watchAll(hands, [
      ...scenes.map(({ label, hatch }) => kitchen(0, label, hatch)), kitchen(1, '정면·도어', [0.9, 0.1]), kitchen(0, '정면·도어', [0.5, 0.6], { conf: 0.1 }),
      () => { lay(hands, [picture('가', '정면·내부', { part: { label: '정면·내부', src: 'ai', ai: '정면·도어', conf: 0.9 } })]); upload(hands, ['나'], null, img); }, () => answer(minds, guess('사진')),
      () => [hands.state.sheets[0], null, { name: '이름', product_index: 1 }, { name: '', product_index: 9 }].map((one) => hands.call('sheetProductText', one)),
    ], minds.log);
  }, beforeMinds);
});

test('치수 글자의 높이와 빗금을 그림마다 한 번만 재는 것이 옛것과 같다', async () => {
  await sameInBoth(open('v1', [picture('가'), picture('나', undefined, { flipX: true }), picture('못 받음')]), async (hands) => {
    await openMinds(hands);
    let read = 0;
    hands.page.brush.pixels = (_x, _y, width, height) => { read += 1; return Uint8ClampedArray.from({ length: width * height * 4 }, (_, at) => (Math.floor(at / 4) % 7 < 2 ? 0 : 255)); };
    const ask = (o: object, img?: unknown): unknown => [hands.call('partTextOf', o, img), hands.call('hatchOf', o, img), read];
    const blank = document.createElement('canvas');
    blank.width = 0;
    return watchAll(hands, [
      ...[...objectsOf(hands), ...objectsOf(hands)].map((one) => () => ask(one)), () => ask({ id: '없음', key: '없음' }), () => ask({ id: '없음', key: '줌' }, loaded(new Image())), () => ask({ id: '없음', key: '빈 것' }, blank),
      () => [hands.get('partTextH'), hands.get('partHatch')], () => choose('없는 단추'),
    ]);
  }, beforeMinds);
});
