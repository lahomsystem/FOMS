/** 기록에 붙일 사진을 올린다. */
import { showFeedback } from './state';

// ── 기록별 첨부(AS-FRESH-01 T5) ────────────────────────────────────────
// 업로드는 기록 저장 **뒤**에 as_log_id 로 결합한다. 업로드만 실패해도 기록은
// 되돌리지 않는다 — as_log 는 append-only 라 롤백이 소프트 삭제 흔적을 남기고,
// 사용자가 쓴 문장이 사라지는 쪽이 훨씬 나쁘다. 재시도는 행의 클립 버튼.
/** [사진] [도면] 단추에서 고른 값('drawing' 또는 ''). 공용 모듈(as-kind-toggle.js)이 없으면 사진. */
export function asKindOf(root) {
  return typeof window.fomsAsKindValue === 'function' ? window.fomsAsKindValue(root) : '';
}

export async function uploadAsLogFiles(orderId, logId, files, statusEl, options) {
  options = options || {};
  if (!orderId || !logId || !files || !files.length) return { ok: 0, total: 0 };
  if (typeof window.fomsUploadOrderAttachmentsBatch !== 'function') {
    showFeedback('업로드 모듈을 불러오지 못했습니다.', true);
    return { ok: 0, total: files.length };
  }
  if (statusEl) {
    statusEl.hidden = false;
    statusEl.textContent = '첨부 업로드 중... (0/' + files.length + ')';
  }
  const result = await window.fomsUploadOrderAttachmentsBatch({
    orderId: orderId,
    files: files,
    folder: 'orders/' + orderId + '/attachments',
    category: 'as',
    asLogId: logId,
    asKind: options.asKind === 'drawing' ? 'drawing' : '',
    sortOrders: files.map(function (_file, index) { return (options.baseSort || 0) + index; }),
    useDirectUpload: true,
    onUploadProgress: function (info) {
      if (statusEl) {
        statusEl.textContent = '첨부 업로드 중... (' + Math.round(info.done) + '/' + info.total + ')';
      }
    },
  });
  if (statusEl) statusEl.hidden = true;
  if (result.ok !== result.total) {
    showFeedback('첨부 ' + (result.total - result.ok) + '건 업로드 실패 — 기록의 클립 버튼으로 다시 올릴 수 있습니다.', true);
  }
  return result;
}
