/** 접수 창에서 지금 고른 것과, 창 안의 자리 찾기. */

export interface Picked {
  id: string;
  file: File;
  /** 미리 보기 주소. 동영상이면 비어 있다. */
  url: string;
}

interface State {
  orderId: string;
  reason: string;
  /** 나머지 장은 설치했는지. */
  rest: boolean;
  files: Picked[];
  busy: boolean;
  /** 같은 내용을 다시 보낼 때 쓰는 열쇠. 내용을 고치면 비운다. */
  key: string;
  opener: HTMLElement | null;
}

export const state: State = { orderId: '', reason: '', rest: true, files: [], busy: false, key: '', opener: null };

let made = 0;

/** 사진 표시와 접수 열쇠에 붙이는 번호. */
export function nextNumber(): number {
  made += 1;
  return made;
}

export function sheet(): HTMLElement | null {
  return document.querySelector<HTMLElement>('[data-remake-sheet]');
}

export function find<E extends HTMLElement>(selector: string): E | null {
  return sheet()?.querySelector<E>(selector) ?? null;
}

export function showMessage(text: string): void {
  const box = find('[data-remake-msg]');
  if (!box) return;
  box.textContent = text;
  box.hidden = !text;
}
