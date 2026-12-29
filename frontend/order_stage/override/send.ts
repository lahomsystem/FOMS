/** 까닭 창에 적은 것을 서버에 보내고, 답에 맞춰 화면을 고친다. */
import { reasonText } from '../../shell/api';
import { retry } from './admin-ask';
import { noteServerStage } from './guard';
import { closeModal, pending, takePending } from './move';
import { currentMutationVersion, showError } from './rules';
import type { OrderPage, PendingMove, StageAnswer, StageData } from './types';
import {
  CLOSE_ITEMS_CONFIRM,
  ERROR_MESSAGES,
  ITEMS_OPEN_CODE,
  REV_CONFLICT_MSG,
  adminTargetKind,
  asOverlayKeptText,
  closeItemsText,
  isAdminRole,
  isRevConflictCode,
} from './words';

interface MoveBody {
  order_ids?: number[];
  to_stage: string;
  reason: string;
  confirm: true;
  include_as?: boolean;
  admin_override?: true;
  override_reason?: string;
  close_remaining_items?: true;
}

interface MoveRequest {
  url: string;
  headers: Record<string, string>;
  body: MoveBody;
}

interface Reply {
  status: number;
  data: StageAnswer | null;
}

/** 창에 적은 것을 읽는다. 빠진 것이 있으면 알리고 null 을 준다. */
function readForm(): { to: string; reason: string } | null {
  const toEl = document.getElementById('erp-stage-override-to') as HTMLSelectElement | null;
  const reasonEl = document.getElementById('erp-stage-override-reason') as HTMLTextAreaElement | null;
  const confirmEl = document.getElementById('erp-stage-override-confirm') as HTMLInputElement | null;
  const to = toEl ? toEl.value : '';
  const reason = reasonEl ? reasonEl.value.trim() : '';
  let missing = '';
  if (!to) missing = '목표 단계를 선택하세요.';
  else if (!reason) missing = '사유를 입력하세요.';
  else if (!confirmEl || !confirmEl.checked) missing = '확인 체크가 필요합니다.';
  if (missing) {
    showError(missing);
    return null;
  }
  return { to, reason };
}

function buildBody({ orderIds, bulk }: PendingMove, to: string, reason: string): MoveBody {
  const body: MoveBody = bulk
    ? { order_ids: orderIds, to_stage: to, reason, confirm: true }
    : { to_stage: to, reason, confirm: true };
  if (bulk) {
    const includeAs = document.getElementById('erp-stage-override-include-as') as HTMLInputElement | null;
    body.include_as = !!(includeAs && includeAs.checked);
  }
  // AS · 삭제로 옮기는 요청에는 admin_override 를 켜야 서버가 받는다.
  // 완료도 CS 확인을 지나야 해서 관리자일 때만 켠다. 매니저가 보내면 409 로 막힌다.
  // 사유는 창의 사유 칸에 적은 글을 그대로 쓴다. 두 번 적게 하지 않는다.
  if (adminTargetKind(to) || (to === 'COMPLETED' && isAdminRole())) {
    body.admin_override = true;
    body.override_reason = reason;
  }
  return body;
}

function buildRequest(move: PendingMove, to: string, reason: string): MoveRequest {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    'X-Requested-With': 'XMLHttpRequest'
  };
  // 여러 건은 주문마다 판 번호가 달라 보내지 않는다
  const version = move.bulk ? null : currentMutationVersion();
  if (version !== null) headers['If-Match'] = String(version);
  return {
    url: move.bulk
      ? '/api/orders/workflow/stage-override/bulk'
      : '/api/orders/' + move.orderIds[0] + '/workflow/stage-override',
    headers,
    body: buildBody(move, to, reason),
  };
}

async function post({ url, headers, body }: MoveRequest): Promise<Reply> {
  const response = await fetch(url, { method: 'POST', headers, body: JSON.stringify(body) });
  return { status: response.status, data: await response.json() as StageAnswer | null };
}

function codeOf({ data }: Reply): string {
  return String((data && data.code) || '').trim();
}

// 거절된 까닭을 사람 말로 띄운다. 409 는 코드를 보고 가른다. 다른 탭에서 먼저 고친 경우만
// '다른 탭' 글을 쓰고, INVALID_STAGE 같은 나머지는 서버가 준 글을 그대로 보여 준다.
function showFailure(reply: Reply): void {
  if (reply.data?.left_as_is) { // 보류 창을 그냥 닫았다
    showError('');
    return;
  }
  const code = codeOf(reply);
  if (ERROR_MESSAGES[code]) {
    showError(ERROR_MESSAGES[code]);
    return;
  }
  if (reply.status === 409 && isRevConflictCode(code)) {
    showError(REV_CONFLICT_MSG);
    return;
  }
  showError(reasonText(reply.data && (reply.data.error || reply.data.message)) || '변경 실패');
}

