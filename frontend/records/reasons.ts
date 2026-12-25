/** 변경 사유 집계 화면. 숫자는 모두 서버가 센다. */
import { html, setHtml } from '../shell/html';
import type { Html } from '../shell/html';
import { need } from './need';

interface Stats {
  /** 사유를 물은 저장. */
  required: number;
  /** 사유가 붙은 저장. */
  attached: number;
  /** 물었지만 사유가 붙지 않은 저장. */
  skipped: number;
  by_code: { label: string; count: number }[];
}

interface Answer {
  success?: boolean;
  data: Stats;
  error?: string;
}

export function startReasons(root: HTMLElement): void {
  const days = need<HTMLSelectElement>(root, '[data-role="days"]');
  const load = (): void => { void showStats(root, days.value); };
  days.addEventListener('change', load);
  load();
}

async function showStats(root: HTMLElement, days: string): Promise<void> {
  try {
    draw(root, await statsOf(`${root.dataset.endpoint}?days=${encodeURIComponent(days)}`));
  } catch (error) {
    const reason = `집계를 불러오지 못했습니다: ${(error as Error).message || ''}`;
    setHtml(need(root, '[data-role="rows"]'), html`<tr><td colspan="2" class="text-danger">${reason}</td></tr>`);
  }
}

async function statsOf(url: string): Promise<Stats> {
  const response = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
  const answer = await response.json() as Answer | null;
  if (answer?.success !== true) throw new Error(answer === null ? 'null' : answer.error);
  return answer.data;
}

function draw(root: HTMLElement, { required, attached, skipped, by_code: reasons }: Stats): void {
  const rate = required ? Math.round((attached / required) * 100) : 0;
  setHtml(need(root, '[data-role="summary"]'), html`
    ${tile('사유를 물은 저장', required)}
    ${tile('사유가 붙은 저장', attached)}
    ${tile('미입력', skipped, skipped ? ' border-warning' : '')}
    ${tile('입력률(%)', rate)}
  `);
  const rows = reasons.map(({ label, count }) => html`<tr><td>${label}</td><td class="text-end">${count}</td></tr>`);
  setHtml(need(root, '[data-role="rows"]'), html`${rows}`);
}

function tile(label: string, value: number, tone = ''): Html {
  return html`
    <div class="col-6 col-md-3">
      <div class="border rounded p-2 text-center${tone}">
        <div class="fs-4 fw-bold">${value}</div>
        <div class="small text-muted">${label}</div>
      </div>
    </div>
  `;
}
