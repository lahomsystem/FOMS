/** 저장해 둔 시공자를 고르는 창과, 이름 줄에서 누르고 적는 동작. */
import {
  buildAsConstructionWorkerRow,
  getConstructionWorkerList,
  loadConstructionWorkerOptions,
  saveConstructionWorkersList,
  syncConstructionWorkerRowState,
} from './installers';
import { closestOf } from './listen';
import { errorText, showFeedback } from './state';

let activeAsConstructionWorkerMenu: HTMLElement | null = null;

function closeAsConstructionWorkerMenu(): void {
  activeAsConstructionWorkerMenu?.remove();
  activeAsConstructionWorkerMenu = null;
}

async function openAsConstructionWorkerMenu(button: HTMLElement, input: HTMLInputElement): Promise<void> {
  closeAsConstructionWorkerMenu();
  try {
    const options = await loadConstructionWorkerOptions();
    if (!options.length) {
      showFeedback('저장된 시공자가 없습니다.', true);
      return;
    }
    const menu = document.createElement('div');
    menu.className = 'as-construction-worker-menu';
    options.forEach((name) => {
      const item = document.createElement('button');
      item.type = 'button';
      item.className = 'as-construction-worker-menu__item';
      item.textContent = name;
      item.addEventListener('click', function () {
        input.value = name;
        closeAsConstructionWorkerMenu();
        const row = input.closest('.as-construction-worker-row');
        const list = getConstructionWorkerList(input);
        if (row) syncConstructionWorkerRowState(row);
        if (list) saveConstructionWorkersList(list).catch(() => {});
      });
      menu.appendChild(item);
    });
    const wrap = button.closest('.as-construction-worker-edit') || button.parentElement;
    if (!wrap) return;
    wrap.appendChild(menu);
    activeAsConstructionWorkerMenu = menu;
  } catch (err) {
    showFeedback('저장된 값 불러오기 실패: ' + errorText(err), true);
  }
}

function closeAsConstructionWorkerAddActions(exceptNode: Node): void {
  document.querySelectorAll('.as-construction-worker-list.show-add-actions').forEach((list) => {
    if (list.contains(exceptNode)) return;
    list.classList.remove('show-add-actions');
  });
}

function focusAsConstructionWorkerInput(row: Element): void {
  const input = row.querySelector<HTMLInputElement>('.as-construction-worker-input');
  if (!input) return;
  input.focus();
  input.select();
}

/** 단추를 누르느라 칸을 벗어난 것은 저장하지 않는다. */
export function onInstallerMouseDown(e: MouseEvent): void {
  if (!closestOf(e, '.as-btn-remove-construction-worker, .as-btn-load-saved-worker')) return;
  const row = closestOf(e, '.as-construction-worker-row');
  if (row) row.dataset.skipBlurSave = '1';
}

export function onInstallerBlur(e: FocusEvent): void {
  const input = closestOf(e, '.as-construction-worker-input');
  if (!input) return;
  const row = input.closest<HTMLElement>('.as-construction-worker-row');
  const list = getConstructionWorkerList(input);
  if (!row || !list) return;
  if (row.dataset.skipBlurSave === '1') {
    row.dataset.skipBlurSave = '';
    return;
  }
  syncConstructionWorkerRowState(row);
  saveConstructionWorkersList(list).catch(() => {});
}

export function onInstallerKey(e: KeyboardEvent): void {
  const input = closestOf(e, '.as-construction-worker-input');
  if (!input || e.key !== 'Enter') return;
  e.preventDefault();
  input.blur();
}

function editName(view: HTMLElement, e: MouseEvent): void {
  const row = view.closest('.as-construction-worker-row');
  if (!row) return;
  e.preventDefault();
  e.stopPropagation();
  row.classList.remove('has-value');
  row.classList.add('editing');
  focusAsConstructionWorkerInput(row);
}

function addName(button: HTMLElement, e: MouseEvent): void {
  const list = getConstructionWorkerList(button);
  if (!list) return;
  e.preventDefault();
  e.stopPropagation();
  const row = buildAsConstructionWorkerRow(list, '', true);
  list.insertBefore(row, button.closest('.as-construction-worker-actions-row'));
  list.classList.remove('show-add-actions');
  focusAsConstructionWorkerInput(row);
}

function showSavedNames(button: HTMLElement, e: MouseEvent): void {
  e.preventDefault();
  const input = button
    .closest('.as-construction-worker-edit')
    ?.querySelector<HTMLInputElement>('.as-construction-worker-input');
  if (input) void openAsConstructionWorkerMenu(button, input);
}

function removeName(button: HTMLElement, e: MouseEvent): void {
  e.preventDefault();
  closeAsConstructionWorkerMenu();
  const list = getConstructionWorkerList(button);
  const row = button.closest('.as-construction-worker-row');
  if (!list || !row) return;
  row.remove();
  saveConstructionWorkersList(list).catch(() => {});
}

/** 빈 곳을 누르면 더하기 단추를 켜고 끈다. */
function toggleAddActions(list: HTMLElement, e: MouseEvent): void {
  e.preventDefault();
  const isOpen = list.classList.contains('show-add-actions');
  closeAsConstructionWorkerAddActions(list);
  list.classList.toggle('show-add-actions', !isOpen);
}

const BUTTONS: [string, (button: HTMLElement, e: MouseEvent) => void][] = [
  ['.as-construction-worker-view', editName],
  ['.as-btn-add-construction-worker', addName],
  ['.as-btn-load-saved-worker', showSavedNames],
  ['.as-btn-remove-construction-worker', removeName],
];

export function onInstallerClick(e: MouseEvent): void {
  for (const [selector, act] of BUTTONS) {
    const button = closestOf(e, selector);
    if (button) {
      act(button, e);
      return;
    }
  }
  const list = closestOf(e, '.as-construction-worker-list');
  if (list && !closestOf(e, 'button, input')) {
    toggleAddActions(list, e);
    return;
  }
  if (!list) closeAsConstructionWorkerMenu();
  closeAsConstructionWorkerAddActions(e.target as Node);
}
