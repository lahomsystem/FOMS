/** 정산 화면의 주소. 새로 고치거나 다른 화면에 다녀와도 보던 탭이 다시 뜨게 한다. */

import { describe, expect, it } from 'vitest';
import { need, press, settled } from '../support/screen';
import { openSummary } from './summary-screen';

const address = (): string => window.location.pathname + window.location.search + window.location.hash;
const at = (url: string) => ({ prepare: () => { window.history.replaceState(null, '', url); } });

describe('열린 탭과 주소', () => {
  it('주소에 적힌 탭을 열고, 탭을 옮기면 다른 값은 둔 채 탭만 고쳐 적는다', async () => {
    const { shell } = await openSummary(at('/settlement?tab=analytics&from=menu#top'));
    expect(need(shell, '[data-settlement-pane="analytics"]').hidden).toBe(false);
    await press(shell, '[data-settlement-tab="products"]');
    expect(address()).toBe('/settlement?tab=products&from=menu#top');
    await press(shell, '[data-settlement-tab="summary"]');
    expect(address()).toBe('/settlement?from=menu#top');
  });

  it('주소의 탭이 이 계정에 없으면 요약 탭을 연다', async () => {
    const { shell } = await openSummary(at('/settlement?tab=nothing'));
    expect(shell.dataset.settlementActiveTab).toBe('summary');
  });

  it('다른 화면으로 옮겨 간 뒤에는 그 화면의 주소를 고치지 않는다', async () => {
    const { shell } = await openSummary(at('/settlement'));
    window.history.replaceState(null, '', '/orders');
    await press(shell, '[data-settlement-tab="analytics"]');
    await settled();
    expect(address()).toBe('/orders');
  });
});
