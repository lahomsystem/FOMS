/** 기록에 붙일 사진을 올린다. 기록을 저장한 뒤에 올리며, 사진만 실패해도 기록은 남긴다. */
import { uploader } from './outside';
import type { UploadResult } from './outside';
import { showFeedback } from './state';

export async function uploadAsLogFiles(
  orderId: string,
  logId: string | number,
  files: File[],
  status: HTMLElement | null,
  options: { asKind?: string; baseSort?: number } = {},
): Promise<UploadResult> {
  if (!orderId || !logId || !files.length) return { ok: 0, total: 0 };
  const upload = uploader();
  if (!upload) {
    showFeedback('업로드 모듈을 불러오지 못했습니다.', true);
    return { ok: 0, total: files.length };
  }
  const showProgress = (done: number, total: number): void => {
    if (status) status.textContent = '첨부 업로드 중... (' + done + '/' + total + ')';
  };
  if (status) status.hidden = false;
  showProgress(0, files.length);
  const baseSort = options.baseSort ?? 0;
  const result = await upload({
    orderId,
    files,
    folder: 'orders/' + orderId + '/attachments',
    category: 'as',
    asLogId: logId,
    asKind: options.asKind === 'drawing' ? 'drawing' : '',
    sortOrders: files.map((_file, index) => baseSort + index),
    useDirectUpload: true,
    onUploadProgress: (progress) => showProgress(Math.round(progress.done), progress.total),
  });
  if (status) status.hidden = true;
  if (result.ok !== result.total) {
    showFeedback('첨부 ' + (result.total - result.ok) + '건 업로드 실패 — 기록의 클립 버튼으로 다시 올릴 수 있습니다.', true);
  }
  return result;
}
