/** 카드의 승인 단추를 누르면 할 일을 승인한다. */
import { rememberPlace, restorePlace } from './place';

// 재전이 버튼(완료 quest 를 다음 단계로 다시 넘김)도 같은 승인 API 에 POST {} 를 보낸다.
const SELECTOR = '.erp-mobile-quest-approve-assignee, .erp-mobile-quest-approve-team, .erp-queue-card__quest-approve, .erp-queue-card__quest-retransition, .erp-mobile-quest-retransition';

function toast(message) {
  if (!message) return;
  if (window.fomsFlashToast) {
    window.fomsFlashToast(message);
  } else {
    alert(message);
  }
}

function invalidateShellCache() {
  const shell = window.FOMS_ERP_SHELL;
  if (!shell) return;
  if (typeof shell.invalidatePrimaryNavFragmentCache === 'function') {
    shell.invalidatePrimaryNavFragmentCache();
  } else if (typeof shell.invalidateFragmentCache === 'function') {
    shell.invalidateFragmentCache(true);
  }
}

/** 승인 후 결과 문장 — 단계가 옮겨졌는지 서버 응답으로만 말한다. */
function resultMessage(data) {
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
function refreshAfterApprove(anchor) {
  if (anchor && window.location.hash !== anchor && window.history && window.history.replaceState) {
    window.history.replaceState(
      null,
      '',
      window.location.pathname + window.location.search + anchor
    );
  }
  window.location.reload();
}

async function approve(btn) {
  const orderId = btn.getAttribute('data-order-id');
  if (!orderId) return;
  const team = btn.getAttribute('data-team');
  const confirmText = btn.getAttribute('data-confirm');
  if (confirmText && !window.confirm(confirmText)) return;

  const anchor = btn.getAttribute('data-refresh-anchor') || '';
  btn.disabled = true;
  try {
    const url = '/api/orders/' + orderId + '/quest/approve';
    const headers = { 'Content-Type': 'application/json' };
    const payload = team ? { team: team } : {};
    const res = await fetch(url, {
      method: 'POST',
      headers: headers,
      body: JSON.stringify(payload)
    });
    let data = await res.json();
    if (!data.success) {
      // 관리자가 업무 게이트(도면 전용 경로 등)에 막혔으면 사유를 받아 한 번만 다시 보낸다.
      const ctl = window.FomsAdminOverride;
      const again = (ctl && typeof ctl.retry === 'function')
        ? await ctl.retry({
          url: url, method: 'POST', headers: headers, body: payload,
          code: data.code || '', message: data.message || data.error || ''
        })
        : null;
      if (again && again.ok) {
        data = again.data;
      } else {
        const failed = (again && again.data) || data;
        // 서버 code(COMMAND_REQUIRED·QUEST_INCOMPLETE·전이 충돌)까지 노출해야 원인 파악이 된다.
        const detail = failed.code ? ' (' + failed.code + ')' : '';
        throw new Error((failed.message || failed.error || '처리하지 못했습니다') + detail);
      }
    }
    invalidateShellCache();
    toast(resultMessage(data));
    // 목록(앵커 없음)에서만 자리 복원 — 상세는 앵커가 자리를 잡는다.
    if (!anchor) rememberPlace(orderId);
    refreshAfterApprove(anchor);
  } catch (error) {
    btn.disabled = false;
    alert(String((error && error.message) || error || '처리 중 오류가 발생했습니다.'));
  }
}

export function startQuestApprove(): void {
  document.addEventListener('click', function (event) {
    var btn = event.target.closest(SELECTOR);
    if (!btn) return;
    // 링크형 CTA(전용 command 단계·상세로 보내는 경우)는 가로채지 않는다.
    if (btn.tagName === 'A') return;
    event.preventDefault();
    approve(btn);
  });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', restorePlace);
  } else {
    restorePlace();
  }
}
