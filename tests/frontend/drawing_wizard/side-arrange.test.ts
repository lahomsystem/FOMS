/** 자동 배치와 시트 나누기, 나누기 되돌리기가 옛것과 같은지 본다. */
import { expect, test } from 'vitest';
import type { Sheet, SheetObject } from '../../../frontend/drawing_wizard/core/types';
import { drawing, sameInBoth, type Hands } from './both-wizards';
import { dice, LABELS, type Dice } from './part-kit';
import { beforeMinds, choose, giveSlots, lay, openMinds, picture, text, watchAll } from './side-kit';

const open = (ui: 'v1' | 'v2', objects: object[], form: object = {}, more: object = {}): Parameters<typeof sameInBoth>[0] => ({ ui, loaded: { ...drawing(objects, form).loaded, ...more } });
const many = (count: number, more: object = {}): object[] => Array.from({ length: count }, (_, at) => picture(`p${at}`, LABELS[at % 8], more));

/** 치수 글자의 높이를 정해 둔다. 0 이면 모르는 그림이다. */
function heights(hands: Hands, height: number): void {
  const known = hands.get<Record<string, number>>('partTextH');
  hands.state.sheets.forEach((sheet) => { sheet.objects.forEach((one) => { if (one.type === 'image') known[one.key] = height; }); });
}

/** 그림 · 글 · 도형이 섞인 시트. 잠근 것 · 돌린 것 · 테두리 밖에 있는 것이 드문드문 있다. */
function anyScene(roll: Dice): object[] {
  const images = Array.from({ length: roll.upTo(7) }, (_, at) => picture(`p${at}`, roll.next() < 0.8 ? roll.pick(LABELS) : undefined, {
    x: roll.upTo(1300) - 50, y: roll.upTo(900) - 20, w: 60 + roll.upTo(500), h: 40 + roll.upTo(400), natural_w: roll.pick([0, 400, 1600]), natural_h: roll.pick([300, 900]),
    ...(roll.next() < 0.15 && { locked: true }), ...(roll.next() < 0.15 && { rotation: roll.pick([15, 90, 360]) }),
  }));
  const words = Array.from({ length: roll.upTo(4) }, (_, at) => text(`t${at}`, roll.pick(['[SR] 18', '[EP]\n20', '메모', '']), { x: roll.upTo(1400), y: roll.upTo(800), size: roll.pick([12, 20, 40]) }));
  const shapes = roll.next() < 0.3 ? [{ id: 'r', type: 'rect', x: roll.upTo(900), y: roll.upTo(700), w: 120, h: 90, rotation: 0, stroke: '#d00', strokeWidth: 3 }] : [];
  return [...words.slice(0, 1), ...images, ...shapes, ...words.slice(1)];
}

test('그림을 놓을 자리와 비켜 갈 것의 셈이 시트가 무엇이든 옛것과 같다', async () => {
  await sameInBoth(open('v1', []), async (hands) => {
    await openMinds(hands);
    const roll = dice(51);
    return watchAll(hands, Array.from({ length: 40 }, (_, turn) => () => {
      const sheet = hands.state.sheets[0]!;
      sheet.form.order_list_on = roll.pick(['1', '']);
      sheet.form.layout.top = roll.pick([899, 700, NaN]);
      const header = document.querySelector<HTMLElement>('#dws-form .dws-header');
      if (header) { Object.defineProperty(header, 'offsetHeight', { configurable: true, value: turn % 3 * 50 }); Object.defineProperty(header, 'offsetTop', { configurable: true, value: 40 }); }
      lay(hands, anyScene(roll));
      heights(hands, roll.pick([0, 12, 40]));
      const parts = sheet.objects.filter((one) => one.type === 'image');
      return [
        hands.call('partArrangePlan', sheet), hands.call('partFreshPlan', sheet), hands.call('partBasePlan', sheet), sheet.objects.map((one) => hands.call('partObjRect', one)), hands.call('partObjRect', { id: '없음' }),
        parts.map((one) => hands.call('partItem', one, { p1: 3 })), [sheet, null, {}, { form: {} }].map((one) => [hands.call('partTableTop', one), hands.call('partFormBoxes', one)]), hands.call('partArrangePlan', { form: sheet.form }),
      ];
    }));
  }, beforeMinds);
});

