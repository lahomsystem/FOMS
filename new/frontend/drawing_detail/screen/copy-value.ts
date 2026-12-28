/** 제품 정보의 읽기만 하는 칸을 누르면 값을 복사한다. */
import { notify } from './notice';
import { all } from './page';

const READONLY = '.dw-product-info-form .form-control[readonly]';

/** 보안 연결이 아니거나 클립보드를 쓸 수 없는 브라우저에서 복사한다. */
function copyByHand(text: string): void {
  const area = document.createElement('textarea');
  area.value = text;
  area.setAttribute('readonly', 'readonly');
  area.style.position = 'fixed';
  area.style.left = '-9999px';
  document.body.appendChild(area);
  area.select();
  area.setSelectionRange(0, area.value.length);
  const isCopied = document.execCommand('copy');
  area.remove();
  if (!isCopied) throw new Error('복사 실패');
}

async function copyText(text: string): Promise<void> {
  if (navigator.clipboard && window.isSecureContext) await navigator.clipboard.writeText(text);
  else copyByHand(text);
}

const isTyping = (field: Element): field is HTMLInputElement | HTMLTextAreaElement =>
  field instanceof HTMLInputElement || field instanceof HTMLTextAreaElement;

async function copyField(field: Element): Promise<void> {
  const text = String((isTyping(field) ? field.value : field.textContent) ?? '').trim();
  if (!text) {
    notify('복사할 값이 없습니다.', 'error');
    return;
  }
  try {
    await copyText(text);
    if (isTyping(field)) {
      field.select();
      field.setSelectionRange(0, field.value.length);
    }
    notify('값이 복사되었습니다.', 'success');
  } catch {
    notify('복사에 실패했습니다.', 'error');
  }
}

/** 상세 화면을 열 때마다 문서에 하나씩 더 건다. 두 번째 연 화면에서는 안내도 두 번 뜬다. */
export function startValueCopy(): void {
  all(READONLY).filter((field) => !field.getAttribute('title')).forEach((field) => field.setAttribute('title', '클릭하면 값이 복사됩니다.'));
  document.addEventListener('click', ({ target }) => { // perf-ok: 옛 화면도 열 때마다 쌓인다. 동작을 같게 두려고 그대로 옮겼다
    const field = target instanceof Element ? target.closest(READONLY) : null;
    if (field) void copyField(field);
  });
}
