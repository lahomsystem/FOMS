/** 승인 대기의 다른 보기(다시 확인 · 배운 것)가 함께 쓰는 줄 처리. */

import { setStatus, type Reply } from '../shell/dom';

/** 왼쪽 길잡이에서 그 보기의 수([data-ds-count])를 모두 바꾼다. */
export function setViewCount(view: string, n: number): void {
  document.querySelectorAll('[data-ds-count="' + view + '"]').forEach(function (node) {
    node.textContent = String(n);
  });
}

/** 줄에서 누른 것. */
export interface Sent {
  row: Element;
  pressed: HTMLButtonElement;
  status: Element | null;
}

/** 보낸 답을 줄에 적는다 — 됐으면 잠깐 뒤 목록을 다시 읽고, 안 됐으면 단추를 다시 살린다. */
export function settleRow(res: Reply<{ message: string }>, sent: Sent, reload: () => void): void {
  if (!res.ok) {
    sent.pressed.disabled = false;
    setStatus(sent.status, res.error, 'error');
    return;
  }
  setStatus(sent.status, res.data.message);
  sent.row.classList.add('is-done');
  window.setTimeout(reload, 600);
}