test('자동 배치가 놓은 자리와 알림이 시트가 무엇이든 옛것과 같다', async () => {
  const answers = ['그래도', '나중에', '시트 ', '나중에'];
  await sameInBoth(open('v1', []), async (hands) => {
    await openMinds(hands);
    const roll = dice(77);
    return watchAll(hands, Array.from({ length: 40 }, (_, turn) => [
      () => {
        hands.state.sheets.length = 1; hands.set('current', 0); hands.call('bindSheetHistory');
        hands.state.sheets[0]!.form.v2_layout = 'x';
        lay(hands, anyScene(roll)); heights(hands, roll.pick([0, 9, 30]));
        hands.call('autoArrangeImages', turn % 2 === 0);
      },
      () => choose(answers[turn % answers.length]!),
    ]).flat());
  }, beforeMinds);
});

const batchOf = (hands: Hands, more: object): object => ({ ...hands.call<object>('newPartBatch', 3), ids: ['p0', 'p1', 'p2'], ...more });

test('같이 올린 묶음을 놓을 때의 알림 · 기다림 · 묻는 창이 옛것과 같다', async () => {
  const seen = await sameInBoth(open('v1', many(3)), async (hands) => {
    await openMinds(hands);
    const go = (count: number, height: number, batch: object | null, ...late: unknown[]) => (): unknown => {
      hands.state.sheets.length = 1; hands.set('current', 0);
      lay(hands, many(count)); heights(hands, height);
      const given = batch && batchOf(hands, batch);
      hands.call('autoArrangeImages', true, given, ...late);
      return given;
    };
    return watchAll(hands, [
      go(3, 0, null), go(3, 0, {}), go(3, 0, { late: 1 }), go(3, 0, { late: 3 }), go(3, 0, { late: 1 }, '늦은 글'), go(3, 0, {}, ''), go(0, 0, {}), go(9, 9, { late: 2 }), go(9, 9, {}), () => choose('그래도'), go(9, 9, {}), () => choose('나중에'), go(9, 9, {}),
      () => choose('시트 '), go(9, 9, {}), () => { hands.state.sheets.push({ ...structuredClone(hands.state.sheets[0]!), id: 's9' }); hands.set('current', 1); return choose('그래도'); },
      () => { hands.set('current', 0); lay(hands, many(3)); hands.call('autoArrangeImages', false); }, () => { hands.call('undo'); }, () => { hands.call('redo'); },
      () => { lay(hands, [picture('막음', '사진', { x: 0, y: 0, w: 1478, h: 1040, locked: true }), ...many(2)]); hands.call('autoArrangeImages', false); }, () => { hands.state.sheets.length = 0; hands.call('autoArrangeImages', false); },
    ]);
  }, beforeMinds);
  expect(seen[7]).toContain('아직 알아보는 중이에요');
  expect(seen[8]).toContain('글자가 작아져요');
  await sameInBoth(open('v1', many(3), {}, { can_save: false }), async (hands) => { await openMinds(hands); return watchAll(hands, [() => { hands.call('autoArrangeImages', false); }]); }, beforeMinds);
});

test('크기가 같아 짝 자리에 놓은 그림은 사람이 고른 것만 빼고 옛것처럼 알린다', async () => {
  const pair = (src: string): object[] => [picture('가', '정면·내부'), picture('나', '서랍 단면', { part: { label: '서랍 단면', src } }), picture('다', '사진', { natural_w: 500 })];
  const seen = await sameInBoth(open('v1', []), async (hands) => {
    await openMinds(hands);
    return watchAll(hands, ['ai', 'user'].map((src) => () => { lay(hands, pair(src)); hands.call('autoArrangeImages', false); }));
  }, beforeMinds);
  expect(seen[0]).toContain('자리에 놓은 그림 1장');
});

test('v2 에서는 옛것처럼 스스로 놓지 않고 알리기만 한다', async () => {
  await sameInBoth(open('v2', many(3)), async (hands) => { await openMinds(hands); return watchAll(hands, [() => { hands.call('autoArrangeImages', false); }, () => { hands.call('autoArrangeImages', true, null); }, () => { hands.call('autoArrangeImages'); }]); }, beforeMinds);
});

