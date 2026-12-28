/** 수정 요청을 보내고, 거두고, 반영했다고 적는다. */
import { ask } from '../../shell/hub';
import { notify, notifyError } from './notice';
import { checkedValues, type Detail, filesIn, MAX_REVISION_FILES, noteIn, reopen } from './page';
import { saveAndReopen, tellAnswer } from './save';
import { postJson } from './upload';
import { uploadReferences } from './upload-references';

/** 보낼 수 없는 까닭. 보낼 수 있으면 빈 글이다. */
function refusal(note: string, fileCount: number, targetCount: number, drawingCount: number): string {
  if (!note) return '수정 요청 메모를 입력해주세요.';
  if (fileCount > MAX_REVISION_FILES) return `참고 파일은 ${MAX_REVISION_FILES}개까지 올릴 수 있습니다. 파일을 줄여 주세요.`;
  return drawingCount > 1 && !targetCount ? '여러 도면이 있을 때는 대상 도면을 선택해야 합니다.' : '';
}

export async function submitRevision(detail: Detail): Promise<void> {
  const { orderId, drawings } = detail;
  const note = noteIn('dw-revision-note');
  const files = filesIn('dw-revision-files');
  const targets = checkedValues('#dw-revision-target-cards .revision-target-checkbox');
  const why = refusal(note, files.length, targets.length, drawings.length);
  if (why) {
    notify(why, 'error');
    return;
  }
  if (!window.confirm('수정 요청을 전송하시겠습니까?')) return;
  try {
    const response = await postJson(`/api/orders/${orderId}/request-revision`, {
      note,
      files: files.length ? await uploadReferences(detail, files) : [],
      target_drawing_keys: targets.length ? targets : null,
      ...ask<() => object>('fomsDrawingRevisionExtras')?.(),
    });
    await tellAnswer(response, { done: '수정 요청 전송 완료', refused: '수정 요청 실패' }, () => reopen(orderId, 'requests'));
  } catch (error) {
    notifyError(error, '수정 요청 중 오류가 발생했습니다.');
  }
}

export async function cancelRevision({ orderId }: Detail): Promise<void> {
  if (!window.confirm('수정 요청을 취소하시겠습니까?\n요청 기록과 참고 파일은 남고, 도면 전달 상태로 돌아갑니다.')) return;
  await saveAndReopen(() => fetch(`/api/orders/${orderId}/cancel-revision-request`, { method: 'POST' }), orderId, 'timeline', {
    done: '수정요청 취소 완료', refused: '수정요청 취소 실패', cut: '수정요청 취소 중 오류가 발생했습니다.',
  });
}

/** 수정 요청 하나를 반영했는지 적는다. */
export async function toggleRevisionCheck({ orderId }: Detail, { dataset }: HTMLElement): Promise<void> {
  const { requestAt = '', byUserId, nextChecked } = dataset;
  const payload = { request_at: requestAt, by_user_id: byUserId ? Number(byUserId) : null, checked: nextChecked === 'true' };
  await saveAndReopen(() => postJson(`/api/orders/${orderId}/request-revision-check`, payload), orderId, 'requests', {
    done: '체크 저장 완료', refused: '체크 저장 실패', cut: '체크 저장 중 오류가 발생했습니다.',
  });
}
