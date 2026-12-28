/** AS 접수 작은 창: 고칠 것을 적어 보낸다. */
import { html, setHtml, type Html } from '../../shell/html';
import { announceChange } from './screen-life';
import { toast } from '../../shell/shared-scripts';
import type { Order } from './types';

function sheetBody(order: Order): Html {
  return html`<form class="foms-cmp-sheet__panel" novalidate>
    <h2 class="foms-cmp-sheet__title">AS 접수</h2>
    <div class="foms-cmp-sheet__who">${order.customer_name} · #${order.id}</div>
    <textarea name="as_content" placeholder="고칠 것을 적어 주세요" aria-label="고칠 것"></textarea>
    <p class="foms-cmp-sheet__msg" data-sheet-msg hidden></p>
    <div class="foms-cmp-actions">
      <button type="button" class="foms-cmp-btn" data-sheet-cancel>취소</button>
      <button type="submit" class="foms-cmp-btn is-as">접수</button>
    </div>
  </form>`;
}

export function closeAsSheets(): void {
  document.querySelectorAll('.foms-cmp-sheet').forEach((sheet) => sheet.remove());
}

export function openAsSheet(order: Order | null): void {
  if (!order) return;
  closeAsSheets();
  const sheet = document.createElement('div');
  sheet.className = 'foms-cmp foms-cmp-sheet';
  sheet.setAttribute('role', 'dialog');
  sheet.setAttribute('aria-modal', 'true');
  sheet.setAttribute('aria-label', 'AS 접수');
  setHtml(sheet, sheetBody(order));
  document.body.appendChild(sheet);
  sheet.querySelector('textarea')?.focus();
  sheet.addEventListener('click', (event) => {
    const target = event.target as Element;
    if (target === sheet || target.closest('[data-sheet-cancel]')) sheet.remove();
  });
  sheet.addEventListener('submit', (event) => {
    event.preventDefault();
    void submit(sheet, order.id);
  });
}

function showMessage(sheet: HTMLElement, text: string): void {
  const message = sheet.querySelector<HTMLElement>('[data-sheet-msg]');
  if (!message) return;
  message.textContent = text;
  message.hidden = false;
}

async function submit(sheet: HTMLElement, orderId: number): Promise<void> {
  const area = sheet.querySelector('textarea');
  const button = sheet.querySelector<HTMLButtonElement>('[type="submit"]');
  if (!area || !button) return;
  const content = area.value.trim();
  if (!content) {
    showMessage(sheet, '고칠 것을 적어 주세요.');
    area.focus();
    return;
  }
  button.disabled = true;
  try {
    await registerAs(orderId, content);
    sheet.remove();
    toast('AS 를 접수했습니다');
    await announceChange();
  } catch (error) {
    showMessage(sheet, (error as Error).message || '네트워크 문제로 접수하지 못했습니다.');
  } finally {
    button.disabled = false;
  }
}

async function registerAs(orderId: number, content: string): Promise<void> {
  const response = await fetch(`/api/orders/${encodeURIComponent(orderId)}/as/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'same-origin',
    body: JSON.stringify({ as_content: content, source_screen: 'erp_completion_dashboard' }),
  });
  const result = await response.json();
  if (!result?.success) throw new Error(result?.message || result?.error || 'AS 접수를 하지 못했습니다.');
}
