/** 주문 지우기. 이유를 적어야 지울 수 있다. */
import { need } from '../statement/dom';
import { jsonBody, post } from '../upload/send';

const FAILED = '지우지 못했습니다. 인터넷 연결을 확인하고 다시 시도해 주세요.';

/** 지운 뒤 갈 주소를 돌려준다. */
async function remove(url: string, reason: string): Promise<string> {
  const { headers, body } = jsonBody({ reason });
  const done = await post<{ redirect?: string } | null>(url, { headers: { Accept: 'application/json', ...headers }, body },
    (why) => why || FAILED);
  return done?.redirect || '/partner';
}

export function bindDelete(root: HTMLElement): void {
  const form = need(root, '[data-pp-delete-form]');
  const input = need<HTMLInputElement>(root, '#ppDeleteReason');
  const go = need<HTMLButtonElement>(root, '[data-pp-delete-go]');
  const status = need(root, '[data-pp-delete-status]');
  need(root, '[data-pp-delete-open]').addEventListener('click', () => {
    form.hidden = false;
    input.focus();
  });
  need(root, '[data-pp-delete-cancel]').addEventListener('click', () => {
    form.hidden = true;
    input.value = '';
    status.textContent = '';
  });
  go.addEventListener('click', async () => {
    const reason = input.value.trim();
    if (!reason) {
      status.textContent = '지우는 이유를 한 줄 적어 주세요.';
      input.focus();
      return;
    }
    go.disabled = true;
    try {
      const next = await remove(root.getAttribute('data-url')!, reason);
      status.textContent = '지웠습니다. 목록으로 갑니다.';
      window.location.href = next;
    } catch (error) {
      go.disabled = false;
      status.textContent = error instanceof TypeError ? FAILED : (error as Error).message;
    }
  });
}
