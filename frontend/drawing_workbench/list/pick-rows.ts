/** 목록에서 주문을 고르고, 고른 수를 묶음 막대에 보인다. */

function orderBoxes(): NodeListOf<HTMLInputElement> {
  return document.querySelectorAll<HTMLInputElement>('.order-checkbox');
}

/** `모두 고르기` 칸을 끈다. 주문이 없는 화면에는 이 칸이 없다. */
function uncheckSelectAll(): void {
  const selectAll = document.getElementById('select-all') as HTMLInputElement | null;
  if (selectAll) selectAll.checked = false;
}

/** 고른 주문이 있으면 막대를 보이고, 없으면 감춘다. */
export function updateBatchBar(): void {
  const count = getSelectedOrderIds().length;
  const bar = document.getElementById('batch-action-bar');
  const countSpan = document.getElementById('selected-count');
  if (!bar || !countSpan) return;
  if (count > 0) {
    bar.classList.remove('d-none');
    bar.classList.add('d-flex');
    countSpan.textContent = String(count);
    return;
  }
  bar.classList.remove('d-flex');
  bar.classList.add('d-none');
  uncheckSelectAll();
}

export function toggleSelectAll(checkbox: HTMLInputElement): void {
  orderBoxes().forEach((box) => { box.checked = checkbox.checked; });
  updateBatchBar();
}

export function clearAllSelections(): void {
  orderBoxes().forEach((box) => { box.checked = false; });
  uncheckSelectAll();
  updateBatchBar();
}

export function getSelectedOrderIds(): number[] {
  return Array.from(document.querySelectorAll<HTMLInputElement>('.order-checkbox:checked'), (box) => parseInt(box.value, 10));
}
