/** 설치 시공비 탭 시험의 도우미. 옛 스크립트와 새 스크립트를 같은 화면에 띄워 견준다. */

import { readFileSync } from 'node:fs';
import { beforeEach, onTestFinished, vi } from 'vitest';
import { emptyParts } from '../../../frontend/crew_pay/tab/parts';
import type { Parts } from '../../../frontend/crew_pay/tab/parts';
import { createTab } from '../../../frontend/crew_pay/tab/state';
import type { Tab } from '../../../frontend/crew_pay/tab/state';
import { need, openShell, settled } from '../support/screen';
import { json, startServer } from '../support/server';
import type { Reply, Sent, Server } from '../support/server';

/**
 * 아직 새 코드로 옮기지 않은 조각이 그리는 자리. 견줄 때 화면에서 뺀다.
 * 조각을 옮기면 그 줄을 지운다. 다 지워지면 탭 전체를 견주는 것이다.
 */
const NOT_MOVED = [
  '[data-settlement-ip-filters]', // filters
  '[data-settlement-ip-ckhead]', // footbar
  '.s-ip-tblhead', // close · footbar
  '[data-settlement-ip-progtxt]', // footbar
  '[data-settlement-ip-progbar]', // footbar
  '[data-settlement-ip-view]', // filters
  '[data-settlement-ip-footbar]', // footbar
  '[data-settlement-ip-charts-toggle]', // charts
  '[data-settlement-ip-charts]', // charts
  '[data-settlement-ip-issues]', // issues
  '[data-settlement-ip-panel]', // detail
  '[data-settlement-ip-settings]', // settings
];
/** 아직 옮기지 않은 조각이 탭 틀에 적는 속성. */
const NOT_MOVED_ATTRIBUTES = ['style']; // detail 의 창 높이
/** 아직 옮기지 않은 조각이 보내는 요청. */
const NOT_MOVED_REQUESTS = ['/api/installer-pay/issues']; // issues

/** 옛 화면이 스크립트를 싣던 차례. */
const OLD_ORDER = [
  'num', 'core', 'settings-rules', 'settings', 'settings-regions', 'settings-extra', 'settings-phone', 'extra', 'override',
  'issues-fix', 'issues-fix2', 'issues-region', 'issues', 'detail-edited', 'detail-picks', 'detail-as', 'detail-pending',
  'detail-cells', 'detail-check', 'inquiry', 'advance', 'detail-manual', 'detail', 'close', 'footbar', 'statement-img', 'adjust',
  'charts', 'filters', 'kpis', 'rows', 'detail-remake', 'url', 'table',
];
const OLD_SCRIPTS = OLD_ORDER.map((name) => readFileSync(`static/js/settlement/installer-pay-${name}.js`, 'utf8'));

const readTemplate = (name: string): string => readFileSync(`templates/crew_pay/${name}.html`, 'utf8');
const TEMPLATE = readTemplate('tab')
  .replace("{% include 'crew_pay/tab_settings.html' %}", readTemplate('tab_settings'))
  .replace("{% include 'crew_pay/tab_dialogs.html' %}", readTemplate('tab_dialogs'));

export const ROOT = '[data-foms-settlement-installer-pay]';
export const MONTH_API = '/api/installer-pay/month';
export const YEAR_API = '/api/installer-pay/year';
const START_PATH = '/admin/settlement/dashboard';

type Loose = (...values: unknown[]) => unknown;
/** 옛 스크립트가 함수를 모아 두던 곳. */
export interface OldNames {
  mounts: OldTab[];
  /** 옛 함수를 이름으로 부른다. */
  run(name: string, ...values: unknown[]): unknown;
  value(name: string): unknown;
}
/** 옛 스크립트의 탭 하나. */
export interface OldTab {
  root: HTMLElement;
  state: Record<string, unknown>;
}

export const good = (data: unknown) => json({ success: true, data, error: null });
export const bad = (status: number, error: string | null) => json({ success: false, data: null, error }, status);

