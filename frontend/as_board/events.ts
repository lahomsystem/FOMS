/**
 * 이 화면이 듣는 이벤트를 모두 한자리에서 단다.
 * 한 번 누르면 여러 함수가 차례로 불리고 앞 함수가 화면을 고치기도 하므로 적힌 차례를 지킨다.
 */
import { onChannelPush, onPhotosClick, onUploadChange, onUploadClick } from './attachment-modal';
import { onAvailabilityClick, onAvailabilityKey } from './availability';
import { onBillingBadgeClick, onBillingBadgeKey, onBillingCancel, onBillingEdit } from './billing';
import { onCardRetry, onCardToggle } from './card-lazy';
import { onDockChange, onDockPick, onFileDragLeave, onFileDragOver, onFileDrop, onPaste } from './chart-dock';
import {
  onFileOpen,
  onKindFlip,
  onNudge,
  onOrderDragEnd,
  onOrderDragOver,
  onOrderDragStart,
  onOrderDrop,
} from './chart-files';
import { onDateTileClick } from './date-inputs';
import { onInstallerBlur, onInstallerClick, onInstallerKey, onInstallerMouseDown } from './installer-menu';
import { listen } from './listen';
import { onLogDelete, onLogEdit, onLogEditCancel } from './log-edit';
import { onBlueprintChange, onPendingClick } from './mark-clicks';
import { onMoveNoticeClose } from './move-notice';
import { onFindScheduleClick, onScheduleLinkClick, onScheduleMapClick, onSearchRetry } from './nearby';
import { onChartKey, onChartSubmit, onPreset } from './quick-add';
import { onChartTypeClick, onFaultToggle, onVerdictClick } from './round-chart';
import { onRowAttach, onStagePick, onStageSend } from './row-stage';
import { onSalesDeliveryClick } from './sales-delivery';
import { onAssignPick, onParcelClick, onRowActionClick } from './sales-delivery-assign';
import { onAssignOpen, onAssignSort } from './sales-delivery-window';
import { onDriftClick } from './schedule-link';
import { onSortClick } from './search';
import { onCellClick, onMoreLogs } from './timeline';

/** 목록의 단추 · 기록 · 비용 · 상태. */
function listenToRows(): void {
  listen(document, 'click', onAvailabilityClick);
  listen(document, 'keydown', onAvailabilityKey);
  listen(document, 'toggle', onCardToggle, true);
  listen(document, 'click', onCardRetry);
  listen(document, 'click', onBillingBadgeClick);
  listen(document, 'keydown', onBillingBadgeKey);
  listen(document, 'click', onCellClick);
  listen(document, 'click', onChartTypeClick);
  listen(document, 'click', onVerdictClick);
  listen(document, 'click', onLogDelete);
  listen(document, 'click', onFaultToggle);
  listen(document, 'click', onBillingEdit);
  listen(document, 'click', onBillingCancel);
  listen(document, 'click', onLogEdit);
  listen(document, 'click', onLogEditCancel);
}

/** 기록에 붙이는 사진. */
function listenToChartFiles(): void {
  listen(document, 'click', onDockPick);
  listen(document, 'paste', onPaste);
  listen(document, 'dragover', onFileDragOver);
  listen(document, 'dragleave', onFileDragLeave);
  listen(document, 'drop', onFileDrop);
  listen(document, 'change', onDockChange);
  listen(document, 'click', onRowAttach);
  listen(document, 'click', onStagePick);
  listen(document, 'click', onStageSend);
  listen(document, 'click', onKindFlip);
  listen(document, 'click', onNudge);
  listen(document, 'dragstart', onOrderDragStart);
  listen(document, 'dragover', onOrderDragOver);
  listen(document, 'drop', onOrderDrop);
  listen(document, 'dragend', onOrderDragEnd);
  listen(document, 'click', onFileOpen);
}

/** 새 기록 · 판매/택배 · 시공자 · 날짜. */
function listenToInputs(): void {
  listen(document, 'submit', onChartSubmit);
  listen(document, 'keydown', onChartKey);
  listen(document, 'click', onPreset);
  listen(document, 'click', onMoreLogs);
  listen(document, 'click', onSalesDeliveryClick);
  listen(document, 'mousedown', onInstallerMouseDown, true);
  listen(document, 'blur', onInstallerBlur, true);
  listen(document, 'keydown', onInstallerKey);
  listen(document, 'click', onInstallerClick);
  listen(document, 'click', onPendingClick);
  listen(document, 'change', onBlueprintChange);
  listen(document, 'click', onDateTileClick);
  listen(document, 'click', onMoveNoticeClose);
}

/** 창을 여는 단추. 문서가 아니라 body 에서 들어야, 여기서 멈춘 이벤트가 문서까지 올라가지 않는다. */
function listenToOpeners(): void {
  listen(document.body, 'click', onDriftClick);
  listen(document.body, 'click', onFindScheduleClick);
  listen(document.body, 'click', onScheduleLinkClick);
  listen(document.body, 'click', onScheduleMapClick);
  listen(document.body, 'click', onPhotosClick);
  listen(document.body, 'click', onAssignOpen);
  listen(document.body, 'click', onAssignPick);
  listen(document.body, 'click', onParcelClick);
  listen(document.body, 'click', onRowActionClick);
}

/** 창 안에 하나씩만 있는 단추. */
function listenToWindows(): void {
  const button = (id: string): HTMLElement | null => document.getElementById(id);
  listen(button('scheduleSortTabs'), 'click', onSortClick);
  listen(button('scheduleSearchRetryBtn'), 'click', onSearchRetry);
  listen(button('as-modal-channel-push-btn'), 'click', onChannelPush);
  if (button('as-modal-upload-btn') && button('as-modal-upload-input')) {
    listen(button('as-modal-upload-btn'), 'click', onUploadClick);
    listen(button('as-modal-upload-input'), 'change', onUploadChange);
  }
  listen(button('salesDeliverySortTabs'), 'click', onAssignSort);
}

export function listenToEvents(): void {
  listenToRows();
  listenToChartFiles();
  listenToInputs();
  listenToOpeners();
  listenToWindows();
}
