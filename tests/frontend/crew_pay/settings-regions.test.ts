/** 기사님별 지역 운임표가 옛것과 같은지 견준다. 기사님 상자가 아직 없어 줄을 바로 만들어 본다. */

import { describe, expect, it } from 'vitest';
import { collectRegions, regionRow } from '../../../frontend/crew_pay/tab/settings/regions';
import type { WorkerSetting } from '../../../frontend/crew_pay/tab/types';
import { need } from '../support/screen';
import { outcome } from './settings-support';
import { loadOld } from './support';

type Region = { region: string; amount: number };
type Fill = (row: HTMLElement) => void;

const workerOf = (regions: unknown): WorkerSetting => ({ name: '가나다', aliases: [], tax_type: null, user_id: null, freight_regions: regions } as WorkerSetting);

/** 옛 줄과 새 줄에 같은 일을 시킨 뒤의 모습과 모은 값. */
function expectSame(regions: unknown, fill: Fill = () => undefined): unknown {
  const old = loadOld();
  const run = (make: (worker: WorkerSetting) => unknown, collect: (row: HTMLTableRowElement) => unknown): unknown => {
    const body = document.createElement('tbody');
    const row = document.createElement('tr');
    row.setAttribute('data-ip-worker', '가나다');
    body.append(row, make(workerOf(regions)) as Node);
    document.body.append(body);
    fill(body);
    const values = Array.from(body.querySelectorAll('input'), (field) => field.value);
    const result = { html: body.innerHTML.replace(/ class=""/g, ''), values, collected: outcome(() => collect(row)) };
    body.remove();
    return result;
  };
  const before = run((worker) => old.run('regionRow', worker), (row) => old.run('collectRegions', row));
  const now = run(regionRow, collectRegions) as { collected: unknown };
  expect(now).toEqual(before);
  return now.collected;
}

function put(row: HTMLElement, name: string, amount: string): void {
  need(row, '[data-ip-region-add]').click();
  const lines = row.querySelectorAll('[data-ip-region-line]');
  const line = lines[lines.length - 1] as Element;
  need<HTMLInputElement>(line, '[data-ip-region]').value = name;
  need<HTMLInputElement>(line, '[data-ip-region-amount]').value = amount;
}

describe('지역 운임표', () => {
  const saved: Region[] = [{ region: '대구', amount: 150000 }, { region: '제주', amount: 0 }];
  it('저장한 줄을 보이고 그대로 모은다', () => {
    expect(expectSame(saved)).toEqual({ value: saved });
    expect(expectSame([])).toEqual({ value: [] });
    expect(expectSame(undefined)).toEqual({ value: [] });
  });
  it('줄을 더하고 뺀다', () => {
    expectSame(saved, (row) => { need(row, '[data-ip-region-del]').click(); });
    expect(expectSame(saved, (row) => put(row, '부산', '200,000'))).toEqual({ value: [...saved, { region: '부산', amount: 200000 }] });
  });
  it('빈 줄은 버리고 반만 채운 줄은 까닭을 보인다', () => {
    expect(expectSame([], (row) => put(row, '', ''))).toEqual({ value: [] });
    expect(expectSame([], (row) => put(row, '부산', '0'))).toEqual({ value: [{ region: '부산', amount: 0 }] });
    for (const [name, amount] of [['부산', ''], ['', '1000'], ['', '0'], ['부산', '많이'], ['부산', '-1']] as const) expectSame([], (row) => put(row, name, amount));
  });
  it('지역 운임표가 없는 줄은 빈 목록이다', () => {
    const old = loadOld();
    const row = document.createElement('tr');
    expect(collectRegions(row)).toEqual(old.run('collectRegions', row));
  });
});