/** 셈이 끝난 한 달. 이름은 지어낸 것이다. */
export function monthData(extra: object = {}): object {
  const person = (worker: string, day: string) => ({
    worker, worker_key: `key-${worker}`, construction: 300000, extras: 0, freight: 20000, adjustment: 0, total: 320000,
    tax_type: 'WITHHOLD_3_3', tax: 10560, pay: 309440, pay_after_advance: 309440, units_filled: 5, checks: [], adjustments: [],
    checked: false, can_check: true, paid: false, status: null,
    days: [{
      day, units: 4, units_filled: 5, min_units: 5, product_amount: 300000, fill: 0, freight: 20000, total: 320000,
      sites: [], extras: [], extras_total: 0, lines: [], as_lines: [], remake_lines: [], manuals: [],
    }],
  });
  return {
    month: '2026-11', closed: false, settings_version: 3, checks: [], distances: {},
    people: [person('가나다', '2026-11-05'), person('라마바', '2026-11-03')],
    summary: { people: 2, total: 640000, groups: {}, checks: 0, units_filled: 10 },
    closing: { people: 2, checked: 0, paid: 0, can_close: false, can_reopen: false, blocked: [], notices: [] },
    ...extra,
  };
}

export function yearData(): object {
  return { year: '2026', months: [], people: [{ name: '가나다', pay_type: 'NONE', total: 1, net: 1, units_filled: 1, months: {} }], summary: {} };
}

export interface Opened {
  root: HTMLElement;
  shell: HTMLElement;
  server: Server;
  /** 조각을 부른 차례. `watchParts` 일 때만 적힌다. */
  calls: unknown[][];
}

export interface Setup {
  /** 주소의 물음표 뒤. */
  search?: string;
  tab?: string;
  /** 조각을 부르는 차례만 적고 조각은 돌리지 않는다. */
  watchParts?: boolean;
  isAdmin?: boolean;
  replies?: Record<string, Reply>;
}

function openScreen({ search = '', tab = 'installer-pay', isAdmin = false, replies = {} }: Setup): Opened {
  window.history.replaceState({ kept: 1 }, '', START_PATH + search);
  const server = startServer();
  server.on(`GET ${MONTH_API}`, () => good(monthData()));
  server.on(`GET ${YEAR_API}`, () => good(yearData()));
  server.on('GET /api/installer-pay/issues', () => good({ items: [], counts: {} }));
  for (const [route, reply] of Object.entries(replies)) server.on(route, reply);
  const shell = openShell(TEMPLATE, { tab });
  giveHeadRows(shell);
  need(shell, ROOT).setAttribute('data-settlement-ip-admin', isAdmin ? '1' : '0');
  return { root: shell.querySelector<HTMLElement>(ROOT) as HTMLElement, shell, server, calls: [] };
}

/** 시험용 화면에는 표 머리의 줄 목록이 없어 채워 준다. 옛 표와 새 표가 함께 쓴다. */
function giveHeadRows(shell: HTMLElement): void {
  for (const head of shell.querySelectorAll('thead')) {
    if (!head.rows) Object.defineProperty(head, 'rows', { get: () => head.querySelectorAll('tr') });
  }
}

const forgetOld = (): void => {
  for (const name of Object.keys(window)) if (/^(FomsSettleInstallerPay|__FOMS_SETTLEMENT_INSTALLER_PAY)/.test(name)) Reflect.deleteProperty(window, name);
};

/** 옛 스크립트를 싣고, 함수를 모아 둔 곳을 준다. */
export function loadOld(): OldNames {
  forgetOld();
  onTestFinished(forgetOld);
  for (const script of OLD_SCRIPTS) new Function(script)();
  return oldNames();
}

const oldFunctions = () => (window as unknown as { FomsSettleInstallerPay: Record<string, unknown> }).FomsSettleInstallerPay;

/** 지금 실려 있는 옛 스크립트의 이름들. */
export function oldNames(): OldNames {
  const functions = oldFunctions();
  return {
    get mounts() { return functions.mounts as OldTab[]; },
    value: (name) => functions[name],
    run: (name, ...values) => (functions[name] as Loose)(...values),
  };
}

