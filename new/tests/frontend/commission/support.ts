/** 영업 수수료 탭 시험이 함께 쓰는 도우미: 옛 스크립트와 새 스크립트에 같은 일을 시켜 견준다. */

import { readFileSync } from 'node:fs';
import { afterEach, expect, vi } from 'vitest';
import { need, openShell, settled } from '../support/screen';
import { json, startServer, type Sent, type Server } from '../support/server';

export const BASE = '/api/sales-commission';
export const PEOPLE = `GET ${BASE}/freelancers`;
export const ROWS = `GET ${BASE}/rows`;
export const CLOSINGS = `GET ${BASE}/closings`;
export const PUT = (id: number): string => `PUT ${BASE}/inputs/${id}`;
const OLD_SCRIPTS = ['core', 'table', 'edit', 'deduct', 'close', 'closing-detail', 'peek', '']
  .map((name) => readFileSync(`static/js/settlement/commission${name ? `-${name}` : ''}.js`, 'utf8'));
const TEMPLATE = readFileSync('templates/commission/tab.html', 'utf8');

export const good = (data: object) => json({ success: true, data, error: null });
export const bad = (status: number, error: string | null, data: object | null = null) => json({ success: false, data, error }, status);

export const PERSON = { user_id: 9, match_name: '시험프리' };
export const OTHER = { user_id: 13, match_name: '<b>시험하루</b>' };
export const ROW = {
  order_id: 101, customer_name: '시험고객', product_summary: '시험장 <3>', construction_date: '2026-11-12',
  measurement_date: '2026-11-02', deal_type: 'LAHOM', state: 'DONE', shipping_price: 1200000, install_cost: 150000,
  deduction_total: 0, rate_bp: 350, rate_override_bp: null, commission: 36750, input_version: 2, drawings: [{ key: 'a' }],
  self_edits: [{ field: 'totals.shipping_price', at: '2026-11-13 10:00' }, { field: 'odd', at: '모름' }],
};
export const LIST = [
  ROW,
  { ...ROW, order_id: 102, customer_name: '', product_summary: '', construction_date: null, measurement_date: null, deal_type: 'MANUAL', state: 'WAIT_RATE', install_cost: null, rate_bp: null, commission: null, self_edits: [], drawings: [], input_version: null },
  { ...ROW, order_id: 103, deal_type: 'ODD', state: 'WAIT_COST', install_cost: null, rate_bp: null, shipping_price: null, deduction_total: 30000, self_edits: undefined },
  { ...ROW, order_id: 104, deal_type: 'HAUD', state: 'FORECAST', commission: null },
  { ...ROW, order_id: 105, deal_type: 'PERSONAL', state: 'FORECAST', commission: 5000 },
  { ...ROW, order_id: 106, state: 'ODD' },
];
export const ROWS_DATA = { rows: LIST, near_misses: [{ order_id: 7, customer_name: '비슷고객', name_seen: '시험프리1' }, { order_id: 8 }] };

export type Act = (root: HTMLElement, server: Server, shell: HTMLElement) => Promise<void>;
interface Options {
  tab?: string;
  setup?: (server: Server) => void;
}

function snapshot(root: HTMLElement): { html: string; values: string[]; cursor: string | null } {
  const copy = root.cloneNode(true) as HTMLElement;
  const values = Array.from(copy.querySelectorAll<HTMLInputElement>('input, select'), (box) => box.value);
  const active = document.activeElement;
  const line = active?.closest('[data-settlement-cm-row]');
  const cursor = line ? `${line.getAttribute('data-settlement-cm-row')} ${active?.getAttribute('data-settlement-cm-input')}`
    : active && root.contains(active) ? Array.from(active.attributes, (each) => each.name).join(' ') : null;
  return { html: copy.innerHTML.replace(/ class=""/g, ''), values, cursor };
}

