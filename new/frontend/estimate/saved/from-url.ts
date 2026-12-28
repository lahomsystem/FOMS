/** 주소에 적힌 견적 · 주문 · 고객명으로 계산기를 연다. 주문 화면 옆에 끼워 열면 고객명이 바뀔 때마다 받아 적는다. */
import { hear } from '../base/leaving';
import { html, setHtml } from '../../shell/html';
import type { Answer } from '../base/answer';
import { textOf } from '../base/answer';
import type { SavedEstimate } from '../base/types';
import { getProducts } from '../state';
import { openSavedEstimate } from './open';
import { loadSidebarEstimates } from './sidebar';

const wait = (ms: number): Promise<void> => new Promise((done) => setTimeout(done, ms));

/** 견적을 열려면 단가를 셈할 제품 목록이 먼저 와 있어야 한다. */
async function productsWithin(ms: number): Promise<boolean> {
  for (let left = ms; left > 0 && !getProducts().length; left -= 100) await wait(100);
  return getProducts().length > 0;
}

function writeCustomerName(customerName: unknown): void {
  const name = String(customerName || '').trim();
  const field = document.querySelector<HTMLInputElement>('#customerName');
  if (!field || field.value === name) return;
  field.value = name;
  for (const type of ['input', 'change']) field.dispatchEvent(new Event(type, { bubbles: true }));
}

function listenOrderPage(): void {
  // 주문 화면은 다른 창이라 이 창에서만 들을 수 있다.
  hear(window, 'message', (event: MessageEvent<{ type?: string; customerName?: unknown } | null>) => {
    if (event.origin !== window.location.origin) return;
    if (event.data?.type === 'foms:wdc:set-customer-name') writeCustomerName(event.data.customerName);
  });
}

function addBackToOrder(orderId: string): void {
  const link = document.createElement('a');
  link.id = 'backToOrderBtn';
  link.className = 'btn btn-secondary ms-2';
  link.href = `/edit/${orderId}`;
  setHtml(link, html`<i class="fas fa-arrow-left"></i> 주문으로 돌아가기`);
  document.getElementById('saveEstimateBtn')?.parentElement?.append(link);
}

async function openById(estimateId: string): Promise<void> {
  const failed = '견적을 불러오는 중 오류가 발생했습니다: ';
  try {
    const response = await fetch(`/api/wdcalculator/estimate/${estimateId}`);
    if (!response.ok) throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    const answer = await response.json() as Answer & { estimate?: SavedEstimate };
    if (!answer.success || !answer.estimate) {
      console.error('견적 로드 실패:', answer);
      alert(failed + (answer.message || '알 수 없는 오류'));
      return;
    }
    if (!await productsWithin(1000)) {
      alert('제품 목록을 불러올 수 없어 견적을 로드할 수 없습니다. 페이지를 새로고침해주세요.');
      return;
    }
    openSavedEstimate(answer.estimate);
    setTimeout(() => void loadSidebarEstimates(), 500);
  } catch (error) {
    console.error('견적 로드 중 오류:', error);
    alert(failed + textOf(error, ''));
  }
}

export function startFromUrl(): void {
  const asked = new URLSearchParams(window.location.search);
  const orderId = asked.get('order_id');
  const estimateId = asked.get('estimate_id');
  writeCustomerName(asked.get('customer_name'));
  listenOrderPage();
  if (orderId && asked.get('embedded') !== '1') addBackToOrder(orderId);
  if (estimateId) void productsWithin(5000).then(() => openById(estimateId));
  else void loadSidebarEstimates();
}
