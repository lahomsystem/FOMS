/** 화면 아래에 잠깐 뜨는 알림. */

const SHOWN_FOR = 3600;
const KEPT = 'foms:hold-toast';

let timer = 0;

function toastBox(): HTMLElement {
  const found = document.querySelector<HTMLElement>('.hd-toast');
  if (found) return found;
  const made = document.createElement('div');
  made.className = 'hd-toast';
  made.setAttribute('role', 'status');
  made.hidden = true;
  document.body.append(made);
  return made;
}

/** 저장소를 막아 둔 브라우저에서는 새로 읽은 뒤의 알림만 빠진다. */
function keep(text: string | null): void {
  try {
    if (text === null) sessionStorage.removeItem(KEPT);
    else sessionStorage.setItem(KEPT, text);
  } catch (error) {
    console.warn('알림을 적어 두지 못했습니다.', error);
  }
}

export function toast(text: string): void {
  const box = toastBox();
  box.textContent = text;
  box.hidden = false;
  window.clearTimeout(timer);
  timer = window.setTimeout(() => {
    box.hidden = true;
    keep(null);
  }, SHOWN_FOR);
}

/** 새 창을 띄울 때 앞 일의 알림이 창을 가리지 않게 걷는다. */
export function hideToast(): void {
  const box = document.querySelector<HTMLElement>('.hd-toast');
  if (box) box.hidden = true;
}

/** 곧 화면을 새로 읽을 때 쓴다. 새로 읽은 화면에서 한 번 더 띄운다. */
export function toastAcrossReload(text: string): void {
  keep(text);
  toast(text);
}

/** 화면을 새로 읽기 바로 앞에 남긴 알림이 있으면 띄운다. */
export function showKeptToast(): void {
  let text: string | null = null;
  try {
    text = sessionStorage.getItem(KEPT);
  } catch (error) {
    console.warn('적어 둔 알림을 읽지 못했습니다.', error);
  }
  keep(null);
  if (text) toast(text);
}
