/** 작업실 상세의 단추와 칸을 제 일과 잇는다. */
import { offer } from '../../shell/hub';
import { hasStarted } from '../cards/start-once';
import { startActs } from './acts';
import { openAssign, saveAssign } from './assign';
import { cancelTransfer } from './cancel-transfer';
import {
  followMode, startTransferModal, toggleAllPending, toggleAllRevisionTargets, toggleAllTargets, toggleRevisionTarget, toggleTarget,
} from './choose-cards';
import { startValueCopy } from './copy-value';
import { startDropzone } from './dropzone';
import { removeFile, showRevisionFiles, showTransferFiles } from './file-preview';
import { downloadHistory, startFocus, startItems } from './look';
import { notify } from './notice';
import { all, byId, type Detail, readDetail } from './page';
import { startPendingDelete } from './pending-delete';
import { cancelRevision, submitRevision, toggleRevisionCheck } from './revision';
import { startRevisionPreview } from './revision-preview';
import { pushToRoom } from './room-push';
import { submitTransfer } from './transfer';
import { uploadReferences } from './upload-references';
import { openGroup } from './viewer';

/** 고객에게 보내기 · 고객 확인 · 수정 요청 고치기 창과, 그 창의 단추를 맡은 스크립트의 표시. */
const SHEETS = ['dwCustomerSendModal', 'dwCustomerOkModal', 'dwRevisionEditModal'];
const SHEET_SCRIPTS: [button: string, mark: string][] = [
  ['data-ok-submit', '__FOMS_DRAWING_CUSTOMER_OK_BOUND'],
  ['data-send-submit', '__FOMS_DRAWING_CUSTOMER_SEND_BOUND'],
  ['data-edit-submit', '__FOMS_DRAWING_REVISION_EDIT_BOUND'],
];

/** 창의 단추를 맡은 스크립트가 실리지 않았으면 눌러도 아무 일이 없으니 새로고침하라고 알린다. */
function warnIfDead({ target }: Event): void {
  const button = target instanceof Element ? target.closest(SHEET_SCRIPTS.map(([name]) => `[${name}]`).join()) : null;
  const script = SHEET_SCRIPTS.find(([name]) => button?.hasAttribute(name));
  if (script && !hasStarted(script[1])) notify('화면 파일을 아직 못 받았어요 — 새로고침한 뒤 다시 눌러 주세요.', 'error');
}

function onPress(id: string, press: (button: HTMLButtonElement) => unknown): void {
  const button = byId<HTMLButtonElement>(id);
  button?.addEventListener('click', () => { press(button); });
}

function listenToButtons(detail: Detail): void {
  onPress('btn-submit-transfer', () => submitTransfer(detail));
  onPress('btn-submit-revision', () => submitRevision(detail));
  onPress('btn-cancel-transfer', () => cancelTransfer(detail));
  onPress('btn-cancel-revision', () => cancelRevision(detail));
  onPress('btn-cancel-revision-mobile', () => cancelRevision(detail));
  onPress('dw-btn-drawing-room-push', (button) => pushToRoom(detail, button));
  onPress('dw-btn-drawing-room-push-mobile', (button) => pushToRoom(detail, button));
  onPress('btn-download-history-json', () => downloadHistory(detail));
  onPress('btn-save-detail-assign', () => saveAssign(detail));
  all('.js-revision-check').forEach((button) => button.addEventListener('click', () => { void toggleRevisionCheck(detail, button); }));
  SHEETS.forEach((id) => byId(id)?.addEventListener('click', warnIfDead));
}

const openPicture = ({ dataset }: HTMLElement): void => openGroup(dataset.groupKey, Number(dataset.index));

function listenToActs(detail: Detail): void {
  startActs({
    'open-picture': openPicture,
    'open-assign': () => { void openAssign(detail); },
    'toggle-target': toggleTarget,
    'toggle-all-targets': toggleAllTargets,
    'toggle-all-pending': toggleAllPending,
    'toggle-revision-target': toggleRevisionTarget,
    'toggle-all-revision-targets': toggleAllRevisionTargets,
    'remove-file': (button) => removeFile(button, button.dataset.dwPreview ?? '', button.dataset.dwInput ?? ''),
  }, {
    'choose-mode': followMode,
    'choose-transfer-files': (input) => showTransferFiles(input as HTMLInputElement),
    'choose-revision-files': (input) => showRevisionFiles(input as HTMLInputElement),
  });
}

/** 다른 스크립트가 부르는 이름. 화면을 떠난 뒤에도 남고, 상세를 다시 열면 새 화면의 것으로 바뀐다. */
function offerNames(detail: Detail): void {
  offer('openDrawingGatewayImageViewer', openGroup, { forOldScripts: true });
  offer('removeFileFromPreview', removeFile, { forOldScripts: true });
  offer('fomsDrawingUploadRevisionFiles', (files: ArrayLike<File>) => uploadReferences(detail, files), { forOldScripts: true });
}

export function startDetail(root: HTMLElement): void {
  const detail = readDetail(root);
  offerNames(detail);
  startPendingDelete(detail.orderId);
  startItems();
  startRevisionPreview();
  startDropzone('dw-transfer-dropzone', 'dw-transfer-files');
  startDropzone('dw-revision-dropzone', 'dw-revision-files');
  startValueCopy();
  listenToActs(detail);
  listenToButtons(detail);
  startTransferModal();
  startFocus();
}
