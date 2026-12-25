/** 완료를 취소할지 묻는 창. */
import { stopWhenRemoved } from '../../shell/screen';

/** 창을 연 단추. 닫으면 초점을 돌려준다. */
const openers = new WeakMap<Element, HTMLElement>();

export function openDialog(detail: Element, opener: HTMLElement): void {
  const dialog = detail.querySelector<HTMLElement>('[data-asdone-dialog]');
  if (!dialog) return;
  openers.set(dialog, opener);
  dialog.hidden = false;
  dialog.querySelector<HTMLElement>('[data-asdone-act="keep"]')?.focus();
}

export function closeDialog(dialog: HTMLElement | null): void {
  if (!dialog) return;
  dialog.hidden = true;
  openers.get(dialog)?.focus();
}

/** 창이 열려 있는 동안 Tab 이 창 밖으로 나가지 않게 가둔다. */
function keepInside(event: KeyboardEvent, dialog: HTMLElement): void {
  const buttons = Array.from(dialog.querySelectorAll<HTMLElement>('button:not([disabled])')).filter((button) => !button.hidden);
  const first = buttons[0];
  const last = buttons[buttons.length - 1];
  const current = document.activeElement;
  let next: HTMLElement | undefined;
  if (!dialog.contains(current)) next = first;
  else if (event.shiftKey && current === first) next = last;
  else if (!event.shiftKey && current === last) next = first;
  if (!next) return;
  event.preventDefault();
  next.focus();
}

/** 초점이 화면 밖에 있어도 키를 들어야 하므로 문서에서 듣는다. */
export function bindDialogKeys(root: HTMLElement): void {
  const onKey = (event: KeyboardEvent): void => {
    const dialog = root.querySelector<HTMLElement>('[data-asdone-dialog]:not([hidden])');
    if (!dialog) return;
    if (event.key === 'Escape') closeDialog(dialog);
    else if (event.key === 'Tab') keepInside(event, dialog);
  };
  document.addEventListener('keydown', onKey);
  stopWhenRemoved(root, [() => document.removeEventListener('keydown', onKey)]);
}
