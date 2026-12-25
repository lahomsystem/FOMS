/** 시작 파일이 두 번 돌 때: 옛 스크립트를 두 번 돌린 것과 문서 · 창에 거는 듣기의 수가 같은지 견준다. */

import { afterEach, describe, expect, it, vi } from 'vitest';
import oldQuest from '../../../static/js/foms/erp-quest-approve.js?raw';
import oldAdminAsk from '../../../static/js/foms/foms-admin-override.js?raw';
import oldTimeline from '../../../static/js/foms/foms-order-timeline-sheet.js?raw';
import oldItemsView from '../../../static/js/foms/order-items-md.js?raw';
import oldProductRows from '../../../static/js/foms/product-item.js?raw';
import oldResume from '../../../static/js/foms/draft_resume.js?raw';
import oldUrgent from '../../../static/js/foms/urgent-call-order.js?raw';
import oldStats from '../../../static/js/orders/change-reason-stats.js?raw';
import oldEntry from '../../../static/js/orders/erp-dashboard-entry.js?raw';
import oldStage from '../../../static/js/orders/erp-stage-override.js?raw';
import oldCallFilter from '../../../static/js/orders/foms-call-filter.js?raw';
import oldCallLog from '../../../static/js/orders/foms-call-log.js?raw';
import oldHistory from '../../../static/js/orders/order-change-history.js?raw';
import oldReason from '../../../static/js/orders/order-change-reason.js?raw';

const SCREENS: Record<string, { old: string[]; load: () => Promise<unknown> }> = {
  'order-quest': { old: [oldQuest], load: () => import('../../../frontend/order_quest/main') },
  'order-stage': { old: [oldStage], load: () => import('../../../frontend/order_stage/main') },
  'order-stage-admin-ask': { old: [oldAdminAsk], load: () => import('../../../frontend/order_stage/admin-ask-main') },
  'order-changes': { old: [oldHistory], load: () => import('../../../frontend/order_changes/main') },
  'order-changes-reason': { old: [oldReason], load: () => import('../../../frontend/order_changes/reason-main') },
  'order-changes-stats': { old: [oldStats], load: () => import('../../../frontend/order_changes/stats-main') },
  'order-detail-entry': { old: [oldEntry], load: () => import('../../../frontend/order_detail/entry-main') },
  'order-detail-calls': { old: [oldCallLog, oldCallFilter], load: () => import('../../../frontend/order_detail/calls-main') },
  'order-detail-timeline': { old: [oldTimeline], load: () => import('../../../frontend/order_detail/timeline-main') },
  'order-detail-urgent-call': { old: [oldUrgent], load: () => import('../../../frontend/order_detail/urgent-call-main') },
  'order-edit-items-view': { old: [oldItemsView], load: () => import('../../../frontend/order_edit/items-view-main') },
  'order-new-resume': { old: [oldResume], load: () => import('../../../frontend/order_new/resume-main') },
  'order-new-product-rows': { old: [oldProductRows], load: () => import('../../../frontend/order_new/product-rows-main') },
};

type Bound = { target: EventTarget; type: string; listener: EventListenerOrEventListenerObject; options?: boolean | AddEventListenerOptions };
const bound: Bound[] = [];
const before = new Set(Object.getOwnPropertyNames(window));

function watch(): void {
  for (const target of [document, window]) {
    const real = target.addEventListener.bind(target) as EventTarget['addEventListener'];
    vi.spyOn(target as EventTarget, 'addEventListener').mockImplementation((type, listener, options) => {
      if (listener) bound.push({ target, type, listener, options });
      real(type, listener, options);
    });
  }
  vi.stubGlobal('fetch', async () => new Response('{}'));
}

function clean(): void {
  for (const { target, type, listener, options } of bound) target.removeEventListener(type, listener, options);
  bound.length = 0;
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  for (const name of Object.getOwnPropertyNames(window)) if (!before.has(name)) Reflect.deleteProperty(window, name);
}

/** 거는 듣기를 '어디:무엇' 으로 적는다. 한 번 돌 때마다 따로 센다. */
async function runTwice(run: () => Promise<void> | void): Promise<string[][]> {
  watch();
  const runs: string[][] = [];
  for (let turn = 0; turn < 2; turn += 1) {
    const from = bound.length;
    await run();
    runs.push(bound.slice(from).map(({ target, type }) => `${target === document ? 'document' : 'window'}:${type}`).sort());
  }
  clean();
  return runs;
}

afterEach(clean);

describe('시작 파일이 두 번 돌 때 거는 듣기', () => {
  it.each(Object.keys(SCREENS))('%s', async (name) => {
    const { old, load } = SCREENS[name]!;
    const oldRuns = await runTwice(() => { for (const script of old) new Function(script)(); });
    const newRuns = await runTwice(async () => {
      vi.resetModules();
      await load();
    });
    expect(newRuns).toEqual(oldRuns);
  });
});
