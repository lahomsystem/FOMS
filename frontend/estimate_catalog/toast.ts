/** 화면 오른쪽 아래의 알림 상자. */

interface WithToast {
  bootstrap?: { Toast?: { getOrCreateInstance(element: Element): { show(): void } } };
}

export function showToast(message: string, isSuccess = true): void {
  const box = document.getElementById('status-toast');
  const { Toast } = (window as unknown as WithToast).bootstrap ?? {};
  if (!box || !Toast) {
    if (!isSuccess) console.warn('알림 상자를 띄우지 못했습니다', message);
    return;
  }
  box.querySelector('.toast-body')!.textContent = message;
  box.classList.remove('bg-danger', 'bg-success', 'text-white');
  box.classList.add(isSuccess ? 'bg-success' : 'bg-danger', 'text-white');
  Toast.getOrCreateInstance(box).show();
}
