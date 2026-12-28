/** 발행 대기, 옵션 채울 주문, 발행함을 차례로 받아 그리고, 다 찬 주문을 한꺼번에 발행한다. */
import { call } from '../lib/request';
import { drawFill, drawIssued, type Issued, type ToFill } from './issued';
import { drawPending, type Pending } from './pending';
import { applySearch, focusOrder } from './search';
import { status } from './status';

type Rows<T> = { rows?: T[] };
type BulkIssue = { issued: unknown[]; skipped: { error: string }[] };

export async function load(root: HTMLElement): Promise<void> {
  const api = root.getAttribute('data-api');
  const pending = await call<Rows<Pending>>(api + '/pending');
  if (pending.ok) drawPending(root, pending.data.rows || []); else status(root, pending.error);
  const fill = await call<Rows<ToFill>>(api + '/fill');
  if (fill.ok) drawFill(root, fill.data.rows || []);
  const issued = await call<Rows<Issued>>(api + '/issued');
  if (issued.ok) drawIssued(root, issued.data.rows || []);
  applySearch(root);
  focusOrder(root);
}

function resultText({ issued, skipped }: BulkIssue): string {
  const done = issued.length + '건 발행했습니다.';
  if (!skipped.length) return done;
  return done + ' ' + skipped.length + '건은 막혔습니다: ' + skipped.map(function (s) { return s.error; }).join(' / ');
}

export async function issueComplete(root: HTMLElement, btn: HTMLButtonElement): Promise<void> {
  if (!window.confirm('금액이 다 찬 대기 주문을 모두 발행할까요? 발행하면 협력사 화면에 보입니다.')) return;
  btn.disabled = true;
  const res = await call<BulkIssue>(root.getAttribute('data-api') + '/issue-complete', {});
  btn.disabled = false;
  if (!res.ok) { status(root, res.error); return; }
  status(root, resultText(res.data));
  load(root);
}
