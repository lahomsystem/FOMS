/** 과거 이력 화면 시험이 함께 쓰는 화면. 주문 번호와 사진은 지어낸 것이다. */

import { onTestFinished, vi } from 'vitest';
import detail from '../../../templates/history/row_detail.html?raw';
import table from '../../../templates/history/table.html?raw';
import { plainHtml } from '../support/screen';

export const SCREEN = '.erp-history-mobile-shell';
export const ARROW = '.history-chevron';
export const PHOTO = 'img.lazy-detail-img';
export const OLD_SCRIPT = '__FOMS_HISTORY_BODY_BOUND';
const SWAPPED = 'foms:erp-shell-fragment-swapped';
export const EMPTY = '<div class="erp-history-mobile-empty"></div>';

/** 표의 주문 한 건. 템플릿의 주문 번호 자리와 사진 주소 자리에 값을 넣는다. */
function rowsOf(orderId: number): string {
  const row = /<tbody>[\s\S]*?(<tr[\s\S]*<\/tr>)/.exec(table);
  if (!row?.[1]) throw new Error('표에 주문 줄이 없습니다.');
  const filled = (html: string): string => plainHtml(html
    .replace(/\{\{ o\.id \}\}/g, String(orderId))
    .replace(/\{\{ photo\.view_url \}\}/g, `/photo/${orderId}.jpg`));
  return filled(row[1].replace("{% include 'history/row_detail.html' %}", detail));
}

/** 휴대폰의 주문 카드. */
export function card(orderId: number): string {
  return `<article class="foms-queue-card-v2" data-order-id="${orderId}"></article>`;
}

/** 화면을 문서에 넣는다. 셸이 화면을 갈아 끼울 때처럼 앞 화면은 사라진다. */
export function showScreen(orderIds: number[], phone = '', v2 = true): HTMLElement {
  document.body.innerHTML = `<div class="erp-history-mobile-shell" data-erp-mobile-v2="${v2}">
    <input id="erp-history-search-q"><table><tbody>${orderIds.map(rowsOf).join('')}</tbody></table>${phone}</div>`;
  onTestFinished(() => { document.body.innerHTML = ''; });
  return document.querySelector<HTMLElement>(SCREEN)!;
}

/** 시작 파일을 돌린다. 셸이 화면을 갈아 끼울 때처럼 부를 때마다 처음부터 다시 돈다. */
export async function runScript(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/history/main');
}

/** 문서에 걸어 둔 갈아 끼움 신호를 시험이 끝나면 뗀다. 화면 코드는 탭이 닫힐 때까지 걸어 두므로 다음 시험까지 남는다. */
export function dropListenersAfter(): void {
  const added = vi.spyOn(document, 'addEventListener');
  onTestFinished(() => {
    added.mock.calls.filter(([name]) => name === SWAPPED).forEach(([name, run]) => { document.removeEventListener(name, run); });
    added.mockRestore();
    delete document.documentElement.dataset.historyPhone;
  });
}

/** 새 조각이 들어왔다고 셸이 알리는 신호. */
export function tellSwapped(): void {
  document.dispatchEvent(new CustomEvent(SWAPPED));
}
