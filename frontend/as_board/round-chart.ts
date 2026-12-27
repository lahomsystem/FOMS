/** 회차 차트를 다시 받고, 해결 · 미해결 · 불량 표시를 저장한다. */
import { isBusy, whileBusy } from './busy';
import { highlightTimelineStatic } from './highlight';
import { closestOf } from './listen';
import { findOneInOrderScopes, orderIdOf } from './orders';
import { errorText } from './state';
import { replaceAsCellSummary, updateAsCellSummary } from './timeline-cell';
import { fetchTimelineHtml, readTimelineJson, sendTimelineJson } from './timeline';

const TYPE_KEY = 'fomsAsRchartType';

function lastChartType(): string {
  try {
    return window.localStorage.getItem(TYPE_KEY) || '';
  } catch {
    return ''; // 저장소를 막아 둔 브라우저
  }
}

function rememberChartType(type: string): void {
  try {
    window.localStorage.setItem(TYPE_KEY, type);
  } catch {
    // 저장소를 막아 둔 브라우저에서는 기억만 하지 않는다.
  }
}

function pickChartType(chart: HTMLElement, button: Element, type: string): void {
  chart.querySelectorAll('.as-rchart-seg__btn').forEach((each) => each.classList.toggle('is-on', each === button));
  const select = chart.querySelector<HTMLSelectElement>('.as-timeline__type');
  if (select) select.value = type;
}

/** 지난번에 고른 기록 종류를 다시 고른다. 차트를 새로 받을 때마다 부른다. */
export function applyChartTypeMemory(chart: HTMLElement | null): void {
  const saved = chart ? lastChartType() : '';
  const button = saved && chart?.querySelector('.as-rchart-seg__btn[data-type="' + saved + '"]');
  if (chart && button) pickChartType(chart, button, saved);
}

/** 차트는 기록 하나에 여러 곳이 함께 바뀌므로 다시 받아 통째로 바꾼다. 저장은 끝난 뒤라 못 받아도 알리지 않는다. */
export async function refreshRoundChart(orderId: string): Promise<void> {
  const chart = findOneInOrderScopes(orderId, '.as-rchart');
  if (!chart) return;
  try {
    const holder = document.createElement('div');
    holder.innerHTML = await fetchTimelineHtml(orderId);
    const fresh = holder.querySelector<HTMLElement>('.as-rchart');
    if (!fresh) return;
    chart.replaceWith(fresh);
    applyChartTypeMemory(fresh);
    highlightTimelineStatic(fresh);
  } catch {
    // 다음에 열 때 새로 받는다.
  }
}

export function onChartTypeClick(e: MouseEvent): void {
  const button = closestOf(e, '.as-rchart-seg__btn');
  if (!button) return;
  e.preventDefault();
  const chart = button.closest<HTMLElement>('.as-rchart');
  if (!chart) return;
  const type = button.dataset.type || 'memo';
  pickChartType(chart, button, type);
  rememberChartType(type);
  chart.querySelector<HTMLElement>('.as-timeline__text')?.focus();
}

async function saveVerdict(orderId: string, verdict: string, text: string): Promise<void> {
  const data = await readTimelineJson(await sendTimelineJson(
    '/api/orders/' + encodeURIComponent(orderId) + '/as/verdict', 'POST', { verdict, text }));
  if (!data.success) throw new Error(data.message || '판정 저장 실패');
  updateAsCellSummary(orderId, data.html ?? '', { line: 'recent', countDelta: 1 });
  await refreshRoundChart(orderId);
}

/** 까닭을 묻는 창에서 취소를 누르면 판정하지 않는다. 비워 두고 확인을 누르면 까닭 없이 저장한다. */
export async function onVerdictClick(e: MouseEvent): Promise<void> {
  const button = closestOf<HTMLButtonElement>(e, '.as-rchart-verdict-btn');
  if (!button || isBusy(button)) return;
  const orderId = orderIdOf(button);
  const verdict = button.dataset.verdict;
  if (!orderId || !verdict) return;
  const label = verdict === 'resolved' ? '완결' : '미결(다음 회차 시작)';
  const reason = window.prompt('회차 판정: ' + label + '\n판정 사유를 입력하세요(비워도 됩니다). 취소를 누르면 판정하지 않습니다.', '');
  if (reason === null) return;
  await whileBusy(button, button, () => saveVerdict(orderId, verdict, reason.trim()), (error) => {
    window.alert(errorText(error) || '판정 저장 중 오류');
  });
}

async function saveFault(orderId: string, cycleId: string, value: boolean): Promise<void> {
  const data = await readTimelineJson(await sendTimelineJson(
    '/api/orders/' + encodeURIComponent(orderId) + '/as/fault', 'POST', { cycle_id: cycleId, value }));
  if (!data.success) throw new Error(data.error || data.message || '시공자 직접 처리 표시를 저장하지 못했습니다');
  replaceAsCellSummary(orderId, data.data?.cell_html);
  await refreshRoundChart(orderId);
}

export async function onFaultToggle(e: MouseEvent): Promise<void> {
  const button = closestOf<HTMLButtonElement>(e, '.as-fault-toggle');
  if (!button || isBusy(button)) return;
  const { orderId, cycleId, faultOn } = button.dataset;
  if (!orderId || !cycleId) return;
  await whileBusy(button, button, () => saveFault(orderId, cycleId, faultOn !== '1'), (error) => {
    window.alert(errorText(error) || '시공자 직접 처리 표시를 저장하지 못했습니다');
  });
}
