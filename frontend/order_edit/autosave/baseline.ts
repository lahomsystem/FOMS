/** 저장된 주문을 열었을 때의 양식을 기억해 두고, 그 뒤로 고친 것이 있는지 본다. */
import { type FormPayload, collectPayload, editCompareJson } from './collect';
import { isEditMode } from './kept';

/** 서버의 내용으로 막 채운 양식. 이것과 같으면 작업본을 남기지 않고 이어쓸지 묻지도 않는다. */
export let editBaselineJson: string | null = null;

export function setEditBaseline(json: string | null): void {
  editBaselineJson = json;
}

/** 지금 양식을 고치기 전 모습으로 삼는다. */
export function captureEditBaseline(): void {
  editBaselineJson = isEditMode() ? JSON.stringify(collectPayload()) : null;
}

/** 고치기 전과 견주어 사람이 고친 칸이 있나. */
export function isEditPayloadDirty(payload: FormPayload): boolean {
  if (!isEditMode() || !editBaselineJson) return false;
  try {
    return editCompareJson(payload) !== editCompareJson(JSON.parse(editBaselineJson));
  } catch (e) {
    return false;
  }
}

/** 사람이 고치고 저장하지 않은 것이 있나. 모르면 있다고 본다 — 폼을 새로 그려도 되는지 정할 때 쓴다. */
export function hasUnsavedEdits(): boolean {
  return !editBaselineJson || isEditPayloadDirty(collectPayload());
}

/** 탭으로 돌아와 폼을 서버의 최신 내용으로 바꾼 뒤, 그 모습을 고치기 전으로 다시 삼는다. */
export function recaptureBaseline(): void {
  try {
    captureEditBaseline();
  } catch (e) {
    // 폼을 못 읽으면 앞서 기억한 모습을 그대로 쓴다.
  }
}