async function outcome(run: () => unknown, act: Act, { tab = 'commission', setup }: Options): Promise<unknown> {
  const server = startServer();
  asked.length = 0;
  answers.length = 0;
  vi.stubGlobal('confirm', (text: string) => ask('confirm', text, server));
  vi.stubGlobal('prompt', (text: string) => ask('prompt', text, server));
  vi.stubGlobal('open', (...args: unknown[]) => { asked.push(['window.open', ...args]); return null; });
  server.on(PEOPLE, () => good({ freelancers: [PERSON, OTHER], default_month: '2026-11' }));
  server.on(ROWS, () => good(ROWS_DATA));
  server.on(CLOSINGS, () => good({ closings: [] }));
  setup?.(server);
  const modal = vi.spyOn(HTMLDialogElement.prototype, 'showModal');
  const shell = openShell(TEMPLATE, { tab });
  const root = need(shell, '[data-foms-settlement-commission]');
  await run();
  await settled();
  const seen: unknown[] = [];
  await act(root, server, shell);
  await settled();
  seen.push(snapshot(root));
  const requests = [...server.requests];
  const modals = modal.mock.calls.length;
  modal.mockRestore();
  shell.remove();
  document.dispatchEvent(new Event('foms:main-content-swapped'));
  return { seen, requests, asked: [...asked], modals };
}

/** 옛 스크립트가 남긴 이름을 지운다. 남아 있으면 새 스크립트는 화면을 새로 읽고 시작하지 않는다. */
function forgetOld(): void {
  Reflect.deleteProperty(window, 'FomsSettleCommission');
}

function runOld(): void {
  forgetOld();
  for (const script of OLD_SCRIPTS) new Function(script)();
}

/** 묻는 창과 새 창. 무엇을 물었는지와 그때까지 보낸 요청 수를 적는다. */
const asked: unknown[][] = [];
const answers: unknown[] = [];
/** 다음에 뜰 묻는 창들의 답을 차례로 정한다. */
export const answer = (...next: unknown[]): void => { answers.push(...next); };
function ask(kind: string, text: string, server: Server): unknown {
  asked.push([kind, text, server.requests.length]);
  if (!answers.length) throw new Error(`답을 정하지 않은 묻는 창입니다: ${text}`);
  return answers.shift();
}

/** 옛것과 새것을 차례로 돌려 견주고, 새것이 보낸 요청을 돌려준다. */
export async function expectSame(act: Act, options: Options = {}): Promise<Sent[]> {
  const shots: unknown[][] = [[], []];
  let side = 0;
  const watched: Act = async (root, server, shell) => {
    const keep = shots[side] as unknown[];
    const wrapped = Object.assign(root, { keep: () => keep.push(snapshot(root)) });
    await act(wrapped, server, shell);
  };
  const old = await outcome(runOld, watched, options);
  side = 1;
  forgetOld();
  vi.resetModules();
  const now = (await outcome(() => import('../../../frontend/commission/main'), watched, options)) as { requests: Sent[] };
  expect(shots[1]).toEqual(shots[0]);
  expect(now).toEqual(old);
  return now.requests;
}

afterEach(() => { document.body.innerHTML = ''; });

/** 중간 모습을 적어 둔다. 끝 모습만으로는 갈라지지 않는 곳에서 부른다. */
export const keep = (root: HTMLElement): void => { (root as HTMLElement & { keep(): void }).keep(); };
export const inputOf = (root: HTMLElement, id: number, field = 'install_cost'): HTMLInputElement =>
  need<HTMLInputElement>(root, `[data-settlement-cm-row="${id}"] [data-settlement-cm-input="${field}"]`);
export const RATE = 'rate_override_bp';

export async function change(root: HTMLElement, box: HTMLInputElement | HTMLSelectElement, value: string): Promise<void> {
  box.value = value;
  box.dispatchEvent(new Event('change', { bubbles: true }));
  await settled();
  keep(root);
}
export async function enter(root: HTMLElement, box: HTMLInputElement, value: string, more: KeyboardEventInit = {}): Promise<void> {
  box.focus();
  box.value = value;
  box.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true, ...more }));
  await settled();
  keep(root);
}
export async function basis(root: HTMLElement, name: string): Promise<void> {
  need(root, `[data-settlement-cm-basis="${name}"]`).click();
  await settled();
  keep(root);
}
export const savedRow = (id: number, patch: object) => good({ row: { ...LIST.find((row) => row.order_id === id), drawings: undefined, input_version: 3, ...patch } });