/** 옛 조각의 이름과 새 이음 자리. */
const OLD_PARTS: Record<string, string> = {
  syncFilters: 'filters.sync', renderKpis: 'totals.draw', renderRows: 'table.drawMonth', renderYearRows: 'table.drawYear',
  renderClose: 'closing.draw', openPanel: 'detail.open', renderPanel: 'detail.draw', closePanel: 'detail.close',
  showIssues: 'issues.show', loadIssues: 'issues.load',
};

/** 첫 조회 전에 조각이 스스로 준비하는 일은 적지 않는다. */
function recorder({ server, calls }: Opened, name: string): Loose {
  return (...values) => { if (server.requests.length) calls.push([name, ...values]); };
}

export async function openOld(setup: Setup = {}): Promise<Opened> {
  // 화면을 넣기 전에 실어야 조각을 바꿔 끼운 뒤에 탭이 켜진다.
  const names = loadOld();
  const opened = openScreen(setup);
  if (setup.watchParts) {
    for (const [old, now] of Object.entries(OLD_PARTS)) {
      const record = recorder(opened, now);
      oldFunctions()[old] = (_tab: OldTab, ...values: unknown[]) => record(...values);
    }
  }
  names.run('mountAll');
  await settled();
  return opened;
}

/** 부르면 적기만 하는 이음 자리. main.ts 가 진짜 조각을 끼워도 바뀌지 않는다. */
function watchedParts(opened: Opened): Parts {
  const watched = {};
  for (const [part, calls] of Object.entries(emptyParts())) {
    const value = Object.fromEntries(Object.keys(calls).map((name) => [name, recorder(opened, `${part}.${name}`)]));
    Object.defineProperty(watched, part, { get: () => value, set: () => undefined });
  }
  return watched as Parts;
}

export async function openNew(setup: Setup = {}): Promise<Opened> {
  forgetOld();
  vi.resetModules();
  const opened = openScreen(setup);
  if (setup.watchParts) vi.doMock('../../../frontend/crew_pay/tab/parts', () => ({ emptyParts: () => watchedParts(opened) }));
  else vi.doUnmock('../../../frontend/crew_pay/tab/parts');
  await import('../../../frontend/crew_pay/main');
  await settled();
  return opened;
}

/** 옛 탭과 새 탭을 하나씩 만들어 도우미를 바로 부를 수 있게 한다. */
export async function openBoth(): Promise<{ old: { names: OldNames; tab: OldTab; opened: Opened }; now: { tab: Tab; opened: Opened } }> {
  const oldOpened = await openOld();
  const names = oldNames();
  const nowOpened = await openNew({ tab: 'other' });
  return {
    old: { names, tab: names.mounts[0] as OldTab, opened: oldOpened },
    now: { tab: createTab(nowOpened.root), opened: nowOpened },
  };
}

const isMoved = (sent: Sent): boolean => !NOT_MOVED_REQUESTS.includes(sent.path);

/** 화면에 남은 것과 보낸 요청. 어느 쪽이 켰는지 적어 둔 표시는 뺀다. */
export function outcomeOf({ root, server, calls }: Opened): object {
  const copy = root.cloneNode(true) as HTMLElement;
  for (const selector of NOT_MOVED) for (const node of copy.querySelectorAll(selector)) node.remove();
  need(copy, '[data-settlement-ip-grid]').classList.remove('is-closed'); // footbar
  for (const name of ['data-started', 'data-settlement-ip-mounted', ...NOT_MOVED_ATTRIBUTES]) copy.removeAttribute(name);
  return { html: copy.outerHTML.replace(/ class=""/g, '').split('\n'), requests: server.requests.filter(isMoved), calls };
}

/** 주소를 모아 쓸 때까지 기다린다. */
export async function addressWritten(): Promise<void> {
  await new Promise((resolve) => { setTimeout(resolve, 300); });
}

/** 시험마다 오늘을 같은 날로 둔다. */
export function fixToday(): void {
  beforeEach(() => {
    vi.setSystemTime(new Date('2026-12-20T10:00:00+09:00'));
    return () => { vi.useRealTimers(); };
  });
}
