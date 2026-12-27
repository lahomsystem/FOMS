/** 이 화면이 알림 띠에 글을 띄우는 자리. */
import { newToast } from './outside';

/**
 * 이 스크립트를 켠 화면의 띠. 화면을 갈아 끼우면 스크립트가 다시 돌아 새 띠를 잡는다.
 * 떠난 화면에서 늦게 끝난 저장이 새 화면의 띠에 글을 적지 않게 처음 잡은 것을 계속 쓴다.
 */
const box = document.getElementById('saveToast');
const text = document.getElementById('toastMessage');
let toast: ReturnType<typeof newToast> = null;

/**
 * 화면을 켤 때 띠를 띄우는 도구를 만들어 둔다. 셸은 화면을 떠날 때 이 도구를 버린다. 그래서 떠난 뒤에 끝난 저장은
 * 띄우는 자리에서 멈추고, 옮겨 간 사람을 AS 화면으로 다시 데려오지 않는다. 띄울 때 만들면 버릴 것이 없어 끝까지 돈다.
 * 주소로 바로 연 화면에서는 이 스크립트가 부트스트랩보다 먼저 돌 수 있어, 그때는 문서를 다 읽은 뒤에 만든다.
 */
export function readyFeedback(): void {
  if (!box) return;
  toast = newToast(box, 2000);
  if (toast) return;
  document.addEventListener('DOMContentLoaded', () => { toast = newToast(box, 2000); }, { once: true });
}

export function showFeedback(message: string, isError = false): void {
  if (!box || !text) return;
  text.textContent = message;
  box.classList.remove('bg-success', 'bg-danger');
  box.classList.add(isError ? 'bg-danger' : 'bg-success');
  toast?.show();
}

/** 오류에 적힌 글. 없으면 빈 글이다. */
export function messageOf(error: unknown): string {
  return (error as { message?: string } | null | undefined)?.message || '';
}

/** 오류에 적힌 글. 없으면 오류를 글로 바꾼 것이다. */
export function errorText(error: unknown): string {
  return messageOf(error) || String(error || '');
}