test.each(['v1', 'v2'] as const)('놓은 자리에 그대로 있는 그림인지 옛것과 같이 가린다(%s)', async (ui) => {
  await sameInBoth(open(ui, []), async (hands) => {
    await openMinds(hands);
    if (ui === 'v2') giveSlots();
    return watchAll(hands, [() => [0, 1, 1.01, 2, 2.01, 3, 4, 4.01, 6, 8, 12, -1, -4].flatMap((off) => ['x', 'y', 'w', 'h'].map((side) => {
      const at: Record<string, number> = { x: 10, y: 20, w: 30, h: 40 };
      at[side]! += off;
      return hands.call('laidAtSlot', { ...at, part: { arr: [10, 20, 30, 40] } });
    })).concat([{}, { part: {} }, { part: { arr: [1, 2] } }].map((one) => hands.call('laidAtSlot', one)))]);
  }, beforeMinds);
});

/** 많은 그림을 놓고 나눈다. */
function split(hands: Hands, objects: object[] = many(12), batch: object | null = null): void {
  lay(hands, objects); heights(hands, 9);
  hands.call('splitPartSheets', hands.state.sheets[hands.get<number>('current')], batch);
}
const go = (hands: Hands, at: number): void => { hands.call('switchSheet', at); };

test('시트를 나누고 되돌리는 일이 옛것과 같다', async () => {
  const seen = await sameInBoth(open('v1', [], { customer_name: '홍길동', page_no: '3', order_list_on: '1', order_list: '발주', checks: { d_site: true } }, { defaults: { page_no: '1', checks: { d_order: true } } }), async (hands) => {
    await openMinds(hands);
    const reset = (): void => { hands.state.sheets.length = 1; hands.set('current', 0); hands.call('bindSheetHistory'); };
    const sheet = (at: number): Sheet => hands.state.sheets[at]!;
    const batch = batchOf(hands, {});
    return watchAll(hands, [
      () => { split(hands, [text('글', '[SR]'), ...many(12), picture('밖', '사진', { x: 1300, y: 10, w: 300, locked: true })], batch); return [batch, hands.get<unknown[]>('partSplitLinks')]; },
      () => { go(hands, 1); hands.call('undo'); hands.call('redo'); }, () => { go(hands, 0); hands.call('undo'); }, () => { hands.call('redo'); }, () => { hands.call('undo'); },
      () => { reset(); split(hands); }, () => { sheet(1).form.color = '손댐'; hands.call('undo'); return sheet(1).objects.length; },
      () => { reset(); split(hands); }, () => { sheet(1).objects.push(text('새 글', '손댐') as SheetObject); sheet(0).objects[0]!.x = 1; hands.call('recordUndo'); hands.call('undo'); }, () => { hands.call('undo'); }, () => { go(hands, 1); hands.call('undo'); },
      () => { reset(); split(hands); }, () => { hands.state.sheets.splice(0, 0, { ...structuredClone(sheet(0)), id: '앞', objects: [] }); hands.set('current', 1); hands.call('undo'); },
      () => { reset(); split(hands); }, () => { hands.state.sheets.push(hands.state.sheets.shift()!); hands.set('current', hands.state.sheets.length - 1); hands.call('undo'); return hands.get('current'); },
      () => { reset(); split(hands, many(2)); }, () => { while (hands.state.sheets.length < 10) hands.state.sheets.push({ ...structuredClone(sheet(0)), id: `더${hands.state.sheets.length}` }); split(hands); },
      () => { reset(); hands.call('partSplitUndone'); hands.call('partSplitHint', false); hands.call('partSplitHint', true); },
      () => hands.state.sheets.map((one) => [hands.call('partSheetSig', one), hands.call('partSheetSig', { ...one, objects: undefined, form: undefined, attachment_id: 3 })]),
      () => [0, 1, 5, -1].map((room) => hands.call('partSplitPlan', sheet(0), hands.call('partArrangePlan', sheet(0)), room)),
    ]);
  }, beforeMinds);
  expect(seen[0]).toContain('시트에서 Ctrl+Z');
  expect(seen[1]).toContain('나누기로 생긴 시트예요');
  expect(seen[3]).toContain('되살리지 않아요');
  expect(seen[6]).toContain('손댄 새 시트');
});
