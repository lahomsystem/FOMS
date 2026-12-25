/** 한꺼번에 보내기와 실패한 집 다시 보내기. */
import { rowOf } from './rows';
import { BASE, type Plan, say, watch } from './watch';
import { confirmText, type Queued, queuedText, resultText, retryConfirmText } from './words';

const ENDPOINT = BASE + 'bulk-dispatch';
const RETRY_LABEL = '이 집 다시 보내기';

/** 보낸다. 거절당하거나 끊기면 띠에 까닭을 알리고, 단추를 다시 연 뒤 null 을 돌려준다. */
async function sendFrom(btn: HTMLButtonElement, label: string | null, url: string, payload: object): Promise<Queued | null> {
  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify(payload),
    });
    const body = await response.json();
    if (response.ok && body && body.success) return body.data || {};
    say(btn, (body && body.error) || '요청에 실패했습니다.');
  } catch (error) {
    say(btn, '요청에 실패했습니다: ' + error);
  }
  btn.disabled = false;
  btn.textContent = label;
  return null;
}

/** 보낼 수 있는 집이 없으면 끝이다. 남은 집으로 세면, 먼저 해결할 집이 있는 날에는 끝나지 않는다. */
function bulkPlan(btn: HTMLButtonElement): Plan {
  return {
    anchor: btn,
    isDone: (state) => state.eligible === 0,
    progress: (state) => '보내는 중… 발송된 집 ' + state.sent + '집 · 남은 집 ' + state.count + '집.',
    finish(state, exhausted) {
      say(btn, resultText(state, exhausted));
      btn.setAttribute('data-naver-bulk-dispatch-count', String(state.eligible));
      btn.textContent = state.eligible ? '남은 ' + state.eligible + '집 다시 보내기' : '오늘 보낼 집이 남지 않았습니다';
      btn.disabled = !state.eligible;
    },
  };
}

export async function runBulk(btn: HTMLButtonElement): Promise<void> {
  const count = btn.getAttribute('data-naver-bulk-dispatch-count') || '0';
  if (!window.confirm(confirmText(count))) return;
  btn.disabled = true;
  const label = btn.textContent;
  btn.textContent = '보내는 중…';
  say(btn, '발송처리를 요청하는 중…');
  const queued = await sendFrom(btn, label, ENDPOINT, {});
  if (!queued) return;
  say(btn, queuedText(queued));
  await watch(bulkPlan(btn));
}

/** 이 집을 보냈거나 실패한 까닭이 바뀌면 끝이다. 까닭이 그대로면 서버가 아직 이 집을 보내 보지 않은 것이다. */
function retryPlan(btn: HTMLButtonElement, linkId: string): Plan {
  let before: string | null = null;
  return {
    anchor: btn,
    isDone(state) {
      const row = rowOf(state, linkId);
      if (!row || row.state !== 'failed') return true;
      const reason = row.failure_reason || '';
      if (before === null) before = reason;
      return reason !== before;
    },
    progress: () => '다시 보냈습니다 — 결과를 기다리는 중…',
    finish(state, exhausted) {
      if (rowOf(state, linkId)?.state !== 'failed') {
        say(btn, '이 집 발송처리 완료.');
        return;
      }
      say(btn, exhausted
        ? '아직 결과가 안 왔습니다 — 잠시 뒤 새로고침해 확인하세요.'
        : '다시 보냈지만 또 실패했습니다 — 사유를 확인하세요.');
    },
  };
}

export async function retryOne(btn: HTMLButtonElement): Promise<void> {
  const linkId = btn.getAttribute('data-naver-dispatch-retry');
  if (!linkId || !window.confirm(retryConfirmText())) return;
  btn.disabled = true;
  btn.textContent = '보내는 중…';
  say(btn, '실패한 집 하나를 다시 보내는 중…');
  const queued = await sendFrom(btn, RETRY_LABEL, BASE + encodeURIComponent(linkId) + '/fulfillment', { action: 'dispatch' });
  if (!queued) return;
  say(btn, '다시 보냈습니다 — 결과를 기다리는 중…');
  await watch(retryPlan(btn, linkId));
}
