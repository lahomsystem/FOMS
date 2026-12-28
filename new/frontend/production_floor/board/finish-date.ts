/** 날짜로 나눈 주문에서 그날 몫만 제작 완료한다. */

import { attr } from '../lib/dom';
import { type Modal, modal, type Pending } from '../lib/links';
import { sendPlain } from '../lib/send-plain';
import { OFFLINE } from '../lib/write';

function saveDate({ cards, date }: Pending): Promise<string | null> {
  const id = encodeURIComponent(attr(cards[0] as Element, 'data-order-id'));
  const key = `date-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
  return sendPlain(`/api/orders/${id}/production/date-done`, { date, done: true, idempotency_key: key });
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
  dialog.error(failed || OFFLINE);
}

/** 날짜 몫을 묻는 창의 [실행]이면 여기서 저장하고 true 를 준다. */
export function runDate(run: Element, job: Pending | null): boolean {
  const dialog = modal();
  if (!dialog || run !== dialog.runBtn() || !job?.date || job.action !== 'complete') return false;
  if (!job.busy && !job.locked && run.getAttribute('aria-disabled') !== 'true') void finishDate(job, dialog);
  return true;
}
