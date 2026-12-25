/** 태블릿과 함께 쓰는 세부 글을 PC 에 맞게 고친다. */
import type { Html } from '../../shell/html';
import { html, setHtml } from '../../shell/html';
import { serverPart } from '../lib/server-part';
import { make } from './drawer';

async function copyText(button: HTMLElement, text: string): Promise<void> {
  try {
    await navigator.clipboard.writeText(text);
    button.textContent = '복사됨';
  } catch (error) {
    console.error('[pc-ship-sheet] 복사 실패:', error);
    button.textContent = '복사 실패';
  }
}

/** PC 로는 전화를 걸지 못하므로 번호를 복사하게 한다. */
function copyInstead(call: HTMLAnchorElement): void {
  const phone = call.getAttribute('href')?.slice('tel:'.length) ?? '';
  const button = make('button', call.className, '복사');
  button.type = 'button';
  button.addEventListener('click', () => void copyText(button, phone));
  call.replaceWith(button);
}

/** 표의 현장 메모는 여러 줄과 색이 있다. 한 줄 칸에서 고치면 잃으므로 읽기만 하게 한다. */
function readOnlyMemo(input: HTMLInputElement): void {
  const text = make('div', 'foms-ship-sheet__text', input.value.trim() || '-');
  input.replaceWith(text);
  text.after(make('p', 'foms-ship-sheet__hint', '현장 메모는 표에서 고쳐요'));
}

const muted = (text: string): Html => html`<p class="foms-ship-sheet__muted">${text}</p>`;

/** AS 기록을 받아 넣는다. 청구 칸은 출고에서 보이지 않는다. */
async function loadAsLog(box: HTMLElement): Promise<void> {
  const url = box.getAttribute('data-ship-as-log-url');
  if (!url) return;
  try {
    const response = await fetch(url, { credentials: 'same-origin', headers: { 'X-Requested-With': 'foms-ship-sheet' } });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const log = await serverPart(response);
    if (!box.isConnected) return;
    setHtml(box, log);
    for (const billing of box.querySelectorAll('.as-rchart-field--billing, .as-billing-state')) billing.remove();
    if (!box.querySelector('.as-rchart')) setHtml(box, muted('AS 기록이 없어요'));
  } catch (error) {
    console.error('[pc-ship-sheet] AS 기록 불러오기 실패:', error);
    if (box.isConnected) setHtml(box, muted('AS 기록을 못 불러왔어요'));
  }
}

export function fitForPc(body: HTMLElement): void {
  body.querySelectorAll<HTMLAnchorElement>('a[href^="tel:"]').forEach(copyInstead);
  body.querySelectorAll<HTMLInputElement>('input[data-tablet-assign-memo]').forEach(readOnlyMemo);
  const box = body.querySelector<HTMLElement>('[data-ship-as-log-url]');
  if (box) void loadAsLog(box);
}
