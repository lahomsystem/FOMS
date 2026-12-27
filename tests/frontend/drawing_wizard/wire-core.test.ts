/** 주문 값으로 채우는 창과, 다른 조각이 마법사를 쓰는 창구가 옛것과 같은지 본다. */
import { expect, test } from 'vitest';
import { json, page as webPage, type Reply } from '../support/server';
import type { Hands } from './both-wizards';
import { exact } from './mixed-values';
import { answered, API, type Options } from './old-wizard';
import { photo, reset, sameWork, SHEETS, watcher } from './wire-kit';

const by = (id: string): HTMLElement => document.getElementById(id)!;
/** 고르는 단추 하나를 고른다. happy-dom 은 속성이 바뀌어야 `:checked` 를 다시 찾으므로 잠깐 붙였다 뗀다. */
function pick(id: string): void {
  const one = by(id) as HTMLInputElement;
  one.checked = true;
  document.querySelectorAll(`input[name="${one.name}"]`).forEach((each) => { each.toggleAttribute('data-again'); each.toggleAttribute('data-again'); });
  one.dispatchEvent(new Event('change', { bubbles: true }));
}

async function run(hands: Hands, steps: (() => unknown)[]): Promise<unknown[]> {
  const look = watcher(hands), seen: unknown[] = [];
  for (const step of steps) { const answer = await step(); await answered(); seen.push([answer, look()]); }
  return seen;
}

const DEFAULTS = { customer_name: '김시험', color: '검정', phone: '010-0000-0000', misc: '', handle: null, page_no: 3, checks: { d_site: true }, layout: { cols: [1] }, cell_font: 20 };
const filled = (): Options => {
  const sheets = SHEETS();
  Object.assign(sheets[0]!, { product_index: 1 });
  Object.assign(sheets[0]!.form!, { phone: '-', misc: '-', address: '지우지 말 것' });
  sheets.push({ ...structuredClone(sheets[1]!), id: 's3', name: '둘째 제품', product_index: 2 } as never);
  return { ui: 'v1', loaded: { state: { v: 1, sheets }, defaults: DEFAULTS as never, products: [{ product_name: '장' }, { product_name: '옷장' }, { product_name: '신발장' }] as never } };
};

test.each([true, false])('자동 채움이 빈칸만 · 모두 · 이 시트 · 모든 시트에서 옛것과 같은 칸을 채우고 되돌아간다(고칠 수 있음: %s)', async (can) => {
  const options = filled();
  options.loaded!.can_save = can;
  const seen = await sameWork(options, (hands) => {
    const asked: Record<string, number> = {};
    const answer: Reply = (sent) => {
      const at = sent.query.item;
      if (!at) return json({ success: true, data: {} });
      asked[at] = (asked[at] ?? 0) + 1;
      if (at === '2' && asked[at] === 1) return webPage(502);
      return json({ success: true, data: { defaults: { ...DEFAULTS, color: `제품 ${at} 색` } } });
    };
    hands.page.server.on(`GET ${API}`, answer);
    const open = (): void => { by('dws-btn-autofill').click(); }, apply = (): void => { by('dws-autofill-apply').click(); };
    return run(hands, [
      open, () => { by('dws-autofill-cancel').click(); }, apply, open, () => { pick('dws-autofill-mode-all'); }, () => { pick('dws-autofill-scope-all'); }, () => { pick('dws-autofill-mode-empty'); },
      apply, () => asked, () => hands.call('undo'), open, () => { pick('dws-autofill-mode-all'); pick('dws-autofill-scope-all'); }, apply, () => asked,
      () => hands.get('sheetHistories'), () => hands.call('switchSheet', 1), () => hands.call('undo'), () => hands.call('redo'), open, apply,
      open, () => { pick('dws-autofill-mode-all'); by('dws-autofill-cancel').click(); }, apply,   // 세는 중에 닫은 것
      // 다른 시트에 다시 할 것이 남아 있던 채로 모든 시트를 채우면, 그 시트의 다시 하기는 비워진다
      () => { hands.call('switchSheet', 1); hands.call('recordUndo'); hands.state.sheets[1]!.form.color = '손으로 적은 색'; hands.call('undo'); hands.call('switchSheet', 0); return hands.get('sheetHistories'); },
      () => { hands.state.sheets[1]!.form.color = '다른 색'; open(); }, () => { pick('dws-autofill-mode-all'); pick('dws-autofill-scope-all'); }, apply, () => hands.get('sheetHistories'),
      () => { hands.state.sheets.length = 0; open(); },
    ]);
  });
  if (can) expect(seen[7]).toContain('자동 채움 완료');
});

