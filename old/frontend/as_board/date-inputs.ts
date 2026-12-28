/** 날짜를 바꾸면 저장하고, 완료일을 지울 때는 먼저 묻는다. */
import { getAsCompletedClearKind, openAsCompletedClearDialog } from './clear-dialog';
import { currentAsTab } from './config';
import { getDateFieldSaveState, saveDateField } from './date-fields';
import { syncDateFieldInputs } from './date-tiles';
import { formatAsConstructionWorkers } from './installers';
import { closestOf } from './listen';
import { getVisibleAsTableRowForOrder, showAsReopenMoveNotice } from './move-notice';
import { orderIdOf } from './orders';
import { errorText, showFeedback } from './state';

const REOPENED = '완료를 되돌렸어요 — 이 주문은 «미완료» 탭으로 옮겨집니다.';
const ONLY_DATE_CLEARED = '잘못 남은 완료 날짜만 지웠어요. 상태는 그대로예요.';

/** 완료일을 지워 저장한다. 완료 탭에서 되돌리면 그 줄이 사라지므로, 넘어가지 않고 그 자리에 까닭을 남긴다. */
async function clearCompletedDate(input: HTMLInputElement, isReopen: boolean): Promise<void> {
  const noticeRow = isReopen && currentAsTab === 'completed' ? getVisibleAsTableRowForOrder(orderIdOf(input)) : null;
  try {
    await saveDateField(input, { silent: true, redirectAfterComplete: !noticeRow });
  } catch (err) {
    showFeedback('저장 실패: ' + errorText(err), true);
    return;
  }
  if (noticeRow) showAsReopenMoveNotice(input, noticeRow);
  showFeedback(isReopen ? REOPENED : ONLY_DATE_CLEARED);
}

/**
 * 완료일을 비울 때만 묻고, 나머지는 바로 저장한다.
 * 묻는 일을 saveDateField 안에 두면 영업/택배 단추처럼 상관없는 자리에서도 창이 뜬다.
 */
async function handleAsDateInputChange(input: HTMLInputElement): Promise<void> {
  const kind = getAsCompletedClearKind(input);
  if (!kind) {
    await saveDateField(input, { redirectAfterComplete: true });
    return;
  }
  const choice = await openAsCompletedClearDialog(input, kind);
  if (choice === 'reopen' || choice === 'clear') {
    await clearCompletedDate(input, choice === 'reopen');
    return;
  }
  syncDateFieldInputs(orderIdOf(input), 'as_completed_date', getDateFieldSaveState(input).savedValue || '');
  // 새로 접수하면 그때 서버가 완료일을 비운다. 여기서 먼저 비우면 새 건이 열리기 전에 완료가 풀린다.
  if (choice === 'new') window.location.href = input.dataset.asReintakeUrl || '';
}

/** 마우스로 누르면 달력을 연다. 손가락으로 누르면 기기가 스스로 열므로 부르지 않는다. */
export function onDateTileClick(e: MouseEvent): void {
  const input = closestOf<HTMLInputElement>(e, '.erp-as-date-tile__input');
  if (!input || typeof input.showPicker !== 'function') return;
  if (!window.matchMedia('(pointer: fine)').matches) return;
  try {
    input.showPicker();
  } catch {
    // 달력을 못 여는 기기에서는 칸에 바로 적는다.
  }
}

/** 날짜 칸과 시공자 줄을 쓸 수 있게 한다. 카드 내용을 받아 넣을 때마다 부르며, 한 번 한 것은 건너뛴다. */
export function bindAsDateAndWorkerInputs(scope: ParentNode): void {
  scope.querySelectorAll<HTMLInputElement>('.editable-date-as').forEach((input) => {
    if (input.dataset.asDateBound === '1') return;
    input.dataset.asDateBound = '1';
    getDateFieldSaveState(input);
    input.addEventListener('change', () => {
      handleAsDateInputChange(input).catch(() => {});
    });
  });
  scope.querySelectorAll<HTMLElement>('.as-construction-worker-list').forEach((list) => {
    if (list.dataset.asWorkerInit === '1') return;
    list.dataset.asWorkerInit = '1';
    list.dataset.savedValue = formatAsConstructionWorkers(list.dataset.savedValue || '');
  });
}
