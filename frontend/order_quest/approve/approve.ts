/** 카드의 승인 단추를 누르면 할 일을 승인한다. */
import { shell as erpShell } from '../../shell/bridges/shell';
import { ask } from '../../shell/hub';
import { rememberPlace, restorePlace } from './place';

interface ApproveAnswer {
  success?: boolean;
  code?: string;
  message?: string;
  error?: string;
  completion_blocked?: { message: string };
  retransitioned?: boolean;
  auto_transitioned?: boolean;
  next_stage?: string;
  missing_team_labels?: string[];
}

interface Approval {
  url: string;
  headers: Record<string, string>;
  payload: { team?: string };
}

/** 관리자 강제 진행 창(다른 구역이 내놓는다). */
interface AdminOverride {
  retry?: (request: {
    url: string;
    method: string;
    headers: Record<string, string>;
    body: { team?: string };
    code: string;
    message: string;
  }) => Promise<{ ok: true; data: ApproveAnswer } | { ok: false; data?: ApproveAnswer } | null>;
}

// '다시 넘기기' 단추(끝낸 할 일을 다음 단계로 다시 넘김)도 같은 승인 API 에 POST {} 를 보낸다.
const SELECTOR = '.erp-mobile-quest-approve-assignee, .erp-mobile-quest-approve-team, .erp-queue-card__quest-approve, .erp-queue-card__quest-retransition, .erp-mobile-quest-retransition';

function toast(message: string) {
  if (!message) return;
  const flash = ask<(text: string) => void>('fomsFlashToast');
  if (flash) {
    flash(message);
  } else {
    alert(message);
  }
}

function invalidateShellCache() {
  const shell = erpShell();
  if (!shell) return;
  if (typeof shell.invalidatePrimaryNavFragmentCache === 'function') {
    shell.invalidatePrimaryNavFragmentCache();
  } else if (typeof shell.invalidateFragmentCache === 'function') {
    shell.invalidateFragmentCache(true);
  }
}

/** 승인 후 결과 문장 — 단계가 옮겨졌는지 서버 응답으로만 말한다. */
function resultMessage(data: ApproveAnswer): string {
  if (data.completion_blocked) {
    return data.completion_blocked.message;
  }
  if ((data.retransitioned || data.auto_transitioned) && data.next_stage) {
    return data.next_stage + ' 단계로 넘겼습니다.';
  }
  const missing = data.missing_team_labels || [];
  if (missing.length) return '기록했습니다 — 남은 팀: ' + missing.join(', ');
  return '기록했습니다.';
}

/**
 * 현재 화면을 실제로 다시 읽는다.
 * @param {string} anchor 상세 화면의 퀘스트 섹션 앵커(목록에서는 빈 문자열).
 */
function refreshAfterApprove(anchor: string) {
  if (anchor && window.location.hash !== anchor && window.history && window.history.replaceState) {
    window.history.replaceState(
      null,
      '',
      window.location.pathname + window.location.search + anchor
    );
  }
  window.location.reload();
}

/**
 * 관리자가 승인하려다 막혔으면(도면은 전용 단추로만 넘긴다 등) 까닭을 받아 한 번만 다시 보낸다.
 * 그래도 막히면 던진다.
 */
async function retryAsAdmin(approval: Approval, refused: ApproveAnswer): Promise<ApproveAnswer> {
  const ctl = ask<AdminOverride>('FomsAdminOverride');
  const again = (ctl && typeof ctl.retry === 'function')
    ? await ctl.retry({
      url: approval.url, method: 'POST', headers: approval.headers, body: approval.payload,
      code: refused.code || '', message: refused.message || refused.error || ''
    })
    : null;
  if (again && again.ok) return again.data;
  const failed = (again && again.data) || refused;
  // 서버가 준 코드까지 보여야 왜 막혔는지 알 수 있다.
  const detail = failed.code ? ' (' + failed.code + ')' : '';
  throw new Error((failed.message || failed.error || '처리하지 못했습니다') + detail);
}

async function sendApproval(approval: Approval): Promise<ApproveAnswer> {
  const res = await fetch(approval.url, {
    method: 'POST',
    headers: approval.headers,
    body: JSON.stringify(approval.payload)
  });
  const data: ApproveAnswer = await res.json();
  return data.success ? data : retryAsAdmin(approval, data);
}

async function approve(btn: HTMLButtonElement) {
  const orderId = btn.getAttribute('data-order-id');
  if (!orderId) return;
  const team = btn.getAttribute('data-team');
  const confirmText = btn.getAttribute('data-confirm');
  if (confirmText && !window.confirm(confirmText)) return;

  const anchor = btn.getAttribute('data-refresh-anchor') || '';
  btn.disabled = true;
  try {
    const data = await sendApproval({
      url: '/api/orders/' + orderId + '/quest/approve',
      headers: { 'Content-Type': 'application/json' },
      payload: team ? { team: team } : {}
    });
    invalidateShellCache();
    toast(resultMessage(data));
    // 목록(앵커 없음)에서만 자리 복원 — 상세는 앵커가 자리를 잡는다.
    if (!anchor) rememberPlace(orderId);
    refreshAfterApprove(anchor);
  } catch (error) {
    btn.disabled = false;
    alert(String((error as Error | null)?.message || error || '처리 중 오류가 발생했습니다.'));
  }
}

/** 화면이 바뀔 때마다 다시 불려도 문서 듣기는 한 번만 건다. */
let started = false;

export function startQuestApprove(): void {
  if (started) return;
  started = true;
  document.addEventListener('click', function (event) { // perf-ok: 바깥 틀이 문서마다 한 번만 싣는다
    const btn = (event.target as Element).closest<HTMLButtonElement>(SELECTOR);
    if (!btn) return;
    // 링크형 CTA(전용 command 단계·상세로 보내는 경우)는 가로채지 않는다.
    if (btn.tagName === 'A') return;
    event.preventDefault();
    approve(btn);
  });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', restorePlace); // perf-ok: DOMContentLoaded 는 문서마다 한 번만 울린다
  } else {
    restorePlace();
  }
}
