/** 추가 옵션과 비고를 여러 개 골라 한 번에 줄로 넣는 창. 고르는 도구일 뿐이라 생긴 줄은 한 줄씩 넣은 것과 같다. */
import { hear } from '../base/leaving';
import { appendOptionRow } from '../form/option-rows';
import { addNoteItem } from '../form/notes';
import { commitPicked } from './multi-add-commit';
import { type Mode, noteGroups, optionGroups, type Picked } from './multi-add-model';
import { startCardSync } from './multi-add-sync';
import { createView, renderGroups, showCount, type View } from './multi-add-view';
import { setPanelKind } from './shell';

let view: View | null = null;
let mode: Mode = 'options';
let picked = new Map<string, Picked>();

function isOpen(): boolean {
  return !!view?.panel.classList.contains('is-open');
}

function close(): void {
  if (!view) return;
  view.backdrop.classList.remove('is-open');
  view.panel.classList.remove('is-open');
  document.body.classList.remove('wd-madd-open');
}

function addManualRow(): void {
  if (mode === 'notes') addNoteItem('input');
  else appendOptionRow(document.getElementById('additionalOptionsContainer'), { forceMode: 'input', formatPriceOnInput: false });
}

function confirmPicked(): void {
  if (!picked.size) return;
  commitPicked(mode, Array.from(picked.values()));
  close();
}

function ensureView(): View {
  if (view) return view;
  view = createView({
    close,
    manual: () => {
      addManualRow();
      close();
    },
    confirm: confirmPicked,
  });
  // 창이 하나뿐이라 듣기도 처음 열 때 한 번만 단다.
  hear(document, 'keydown', (event) => {
    if (event.key === 'Escape' && isOpen()) close();
  });
  return view;
}

function open(next: Mode, title: string): void {
  // 빨리 두 번 눌러도 이미 고른 것이 지워지지 않게, 열려 있으면 그대로 둔다.
  if (isOpen()) return;
  const opened = ensureView();
  mode = next;
  const chosen = new Map<string, Picked>();
  picked = chosen;
  opened.title.textContent = title;
  opened.search.value = '';
  renderGroups(opened.body, next === 'options' ? optionGroups() : noteGroups(), chosen, () => showCount(opened, chosen.size));
  showCount(opened, chosen.size);
  opened.backdrop.classList.add('is-open');
  opened.panel.classList.add('is-open');
  setPanelKind(opened.panel, 'wd-madd', 'modal');
  document.body.classList.add('wd-madd-open');
}

/** 열지 못하면 false 를 준다. 그때 부른 쪽은 한 줄씩 넣는다. */
export function openOptionPicker(): boolean {
  if (!isOpen() && !document.getElementById('additionalOptionsContainer')) return false;
  open('options', '추가 옵션 선택');
  return true;
}

export function openNotePicker(): boolean {
  open('notes', '비고 선택');
  return true;
}

export function startMultiAdd(): void {
  startCardSync();
}
