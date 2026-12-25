/** 날짜로 나눈 주문에서 그날 몫만 제작 완료한다. */

import { reasonText } from '../../shell/api';
import { attr } from '../lib/dom';
import { type Modal, modal, type Pending } from '../lib/links';

const LOST = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';

interface Answer {
  success?: boolean;
  error?: string;
  message?: string;
}

/** 저장했으면 null, 못 했으면 까닭을 준다. 까닭을 모르면 빈 글이다. */
async function saveDate({ cards, date }: Pending): Promise<string | null> {
  const id = encodeURIComponent(attr(cards[0] as Element, 'data-order-id'));
  const key = `date-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
  try {
    const response = await fetch(`/api/orders/${id}/production/date-done`, {
      method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ date, done: true, idempotency_key: key }),
    });
    const answer = await response.json().catch(() => null) as Answer | null;
    if (response.ok && answer?.success === true) return null;
    return reasonText(answer?.error) || answer?.message || '';
  } catch {
    return '';
  }
}

async function finishDate(job: Pending, dialog: Modal): Promise<void> {
  job.busy = true;
  dialog.busy(true, job.run);
  const failed = await saveDate(job);
  if (failed === null) {
    // 날짜 줄과 단계는 서버가 다시 그려 준다.
    window.location.reload();
    return;
  }
  job.busy = false;
  dialog.busy(false, job.run);
  dialog.error(failed || LOST);
}

/** 날짜 몫을 묻는 창의 [실행]이면 여기서 저장하고 true 를 준다. */
export function runDate(run: Element, job: Pending | null): boolean {
  const dialog = modal();
  if (!dialog || run !== dialog.runBtn() || !job?.date || job.action !== 'complete') return false;
  if (!job.busy && !job.locked && run.getAttribute('aria-disabled') !== 'true') void finishDate(job, dialog);
  return true;
}
