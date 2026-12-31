/** 지사 실측비 · 운영비용을 다루는 주소와, 거리마다의 금액을 묻는 일. 금액은 서버만 셈한다. */

import { request } from '../server';
import type { MeasureRule } from './types';

const BASE = '/api/installer-pay/branch';

export function branchUrl(path: string): string {
  return BASE + path;
}

export interface FeeRow {
  km: number;
  amount: number;
}

/** 거리마다 실측비가 얼마인지 서버에 묻는다. */
export async function feesFor(rule: MeasureRule, kms: readonly number[]): Promise<FeeRow[]> {
  const query = new URLSearchParams({ kms: kms.join(',') });
  for (const key of ['free_km', 'base', 'step_km', 'step_pay'] as const) query.set(key, String(rule[key]));
  return (await request<{ rows: FeeRow[] }>('GET', branchUrl(`/fee-preview?${query}`))).data?.rows ?? [];
}
