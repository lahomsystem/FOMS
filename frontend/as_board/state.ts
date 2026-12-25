/** 이 화면이 알림 띠에 글을 띄우는 자리. */
import { newToast } from './outside';

/** 알림 띠는 처음 띄울 때 만든다. 화면을 열 때마다 스크립트가 다시 돌아 새 띠를 잡는다. */
let toast: ReturnType<typeof newToast> | null = null;

export function showFeedback(message: string, isError = false): void {
  const box = document.getElementById('saveToast');
  const text = document.getElementById('toastMessage');
  if (!box || !text) return;
  text.textContent = message;
  box.classList.remove('bg-success', 'bg-danger');
  box.classList.add(isError ? 'bg-danger' : 'bg-success');
  toast ??= newToast(box, 2000);
  toast.show();
}

/** 오류에 적힌 글. 없으면 빈 글이다. */
export function messageOf(error: unknown): string {
  return (error as { message?: string } | null | undefined)?.message || '';
}

/** 오류에 적힌 글. 없으면 오류를 글로 바꾼 것이다. */
export function errorText(error: unknown): string {
  return messageOf(error) || String(error || '');
}
