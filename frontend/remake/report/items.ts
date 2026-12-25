/** 다시 만들 장을 고르는 목록. */

import { type Html, html, setHtml } from '../../shell/html';
import { find } from './state';

export interface Item {
  ref: string | number;
  name?: string | null;
  spec?: string | null;
}

function labelOf({ name, spec }: Item): string {
  const size = String(spec || '').split(' x ').join(' × ');
  return size ? `${name || ''} (${size})` : String(name || '');
}

function fill(content: Html | Html[]): void {
  const box = find('[data-remake-items]');
  if (box) setHtml(box, html`${content}`);
}

export function drawNote(text: string): void {
  fill(html`<p class="fld-rm-wait">${text}</p>`);
}

export function drawItems(items: Item[]): void {
  if (!items.length) {
    drawNote('이 주문에 고를 장이 없습니다.');
    return;
  }
  fill(items.map((item) => html`
    <label class="fld-rm-item">
      <input type="checkbox" value="${item.ref}" data-remake-item="">
      <span>${labelOf(item)}</span>
    </label>`));
}

export function pickedRefs(): string[] {
  const checked = document.querySelectorAll<HTMLInputElement>('[data-remake-sheet] [data-remake-item]:checked');
  return Array.from(checked, (check) => check.value);
}
