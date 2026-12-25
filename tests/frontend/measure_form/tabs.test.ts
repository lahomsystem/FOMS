/** 탭을 바꾸거나 칸 하나만 다시 그릴 때 화면이 옛 양식과 같은지 견준다. */

import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { OpenOrder } from '../../../frontend/measure_form/model';
import * as tabs from '../../../frontend/measure_form/tabs';
import { json } from '../support/server';
import { CS_TEAM, FACTORY2 } from './support/old-form-b';
import { FULL_ORDER } from './support/old-form-c';
import { both } from './support/old-form-d';
import type { Side } from './support/old-form-d';

const NAMES = ['renderActiveTab', 'refreshItemBody', 'refreshSpecPanel', 'refreshJasuOnly', 'updateDerivedAmounts', 'switchTab'];
const replies = { 'GET /api/orders/7/attachments': () => json({ success: true, attachments: [] }) };

async function sameAsOld(act: (side: Side) => void, order: Partial<OpenOrder> = {}): Promise<string> {
  const labelled = (side: Side): void => {
    const host = document.querySelector<HTMLElement>('div[data-foms-tablet-measure-detail]');
    Object.assign(host?.dataset ?? {}, { factory2Label: FACTORY2, csTeamShort: CS_TEAM });
    act(side);
  };
  const { before, after } = await both(NAMES, tabs, { order, replies, act: labelled });
  expect(after).toStrictEqual(before);
  return JSON.stringify(after);
}

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => {
  vi.unstubAllGlobals();
  Reflect.deleteProperty(window, 'erpAlimtalkTraceRender');
  vi.useRealTimers();
});

it('탭 셋의 화면과 단추가 옛것과 같다', async () => {
  const marks = { order: 'foms-tmf__ordergrid', calc: 'WD 계산기', estimate: 'foms-tmf__estframe', 없는탭: 'foms-tmf__ordergrid' };
  for (const [activeTab, mark] of Object.entries(marks)) {
    for (const ctx of [{}, { customerName: '김철수 & <이영희>' }]) {
      for (const parties of [FULL_ORDER.parties, {}]) {
        const structured = { ...FULL_ORDER, parties };
        expect(await sameAsOld((side) => { side.run('renderActiveTab'); }, { activeTab, ctx, structured })).toContain(mark);
      }
    }
  }
  await sameAsOld((side) => { side.run('renderActiveTab'); }, { activeTab: 'estimate', orderId: '' });
});

it('도면 단계부터 도면팀 안내를 보인다', async () => {
  const seen: boolean[] = [];
  for (const stage of ['MEASURE', 'DRAWING']) {
    await sameAsOld((side) => {
      side.run('renderActiveTab');
      seen.push((document.querySelector('[data-tmf-drawing-notice]') as HTMLElement).hidden === true);
    }, { structured: { ...FULL_ORDER, workflow: { stage } } });
  }
  expect(seen).toEqual([true, true, false, false]);
});

it('고칠 수 없는 주문은 주문 탭에서만 막고 알린다', async () => {
  for (const ctx of [{}, { editUrl: '/edit/7?a=1&b="2"' }]) {
    expect(await sameAsOld((side) => { side.run('renderActiveTab'); }, { structured: {}, ctx })).toContain('편집할 수 없습니다');
  }
  expect(await sameAsOld((side) => { side.run('renderActiveTab'); }, { structured: {}, activeTab: 'calc' })).toContain('WD 계산기');
});

it('다른 탭을 누를 때만 다시 그리고, 그때마다 알림톡 기록을 다시 그리게 한다', async () => {
  const trace = vi.fn();
  Reflect.set(window, 'erpAlimtalkTraceRender', trace);
  await sameAsOld((side) => { for (const tab of ['order', '없는탭', 'calc', 'calc', 'estimate', 'order']) side.run('switchTab', tab); });
  expect(trace).toHaveBeenCalledTimes(6);
  await sameAsOld((side) => { side.open(null); side.run('switchTab', 'calc'); });
  expect(trace).toHaveBeenCalledTimes(6);
});

it('제품 · 규격 · 자수 · 금액만 다시 그린 화면이 옛것과 같다', async () => {
  for (const name of ['refreshItemBody', 'refreshSpecPanel']) {
    expect(await sameAsOld((side) => {
      side.run('renderActiveTab');
      Object.assign(side.order.structured.items?.[0] ?? {}, { spec_rows: [{ spec_width: '7777' }], spec_width: '7777' });
      side.run(name);
    })).toMatch(/value=\\?"7777/);
  }
  for (const activeItem of [0, 1]) {
    const before = { activeItem };
    const seen = await sameAsOld((side) => {
      side.run('renderActiveTab');
      side.order.structured.items = [...(side.order.structured.items ?? []), { product_name: '새 제품', price: '70,000' }];
      side.order.amounts.deposit = '100,000';
      for (const name of ['refreshItemBody', 'refreshSpecPanel', 'refreshJasuOnly', 'updateDerivedAmounts']) side.run(name);
    }, before);
    expect(seen).toContain('제품 항목 3');
  }
});

it('자수만 다시 그리면 바뀐 자수가 보이고, 규격이 비면 숨는다', async () => {
  const shown: string[] = [];
  await sameAsOld((side) => {
    side.run('renderActiveTab');
    const [item] = side.order.structured.items ?? [];
    for (const width of ['4500', '']) {
      Object.assign(item ?? {}, { spec_rows: [{ spec_width: width }], spec_width: width });
      side.run('refreshJasuOnly');
      const box = document.querySelector<HTMLElement>('.foms-tmf__jasu');
      shown.push(`${box?.hidden} ${box?.querySelector('strong')?.textContent}`);
    }
  });
  expect(shown.slice(2)).toEqual(shown.slice(0, 2));
  expect(new Set(shown).size).toBe(2);
});

it('그릴 자리가 없으면 조용히 넘어간다', async () => {
  await sameAsOld((side) => {
    document.querySelector('[data-foms-tmf]')?.remove();
    for (const name of NAMES.slice(1, 5)) side.run(name);
    document.querySelector('div[data-foms-tablet-measure-detail]')?.remove();
    side.run('renderActiveTab');
  });
});
