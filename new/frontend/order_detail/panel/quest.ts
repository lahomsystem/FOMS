/** 할 일을 승인한다. */
import { shell } from '../../shell/bridges/shell';
import { ask } from '../../shell/hub';
import { STAGE_LABELS, TEAM_LABELS, label } from './core';
import { needed } from './needed';
import type { OrderId } from './types';

interface ApproveAnswer {
  success?: boolean;
  code?: string;
  message?: string;
  error?: string;
  /** 확인은 적었지만 보류나 AS 때문에 완료로 넘어가지 못했다. */
  completion_blocked?: { message: string };
  retransitioned?: boolean;
  auto_transitioned?: boolean;
  next_stage?: string;
  all_approved?: boolean;
  missing_teams?: string[];
}

interface Approval {
  url: string;
  method: 'POST';
  headers: Record<string, string>;
  body: { team?: string };
}

/** 관리자 강제 진행 창(다른 구역이 내놓는다). */
interface AdminOverride {
  retry?: (request: Approval & { code: string; message: string }) => Promise<{ ok?: boolean; data?: ApproveAnswer | null } | null>;
}

/** 다음 단계로 넘어가는 승인은 되돌리기 어려워 먼저 묻고, 두 번 눌리지 않게 단추를 잠근다. */
function beginQuestApprove(btn: HTMLButtonElement): boolean {
  if (btn.disabled) return false;
  const question = btn.dataset.confirm;
  if (question && !window.confirm(question)) return false;
  btn.disabled = true;
  return true;
}

/** 막힌 승인을 관리자가 까닭을 적고 한 번만 다시 보낸다. 그래도 안 되면 null 이다. */
async function punchQuestApprove(approval: Approval, refused: ApproveAnswer): Promise<ApproveAnswer | null> {
  const again = await ask<AdminOverride>('FomsAdminOverride')?.retry?.({
    ...approval, code: refused.code || '', message: refused.message || refused.error || ''
  });
  return again?.ok && again.data?.success ? again.data : null;
}

function failQuestApprove(btn: HTMLButtonElement, refused: ApproveAnswer): void {
  btn.disabled = false;
  const code = refused.code ? ` (${refused.code})` : '';
  alert(`처리하지 못했습니다: ${refused.message || refused.error || '알 수 없는 오류'}${code}`);
}

/** 승인한 뒤 알릴 말. 아직 승인할 팀이 남았으면 undefined 다. */
function doneMessage(answer: ApproveAnswer): string | undefined {
  if (answer.completion_blocked) return answer.completion_blocked.message;
  if ((answer.retransitioned || answer.auto_transitioned) && answer.next_stage) {
    return `${label(STAGE_LABELS, answer.next_stage, answer.next_stage)} 단계로 넘겼습니다`;
  }
  return answer.all_approved ? '기록했습니다' : undefined;
}

function teamsLeftMessage(answer: ApproveAnswer): string {
  const teams = needed(answer.missing_teams, 'missing_teams').map((team) => label(TEAM_LABELS, team, team));
  return `기록했습니다 — 남은 팀: ${teams.join(', ')}`;
}

function say(message: string): void {
  const flash = ask<(text: string) => void>('fomsFlashToast') ?? alert;
  flash(message);
}

async function sendApproval(approval: Approval): Promise<ApproveAnswer> {
  const { url, method, headers, body } = approval;
  const response = await fetch(url, { method, headers, body: JSON.stringify(body) });
  return response.json();
}

async function approve(orderId: OrderId, body: Approval['body'], btn: HTMLButtonElement, tell: (answer: ApproveAnswer) => void): Promise<void> {
  if (!beginQuestApprove(btn)) return;
  const approval: Approval = {
    url: `/api/orders/${orderId}/quest/approve`, method: 'POST', headers: { 'Content-Type': 'application/json' }, body
  };
  try {
    const first = await sendApproval(approval);
    const answer = first.success ? first : await punchQuestApprove(approval, first);
    if (!answer) {
      failQuestApprove(btn, first);
      return;
    }
    shell()?.invalidatePrimaryNavFragmentCache?.();
    tell(answer);
    window.location.reload();
  } catch (err) {
    btn.disabled = false;
    console.error('승인 실패:', err);
    alert('처리 중 오류가 발생했습니다.');
  }
}

export function approveQuestTeam(orderId: OrderId, team: string | undefined, btn: HTMLButtonElement): Promise<void> {
  return approve(orderId, { team }, btn, (answer) => say(doneMessage(answer) ?? teamsLeftMessage(answer)));
}

/** 담당자 승인은 남은 팀을 따지지 않는다. 알릴 말이 없으면 바로 다시 연다. */
export function approveQuestAssignee(orderId: OrderId, btn: HTMLButtonElement): Promise<void> {
  return approve(orderId, {}, btn, (answer) => {
    const message = doneMessage(answer);
    if (message) say(message);
  });
}
