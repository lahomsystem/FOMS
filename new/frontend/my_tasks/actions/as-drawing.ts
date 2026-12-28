/** AS 도면을 확인하거나 고쳐 달라고 하는 창. */
import { html } from '../../shell/html';
import { orderNo } from '../lib/parts';
import { asDrawingName } from '../lib/text';
import type { AsDrawing } from '../lib/types';
import { send } from './call';
import { makeDialog, onSubmit, openDialog, questionBody, submit, writtenMemo } from './dialog';

const LONGEST_REASON = 500;

export function askAsConfirm({ id }: AsDrawing, pressed: HTMLElement): void {
  const dialog = makeDialog({
    size: 'modal-sm',
    body: questionBody('이 AS 도면을 확인할까요? 도면팀에 알림이 갑니다.'),
    submit: html`<button type="button" class="btn btn-primary" data-first data-mytask-submit>확인</button>`,
  });
  onSubmit(dialog, () => void submit(dialog, () => send(`/api/orders/${id}/drawing/as/confirm`, {}), '확인했어요.'));
  openDialog(dialog, pressed);
}

export function askAsRevision({ id, name, round }: AsDrawing, pressed: HTMLElement): void {
  const dialog = makeDialog({
    size: 'modal-fullscreen-sm-down',
    title: html`<i class="fas fa-undo" aria-hidden="true"></i> 수정 요청`,
    body: html`<div class="modal-body">
      <p class="mytask-who"><b>${name}</b> ${orderNo(id)} · ${asDrawingName(round)}</p>
      <label class="form-label fw-bold" for="mytask-memo">무엇을 고쳐야 하나요</label>
      <textarea class="form-control" id="mytask-memo" rows="4" maxlength="${LONGEST_REASON}" data-first></textarea>
      <div class="mytask-err" data-mytask-error role="alert"></div>
    </div>`,
    submit: html`<button type="button" class="btn btn-danger" data-mytask-submit>수정 요청 보내기</button>`,
  });
  onSubmit(dialog, () => {
    const reason = writtenMemo(dialog, '무엇을 고쳐야 하는지 적어 주세요.');
    if (!reason) return;
    void submit(dialog, () => send(`/api/orders/${id}/drawing/as/request-revision`, { reason }), '수정 요청 전송 완료');
  });
  openDialog(dialog, pressed);
}
