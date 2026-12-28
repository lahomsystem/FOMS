/** 유상 · 무상을 정해 저장한다. */
import { updateAsBillingBadge } from './billing';
import { highlightTimelineStatic } from './highlight';
import { orderIdOf } from './orders';
import { refreshRoundChart } from './round-chart';
import { errorText } from './state';
import { readTimelineJson, type TimelineAnswer } from './timeline';
import { updateAsCellSummary } from './timeline-cell';

interface BillingPayload {
  type: string;
  reason: string;
  amount?: number;
}

const valueIn = (form: Element, selector: string): string =>
  (form.querySelector<HTMLInputElement>(selector)?.value || '').trim();

/** 빈 금액은 보내지 않는다. 보내면 서버가 지우라는 뜻으로 읽는다. */
function payloadOf(form: Element): BillingPayload {
  const payload: BillingPayload = {
    type: valueIn(form, '.as-billing-type'),
    reason: valueIn(form, '.as-billing-reason'),
  };
  const amount = valueIn(form, '.as-billing-amount');
  if (payload.type === 'paid' && amount !== '') payload.amount = Number(amount);
  return payload;
}

async function sendBilling(orderId: string, payload: BillingPayload): Promise<TimelineAnswer> {
  const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/as/billing', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'same-origin',
    body: JSON.stringify(payload),
  });
  const data = await readTimelineJson(res);
  if (!data.success) throw new Error(data.message || '판정 저장 실패');
  return data;
}

/** 새로 남은 기록을 맨 위에 넣는다. 같은 값으로 다시 정하면 남은 기록이 없다. */
function showNewEntry(orderId: string, timeline: Element, html: string): void {
  const stream = timeline.querySelector('.as-timeline__stream');
  if (stream) {
    stream.insertAdjacentHTML('afterbegin', html);
    highlightTimelineStatic(stream);
    timeline.querySelector('.as-timeline__empty')?.remove();
  }
  updateAsCellSummary(orderId, html, { line: 'recent', countDelta: 1 });
}

function showDecision(orderId: string, timeline: Element, type: string, data: TimelineAnswer): void {
  const state = timeline.querySelector<HTMLElement>('.as-billing-state');
  if (state) {
    state.textContent = '비용 ' + (data.state_text || '');
    state.dataset.billingType = type;
  }
  updateAsBillingBadge(orderId, data.badge_html);
  if (data.html) showNewEntry(orderId, timeline, data.html);
}

/** 저장이 안 되면 적은 것을 잃지 않게 칸을 연 채로 둔다. 사유가 꼭 있어야 하는지는 서버가 가린다. */
export async function submitBillingDecision(form: HTMLFormElement): Promise<void> {
  if (form.dataset.busy === '1') return;
  const timeline = form.closest<HTMLElement>('.as-timeline, .as-rchart');
  const orderId = orderIdOf(timeline);
  if (!timeline || !orderId || !form.querySelector('.as-billing-type')) return;
  const payload = payloadOf(form);
  const submitBtn = form.querySelector<HTMLButtonElement>('.as-timeline__submit');
  form.dataset.busy = '1';
  if (submitBtn) submitBtn.disabled = true;
  try {
    showDecision(orderId, timeline, payload.type, await sendBilling(orderId, payload));
    form.remove();
    if (timeline.classList.contains('as-rchart')) await refreshRoundChart(orderId);
  } catch (err) {
    alert(errorText(err) || '판정 저장 중 오류');
  } finally {
    form.dataset.busy = '';
    if (submitBtn) submitBtn.disabled = false;
  }
}
