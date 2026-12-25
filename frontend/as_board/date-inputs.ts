/** 날짜를 바꾸면 저장하고, 완료일을 지울 때는 먼저 묻는다. */
import { getAsCompletedClearKind, openAsCompletedClearDialog } from './clear-dialog';
import { currentAsTab } from './config';
import { getDateFieldSaveState, saveDateField } from './date-fields';
import { syncDateFieldInputs } from './date-tiles';
import { formatAsConstructionWorkers } from './installers';
import { addAsDashboardListener } from './listen';
import { getVisibleAsTableRowForOrder, showAsReopenMoveNotice } from './move-notice';
import { orderIdOf } from './orders';
import { showFeedback } from './state';

/**
 * AS 날짜 인풋 change 진입점. 완료일을 **비우는** 경우에만 건 상태별 확인을 거치고,
 * 나머지(방문일·완료일 입력)는 기존 저장 경로 그대로다.
 *
 * saveDateField 초입이 아니라 이 change 핸들러에 두는 이유: flushDateFieldIfNeeded·
 * 영업/택배 버튼(silent)·applyRefDateToAsVisit 등 무관한 경로에서도 팝업이 뜬다.
 * @param {HTMLInputElement} input .editable-date-as
 * @returns {Promise<void>}
 */
async function handleAsDateInputChange(input) {
  const kind = getAsCompletedClearKind(input);
  if (!kind) {
    await saveDateField(input, { redirectAfterComplete: true });
    return;
  }
  const choice = await openAsCompletedClearDialog(input, kind);
  const orderId = orderIdOf(input);
  if (choice === 'cancel') {
    // 아무것도 저장하지 않고 원래 완료일로 되돌린다.
    syncDateFieldInputs(orderId, 'as_completed_date', getDateFieldSaveState(input).savedValue || '');
    return;
  }
  if (choice === 'new') {
    // 완료일 저장은 **취소**하고 재접수 화면으로 보낸다 — 새 건 발급 경로가
    // as_completed_date=None 을 이미 하므로(as_cycle_service.register_as_cycle) 여기서
    // 빈 값을 먼저 저장하면 건이 하나 열리기 전에 완료가 풀려 상태가 어긋난다.
    syncDateFieldInputs(orderId, 'as_completed_date', getDateFieldSaveState(input).savedValue || '');
    window.location.href = input.dataset.asReintakeUrl;
    return;
  }
  // 되돌리기는 그 행을 완료 탭에서 빼므로(legacy_status_projection) 왜 사라졌는지
  // **그 자리에** 남긴다(목업 1-A). 안내 줄을 낼 수 있으면 리다이렉트를 끈다 —
  // 페이지가 통째로 넘어가 버리면 남길 자리 자체가 없어진다.
  const noticeRow = (choice === 'reopen' && currentAsTab === 'completed')
    ? getVisibleAsTableRowForOrder(orderId)
    : null;
  try {
    await saveDateField(input, { silent: true, redirectAfterComplete: !noticeRow });
  } catch (err) {
    showFeedback('저장 실패: ' + String((err && err.message) || err || ''), true);
    return;
  }
  if (noticeRow) {
    showAsReopenMoveNotice(input, noticeRow);
    showFeedback('완료를 되돌렸어요 — 이 주문은 «미완료» 탭으로 옮겨집니다.');
    return;
  }
  showFeedback(choice === 'reopen'
    ? '완료를 되돌렸어요 — 이 주문은 «미완료» 탭으로 옮겨집니다.'
    : '잘못 남은 완료 날짜만 지웠어요. 상태는 그대로예요.');
}

// 모바일 v2 날짜 타일: 투명 date 입력은 터치 기기에선 탭 = 피커지만, 마우스(좁은 PC 창)
// 로 누르면 보이지 않는 날짜 칸에 커서만 들어간다 → 정밀 포인터일 때만 피커를 직접 연다.
// 터치에서 부르면 iOS 가 피커를 두 번 여는 수가 있어 막는다.
const onDateTileClick = (e) => {
  const input = e.target && e.target.closest ? e.target.closest('.erp-as-date-tile__input') : null;
  if (!input || typeof input.showPicker !== 'function') return;
  if (!window.matchMedia || !window.matchMedia('(pointer: fine)').matches) return;
  try {
    input.showPicker();
  } catch (err) {
    // 사용자 동작 밖·미지원 — 포커스는 이미 들어가 키보드 입력으로 대체된다.
  }
};

// --- per-card 바인딩 함수 (페이지별 렌더마다 init에서 호출, dataset 가드로 멱등) ---
export function bindAsDateAndWorkerInputs(scope) {
  const root = scope || document;
  root.querySelectorAll('.editable-date-as').forEach(input => {
    if (input.dataset.asDateBound === '1') return;
    input.dataset.asDateBound = '1';
    getDateFieldSaveState(input);
    addAsDashboardListener(input, 'change', function () {
      handleAsDateInputChange(this).catch(() => {});
    });
  });
  root.querySelectorAll('.as-construction-worker-list').forEach(list => {
    if (list.dataset.asWorkerInit === '1') return;
    list.dataset.asWorkerInit = '1';
    list.dataset.savedValue = formatAsConstructionWorkers(list.dataset.savedValue || '');
  });
}
