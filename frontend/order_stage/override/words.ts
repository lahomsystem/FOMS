/** 단계를 옮길 때 쓰는 이름과 안내 글. */

export const RANK = {
  RECEIVED: 0,
  MEASURE: 1,
  DRAWING: 2,
  CONFIRM: 3,
  PRODUCTION: 4,
  CONSTRUCTION: 5,
  CS: 6,
  COMPLETED: 7
};

export const LABELS = {
  RECEIVED: '주문접수',
  MEASURE: '실측',
  DRAWING: '도면',
  CONFIRM: '고객컨펌',
  PRODUCTION: '생산',
  CONSTRUCTION: '시공',
  CS: 'CS',
  COMPLETED: '완료'
};

// 관리자 전용 목표(AS 3종·삭제). 본공정 RANK 밖이라 서버에 admin_override 를 함께 싣는다.
const ADMIN_ONLY_TARGETS = {
  AS_RECEIVED: 'AS',
  AS: 'AS',
  AS_COMPLETED: 'AS',
  DELETED: 'DELETED'
};

// 서버가 내는 거부 코드를 사람 말로 옮긴 표. 여기 있는 것들은 사유를 더 적어도
// 뚫리지 않는다(모델에 길이 없거나, 권한 자체가 없거나, 정합 축이다).
export const ERROR_MESSAGES = {
  AS_NO_PATH: '진행 중인 AS 는 접수로 되돌릴 수 없습니다. AS 를 완료한 뒤 다시 접수하세요.',
  ADMIN_ONLY: '관리자만 검사를 건너뛸 수 있습니다.',
  REASON_REQUIRED: '검사를 건너뛰려면 사유가 필요합니다.',
  IF_MATCH_UNSUPPORTED_TARGET:
    '이 목표는 다른 탭 감지(If-Match)를 아직 지원하지 않습니다. 새로고침 후 다시 시도하세요.'
};

// 남은 제품 문지기(제품마다 '시공 끝' 2단계 N4). 관리자 뚫기로는 못 넘고, 확인을 받아
// close_remaining_items 로 남은 제품을 시공 끝으로 찍어 한 번 더 보낸다(사유는 위 칸 그대로).
export const ITEMS_OPEN_CODE = 'ITEMS_CONSTRUCTION_OPEN';
export const CLOSE_ITEMS_CONFIRM = '남은 제품도 시공 끝으로 찍고 넘길까요?';

// 확인 창 글 — 일괄은 막힌 주문마다 한 줄("#12 11/17 부엌가구"), 단건은 서버 글 그대로.
export function closeItemsText(payload) {
  const blocked = (payload && payload.data && Array.isArray(payload.data.blocked)) ? payload.data.blocked : [];
  if (blocked.length) {
    return '남은 제품 시공이 있는 주문 ' + blocked.length + '건\n' + blocked.map(function (it) {
      return '#' + it.order_id + ' ' + (it.remaining_summary || '남은 제품');
    }).join('\n');
  }
  return (payload && (payload.message || payload.error)) || '';
}

export function adminTargetKind(code) {
  return ADMIN_ONLY_TARGETS[String(code || '').trim()] || '';
}

// 열린 AS(접수 · 처리 중) 주문은 단계만 옮기고 주문 상태의 AS 표시는 그대로 둔다(서버 as_overlay_kept).
// 단건은 data.as_overlay_kept, 일괄은 data.results[].as_overlay_kept 로 온다.
const AS_OVERLAY_KEPT_MSG = 'AS 표시는 그대로 남습니다. 잘못 접수한 AS 는 [AS 접수 취소]로 지워 주세요.';

export function asOverlayKeptText(data) {
  if (!data) return '';
  let count = data.as_overlay_kept ? 1 : 0;
  (Array.isArray(data.results) ? data.results : []).forEach(function (it) {
    if (it && it.as_overlay_kept) count += 1;
  });
  if (!count) return '';
  return (count > 1 ? 'AS 접수 중인 주문 ' + count + '건: ' : '') + AS_OVERLAY_KEPT_MSG;
}

// 정합 축(다른 탭 감지·멱등 키) 거부 코드. 사유를 적어도 뚫리지 않으므로 문구가 다르다.
const REV_CONFLICT_CODES = [
  'REVISION_CONFLICT',
  'REVISION_ERROR',
  'PRECONDITION_REQUIRED',
  'IDEMPOTENCY_KEY_EXPIRED',
  'IDEMPOTENCY_KEY_CONFLICT'
];
export const REV_CONFLICT_MSG =
  '다른 탭/사용자가 이미 상태를 변경했습니다. 새로고침 후 다시 시도하세요.';

// 코드가 아예 없는 옛 응답도 정합 축으로 본다(기존 문구 보존).
export function isRevConflictCode(code) {
  return !code || REV_CONFLICT_CODES.indexOf(code) !== -1;
}

// admin_override 는 ADMIN 전용이다 — canOverride() 는 MANAGER 까지 포함하므로 쓰지 않는다.
export function isAdminRole() {
  const ctl = window.FomsAdminOverride;
  if (ctl && typeof ctl.canOverride === 'function') {
    return !!ctl.canOverride();
  }
  return String(window.MY_ROLE || '').toUpperCase() === 'ADMIN';
}

// Q5(2차 묶음 2a-2): 생산 이후로 강제 변경할 때 도면이 수령 확정(CONFIRMED)이 아니면 경고 한 줄.
// 문구는 서버 stage_override_drawing_warning(foms/services/orders/confirm_drawing_gate.py)과
// 같은 글자다. 서버는 넘긴 순간의 도면 상태를 STAGE_OVERRIDE 기록에 남긴다(막지는 않는다).
const DRAWING_STATUS_WORDS = { RETURNED: '수정 중', TRANSFERRED: '수령 전' };
const PRODUCTION_AND_AFTER = { PRODUCTION: true, CONSTRUCTION: true, CS: true, COMPLETED: true };
const DRAWING_UNKNOWN_WARNING =
  '도면이 확정되지 않은 주문이면 옛 도면으로 생산될 수 있어요. 고객컨펌 완료 여부를 먼저 확인하세요.';

export function drawingWarningText(status, to) {
  if (!PRODUCTION_AND_AFTER[String(to || '').trim()]) return '';
  if (status === null || status === undefined || status === '') return DRAWING_UNKNOWN_WARNING;
  const s = String(status).trim().toUpperCase();
  if (s === 'CONFIRMED') return '';
  const word = DRAWING_STATUS_WORDS[s] || '기록 없음';
  return '도면이 아직 확정되지 않았어요(지금 상태: ' + word + '). 옛 도면으로 생산될 수 있어요.';
}

// 한 건이면 그 주문의 여는 버튼(data-drawing-status, 서버 판정 정본 필터)에서 읽는다. 모르면 null.
export function resolveDrawingStatus(opts, orderIds) {
  if (opts && opts.drawingStatus !== undefined && opts.drawingStatus !== null) {
    return String(opts.drawingStatus);
  }
  if (!orderIds || orderIds.length !== 1) return null;
  const btns = document.querySelectorAll('[data-erp-stage-override-open][data-drawing-status]');
  for (let i = 0; i < btns.length; i += 1) {
    if (Number(btns[i].getAttribute('data-order-id')) === orderIds[0]) {
      return btns[i].getAttribute('data-drawing-status');
    }
  }
  return null;
}

export const BLOCK_MSG =
  '단계 역행/건너뛰기는 「단계 강제 변경」에서 사유·확인 후 진행하세요.';
