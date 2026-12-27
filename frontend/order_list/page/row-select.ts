/** 주문 줄을 고른다. 줄을 누르거나, 줄의 네모를 누르거나, 맨 위 네모로 한꺼번에 고른다. */

const CHECKBOX = 'input.order-checkbox';
/** 줄 안에서 따로 하는 일이 있어, 눌러도 줄을 고르지 않는 자리. */
const OWN_JOB = 'a, button, .btn, .toggle-options, .toggle-notes';

function updateSelectAll(): void {
  const selectAll = document.querySelector<HTMLInputElement>('#select-all');
  if (!selectAll) return;
  const boxes = Array.from(document.querySelectorAll<HTMLInputElement>(CHECKBOX));
  const checked = boxes.filter((box) => box.checked).length;
  selectAll.checked = checked > 0 && checked === boxes.length;
  selectAll.indeterminate = checked > 0 && checked < boxes.length;
}

function selectEvery(checked: boolean): void {
  document.querySelectorAll<HTMLInputElement>('.order-checkbox').forEach((box) => { box.checked = checked; });
  document.querySelectorAll('tbody tr').forEach((row) => row.classList.toggle('selected', checked));
}

function onRowClick(row: HTMLElement, target: EventTarget | null): void {
  if (!(target instanceof Element) || target.matches('input[type="checkbox"]') || target.closest(OWN_JOB)) return;
  const box = row.querySelector<HTMLInputElement>(CHECKBOX);
  if (!box) return;
  box.checked = !box.checked;
  row.classList.toggle('selected', box.checked);
  updateSelectAll();
}

/** 문서에 거는 듣기. 탭에서 한 번만 부른다. */
export function listenForCheckboxes(): void {
  document.addEventListener('change', ({ target }) => { // perf-ok: 시작 파일이 listenOnce 로 탭마다 한 번만 부른다
    if (!(target instanceof HTMLInputElement) || !target.matches(CHECKBOX)) return;
    target.closest('tr')?.classList.toggle('selected', target.checked);
    updateSelectAll();
  });
}

/** 화면을 갈아 끼울 때마다 새 줄에 건다. */
export function startRowSelect(): void {
  const selectAll = document.querySelector<HTMLInputElement>('#select-all');
  selectAll?.addEventListener('click', () => selectEvery(selectAll.checked));
  document.querySelectorAll<HTMLElement>('tbody tr').forEach((row) => {
    row.addEventListener('click', (event) => onRowClick(row, event.target));
    row.style.cursor = 'pointer';
  });
  document.querySelectorAll('.order-checkbox:checked').forEach((box) => box.closest('tr')?.classList.add('selected'));
}
