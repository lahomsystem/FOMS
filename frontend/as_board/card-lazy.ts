/** 카드를 펼칠 때 상세를 받아 넣는다. */
import { bindAsDateAndWorkerInputs } from './date-inputs';
import { highlightTimelineStatic } from './highlight';
import { closestOf } from './listen';
import { orderIdOf } from './orders';
import { applyChartTypeMemory } from './round-chart';

/** 뒤늦게 끼운 조각에도 날짜 칸을 묶고 찾는 말을 칠한다. */
export function rebindLazyCard(scope: Element): void {
  bindAsDateAndWorkerInputs(scope);
  highlightTimelineStatic(scope);
}

const LOADING = '<div class="erp-as-card-lazy__status text-muted small py-2">불러오는 중...</div>';
const FAILED = '<div class="erp-as-card-lazy__status text-danger small py-2">'
  + '내용을 불러오지 못했습니다. '
  + '<button type="button" class="btn btn-sm btn-link p-0 align-baseline as-card-lazy-retry">재시도</button>'
  + '</div>';

async function loadAsCardDetail(placeholder: HTMLElement): Promise<void> {
  if (placeholder.dataset.loading === '1') return;
  const orderId = orderIdOf(placeholder);
  if (!orderId) return;
  placeholder.dataset.loading = '1';
  placeholder.innerHTML = LOADING;
  try {
    const res = await fetch('/erp/as/card-detail/' + encodeURIComponent(orderId), {
      headers: { Accept: 'text/html' },
      credentials: 'same-origin',
    });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    placeholder.innerHTML = await res.text();
    placeholder.dataset.loaded = '1';
    placeholder.dataset.loading = '';
    applyChartTypeMemory(placeholder.querySelector<HTMLElement>('.as-rchart'));
    rebindLazyCard(placeholder);
  } catch {
    placeholder.dataset.loading = '';
    placeholder.innerHTML = FAILED;
  }
}

/** 펼침은 위로 올라오지 않는 이벤트라 문서가 내려가는 길(capture)에서 듣는다. */
export function onCardToggle(event: Event): void {
  const details = event.target;
  if (!(details instanceof HTMLDetailsElement) || !details.matches('.erp-as-mobile-card__detail') || !details.open) return;
  const placeholder = details.querySelector<HTMLElement>('[data-as-card-lazy]');
  if (!placeholder || placeholder.dataset.loaded === '1') return;
  void loadAsCardDetail(placeholder);
}

export function onCardRetry(event: Event): void {
  const placeholder = closestOf(event, '.as-card-lazy-retry')?.closest<HTMLElement>('[data-as-card-lazy]');
  if (!placeholder) return;
  placeholder.dataset.loaded = '';
  void loadAsCardDetail(placeholder);
}
