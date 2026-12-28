/** 첫 화면 카드의 체크리스트 한 줄. */
import { countText, listIn } from './lists';

export function drawLines(): void {
  for (const line of document.querySelectorAll<HTMLElement>('[data-cl-line]')) {
    const list = listIn(line), text = line.querySelector('[data-cl-line-text]');
    if (!list || !text) continue;
    text.textContent = `시공 체크리스트 · ${countText(list.total, list.done)}`;
    line.classList.toggle('all', list.done === list.total);
  }
}
