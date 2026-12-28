/** 새 묶음이 거는 듣기의 수와 자리가 옛 스크립트 61개가 걸던 것과 같은지, 화면 갈래와 설정마다 센다. */
import { expect, test } from 'vitest';
import type { WizardConfig } from '../../../frontend/drawing_wizard/core/types';
import { listenersOf } from './listeners';
import { runNew } from './new-wizard';
import { openWizard, runOld, type Options } from './old-wizard';
import { photo, SHEETS } from './wire-kit';

const SEND = { user_id: 7, can_transfer: true, hotfix_stage: false, is_partner: false, can_set_factory: false };
const FIX = { ...SEND, hotfix_stage: true, can_set_factory: true };
const FACTORY: WizardConfig['factory'] = { can_set: true, by_sheet: { s1: 2 } } as WizardConfig['factory'];
const AS: WizardConfig['as_drawing'] = {
  round: { round_id: 'r1', no: 1, status: 'open', opened_at: '2026-03-01', memo: '' },
  as_received_date: '2026-03-01', original_construction_date: '2026-01-05', locked_sheet_ids: ['s1'],
};

/** 다른 구역의 묶음. 화면은 이것들을 마법사와 따로 싣는다. */
async function runOthers(config: Partial<WizardConfig>): Promise<void> {
  const fix = '../../../frontend/drawing_base/fix';
  if (config.as_drawing) await import(`${fix}/as-room-push-main.ts`);
  if (config.factory?.can_set) await import(`${fix}/sheet-factory-main.ts`);
  if (config.save_send?.hotfix_stage) await import(`${fix}/send-main.ts`);
  if (config.save_send?.hotfix_stage && config.save_send.can_set_factory) await import(`${fix}/hotfix-factory-pick-main.ts`);
}

const loaded = { state: { v: 1 as const, sheets: SHEETS() }, measure_photos: [photo('p1'), photo('p2')] };
const CASES: [name: string, options: Options, atLeast: number][] = [
  ['예전 화면', { ui: 'v1', loaded, config: { save_send: SEND } }, 190],
  ['새 화면', { ui: 'v2', loaded, config: { save_send: SEND } }, 190],
  ['볼 수만 있는 예전 화면', { ui: 'v1', loaded: { ...loaded, can_save: false }, config: { save_send: SEND } }, 150],
  ['볼 수만 있는 새 화면', { ui: 'v2', loaded: { ...loaded, can_save: false }, config: { save_send: SEND } }, 150],
  ['빈 도면', { ui: 'v1', config: { save_send: SEND } }, 150],
  ['AS 도면', { ui: 'v1', loaded, config: { save_send: SEND, as_drawing: AS } }, 190],
  ['공장 줄이 있는 화면', { ui: 'v2', loaded, config: { save_send: SEND, factory: FACTORY } }, 190],
  ['바로 반영하는 단계', { ui: 'v1', loaded, config: { save_send: FIX, factory: FACTORY } }, 190],
];

/** 자리마다 건 것을 건 차례대로 모은다. 같은 자리의 차례가 바뀌면 먼저 받는 쪽이 달라진다. */
function byPlace(list: string[]): Record<string, string[]> {
  const places: Record<string, string[]> = {};
  list.forEach((one) => { const [place, what] = one.split(' · ') as [string, string]; (places[place] ??= []).push(what); });
  return places;
}

test.each(CASES)('%s 의 듣기가 옛것과 같다', async (_name, options, atLeast) => {
  const page = await openWizard(options);
  const old = await listenersOf(() => runOld(page, { rest: true }));
  await openWizard(options);
  const now = await listenersOf(async () => { await runOthers(options.config ?? {}); await runNew(); });
  const [nowAt, oldAt] = [byPlace(now), byPlace(old)];
  // 손보는 묶음은 이제 마법사보다 먼저 실린다. 옛것은 마법사 스크립트들 사이에서 실렸으므로 document 만 차례를 빼고 본다.
  if (options.config?.save_send?.hotfix_stage) [nowAt, oldAt].forEach((at) => { at.document!.sort(); });
  expect(nowAt).toEqual(oldAt);
  expect(now).toHaveLength(old.length);
  expect(old.length).toBeGreaterThan(atLeast);
});
