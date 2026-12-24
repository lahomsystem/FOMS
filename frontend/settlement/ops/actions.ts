/** 목록의 두 저장 단추. 잔금 입금 확인과 정산 비용 청구. */

import { find, setHidden, setText } from '../lib/dom';
import { postBalanceConfirm, postSettlementIssue, Refused } from './api';
import { rowById } from './model';
import type { Board } from './model';
import { clearNotice, part, showNotice } from './view';

const OFFLINE = '네트워크 오류입니다. 잠시 후 다시 시도하세요.';
const ALL_REQUIRED = '세 항목이 모두 있어야 청구가 기록됩니다.';

function failureText(error: unknown): string {
  return error instanceof Refused ? error.message : OFFLINE;
}

/** 안내 글에 적는 주문 이름. "시험손님가 #12" 꼴이다. */
function orderName(board: Board, orderId: string): string {
  const row = rowById(board, orderId);
  return `${row ? `${row.customer_name} ` : ''}#${orderId}`;
}

export async function confirmBalance(board: Board, orderId: string): Promise<void> {
  if (board.busy) return;
  const name = orderName(board, orderId);
  board.busy = true;
  clearNotice(board.root);
  try {
    await postBalanceConfirm(orderId);
    showNotice(board.root, 'ok', '잔금 입금을 확인했습니다.', `${name} — 목록을 다시 읽었습니다.`);
    await board.load();
  } catch (error) {
    showNotice(board.root, 'error', '입금 확인에 실패했습니다.', failureText(error));
  } finally {
    board.busy = false;
  }
}

function field(board: Board, name: string): HTMLInputElement | null {
  return find<HTMLInputElement>(board.root, `[data-settlement-ops-issue-${name}]`);
}

export function openIssueForm(board: Board, orderId: string): void {
  board.issueOrderId = orderId;
  setText(part(board.root, 'issue-target'), orderName(board, orderId));
  setHidden(part(board.root, 'issue-form'), false);
  field(board, 'department')?.focus();
}

export function closeIssueForm(board: Board): void {
  board.issueOrderId = null;
  setHidden(part(board.root, 'issue-form'), true);
  for (const name of ['amount', 'reason', 'department']) {
    const input = field(board, name);
    if (input) input.value = '';
  }
}

type Claim = { department: string; amount: number; reason: string };

/** 양식의 값을 읽는다. 빠진 것이 있으면 무엇이 빠졌는지 글로 돌려준다. */
function readClaim(board: Board): Claim | string {
  const department = field(board, 'department')?.value || '';
  const amount = parseInt(field(board, 'amount')?.value || '', 10);
  const reason = (field(board, 'reason')?.value || '').trim();
  if (!department) return '귀속 부서를 고르세요.';
  if (!Number.isFinite(amount) || amount === 0) return '청구 금액을 숫자로 입력하세요.';
  if (!reason) return '사유를 입력하세요.';
  return { department, amount, reason };
}

function setSubmitDisabled(board: Board, disabled: boolean): void {
  const submit = find<HTMLButtonElement>(board.root, '[data-settlement-ops-issue-submit]');
  if (submit) submit.disabled = disabled;
}

export async function submitIssue(board: Board): Promise<void> {
  const orderId = board.issueOrderId;
  if (board.busy || !orderId) return;
  const claim = readClaim(board);
  if (typeof claim === 'string') {
    showNotice(board.root, 'error', claim, ALL_REQUIRED);
    return;
  }
  board.busy = true;
  setSubmitDisabled(board, true);
  try {
    await postSettlementIssue(orderId, claim);
    showNotice(board.root, 'ok', '정산 비용 청구를 기록했습니다.', `#${orderId} — 목록을 다시 읽었습니다.`);
    closeIssueForm(board);
    await board.load();
  } catch (error) {
    showNotice(board.root, 'error', '정산 청구에 실패했습니다.', failureText(error));
  } finally {
    board.busy = false;
    setSubmitDisabled(board, false);
  }
}
