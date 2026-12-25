/** 저장해 둔 시공자를 고르는 창과, 이름 줄에서 누르고 적는 동작. */
import {
  buildAsConstructionWorkerRow,
  getConstructionWorkerList,
  loadConstructionWorkerOptions,
  saveConstructionWorkersList,
  syncConstructionWorkerRowState,
} from './installers';
import { showFeedback } from './state';

let activeAsConstructionWorkerMenu = null;

function closeAsConstructionWorkerMenu() {
  if (activeAsConstructionWorkerMenu) {
    activeAsConstructionWorkerMenu.remove();
    activeAsConstructionWorkerMenu = null;
  }
}

async function openAsConstructionWorkerMenu(button, input) {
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
    showFeedback('저장된 값 불러오기 실패: ' + String(err?.message || err || ''), true);
  }
}

function closeAsConstructionWorkerAddActions(exceptNode) {
  document.querySelectorAll('.as-construction-worker-list.show-add-actions').forEach((list) => {
    if (exceptNode && list.contains(exceptNode)) return;
    list.classList.remove('show-add-actions');
  });
}

function focusAsConstructionWorkerInput(row) {
  const input = row && row.querySelector('.as-construction-worker-input');
  if (!input) return;
  input.focus();
  try {
    input.select();
  } catch (err) {
    // Selection can fail in older browsers while focus still succeeds.
  }
}

function onInstallerMouseDown(e) {
  if (!e.target.closest('.as-btn-remove-construction-worker, .as-btn-load-saved-worker')) return;
  const row = e.target.closest('.as-construction-worker-row');
  if (row) row.dataset.skipBlurSave = '1';
}

function onInstallerBlur(e) {
  const input = e.target && e.target.closest('.as-construction-worker-input');
  if (!input) return;
  const row = input.closest('.as-construction-worker-row');
  const list = getConstructionWorkerList(input);
  if (!row || !list) return;
  if (row.dataset.skipBlurSave === '1') {
    row.dataset.skipBlurSave = '';
    return;
  }
  syncConstructionWorkerRowState(row);
  saveConstructionWorkersList(list).catch(() => {});
}

function onInstallerKey(e) {
  const input = e.target && e.target.closest('.as-construction-worker-input');
  if (!input || e.key !== 'Enter') return;
  e.preventDefault();
  input.blur();
}

function onInstallerClick(e) {
  const view = e.target && e.target.closest('.as-construction-worker-view');
  if (view) {
    const row = view.closest('.as-construction-worker-row');
    if (!row) return;
    e.preventDefault();
    e.stopPropagation();
    row.classList.remove('has-value');
    row.classList.add('editing');
    focusAsConstructionWorkerInput(row);
    return;
  }

  const addBtn = e.target && e.target.closest('.as-btn-add-construction-worker');
  if (addBtn) {
    const list = getConstructionWorkerList(addBtn);
    if (!list) return;
    e.preventDefault();
    e.stopPropagation();
    const row = buildAsConstructionWorkerRow(list, '', true);
    const actionsRow = addBtn.closest('.as-construction-worker-actions-row');
    list.insertBefore(row, actionsRow || null);
    list.classList.remove('show-add-actions');
    focusAsConstructionWorkerInput(row);
    return;
  }

  const loadBtn = e.target && e.target.closest('.as-btn-load-saved-worker');
  if (loadBtn) {
    e.preventDefault();
    const wrap = loadBtn.closest('.as-construction-worker-edit');
    const input = wrap ? wrap.querySelector('.as-construction-worker-input') : null;
    if (input) openAsConstructionWorkerMenu(loadBtn, input);
    return;
  }

  const removeBtn = e.target && e.target.closest('.as-btn-remove-construction-worker');
  if (removeBtn) {
    e.preventDefault();
    closeAsConstructionWorkerMenu();
    const list = getConstructionWorkerList(removeBtn);
    const row = removeBtn.closest('.as-construction-worker-row');
    if (!list || !row) return;
    row.remove();
    saveConstructionWorkersList(list).catch(() => {});
    return;
  }

  const list = e.target && e.target.closest('.as-construction-worker-list');
  if (list && !e.target.closest('button, input')) {
    e.preventDefault();
    const isOpen = list.classList.contains('show-add-actions');
    closeAsConstructionWorkerAddActions(list);
    list.classList.toggle('show-add-actions', !isOpen);
    return;
  }

  if (activeAsConstructionWorkerMenu && !e.target.closest('.as-construction-worker-list')) {
    closeAsConstructionWorkerMenu();
  }
  closeAsConstructionWorkerAddActions(e.target);
}
