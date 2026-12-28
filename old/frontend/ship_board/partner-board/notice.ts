/** 협력사 희망 판이 화면 아래에 띄우는 알림 한 줄. */
import { html, setHtml } from '../../shell/html';

let hideTimer: number | undefined;

function hideToast(): void {
  window.clearTimeout(hideTimer);
  document.getElementById('prb-toast')?.remove();
}

interface NoticeOptions {
  /** 이만큼 뒤에 저절로 지운다. 안 적으면 다음 알림이 뜰 때까지 남는다. */
  ms?: number;
  onUndo?: () => void;
}

export function toast(text: string, { ms, onUndo }: NoticeOptions = {}): void {
  hideToast();
  const notice = document.createElement('div');
  notice.className = 'prb-toast';
  notice.id = 'prb-toast';
  notice.setAttribute('role', 'status');
  setHtml(notice, html`<span>${text}</span>${onUndo && html`<button type="button" data-prb-undo>되돌리기</button>`}`);
  // 다른 화면으로 옮겨도 알림은 남으므로 단추에 바로 건다.
  if (onUndo) notice.querySelector('button')?.addEventListener('click', onUndo);
  document.body.append(notice);
  if (ms) hideTimer = window.setTimeout(hideToast, ms);
}
