/** 도면을 고쳐 달라고 부탁하는 창. */
import { offer } from '../../shell/hub';
import { showErpToast } from './core';
import { openDraftsmanAssignModal, saveDraftsmanAssignment } from './drawing-assign';
import { getDrawingCurrentFiles, getDrawingTargetNumber, renderRevisionTargetSelector } from './drawing-targets';
import { type SentFile, uploadRevisionGatewayFiles } from './drawing-upload';
import { needed } from './needed';
import type { OrderId } from './types';

/** 수정 요청 창을 연 주문. 보내는 동안 다른 주문의 창을 열면 바뀐다. */
export let currentRevisionOrderId: OrderId | null = null;

const inputOf = (id: string): HTMLInputElement | null => document.getElementById(id) as HTMLInputElement | null;

const noteInput = (): HTMLInputElement => needed(inputOf('drawing-revision-note'), 'drawing-revision-note');

function openRevisionRequestModal(orderId: OrderId): void {
  currentRevisionOrderId = orderId;
  noteInput().value = '';
  for (const input of [inputOf('drawing-revision-target-key'), inputOf('drawing-revision-files')]) {
    if (input) input.value = '';
  }
  renderRevisionTargetSelector(orderId);
  const Modal = needed(window.bootstrap?.Modal, 'bootstrap');
  new Modal(needed(document.getElementById('erpDrawingRevisionModal'), 'erpDrawingRevisionModal')).show();
}

/** 서버가 받는 사진 수와 같다. 올리기 전에 막아야 쓰지 않는 파일이 저장소에 남지 않는다. */
const MAX_REVISION_FILES = 20;

interface Revision {
  note: string;
  targetKey: string;
  files: File[];
}

function readRevision(): Revision {
  return {
    note: noteInput().value.trim(),
    targetKey: (inputOf('drawing-revision-target-key')?.value || '').trim(),
    files: Array.from(inputOf('drawing-revision-files')?.files || []),
  };
}

/** 보내기 전에 채워야 할 것. 다 채웠으면 빈 글이다. */
function missingFrom({ note, targetKey, files }: Revision, orderId: OrderId): string {
  if (!note) return '수정 요청 사항(메모)을 입력해주세요.';
  if (getDrawingCurrentFiles(orderId).length > 1 && !targetKey) return '수정할 도면 번호를 선택해주세요.';
  if (files.length > MAX_REVISION_FILES) return `참고 사진은 ${MAX_REVISION_FILES}개까지 올릴 수 있습니다. 사진을 줄여 주세요.`;
  return '';
}

async function requestRevision(orderId: OrderId, { note, targetKey }: Revision, uploaded: SentFile[]): Promise<void> {
  const res = await fetch(`/api/orders/${orderId}/request-revision`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      note,
      files: uploaded,
      target_drawing_key: targetKey || null,
      target_drawing_number: getDrawingTargetNumber(orderId, targetKey),
    }),
  });
  const data = (await res.json()) as { success?: boolean; message?: string };
  if (!data.success) {
    showErpToast('요청 실패: ' + data.message, 'error');
    return;
  }
  showErpToast(data.message || '수정 요청이 전송되었습니다.', 'success');
  window.location.reload();
}

async function submitDrawingRevision(): Promise<void> {
  const orderId = currentRevisionOrderId;
  if (!orderId) return;
  const revision = readRevision();
  const missing = missingFrom(revision, orderId);
  if (missing) {
    showErpToast(missing, 'info');
    return;
  }
  if (!confirm('수정 요청을 보내시겠습니까? (도면팀에게 알림이 전송됩니다)')) return;
  try {
    const uploaded = revision.files.length > 0 ? await uploadRevisionGatewayFiles(orderId, revision.files) : [];
    await requestRevision(currentRevisionOrderId ?? orderId, revision, uploaded);
  } catch (e) {
    console.error(e);
    showErpToast('오류가 발생했습니다.', 'error');
  }
}

/** 사진을 저장소로 바로 올릴지. 먼저 실린 스크립트가 정해 두었으면 그 값을 따른다. */
function directUpload(): boolean {
  if (window.USE_DIRECT_UPLOAD !== undefined) return window.USE_DIRECT_UPLOAD;
  return document.getElementById('erp-dashboard-config')?.getAttribute('data-use-direct-upload') !== 'false';
}

let started = false;

/** 다른 구역과 화면의 `onclick` 이 부르는 이름을 내놓는다. 화면을 갈아 끼워도 한 번만 내놓는다. */
export function startDashboardDrawing(): void {
  if (started) return;
  started = true;
  offer('USE_DIRECT_UPLOAD', directUpload(), { forOldScripts: true });
  offer('openRevisionRequestModal', openRevisionRequestModal, { forOldScripts: true });
  offer('submitDrawingRevision', submitDrawingRevision, { forOldScripts: true });
  offer('openDraftsmanAssignModal', openDraftsmanAssignModal, { forOldScripts: true });
  offer('saveDraftsmanAssignment', saveDraftsmanAssignment, { forOldScripts: true });
}
