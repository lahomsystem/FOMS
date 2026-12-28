/** 줄을 치우는 [확인] 단추. 누른 사람의 서랍에서만 빠진다. */
import { reasonText } from '../../shell/api';
import { targetOf } from '../customer/dom';
import type { Item } from './item';
import type { requestDrawer } from './drawer';
import { sharedSend, WRITE_HEADER } from './writer';

const FAILED = '확인하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';

function send(url: string, item: Item): Promise<Response> {
  return (sharedSend() ?? fetch)(url, {
    method: 'POST',
    credentials: 'same-origin',
    body: JSON.stringify({ note_ids: item.note_ids || [item.id] }),
    headers: { 'Content-Type': 'application/json', ...WRITE_HEADER },
  });
}

/** 그사이 고쳐 달라는 요청이 온 AS 면 서버가 409 로 거절한다. 까닭을 보여 주고 목록을 다시 받아 온다. */
async function confirm(button: HTMLButtonElement, url: string, item: Item, drawer: typeof requestDrawer): Promise<void> {
  const response = await send(url, item);
  const answer = await response.json() as { success?: boolean; error?: string } | null;
  if (response.status === 409 && answer?.error) {
    window.alert(reasonText(answer.error));
    await drawer.reload('dismiss');
    button.disabled = false;
    return;
  }
  if (!answer?.success) throw new Error(reasonText(answer?.error));
  await drawer.reload('dismiss');
}

async function dismiss(button: HTMLButtonElement): Promise<void> {
  const drawer = window.FOMSRequestDrawer;
  const root = button.closest('[data-dwrd-root]');
  const id = button.getAttribute('data-dwrd-dismiss');
  const item = drawer?.items().find((one) => String(one.id) === id);
  if (!drawer || !item || !root || button.disabled) return;
  button.disabled = true;
  try {
    await confirm(button, `${root.getAttribute('data-dwrd-url')}/dismiss`, item, drawer);
  } catch {
    button.disabled = false;
    window.alert(FAILED);
  }
}

export function listenToDismiss(): void {
  document.addEventListener('click', (event) => { // perf-ok: main.ts 의 startOnce 가 탭마다 한 번만 부른다
    const button = targetOf(event)?.closest<HTMLButtonElement>('[data-dwrd-dismiss]');
    if (button) void dismiss(button);
  });
}
