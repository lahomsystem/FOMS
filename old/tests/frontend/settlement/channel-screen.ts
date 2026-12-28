/** 네이버 정산 탭 시험이 함께 쓰는 화면과 자료. 이름과 금액은 모두 지어낸 것이다. */

import { onTestFinished, vi } from 'vitest';
import type { Dashboard, Ledger, StripAnswer, SyncStatus } from '../../../frontend/settlement/channel/model';
import channel from '../../../templates/settlement/channel.html?raw';
import { need, openShell } from '../support/screen';
import { json, startServer } from '../support/server';
import type { Sent, Server } from '../support/server';

export const CHANNEL = 'GET /api/settlement/channel';
export const SYNC = 'POST /api/settlement/channel/sync';
export const PROGRESS = 'GET /api/settlement/channel/sync/progress';
/** 한국 시각 12월 16일 오전 10시 30분. */
const NOW = '2026-12-16T01:30:00Z';

export const SYNCED: SyncStatus = {
  last_run_at: '2026-12-15T20:30:00Z', last_ok_at: '2026-12-15T20:30:00Z', status: 'OK', rev: 'r1',
  coverage_from: '2026-10-01', coverage_to: '2026-12-30', rolling_days: 45,
  final_before: '2026-11-01', vat_available_to: '2026-11-30',
};

/** 화면이 물은 장부를 그대로 답한다. 날짜 묶음을 정하지 않으면 모든 줄을 하루에 담는다. */
export function ledgerFor({ query }: Sent, changes: Partial<Ledger> = {}): Ledger {
  const date = '2026-12-01';
  const rows = (changes.rows ?? []).map((row) => ({ settle_expect_date: date, ...row }));
  return {
    kind: query.ledger as Ledger['kind'], groups: rows.length ? [{ date, count: rows.length, amount: 0 }] : [],
    pagination: { page: Number(query.page), pages: 1, total: 0 },
    axis: { basis: query.basis ?? '', label: '정산 예정일', supported: true, excluded: 0, shifted_out: 0 },
    ...changes, rows,
  };
}

const NOTHING = { pay_holdback: 0, settlement_limit: 0, amount: 0 };

/** 화면이 물은 조건을 그대로 되돌려 주는 답. */
export function answerTo(sent: Sent, changes: Partial<Dashboard> = {}) {
  const { from = '', to = '', basis = '', granularity = '' } = sent.query;
  const data: Dashboard = {
    basis, granularity, range: { from, to, prev: { from: '2026-10-02', to: '2026-11-15' } }, sync: SYNCED,
    kpi: { settled_amount: 1_250_000 }, daily: [], daily_prev: [], waterfall: [], deposit_channels: [], reconcile: {},
    holdback: { rows: [], count: 0, total: NOTHING, window: { held: NOTHING, released: NOTHING, net: NOTHING } },
    commission: {}, vat: {}, exceptions: [], ledger: ledgerFor(sent), ...changes,
  };
  return json({ success: true, data });
}

type Changes = Partial<Dashboard> | ((sent: Sent) => Partial<Dashboard>);

/** 장부를 묻는 주소의 답을 정한다. 요약 탭의 띠도 같은 주소를 쓰므로 갈라 준다. */
export function answerWith(server: Server, changes: Changes = {}, strip?: StripAnswer): void {
  server.on(CHANNEL, (sent) => {
    if (sent.query.view === 'strip') return json({ success: true, data: strip ?? null });
    return answerTo(sent, typeof changes === 'function' ? changes(sent) : changes);
  });
}

/** 장부를 물은 요청만 고른다. */
export function asked(server: Server): Sent['query'][] {
  return server.sentTo(CHANNEL).map(({ query }) => query).filter(({ view }) => view !== 'strip');
}

/** 시계를 돌리고, 밀려 있던 답과 화면 갱신이 끝나기를 기다린다. */
export async function wait(ms = 0): Promise<void> {
  await vi.advanceTimersByTimeAsync(ms);
  for (let turn = 0; turn < 4; turn += 1) await vi.advanceTimersByTimeAsync(0);
}

export async function tap(root: ParentNode, selector: string): Promise<void> {
  need(root, selector).click();
  await wait();
}

/** 고르는 칸에서 하나를 고른다. */
export async function choose(root: ParentNode, selector: string, value: string): Promise<void> {
  const field = need<HTMLSelectElement>(root, selector);
  field.value = value;
  field.dispatchEvent(new Event('change', { bubbles: true }));
  await wait();
}

export function typeIn(root: ParentNode, text: string): HTMLInputElement {
  const field = need<HTMLInputElement>(root, '[data-settlement-ch-q]');
  field.value = text;
  field.dispatchEvent(new Event('input', { bubbles: true }));
  return field;
}

export function keyDown(node: Element, key: string): void {
  node.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
}

/** 네이버 탭은 감출 때 `hidden` 을 쓴다. */
export function seen(root: ParentNode, selector: string): boolean {
  return !need(root, selector).closest('[hidden]');
}

/** happy-dom 에는 브라우저의 `new Option(글, 값)` 이 없다. */
function newOption(text: string, value: string): HTMLOptionElement {
  const option = document.createElement('option');
  option.textContent = text;
  option.value = value;
  return option;
}

/** 화면이 열릴 때처럼 스크립트를 처음부터 다시 돌린다. */
async function runScript(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/settlement/channel');
}

interface Options {
  data?: Changes;
  strip?: StripAnswer;
  tab?: string;
  range?: string;
  prepare?: (server: Server, shell: HTMLElement) => void;
}

/** 네이버 정산 탭을 연다. 시계는 멈춰 있으므로 `wait` 로 돌린다. */
export async function openChannel(options: Options = {}): Promise<{ shell: HTMLElement; server: Server }> {
  const { data, strip, tab = 'channel', range, prepare } = options;
  vi.useFakeTimers({ toFake: ['Date', 'setTimeout', 'clearTimeout'], now: new Date(NOW) });
  const server = startServer();
  answerWith(server, data, strip);
  const shell = openShell(channel, { tab, ...(range && { range }) });
  Object.assign(window, { Option: function Option(text: string, value: string) { return newOption(text, value); } });
  prepare?.(server, shell);
  onTestFinished(() => {
    vi.useRealTimers();
    Reflect.deleteProperty(window, 'Option');
    Reflect.deleteProperty(window, '__FOMS_SETTLEMENT_CHANNEL_BOUND');
  });
  await runScript();
  await wait();
  return { shell, server };
}
