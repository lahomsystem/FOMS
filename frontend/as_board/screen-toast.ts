/** 지금 화면의 저장 알림 띠에 글을 띄운다. 띄울 때마다 화면에서 띠를 다시 찾는다. */
import { ask } from '../shell/hub';

interface ToastMaker {
  getOrCreateInstance(element: Element, options?: { delay: number }): { show(): void };
}

/** 띠나 띠를 띄우는 공용 스크립트가 없으면 거짓이다. 그때 어떻게 알릴지는 부른 쪽이 정한다. */
export function showScreenToast(message: string, isError: boolean, options?: { delay: number }): boolean {
  const box = document.getElementById('saveToast');
  const text = document.getElementById('toastMessage');
  const maker = ask<{ Toast?: ToastMaker }>('bootstrap')?.Toast;
  if (!box || !text || !maker) return false;
  text.textContent = message;
  box.classList.remove('bg-success', 'bg-danger');
  box.classList.add(isError ? 'bg-danger' : 'bg-success');
  (options ? maker.getOrCreateInstance(box, options) : maker.getOrCreateInstance(box)).show();
  return true;
}
