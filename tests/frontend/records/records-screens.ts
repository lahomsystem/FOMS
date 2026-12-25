/** 기록 보기 시험이 함께 쓰는 화면. 옛 스크립트와 새 스크립트를 같은 자리에서 같은 답으로 돌린다. 이름은 모두 지어낸 것이다. */

import { onTestFinished, vi } from 'vitest';
import oldColumns from '../../../static/js/admin/audit-table-columns.js?raw';
import oldReasons from '../../../static/js/orders/change-reason-stats.js?raw';
import oldChanges from '../../../templates/admin/change_logs.html?raw';
import oldReasonsPage from '../../../templates/admin/change_reasons.html?raw';
import newChanges from '../../../templates/records/changes.html?raw';
import newReasonsPage from '../../../templates/records/reasons.html?raw';
import { plainHtml, settled } from '../support/screen';
import { startServer } from '../support/server';
import type { Reply, Server } from '../support/server';

export type Side = 'old' | 'new';
export type ScreenName = 'changes' | 'reasons' | 'table';

export const MY_CHANGES = 'GET /api/me/change-events';
export const STATS = 'GET /api/orders/change-reason-stats';

const TABLE = `<table data-foms-resizable-table="security-logs">
  <thead><tr><th>시간</th><th>행위</th><th>대상</th></tr></thead><tbody><tr><td>가</td><td>나</td><td>다</td></tr></tbody></table>`;

const INLINE = /<script>([\s\S]*?)<\/script>/;
const STATIC_PARTS = /<style>[\s\S]*?<\/style>|<script[\s\S]*?<\/script>|<link[^>]*>|<!--[\s\S]*?-->/g;

const PAGES: Record<ScreenName, Record<Side, string>> = {
  changes: { old: oldChanges, new: newChanges },
  reasons: { old: oldReasonsPage, new: newReasonsPage },
  table: { old: TABLE, new: TABLE },
};
const OLD_SCRIPTS: Record<ScreenName, string> = { changes: INLINE.exec(oldChanges)?.[1] ?? '', reasons: oldReasons, table: oldColumns };

export interface Opened {
  main: HTMLElement;
  server: Server;
  alerts: string[];
  confirms: string[];
  /** 요청마다 주소와 함께 보낸 머리글 · 쿠키 규칙 · 몸. */
  calls: { url: string; init: RequestInit | undefined }[];
}

interface Options {
  replies?: Record<string, Reply>;
  /** 되돌릴지 묻는 창에 하는 대답. */
  agree?: boolean;
  /** 화면을 붙인 뒤 스크립트를 돌리기 전에 할 일. */
  before?: (main: HTMLElement) => void;
}

/** 부트스트랩 창 흉내. */
class FakeModal {
  constructor(private readonly element: Element) {}

  static getInstance(element: Element): FakeModal { return new FakeModal(element); }

  show(): void { this.element.classList.add('show'); }

  hide(): void { this.element.classList.remove('show'); }
}

/** 옛 스크립트를 돌린다. 옛 스크립트는 단 이벤트를 떼지 않으므로 시험이 끝나면 대신 뗀다. */
function runOld(script: string): void {
  const ready: EventListener[] = [];
  const onWindow = vi.spyOn(window, 'addEventListener');
  const onDocument = vi.spyOn(document, 'addEventListener').mockImplementation((name, listener) => {
    if (name === 'DOMContentLoaded') ready.push(listener as EventListener);
  });
  new Function(script)();
  const added = onWindow.mock.calls.slice();
  onWindow.mockRestore();
  onDocument.mockRestore();
  for (const listener of ready) listener(new Event('DOMContentLoaded'));
  onTestFinished(() => { for (const [name, listener] of added) window.removeEventListener(name, listener); });
}

export async function runNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/records/main');
}

/** 화면을 붙이고 스크립트를 돌린 뒤 첫 답이 그려질 때까지 기다린다. */
export async function open(side: Side, name: ScreenName, { replies = {}, agree = true, before }: Options = {}): Promise<Opened> {
  document.querySelector('main')?.remove();
  const server = startServer();
  for (const [route, reply] of Object.entries(replies)) server.on(route, reply);
  const calls: Opened['calls'] = [];
  const answer = globalThis.fetch;
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
    calls.push({ url, init });
    return answer(url, init);
  });
  const alerts: string[] = [];
  const confirms: string[] = [];
  vi.stubGlobal('alert', (text: string) => { alerts.push(text); });
  vi.stubGlobal('confirm', (text: string) => { confirms.push(text); return agree; });
  vi.stubGlobal('bootstrap', { Modal: FakeModal });
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  const main = document.createElement('main');
  main.innerHTML = plainHtml(PAGES[name][side].replace(/\{\{ url_for\('events\.api_change_reason_stats'\) \}\}/, '/api/orders/change-reason-stats'))
    .replace(STATIC_PARTS, '');
  document.body.append(main);
  onTestFinished(() => leave(main));
  before?.(main);
  if (side === 'old') runOld(OLD_SCRIPTS[name]);
  else await runNew();
  await settled();
  return { main, server, alerts, confirms, calls };
}

/** 셸이 다른 화면으로 갈아 끼울 때처럼 떼어 낸다. */
export function leave(main: HTMLElement): void {
  main.remove();
  document.dispatchEvent(new Event('foms:main-content-swapped'));
}

/** 옛 화면과 새 화면을 견줄 모양. 줄바꿈 빈칸과 인라인 스타일처럼 일부러 바꾼 것만 뺀다. */
export function shapeOf(root: Element): string {
  const copy = root.cloneNode(true) as Element;
  for (const node of [copy, ...copy.querySelectorAll('*')]) {
    for (const name of ['style', 'hidden', 'data-started']) node.removeAttribute(name);
  }
  return copy.innerHTML.replace(/\s+/g, ' ').replace(/> | </g, (gap) => gap.trim());
}
