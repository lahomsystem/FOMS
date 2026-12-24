/** 고객에게 보내기 · 고객컨펌 완료. 도면 작업실의 창과 스크립트를 그대로 빌려 쓴다. */
import { html, setHtml } from '../../shell/html';
import { refreshBoard } from '../lib/board';
import { orderNo } from '../lib/parts';
import { confirmSub, drawingName } from '../lib/text';
import type { Confirm } from '../lib/types';
import { borrowedFilesReady } from './borrowed-files';
import { read } from './call';
import { closeDialog, finish, openDialog } from './dialog';
import { showNotice } from './notice';

export type CustomerAct = 'send' | 'resend' | 'confirm';

const DIALOGS: Record<CustomerAct, string> = {
  send: '#dwCustomerSendModal',
  resend: '#dwCustomerSendModal',
  confirm: '#dwCustomerOkModal',
};
const NOT_LOADED = '창을 불러오지 못했습니다. 새로고침한 뒤 다시 눌러 주세요.';

let isLoading = false;

export function isCustomerLoading(): boolean {
  return isLoading;
}

/** 빌려 온 창은 여는 단추를 보고 처음 보내는지 다시 보내는지 가른다. */
function modeButton(act: CustomerAct): HTMLElement {
  const button = document.createElement('button');
  if (act === 'resend') button.setAttribute('data-customer-send-mode', 'again');
  return button;
}

function pickDialog(source: unknown, act: CustomerAct): HTMLElement | null {
  const template = document.createElement('template');
  template.innerHTML = String((source as { html?: string } | null)?.html ?? '');
  return template.content.querySelector<HTMLElement>(DIALOGS[act]);
}

/** 창 안에서 거절당한 채 닫았으면 그새 다른 사람이 처리했을 수 있어 목록을 다시 받는다. */
function refreshIfRefused(dialog: HTMLElement): void {
  const problem = dialog.querySelector('[data-send-error], [data-ok-error]');
  if (problem?.textContent?.trim()) void refreshBoard();
}

/** 빌려 온 창은 보내는 동안 단추를 잠가 초점이 창 밖으로 풀린다. 답이 오면 되돌려야 Esc 로 닫을 수 있다. */
function keepFocusInside(dialog: HTMLElement): void {
  const watcher = new MutationObserver(() => {
    if (!dialog.hasAttribute('data-waiting') && !dialog.contains(document.activeElement)) dialog.focus({ preventScroll: true });
  });
  watcher.observe(dialog, { attributeFilter: ['data-waiting'] });
}

/** 고객컨펌 창은 도면 상세 화면의 것이라 누구 도면인지 적혀 있지 않다. 목록에서 열었으니 맨 위에 적는다. */
function nameOrder(dialog: HTMLElement, { id, name, round }: Confirm): void {
  const line = document.createElement('p');
  line.className = 'mytask-who';
  setHtml(line, html`<b>${name}</b> ${orderNo(id)} · ${drawingName(round)}`);
  dialog.querySelector('.modal-body')?.prepend(line);
}

/** 다시 보내도 되는지 묻는 줄의 앞부분. 도면 작업실은 보낸 기록이 있을 때만 채우므로, 비었으면 목록에 적힌 글을 넣는다. */
function fillSentText(dialog: HTMLElement, row: Confirm): void {
  if (!dialog.dataset.sentText) dialog.dataset.sentText = confirmSub(row);
}

/** 창을 받는 동안 목록을 닫거나 다른 화면으로 갔으면 띄우지 않는다. */
function placeWatcher(root: HTMLElement): () => boolean {
  const { pathname } = window.location;
  return () => window.location.pathname === pathname && root.querySelector('.mytask-sheet, .dwrd-drawer') !== null;
}

async function load(root: HTMLElement, id: number, act: CustomerAct): Promise<HTMLElement | null> {
  const [answer, isReady] = await Promise.all([read(`/api/my-tasks/orders/${id}/dialogs`), borrowedFilesReady(root)]);
  if (!answer.ok) {
    showNotice(answer.message);
    if (answer.status === 409 || answer.status === 404) void refreshBoard();
    return null;
  }
  const dialog = isReady ? pickDialog(answer.fields.data, act) : null;
  if (!dialog) showNotice(NOT_LOADED);
  return dialog;
}

export async function openCustomer(root: HTMLElement, row: Confirm, act: CustomerAct, pressed: HTMLElement): Promise<void> {
  const isStillHere = placeWatcher(root);
  isLoading = true;
  pressed.setAttribute('aria-busy', 'true');
  const dialog = await load(root, row.id, act);
  pressed.removeAttribute('aria-busy');
  isLoading = false;
  if (!dialog || !isStillHere()) return;
  if (act === 'confirm') nameOrder(dialog, row);
  if (act === 'resend') fillSentText(dialog, row);
  dialog.addEventListener('hidden.bs.modal', () => refreshIfRefused(dialog));
  keepFocusInside(dialog);
  // 컨펌 창은 메모 칸에서 시작한다. 제품과 도면을 골라야 하면 그 목록이 휴대폰 자판에 가리지 않게 그대로 둔다.
  if (!dialog.querySelector('[data-ok-scope]')) dialog.querySelector('#dw-ok-note')?.setAttribute('data-first', '');
  openDialog(dialog, pressed, modeButton(act));
}

/** 끝남 신호. 도면 작업실의 창도 같은 신호를 보내므로 우리가 띄운 창의 것만 받는다. */
export function followCustomerDone(): void {
  document.addEventListener('foms:drawing-customer-done', (event) => {
    const { target } = event;
    const dialog = target instanceof Element ? target.closest<HTMLElement>('[data-mytask-dialog]') : null;
    if (!dialog) return;
    event.preventDefault();
    closeDialog(dialog);
    finish((event as CustomEvent<{ message?: string }>).detail?.message ?? '');
  });
}
