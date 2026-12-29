/** 주문 화면의 다른 스크립트와 값을 주고받는다. 옛 화면과 새 화면이 같은 이름을 쓴다. */
import { ask } from '../../shell/hub';

interface Line {
  uid?: string;
  construction_date?: string | null;
  [name: string]: unknown;
}

export interface OrderDoc {
  workflow?: { stage?: string };
  schedule?: { construction?: { date?: string | null } };
  items?: Line[];
}

interface Autosave {
  hasUnsavedEdits?: () => boolean;
  recaptureBaseline?: () => void;
}

type FollowVersion = (orderId: number, change: { base_mutation_version: number; mutation_version: number }) => void;

/** 서버에 저장된 주문의 사본. 다음 저장이 이 값과 견준다. */
export const savedDoc = (): OrderDoc | null => ask<OrderDoc>('__erpLastStructuredData');

/** 보류하거나 넘기면서 오른 번호를 이어받는다. 그래야 다음 저장이 '다른 사용자가 먼저 수정'으로 막히지 않는다. */
export function followVersion(orderId: number, before: number, after: number): void {
  ask<FollowVersion>('erpFollowRecordVersion')?.(orderId, { base_mutation_version: before, mutation_version: after });
}

export const stageField = (): HTMLSelectElement | null => document.querySelector<HTMLSelectElement>('#erp-workflow-stage');

export function showStage(stage: string): void {
  const field = stageField();
  if (field) field.value = stage;
  ask<{ noteServerStage?: (stage: string) => void }>('FOMS_STAGE_OVERRIDE')?.noteServerStage?.(stage);
  const doc = savedDoc();
  if (doc) doc.workflow = { ...doc.workflow, stage };
}

/** 화면의 칸을 서버에 맞춰 바꾼다. 직원이 고친 것이 없었으면 바꾼 뒤의 모습을 고치기 전으로 삼는다. */
export async function changeFields(change: () => void | Promise<void>): Promise<void> {
  const autosave = ask<Autosave>('fomsErpAutosave');
  const isClean = autosave?.hasUnsavedEdits?.() === false;
  await change();
  if (isClean) autosave?.recaptureBaseline?.();
}
