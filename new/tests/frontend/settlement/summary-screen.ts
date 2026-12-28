/** 요약 · 분석 탭 시험이 함께 쓰는 화면과 자료. 이름과 금액은 모두 지어낸 것이다. */

import { onTestFinished, vi } from 'vitest';
import type { Aggregates } from '../../../frontend/settlement/summary/model';
import analytics from '../../../templates/settlement/analytics.html?raw';
import body from '../../../templates/settlement/body.html?raw';
import summary from '../../../templates/settlement/summary.html?raw';
import { need, openShell, settled, textsOf } from '../support/screen';
import { json, startServer } from '../support/server';
import type { Server } from '../support/server';

export const AGGREGATES = 'GET /api/settlement/aggregates';
/** 한국 시각 12월 16일 오전 10시 30분. */
const NOW = '2026-12-16T01:30:00Z';
const OLD_SCRIPTS = ['__FOMS_SETTLEMENT_DASHBOARD_BOUND', '__FOMS_SETTLEMENT_URL_STATE_BOUND'];

/** 하루에 하나씩인 구간. 금액은 만원으로 적는다. */
export function day(date: number, expected: number, actual = expected, counts: [number, number] = [1, 1]) {
  return {
    key: `2026-12-${String(date).padStart(2, '0')}`, label: `12/${date}`,
    expected: expected * 10000, actual: actual * 10000, expected_count: counts[0], actual_count: counts[1],
  };
}

export function aggregatesReply(data: Aggregates = {}) {
  const range = {
    date_from: '2026-12-01', date_to: '2026-12-31', prev_date_from: '2026-11-01', prev_date_to: '2026-11-30',
  };
  return json({ success: true, data: { range, forecast: { buckets: [day(1, 100)] }, ...data } });
}

/** 틀에서 탭 줄 · 기간 바 · 안내와 요약 · 분석 탭만 꺼낸다. 탭 단추를 찍는 반복문은 손으로 푼다. */
function bodyHtml(): string {
  const names = Array.from(body.matchAll(/^ {2}\('([\w-]+)', '/gm), (match) => match[1] ?? '');
  const html = body
    .replace(/\{% for name, label[\s\S]*?%\}([\s\S]*?)\{% endfor %\}/, (_, tab: string) => (
      names.map((name) => tab.split('{{ name }}').join(name)).join('')))
    .replace(/\{\{ pane_attrs\('([\w-]+)'\) \}\}/g, 'data-settlement-pane="$1"')
    .replace("{% include 'settlement/summary.html' %}", () => summary)
    .replace("{% include 'settlement/analytics.html' %}", () => analytics);
  return html.slice(html.indexOf('<div class="s-focusbar"'), html.indexOf('</div>', html.indexOf('foms-settle-tooltip')) + 6);
}

/** 화면이 열릴 때처럼 스크립트를 처음부터 다시 돌린다. */
async function runScript(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/settlement/main');
}

interface Options { data?: Aggregates; now?: string; url?: string; prepare?: (server: Server, shell: HTMLElement) => void }

/** 정산 화면을 연다. 답이나 화면을 미리 바꿔 두려면 `prepare` 를 쓴다. */
export async function openSummary(options: Options = {}): Promise<{ shell: HTMLElement; server: Server }> {
  const { data, now = NOW, url = '/api/settlement/aggregates', prepare } = options;
  vi.useFakeTimers({ toFake: ['Date'], now: new Date(now) });
  const server = startServer();
  server.on(AGGREGATES, () => aggregatesReply(data));
  const shell = openShell(bodyHtml(), { tab: 'summary' });
  shell.setAttribute('data-aggregates-url', url);
  prepare?.(server, shell);
  onTestFinished(() => {
    vi.useRealTimers();
    window.localStorage.clear();
    document.body.className = '';
    window.history.replaceState(null, '', '/');
    for (const name of OLD_SCRIPTS) Reflect.deleteProperty(window, name);
  });
  await runScript();
  await settled();
  return { shell, server };
}

/** 그 자리에 마우스를 올렸을 때 뜨는 말풍선. 첫 줄이 제목이다. */
export function tipOf(shell: HTMLElement, node: Element): string[] {
  node.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, clientX: 10, clientY: 10 }));
  return tipLines(shell);
}

export function tipLines(shell: HTMLElement): string[] {
  const tip = need(shell, '#foms-settle-tooltip');
  if (!tip.classList.contains('s-on')) return [];
  const rows = Array.from(tip.querySelectorAll('.s-tt-row'), (row) => textsOf(row, '.s-tt-val, .s-tt-lbl').join(' '));
  return [...textsOf(tip, '.s-tt-title'), ...rows];
}

/** 꾸밈용 CSS 변수에 담긴 값. 막대 폭과 색이 여기에 있다. */
export function cssValues(root: ParentNode, selector: string, name: string): string[] {
  return Array.from(root.querySelectorAll<HTMLElement>(selector), (node) => node.style.getPropertyValue(name));
}

export function rowsOf(root: ParentNode, selector: string): string[][] {
  return Array.from(need(root, selector).querySelectorAll('tr'), (row) => textsOf(row, 'th, td'));
}
