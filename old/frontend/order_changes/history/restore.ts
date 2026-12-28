/** 바뀐 칸 하나를 예전 값으로 되돌린다. */
import { ask } from '../../shell/hub';

export interface Change {
  id?: number | string;
  text: string;
  item?: string | null;
  first_fill?: boolean;
  restorable?: boolean;
  reason?: string;
}

export interface ServerAnswer<T> {
  success?: boolean;
  error?: string;
  data?: T;
}

/** 열려 있는 이력 화면 하나. */
export interface HistoryView {
  orderId: string | undefined;
  /** 되돌린 뒤 이력을 다시 읽는다. */
  reload: () => void;
}

/** 답을 읽는다. 성공이 아니면 서버가 준 까닭(없으면 `fallback`)으로 던진다. */
export function readAnswer<T>(request: Promise<Response>, fallback: string): Promise<T> {
  return request
    .then(function (response) { return response.json(); })
    .then(function (payload: ServerAnswer<T>) {
      if (!payload || payload.success !== true) {
        throw new Error((payload && payload.error) || fallback);
      }
      return payload.data as T;
    });
}

/** 되돌리기 요청 경로(요청 본문에 경로·값을 싣지 않는다). */
function restoreUrl(view: HistoryView, changeId: number | string) {
  // 주문 번호가 없으면 되돌리기 단추를 붙이지 않으므로 여기서는 늘 있다.
  return '/api/orders/' + encodeURIComponent(view.orderId!) +
    '/field-changes/' + encodeURIComponent(changeId) + '/restore';
}

/** 되돌리기 버튼(또는 불가 사유)을 변경 1줄에 붙인다. */
export function appendRestoreControl(view: HistoryView, item: HTMLElement, change: Change): void {
  if (!change.id || !view.orderId) return;
  if (!change.restorable) {
    if (!change.reason) return;
    const note = document.createElement('span');
    note.className = 'foms-change-restore-note text-muted small';
    note.textContent = ' (' + change.reason + ')';
    item.appendChild(note);
    return;
  }
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'btn btn-sm btn-outline-secondary ms-2';
  button.textContent = '되돌리기';
  button.addEventListener('click', function () {
    openRestoreForm(view, item, button, change);
  });
  item.appendChild(button);
}

function formButton(className: string, label: string): HTMLButtonElement {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = className;
  button.textContent = label;
  return button;
}

function reasonInput(): HTMLInputElement {
  const input = document.createElement('input');
  input.type = 'text';
  input.className = 'form-control form-control-sm';
  input.placeholder = '되돌리기 사유 (필수)';
  input.maxLength = 200;
  return input;
}

/** 사유 입력 줄을 펼친다(모달 없이 그 자리에서 — 어떤 변경인지 눈에서 안 놓치게). */
function openRestoreForm(view: HistoryView, item: HTMLElement, button: HTMLButtonElement, change: Change) {
  if (item.querySelector('[data-role="restore-form"]')) return;
  button.disabled = true;

  const form = document.createElement('div');
  form.className = 'foms-change-restore-form mt-1';
  form.dataset.role = 'restore-form';

  const input = reasonInput();
  const confirm = formButton('btn btn-sm btn-primary mt-1 me-1', '되돌리기 실행');
  const cancel = formButton('btn btn-sm btn-outline-secondary mt-1', '취소');

  const status = document.createElement('div');
  status.className = 'text-danger small';

  cancel.addEventListener('click', function () {
    form.remove();
    button.disabled = false;
  });
  confirm.addEventListener('click', function () {
    const reason = (input.value || '').trim();
    if (!reason) {
      status.textContent = '사유를 입력해주세요.';
      input.focus();
      return;
    }
    confirm.disabled = true;
    status.className = 'text-muted small';
    status.textContent = '되돌리는 중...';
    submitRestore(view, change.id!, reason, status, confirm); // 번호 없는 줄에는 단추가 없다
  });

  form.appendChild(input);
  form.appendChild(confirm);
  form.appendChild(cancel);
  form.appendChild(status);
  item.appendChild(form);
  input.focus();
}

/** 되돌리기를 실행하고, 성공하면 이력을 다시 읽는다(방금 만든 기록까지 보이게). */
function submitRestore(view: HistoryView, changeId: number | string, reason: string, status: HTMLElement, confirmButton: HTMLButtonElement) {
  const csrfToken = ask<() => string>('fomsCsrfToken');
  const request = fetch(restoreUrl(view, changeId), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
      'X-CSRFToken': csrfToken ? csrfToken() : ''
    },
    body: JSON.stringify({ reason: reason })
  });
  readAnswer(request, '되돌리지 못했습니다.')
    .then(function () {
      view.reload();
    })
    .catch(function (error: Error) {
      confirmButton.disabled = false;
      status.className = 'text-danger small';
      status.textContent = error.message;
    });
}
