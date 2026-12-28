/** 화면 오른쪽 위에 잠깐 뜨는 안내 글. */

type Tone = 'error' | 'success' | 'warning';

const COLORS: Record<Tone, string> = { error: 'danger', success: 'success', warning: 'warning' };
const SHOWN_FOR = 2600;

export function notify(message: string, tone: Tone): void {
  const box = document.createElement('div');
  box.className = `alert alert-${COLORS[tone]} shadow-sm`;
  Object.assign(box.style, { position: 'fixed', top: '82px', right: '16px', zIndex: '2000', maxWidth: '420px' });
  box.textContent = message;
  document.body.appendChild(box);
  setTimeout(() => box.remove(), SHOWN_FOR);
}

/** 잡은 오류를 적어 두고 알린다. 오류에 글이 있으면 그 글을 보인다. */
export function notifyError(error: unknown, otherText: string): void {
  console.error(error);
  notify((error as Error).message || otherText, 'error');
}
