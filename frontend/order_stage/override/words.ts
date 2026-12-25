/** 단계를 옮길 때 쓰는 이름과 안내 글. */
import { canOverride } from './admin-ask';
import type { OpenOptions, StageAnswer, StageData } from './types';

export const RANK: Record<string, number> = {
  RECEIVED: 0,
  MEASURE: 1,
  DRAWING: 2,
  CONFIRM: 3,
  PRODUCTION: 4,
  CONSTRUCTION: 5,
  CS: 6,
  COMPLETED: 7
};

export const LABELS: Record<string, string> = {
  RECEIVED: '주문접수',
  MEASURE: '실측',
  DRAWING: '도면',
  CONFIRM: '고객컨펌',
  PRODUCTION: '생산',
  CONSTRUCTION: '시공',
  CS: 'CS',
  COMPLETED: '완료'
};

// 관리자만 고르는 것(AS 셋과 삭제). 본 단계가 아니어서 admin_override 를 함께 보낸다.
const ADMIN_ONLY_TARGETS: Record<string, string> = {
  AS_RECEIVED: 'AS',
  AS: 'AS',
  AS_COMPLETED: 'AS',
  DELETED: 'DELETED'
};

// 서버가 준 거절 코드를 사람 말로 옮긴 표. 여기 있는 것은 사유를 더 적어도 넘어가지 않는다.
// 갈 길이 없거나, 권한이 없거나, 다른 사람이 먼저 고친 경우다.
export const ERROR_MESSAGES: Record<string, string> = {
  AS_NO_PATH: '진행 중인 AS 는 접수로 되돌릴 수 없습니다. AS 를 완료한 뒤 다시 접수하세요.',
  ADMIN_ONLY: '관리자만 검사를 건너뛸 수 있습니다.',
  REASON_REQUIRED: '검사를 건너뛰려면 사유가 필요합니다.',
  IF_MATCH_UNSUPPORTED_TARGET:
    '이 목표는 다른 탭 감지(If-Match)를 아직 지원하지 않습니다. 새로고침 후 다시 시도하세요.'
};

// '시공 끝'을 안 찍은 제품이 남아 막힌 경우. 관리자가 사유를 적어도 못 넘고, 확인을 받아
// close_remaining_items 로 남은 제품을 시공 끝으로 찍어 한 번 더 보낸다(사유는 위 칸 그대로).
export const ITEMS_OPEN_CODE = 'ITEMS_CONSTRUCTION_OPEN';
export const CLOSE_ITEMS_CONFIRM = '남은 제품도 시공 끝으로 찍고 넘길까요?';

// 확인 창 글 — 일괄은 막힌 주문마다 한 줄("#12 11/17 부엌가구"), 단건은 서버 글 그대로.
export function closeItemsText(payload: StageAnswer | null | undefined): string {
  const blocked = (payload && payload.data && Array.isArray(payload.data.blocked)) ? payload.data.blocked : [];
  if (blocked.length) {
    return '남은 제품 시공이 있는 주문 ' + blocked.length + '건\n' + blocked.map(function (it) {
      return '#' + it.order_id + ' ' + (it.remaining_summary || '남은 제품');
    }).join('\n');
  }
  return (payload && (payload.message || payload.error)) || '';
}

export function adminTargetKind(code: string | null | undefined): string {
  return ADMIN_ONLY_TARGETS[String(code || '').trim()] || '';
}

// 열린 AS(접수 · 처리 중) 주문은 단계만 옮기고 주문 상태의 AS 표시는 그대로 둔다(서버 as_overlay_kept).
// 단건은 data.as_overlay_kept, 일괄은 data.results[].as_overlay_kept 로 온다.
const AS_OVERLAY_KEPT_MSG = 'AS 표시는 그대로 남습니다. 잘못 접수한 AS 는 [AS 접수 취소]로 지워 주세요.';