test('보지 않는 시트의 이력은 50개까지만 쌓인다', async () => {
  const seen = await sameWork(filled(), (hands) => {
    hands.page.server.on(`GET ${API}`, () => json({ success: true, data: { defaults: DEFAULTS } }));
    return run(hands, [() => { by('dws-btn-autofill').click(); pick('dws-autofill-mode-all'); pick('dws-autofill-scope-all'); }, ...Array.from({ length: 52 }, (_, at) => async () => {
      hands.state.sheets.forEach((sheet) => { Object.assign(sheet.form, { color: `색 ${at}` }); });
      by('dws-btn-autofill').click(); pick('dws-autofill-mode-all'); pick('dws-autofill-scope-all');
      await answered();
      by('dws-autofill-apply').click();
      return Object.values(hands.get<Record<string, { undo: unknown[] }>>('sheetHistories')).map((one) => one.undo.length);
    })]);
  });
  expect(seen[52]).toMatch(/^\[\[50,50,50\]/);
});

type Core = Record<string, (...given: unknown[]) => unknown>;
const core = (): Core => Reflect.get(window, 'FomsWizardCore') as Core;
const loaded = { state: { v: 1 as const, sheets: SHEETS() }, measure_photos: [photo('p1'), { ...photo('p2'), item_index: 3 } as never], defaults: DEFAULTS as never };

test.each([['v1', true], ['v2', true], ['v1', false]] as const)('창구의 이름과 답이 옛것과 같다(%s, 고칠 수 있음: %s)', async (ui, can) => {
  await sameWork({ ui, loaded: { ...loaded, can_save: can } }, (hands) => {
    const c = core(), images = (): unknown[] => hands.state.sheets[0]!.objects.filter((one) => one.type === 'image');
    const told: string[] = [];
    ['change', 'render', 'sheet', 'removed', 'added'].forEach((name) => { c.on!(name, (data: unknown) => { told.push(exact([name, data])); }); });
    const reads = ['canSave', 'hydrated', 'isDirty', 'products', 'photos', 'customer', 'productText', 'state', 'sheet', 'index', 'selectedId', 'textSize', 'zoom', 'editing', 'dragging', 'threshold'];
    const readAll = (): unknown[] => reads.map((name) => [name, c[name]!()]);
    return run(hands, [
      () => [Object.keys(c).sort(), c.ui, c.stageW, c.stageH, c.orderId, c.partLabels], readAll,
      () => (c.photos!() as unknown[]).map((one) => c.photoVisible!(one)), () => [c.viewUrl!('a/b 1.png'), c.normalize!({ type: 'rect', x: 1 }), typeof c.rid!()],
      ...[['o-1'], ['o-2', '없음'], ['o-2', 'o-3'], [], null].map((ids) => () => { c.select!(ids); return [c.selectedId!(), hands.get('selectedIds')]; }),
      () => ['o-1', 'o-2', '없음'].map((id) => [c.find!(id), !!c.image!(id)]), () => [c.image!('o-2') === null, c.stage!() === hands.get('konvaStage'), c.layer!() === hands.get('konvaLayer'), c.tabbar!() === by('dws-tabbar')],
      () => [c.baseline!(images()), c.baseline!([]), c.baseline!(null), c.items!(images())],
      () => [c.hatch!(images()[0]), c.hatch!(null), c.hatch!({})],
      ...[null, [], ['SR', 'EP'], ['없음'], ['DOOR', '없음']].flatMap((kinds) => [() => c.addPresets!(kinds), () => hands.call('undo')]),
      ...[null, [], [[]], [['o-2']], [['o-2'], [], ['o-4', '없음']], Array.from({ length: 9 }, () => ['o-2'])].flatMap((groups) => [
        () => { reset(hands, ['o-2']); return (c.split!(groups, (sheet: { objects: unknown[] }) => { told.push(exact(sheet)); }) as unknown[]).length; }, () => told.splice(0), () => hands.call('undo'), () => hands.call('redo'),
      ]),
      () => (c.split!([['o-2']]) as unknown[]).length, () => c.redraw!(), () => c.renderForm!(), () => c.setPartLabel!('o-4', '측면'), () => c.setZoom!(1.2), () => c.fitZoom!(), () => c.setTool!('pen'), readAll,
      () => c.addSheet!(), () => c.duplicateSheet!(0), () => c.switchSheet!(0), () => c.toast!('알림'), () => c.recordUndo!(), () => c.markDirty!(), () => c.undo!(), () => told.splice(0),
      () => c.save!(), () => c.saveAll!(), () => c.queueSheets!([]), () => c.refreshPending!(),
      () => { hands.state.sheets.length = 0; return [c.sheet!() ?? null, c.baseline!(images0), c.addPresets!(null), c.split!([['o-2']])]; },
    ]);
  });
});
const images0 = [{ id: 'o-2', type: 'image', key: 'k1', w: 10, h: 10, natural_w: 10, natural_h: 10 }];
