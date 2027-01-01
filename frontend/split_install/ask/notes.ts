/** 제품의 시공일 칸 아래에 몇 차인지 적고, 뒷날 시공하는 제품의 칸을 연한 청록으로 칠한다. */
import type { OrderSplit, Product } from './types';

const FIELD = '[data-erp="construction_date"]';
const NOTE = 'spl-note';

let watching: MutationObserver | null = null;

function rowOf(list: Element, { ref }: Product): HTMLElement | null {
  const rows = [...list.querySelectorAll<HTMLElement>('.erp-item-row')];
  return rows.find((row) => (ref.startsWith('idx:') ? `idx:${row.dataset.itemIndex}` : row.dataset.itemUid) === ref) ?? null;
}

/** 직원이 날짜를 고쳤으면 저장하기 전까지는 몇 차인지 알 수 없어 글을 걷는다. */
function write(field: HTMLInputElement, text: string, isLater: boolean): void {
  const place = field.parentElement;
  if (!place) return;
  field.dataset.splDay ??= field.value;
  const isKept = field.dataset.splDay === field.value;
  place.classList.toggle('is-later-round', isLater && isKept);
  const shown = place.querySelector(`.${NOTE}`);
  const words = isKept ? text : '';
  if ((shown?.textContent ?? '') === words) return;
  shown?.remove();
  if (!words) return;
  const note = document.createElement('small');
  note.className = NOTE;
  note.textContent = words;
  place.append(note);
}

function writeAll(list: Element, split: OrderSplit): void {
  for (const round of split.rounds) {
    for (const product of round.products) {
      const field = rowOf(list, product)?.querySelector<HTMLInputElement>(FIELD);
      if (field) write(field, split.ask ? '' : product.note, round.no > 1);
    }
  }
}

/** 제품 줄은 주문을 다시 읽거나 항목을 더할 때마다 새로 그려지므로 지켜보다가 다시 적는다. */
export function showNotes(split: OrderSplit): void {
  watching?.disconnect();
  const list = document.querySelector<HTMLElement>('#erp-items');
  if (!list) return;
  const draw = (): void => writeAll(list, split);
  draw();
  watching = new MutationObserver(draw);
  watching.observe(list, { childList: true, subtree: true });
  list.onchange = draw;
}
