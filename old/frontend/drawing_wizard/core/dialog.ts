/** `<dialog>` 창을 열고 닫기. 창을 띄우는 기능이 없거나 막힌 브라우저에서는 `open` 속성으로 대신한다. */

export function openDialog(dialog: HTMLDialogElement): void {
  if (dialog.showModal) {
    try { dialog.showModal(); } catch (_) { dialog.setAttribute('open', ''); }
  } else {
    dialog.setAttribute('open', '');
  }
}

export function closeDialog(dialog: HTMLDialogElement): void {
  if (dialog.close) {
    try { dialog.close(); } catch (_) { dialog.removeAttribute('open'); }
  } else {
    dialog.removeAttribute('open');
  }
}