export function asOverlayKeptText(data: StageData | null | undefined): string {
  if (!data) return '';
  let count = data.as_overlay_kept ? 1 : 0;
  (Array.isArray(data.results) ? data.results : []).forEach(function (it) {
    if (it && it.as_overlay_kept) count += 1;
  });
  if (!count) return '';
  return (count > 1 ? 'AS 접수 중인 주문 ' + count + '건: ' : '') + AS_OVERLAY_KEPT_MSG;
}

// 다른 탭에서 먼저 고쳤거나 같은 요청이 또 온 경우의 코드. 사유를 적어도 못 넘어서 글이 다르다.
const REV_CONFLICT_CODES = [
  'REVISION_CONFLICT',
  'REVISION_ERROR',
  'PRECONDITION_REQUIRED',
  'IDEMPOTENCY_KEY_EXPIRED',
  'IDEMPOTENCY_KEY_CONFLICT'
];
export const REV_CONFLICT_MSG =
  '다른 탭/사용자가 이미 상태를 변경했습니다. 새로고침 후 다시 시도하세요.';

// 코드가 없는 답도 다른 탭에서 먼저 고친 것으로 본다.
export function isRevConflictCode(code: string | null | undefined): boolean {
  return !code || REV_CONFLICT_CODES.indexOf(code) !== -1;
}

// 검사를 건너뛰는 것은 관리자만 한다. rules.ts 의 canOverride() 는 매니저도 넣으므로 여기서는 쓰지 않는다.
export function isAdminRole(): boolean {
  return canOverride();
}

// 생산이나 그 뒤로 강제로 옮길 때 도면이 수령 확정(CONFIRMED)이 아니면 한 줄로 알린다.
// 글은 서버 stage_override_drawing_warning(foms/services/orders/confirm_drawing_gate.py)과
// 같은 글자다. 서버는 넘긴 순간의 도면 상태를 STAGE_OVERRIDE 기록에 남긴다(막지는 않는다).
const DRAWING_STATUS_WORDS: Record<string, string> = { RETURNED: '수정 중', TRANSFERRED: '수령 전' };
const PRODUCTION_AND_AFTER: Record<string, boolean> = { PRODUCTION: true, CONSTRUCTION: true, CS: true, COMPLETED: true };
const DRAWING_UNKNOWN_WARNING =
  '도면이 확정되지 않은 주문이면 옛 도면으로 생산될 수 있어요. 고객컨펌 완료 여부를 먼저 확인하세요.';

export function drawingWarningText(status: string | null | undefined, to: string | null | undefined): string {
  if (!PRODUCTION_AND_AFTER[String(to || '').trim()]) return '';
  if (status === null || status === undefined || status === '') return DRAWING_UNKNOWN_WARNING;
  const s = String(status).trim().toUpperCase();
  if (s === 'CONFIRMED') return '';
  const word = DRAWING_STATUS_WORDS[s] || '기록 없음';
  return '도면이 아직 확정되지 않았어요(지금 상태: ' + word + '). 옛 도면으로 생산될 수 있어요.';
}

// 한 건이면 그 주문의 여는 버튼(data-drawing-status, 서버가 판정해 적어 둔 값)에서 읽는다. 모르면 null.
export function resolveDrawingStatus(
  opts: Pick<OpenOptions, 'drawingStatus'> | null | undefined,
  orderIds: number[] | null | undefined,
): string | null {
  if (opts && opts.drawingStatus !== undefined && opts.drawingStatus !== null) {
    return String(opts.drawingStatus);
  }
  if (!orderIds || orderIds.length !== 1) return null;
  const btns = document.querySelectorAll('[data-erp-stage-override-open][data-drawing-status]');
  for (const btn of btns) {
    if (Number(btn.getAttribute('data-order-id')) === orderIds[0]) {
      return btn.getAttribute('data-drawing-status');
    }
  }
  return null;
}

export const BLOCK_MSG =
  '단계 역행/건너뛰기는 「단계 강제 변경」에서 사유·확인 후 진행하세요.';