/** 화면이 들고 있는 단계를 새 단계로 고친다. */
function showNewStage(to: string): void {
  const stageEl = document.getElementById('erp-workflow-stage') as HTMLSelectElement | null;
  if (stageEl) stageEl.value = to;
  noteServerStage(to);
  const saved = (window as OrderPage).__erpLastStructuredData;
  if (saved && typeof saved === 'object') {
    saved.workflow = saved.workflow || {};
    saved.workflow.stage = to;
  }
}

function tellLeftovers(data: StageData | null | undefined): void {
  // AS 접수 · 완료 주문은 한꺼번에 바꿀 때 뺀다. 바꾸면 AS 화면에서 사라진다.
  const skippedAs = (data && data.skipped_as) || [];
  if (skippedAs.length) {
    window.alert('AS 상태라 제외한 주문 ' + skippedAs.length + '건: '
      + skippedAs.map((order) => '#' + order.order_id).join(', ')
      + '\n' + ((data && data.warning) || ''));
  }
  // 단계는 옮겼지만 AS 표시는 남았다 — 지워진 줄 알고 넘어가지 않게 알린다.
  const keptText = asOverlayKeptText(data);
  if (keptText) window.alert(keptText);
}

function applySuccess(to: string, answer: StageAnswer): void {
  // 새 판 번호를 적어 둔다. 그래야 다음 저장이 옛 번호로 나가 거절되지 않는다.
  if (answer.data && typeof answer.data.mutation_version === 'number') {
    (window as OrderPage).__erpLastMutationVersion = answer.data.mutation_version;
  }
  // AS · 삭제는 본 단계를 옮기지 않는다. 단계 칸을 바꾸면 화면이 실제와 달라진다.
  if (!adminTargetKind(to)) showNewStage(to);
  tellLeftovers(answer.data);

  const done = takePending(); // 창이 닫힐 때 취소로 치지 않게 먼저 비운다
  closeModal();
  done?.resolve(answer);
  if (done && typeof done.options.onSuccess === 'function') done.options.onSuccess(answer);
  else if (!done || !done.options.skipReload) window.location.reload();
}

// 남은 제품이 있어 막혔다 — 막힌 주문 목록(일괄)이나 서버 글(단건)을 보여 주고, 확인을 받으면
// 남은 제품을 찍고 다시 보낸다. 동의한 사람이 어느 주문의 무엇을 찍는지 다 보게 한다.
async function resendClosingItems(request: MoveRequest, blocked: Reply): Promise<void> {
  const text = closeItemsText(blocked.data);
  if (!window.confirm((text ? text + '\n\n' : '') + CLOSE_ITEMS_CONFIRM)) {
    showFailure(blocked);
    return;
  }
  const again = await post({ ...request, body: { ...request.body, close_remaining_items: true } });
  if (again.data && again.data.success) applySuccess(request.body.to_stage, again.data);
  else showFailure(again);
}

async function send(request: MoveRequest): Promise<void> {
  const to = request.body.to_stage;
  const first = await post(request);
  if (first.data && first.data.success) {
    applySuccess(to, first.data);
    return;
  }
  const code = codeOf(first);
  if (first.status === 409 && code === ITEMS_OPEN_CODE) {
    await resendClosingItems(request, first);
    return;
  }
  // 막힌 사람이 관리자면 사유를 물어 딱 한 번 다시 보낸다. 다시 보내지 않았으면 처음 받은 까닭을 띄운다.
  const message = (first.data && (first.data.message || first.data.error)) || '';
  const again = await retry<StageAnswer>({ ...request, method: 'POST', code, message });
  if (!again.retried) showFailure(first);
  else if (again.ok && again.data) applySuccess(to, again.data);
  else showFailure(again);
}

export function submitOverride(): void {
  if (!pending) return;
  const form = readForm();
  if (!form) return;
  const button = document.getElementById('erp-stage-override-submit') as HTMLButtonElement | null;
  if (button) button.disabled = true;
  showError('');
  send(buildRequest(pending, form.to, form.reason))
    .catch(() => showError('서버 통신 오류'))
    .finally(() => { if (button) button.disabled = false; });
}
