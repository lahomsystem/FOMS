/** 처리한 뒤 잠깐 보이는 알림 글. 창 위에 뜨고, 다른 처리 창을 열면 바로 사라진다. */

const SHOWN_MS = 3600;

let box: HTMLElement | null = null;
let timer = 0;

function noticeBox(): HTMLElement {
  if (box?.isConnected) return box;
  box = document.createElement('div');
  box.className = 'mytask-toast';
  box.setAttribute('role', 'status');
  document.body.append(box);
  return box;
}

export function showNotice(text: string): void {
  if (!text) return;
  const shown = noticeBox();
  shown.textContent = text;
  shown.hidden = false;
  window.clearTimeout(timer);
  timer = window.setTimeout(hideNotice, SHOWN_MS);
}

export function hideNotice(): void {
  if (box) box.hidden = true;
}
