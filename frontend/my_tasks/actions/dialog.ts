/** 처리 창 하나를 띄우고 닫는 일. 새로 만든 창과 도면 작업실에서 빌려 온 창이 함께 쓴다. */
import { type Html, NOTHING, html, setHtml } from '../../shell/html';
import { hideModal, isBigPhotoOpen } from '../../shell/shared-scripts';
import { closeRow } from '../lib/open-row';
import { refreshBoard } from '../lib/board';
import type { Answer, Fields } from './call';
import { hideNotice, showNotice } from './notice';

interface OpensWith {
  show(opener?: HTMLElement): void;
}

export interface Parts {
  title?: Html;
  body: Html;
  /** 아래 오른쪽 단추. */
  submit: Html;
  size: string;
}

export const CANCEL = html`<button type="button" class="btn btn-secondary" data-bs-dismiss="modal">취소</button>`;

export function isDialogOpen(): boolean {
  return document.querySelector('[data-mytask-dialog]') !== null;
}

/** 물음 한 줄짜리 창의 몸. 거절된 까닭은 물음 아래에 나온다. */
export function questionBody(question: string): Html {
  return html`<div class="modal-body mytask-ask">${question}<div class="mytask-err mytask-err--ask" data-mytask-error role="alert"></div></div>`;
}

function headOf(title: Html | undefined): Html {
  if (!title) return NOTHING;
  return html`<div class="modal-header"><h5 class="modal-title">${title}</h5><button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="닫기"></button></div>`;
}

export function makeDialog({ title, body, submit, size }: Parts): HTMLElement {
  const dialog = document.createElement('div');
  dialog.className = 'modal fade';
  dialog.setAttribute('role', 'dialog');
  dialog.setAttribute('aria-modal', 'true');
  setHtml(
    dialog,
    html`<div class="modal-dialog modal-dialog-centered ${size}"><div class="modal-content">
      ${headOf(title)}${body}<div class="modal-footer">${CANCEL}${submit}</div>
    </div></div>`,
  );
  return dialog;
}

function focusFirst(dialog: HTMLElement): void {
  const first = dialog.querySelector<HTMLElement>('[data-first]') ?? dialog.querySelector<HTMLElement>('.btn-close, button');
  first?.focus({ preventScroll: true });
}

/** 바탕은 부트스트랩이 body 끝에 붙인다. 다른 창의 바탕과 층이 달라 이름을 달아 가른다. */
function markBackdrop(): void {
  const backdrops = document.querySelectorAll('body > .modal-backdrop');
  backdrops[backdrops.length - 1]?.classList.add('mytask-backdrop');
}

/** 창을 띄운다. mode 는 빌려 온 창이 무엇으로 열렸는지 읽는 단추다. */
export function openDialog(dialog: HTMLElement, pressed: HTMLElement, mode?: HTMLElement): void {
  hideNotice();
  dialog.setAttribute('data-mytask-dialog', '');
  dialog.dataset.path = window.location.pathname;
  dialog.tabIndex = -1;
  // 같은 이름의 창이 이미 있는 화면(도면 상세)에서도 이 창이 먼저 찾아지도록 맨 앞에 넣는다.
  document.body.prepend(dialog);
  dialog.addEventListener('hide.bs.modal', (event) => {
    // Esc 한 번에 위에 뜬 그림 창과 이 창이 함께 닫히지 않게 한다.
    if (dialog.hasAttribute('data-waiting') || isBigPhotoOpen()) event.preventDefault();
  });
  dialog.addEventListener('shown.bs.modal', () => {
    dialog.dataset.shown = 'true';
    focusFirst(dialog);
  });
  dialog.addEventListener('hidden.bs.modal', () => {
    dialog.remove();
    if (pressed.isConnected) pressed.focus({ preventScroll: true });
  });
  const modal = window.bootstrap?.Modal?.getOrCreateInstance?.(dialog) as OpensWith | undefined;
  modal?.show(mode);
  markBackdrop();
}

/** 다 떠오르기 전에는 부트스트랩이 닫으라는 말을 듣지 않아, 그때는 다 뜬 뒤에 닫는다. */
export function closeDialog(dialog: HTMLElement): void {
  if (dialog.dataset.shown) hideModal(dialog);
  else dialog.addEventListener('shown.bs.modal', () => hideModal(dialog), { once: true });
}

/** 창을 띄운 채 다른 화면으로 갔으면 닫는다. 답을 기다리는 창은 까닭을 알려야 하므로 둔다. */
export function closeIfMoved(): void {
  const dialog = document.querySelector<HTMLElement>('[data-mytask-dialog]');
  if (dialog && dialog.dataset.path !== window.location.pathname && !dialog.hasAttribute('data-waiting')) closeDialog(dialog);
}

/** 처리가 끝났다: 펼친 줄을 접고 목록을 다시 받고 알린다. */
export function finish(text: string): void {
  closeRow();
  void refreshBoard();
  showNotice(text);
}

export function showError(dialog: HTMLElement, text: string): void {
  const box = dialog.querySelector('[data-mytask-error]');
  if (box) box.textContent = text;
  if (text) box?.scrollIntoView({ block: 'nearest' });
}

function setWaiting(dialog: HTMLElement, waiting: boolean): void {
  dialog.toggleAttribute('data-waiting', waiting);
  const content = dialog.querySelector<HTMLElement>('.modal-content');
  if (content) content.inert = waiting;
  const button = dialog.querySelector<HTMLButtonElement>('[data-mytask-submit]');
  if (!button) return;
  button.disabled = waiting;
  if (!waiting) button.focus({ preventScroll: true });
}

/** 한 번만 보낸다. 답이 올 때까지 창을 닫지 못하고, 거절되면 창을 둔 채 까닭을 적는다. */
export async function submit(
  dialog: HTMLElement, ask: () => Promise<Answer>, doneText: string | ((fields: Fields) => string),
): Promise<Answer | null> {
  if (dialog.hasAttribute('data-waiting')) return null;
  showError(dialog, '');
  setWaiting(dialog, true);
  const answer = await ask();
  setWaiting(dialog, false);
  if (answer.ok) {
    closeDialog(dialog);
    finish(typeof doneText === 'string' ? doneText : doneText(answer.fields));
  } else {
    // 보류한 주문이라 물었더니 그냥 닫은 것은 잘못된 일이 아니다.
    showError(dialog, answer.fields.left_as_is ? '' : answer.message);
    if (answer.status === 409) void refreshBoard();
  }
  return answer;
}

export function onSubmit(dialog: HTMLElement, run: () => void): void {
  dialog.querySelector('[data-mytask-submit]')?.addEventListener('click', run);
}

/** 적은 글. 비었으면 창 안에 말하고 그 칸으로 간다. */
export function writtenMemo(dialog: HTMLElement, emptyText: string): string {
  const memo = dialog.querySelector('textarea');
  const text = memo?.value.trim() ?? '';
  if (!text) {
    showError(dialog, emptyText);
    memo?.focus();
  }
  return text;
}
