/** 붙여넣기 · 복사 · 잘라내기. */
import {
  copySelectedToClip,
  insertPlainText,
  insertStyledRuns,
  isOwnClip,
  pasteClipObjects,
  pastePlainTextAsObject,
  rememberStyledSelection,
  styledClip,
} from './clipboard';
import { syncEditable, type FormCell } from './form';
import { recordUndo } from './history';
import { addImagesFromFiles } from './image-add';
import { canSave } from './load';
import { deleteSelected } from './object-actions';
import { wiz } from './state';
import { editCtx, selectionInside } from './text-edit';

function isTextBox(el: Element | null): boolean { return !!el && (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT'); }

/** 양식 칸이나 고치고 있는 글에 글자로 붙여 넣는다. 이 화면에서 복사한 글이면 고른 색과 굵기를 살린다. */
function pasteIntoText(cell: FormCell, text: string): void {
  if (editCtx && cell === editCtx.area && styledClip && styledClip.text === text) { insertStyledRuns(styledClip.runs); }
  else { insertPlainText(text); }
  if (!cell.getAttribute('data-dws-form-key')) { return; }
  if (!cell._dwsPushed) { recordUndo(); cell._dwsPushed = true; }
  syncEditable(cell);
}

/** 붙여 넣은 그림 파일들. 복사한 데에 따라 `items` 가 비고 `files` 만 차 있기도 하다. */
function pastedImages(cd: DataTransfer): File[] {
  const items = Array.from(cd.items || [])
    .filter(function (one) { return one.kind === 'file' && !!one.type && one.type.indexOf('image') === 0; })
    .map(function (one) { return one.getAsFile(); })
    .filter(function (file) { return file !== null; });
  return items.length ? items : Array.from(cd.files || []).filter(function (file) { return !!file && !!file.type && file.type.indexOf('image') === 0; });
}

/** 글을 적는 중이면 그 자리에, 아니면 도면에 붙여 넣는다. 도면에서는 이 화면에서 복사한 것 · 그림 · 글 차례로 본다. */
export function onPaste(e: ClipboardEvent): void {
  const ae = document.activeElement as FormCell | null, cd = e.clipboardData;
  if (!canSave || isTextBox(ae) || !cd) { return; }
  if (ae && ae.isContentEditable) {
    e.preventDefault();
    pasteIntoText(ae, cd.getData('text/plain'));
    return;
  }
  const images = pastedImages(cd);
  if (isOwnClip(cd)) { e.preventDefault(); pasteClipObjects(); return; }
  if (images.length) { e.preventDefault(); addImagesFromFiles(images); return; }
  const text = cd.getData('text/plain');
  if (text && text.trim()) { e.preventDefault(); pastePlainTextAsObject(text); }
}

/** 화면의 글자를 끌어 골라 두었는지. */
function hasPickedText(): boolean {
  const sel = window.getSelection();
  return !!sel && !sel.isCollapsed && !!String(sel).trim();
}

/** 글을 적는 칸에 커서가 있는지. */
function isWriting(): boolean {
  const ae = document.activeElement as HTMLElement | null;
  return isTextBox(ae) || !!ae?.isContentEditable;
}

/** 고른 것을 복사하거나 잘라 낸다. 글을 적는 중이거나 화면의 글자를 골랐으면 브라우저가 하던 대로 둔다. */
export function onCopyCut(e: ClipboardEvent, isCut: boolean): void {
  if (editCtx && selectionInside(editCtx.area)) { rememberStyledSelection(); return; }
  const cd = e.clipboardData;
  if (!wiz.selectedIds.length || isWriting() || hasPickedText()) { return; }
  if (!cd || !copySelectedToClip(cd)) { return; }
  e.preventDefault();
  if (isCut) { deleteSelected(); }
}
