/** 네이버 정산 파일 내려받기. 화면에 걸린 조건이 파일에도 맞게 걸려야 한다. */

import { describe, expect, it } from 'vitest';
import { need, setShell, textsOf } from '../support/screen';
import { choose, keyDown, ledgerFor, openChannel, tap, typeIn, wait } from './channel-screen';

const BUTTON = '[data-settlement-ch-export-btn]';
const MENU = '.s-ch-export-menu';
const LINKS = '[data-settlement-ch-export-kind]';
const KINDS = ['settle_case', 'commission', 'vat_daily', 'vat_case', 'settle_daily', 'settle_case_sheet'];

/** 파일마다 받을 주소에 적힌 조건. */
function fileQueries(shell: HTMLElement): Record<string, Record<string, string>> {
  return Object.fromEntries(Array.from(shell.querySelectorAll<HTMLAnchorElement>(LINKS), (link) => {
    const url = new URL(link.getAttribute('href') ?? '', 'https://foms.test');
    expect(url.pathname).toBe('/api/settlement/channel/export.csv');
    return [link.getAttribute('data-settlement-ch-export-kind') ?? '', Object.fromEntries(url.searchParams)];
  }));
}

const isOpen = (shell: HTMLElement): boolean => need(shell, BUTTON).getAttribute('aria-expanded') === 'true'
  && !need(shell, MENU).closest('[hidden]');

const DATA = (sent: Parameters<typeof ledgerFor>[0]) => ({ ledger: ledgerFor(sent, { rows: [
  { product_order_type: 'DELIVERY', product_order_type_label: '배송비', commission_type: 'DELIVERY', detail_type: 'DELIVERY' },
] }) });

describe('받을 파일', () => {
  it('여섯 가지를 지금 기간과 날짜 기준으로 받는다', async () => {
    const { shell } = await openChannel({ range: '2026-12-01..2026-12-31' });
    await choose(shell, '[data-settlement-ch-basis]', 'pay');
    await tap(shell, BUTTON);
    const common = { channel: 'NAVER', from: '2026-12-01', to: '2026-12-31', basis: 'pay' };
    expect(fileQueries(shell)).toEqual(Object.fromEntries(KINDS.map((kind) => [kind, { kind, ...common }])));
  });

  it.each([
    ['case', ['settle_case', 'settle_case_sheet'], 2],
    ['commission', ['commission'], 3],
    ['vat', ['vat_case'], 3],
    ['exceptions', ['settle_case', 'settle_case_sheet'], 2],
  ])('%s: 유형과 검색어는 그것을 건 장부의 파일에만 싣는다', async (ledger, filtered, warned) => {
    const { shell } = await openChannel({ data: DATA });
    if (ledger !== 'exceptions') await tap(shell, `[data-settlement-ch-ledger="${ledger}"]`);
    await choose(shell, '[data-settlement-ch-type]', 'DELIVERY');
    keyDown(typeIn(shell, '시험손님가'), 'Enter');
    await wait();
    if (ledger === 'exceptions') await tap(shell, `[data-settlement-ch-ledger="${ledger}"]`);
    await tap(shell, BUTTON);
    const queries = fileQueries(shell);
    expect(KINDS.filter((kind) => queries[kind]?.q === '시험손님가')).toEqual(filtered);
    expect(KINDS.filter((kind) => queries[kind]?.type === 'DELIVERY')).toEqual(filtered);
    expect(textsOf(shell, `${MENU} .s-ch-export-sub--warn`))
      .toEqual(Array(warned).fill('지금 검색어는 이 표에 안 실립니다(원장이 다릅니다)'));
  });

  it('기간을 바꾼 뒤 다시 열면 새 기간의 파일을 받는다', async () => {
    const { shell } = await openChannel({ range: '2026-12-01..2026-12-31' });
    await tap(shell, BUTTON);
    await tap(shell, BUTTON);
    setShell(shell, { range: '2026-10-01..2026-10-31' });
    await wait();
    await tap(shell, BUTTON);
    expect(fileQueries(shell).settle_case).toMatchObject({ from: '2026-10-01', to: '2026-10-31' });
  });
});

describe('메뉴 닫기', () => {
  it.each([
    ['단추를 다시 누르면', (shell: HTMLElement) => need(shell, BUTTON).click()],
    ['바깥을 누르면', (shell: HTMLElement) => need(shell, '#foms-settle-ch-kpi').click()],
    ['파일을 고르면', (shell: HTMLElement) => {
      const link = need(shell, LINKS);
      link.addEventListener('click', (event) => event.preventDefault());
      link.click();
    }],
    ['초점이 나가면', (shell: HTMLElement) => need(shell, LINKS)
      .dispatchEvent(new FocusEvent('focusout', { bubbles: true, relatedTarget: need(shell, '[data-settlement-ch-sync-btn]') }))],
  ])('%s 닫힌다', async (_, close) => {
    const { shell } = await openChannel();
    await tap(shell, BUTTON);
    expect(isOpen(shell)).toBe(true);
    close(shell);
    await wait();
    expect(isOpen(shell)).toBe(false);
  });

  it('Esc 를 누르면 닫고 초점을 단추로 돌려준다', async () => {
    const { shell } = await openChannel();
    await tap(shell, BUTTON);
    need(shell, LINKS).focus();
    keyDown(need(shell, LINKS), 'Escape');
    expect([isOpen(shell), document.activeElement]).toEqual([false, need(shell, BUTTON)]);
  });

  it('메뉴 안에서 초점이 옮겨 다니는 동안에는 열려 있다', async () => {
    const { shell } = await openChannel();
    await tap(shell, BUTTON);
    const [first, second] = Array.from(shell.querySelectorAll<HTMLElement>(LINKS));
    first!.dispatchEvent(new FocusEvent('focusout', { bubbles: true, relatedTarget: second! }));
    expect(isOpen(shell)).toBe(true);
  });
});
