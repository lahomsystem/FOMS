/** 표의 칸을 눌러 그 자리에서 고친다. */

import { html, setHtml } from '../../shell/html';
import type { Html } from '../../shell/html';
import { saveCell } from './cell-save';
import type { EditedCell } from './cell-save';
import { closeManagerPicker, openManagerPicker } from './manager-picker';
import type { Managers } from './managers';

type Editor = { input: HTMLInputElement; pickerOpen: boolean; finish: (value: string | null) => void; stopWaiting: () => void };

const BLUR_WAIT_MS = 200;

/** 누른 자리가 고칠 수 있는 칸이면 그 칸을 읽는다. */
function readCell(target: Element): EditedCell | null {
  const cell = target.closest<HTMLElement>('td.editable-cell');
  const row = cell?.closest<HTMLElement>('tr.measurement-row');
  if (!cell || !row || target.closest('input, button, a') || cell.querySelector('input')) return null;

  const { orderId = '', isErp, manualRow } = row.dataset;
  const field = cell.dataset.field ?? '';
  const edited = {
    cell, row, field, orderId, isErp: isErp === 'true', isManual: manualRow === 'true', current: (cell.textContent || '').trim()
  };
  return edited.isManual || edited.isErp || field === 'manager' ? edited : null;
}

/** 단추를 누르면 칸이 먼저 닫히지 않게 누르는 순간 움직인다. 키보드로 누르면 click 만 온다. */
function iconButton(title: string, icon: Html, act: () => void): HTMLButtonElement {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'measurement-manager-editor__icon-btn';
  button.title = title;
  setHtml(button, icon);

  let handledByPointer = false;
  const run = (event: Event): void => {
    event.preventDefault();
    event.stopPropagation();
    act();
  };
  button.addEventListener('pointerdown', (event) => {
    handledByPointer = true;
    run(event);
  });
  button.addEventListener('click', (event) => {
    if (!handledByPointer) run(event);
    handledByPointer = false;
  });
  return button;
}

/** 담당자 칸에는 지우기 단추와 저장된 이름을 고르는 단추를 붙인다. */
function managerEditor(editor: Editor, managers: Managers): HTMLElement {
  const { input } = editor;
  const wrap = document.createElement('div');
  wrap.className = 'measurement-manager-editor';

  const clear = iconButton('담당자 지우기', html`<i class="fas fa-times"></i>`, () => { editor.finish(''); });
  clear.dataset.managerAction = 'clear';
  const list = iconButton('저장된 담당자 불러오기', html`<i class="fas fa-list"></i>`, () => {
    editor.stopWaiting();
    editor.pickerOpen = true;
    if (!managers.names.length) {
      closeManagerPicker();
      if (managers.loaded) window.alert('저장된 담당자 목록이 없습니다. 출고 설정에서 추가해 주세요.');
      return;
    }
    openManagerPicker({
      names: managers.names, anchor: list, editor: wrap, onSelect: editor.finish,
      onDismiss: () => { editor.finish(input.value.trim()); }
    });
  });

  const syncClear = (): void => { clear.disabled = !input.value.trim(); };
  input.addEventListener('input', syncClear);
  syncClear();
  wrap.append(input, clear, list);
  return wrap;
}

function listenKeys({ input, finish }: Editor): void {
  input.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== 'Escape') return;
    event.preventDefault();
    finish(event.key === 'Enter' ? input.value.trim() : null);
  });
}

function fill(cell: HTMLElement, nodes: Node[]): void {
  cell.textContent = '';
  cell.append(...nodes);
}

function openEditor(edited: EditedCell, managers: Managers, resort: (row: HTMLElement) => void): void {
  const { cell, current } = edited;
  const before = Array.from(cell.childNodes);
  const input = document.createElement('input');
  input.type = 'text';
  input.value = current === '-' ? '' : current;
  input.className = 'measurement-manager-editor__input';

  let done = false;
  let blurTimer = 0;
  const putBack = (): void => { fill(cell, before); };
  const editor: Editor = {
    input,
    pickerOpen: false,
    stopWaiting: () => { window.clearTimeout(blurTimer); },
    /** 고치기를 끝낸다. `null` 이면 저장하지 않고 되돌린다. */
    finish: (value) => {
      if (done) return;
      done = true;
      editor.stopWaiting();
      closeManagerPicker();
      if (value === null) putBack();
      else void saveCell(edited, value, putBack, resort);
    }
  };

  fill(cell, [edited.field === 'manager' ? managerEditor(editor, managers) : input]);
  input.focus();
  input.select();
  listenKeys(editor);
  input.addEventListener('blur', () => {
    blurTimer = window.setTimeout(() => {
      if (!editor.pickerOpen) editor.finish(input.value.trim());
    }, BLUR_WAIT_MS);
  });
}

export function startCellEdit(tbody: HTMLElement, managers: Managers, resort: (row: HTMLElement) => void): void {
  tbody.addEventListener('click', (event) => {
    const edited = readCell(event.target as Element);
    if (edited) openEditor(edited, managers, resort);
  });
}
