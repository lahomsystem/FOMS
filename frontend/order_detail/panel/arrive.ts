/** 다른 화면에서 주소에 주문을 적어 보냈을 때 그 주문을 찾아 보인다. */
import { needed } from './needed';

type PageWithCollapse = {
  bootstrap?: { Collapse: new (element: Element, options: { toggle: boolean }) => { show(): void } };
};

function openQuestFold(orderId: string): void {
  const fold = document.getElementById(`quest-collapse-${orderId}`);
  if (!fold) return;
  const { Collapse } = needed((window as unknown as PageWithCollapse).bootstrap, 'bootstrap');
  new Collapse(fold, { toggle: false }).show();
}

function showOrderRow(orderId: string, openQuest: boolean): void {
  const row = document.querySelector(`.erp-main-row[data-order-id="${orderId}"]`);
  if (!row) return;
  row.scrollIntoView({ behavior: 'smooth', block: 'center' });
  row.classList.add('table-info');
  setTimeout(() => row.classList.remove('table-info'), 2500);
  if (openQuest) openQuestFold(orderId);
}

/** 주소에 적힌 주문의 줄로 내려가 잠깐 색을 입힌다. `open_quest` 가 있으면 할 일도 펼친다. */
export function showOrderFromAddress(): void {
  const params = new URLSearchParams(window.location.search);
  const orderId = params.get('focus_order');
  if (!orderId) return;
  const openQuest = params.get('open_quest') === 'true';
  // 목록이 다 그려진 뒤에 내려가야 자리가 맞는다.
  setTimeout(() => showOrderRow(orderId, openQuest), 500);
}

const DRAWING_TABS = new Map([
  ['request', 'requests'],
  ['requests', 'requests'],
  ['file', 'compare'],
  ['files', 'compare'],
  ['compare', 'compare']
]);

/** 도면 창구로 오라는 주소면 도면 작업실로 보낸다. */
export function goToDrawingDesk(): void {
  const params = new URLSearchParams(window.location.search);
  const focus = (params.get('focus') || '').toLowerCase();
  const orderId = (params.get('order_id') || '').trim();
  if (focus !== 'drawing-gateway' || !orderId) return;
  const tab = DRAWING_TABS.get((params.get('tab') || '').toLowerCase()) ?? 'timeline';
  window.location.href = `/erp/drawing-workbench/${orderId}?tab=${tab}`;
}
