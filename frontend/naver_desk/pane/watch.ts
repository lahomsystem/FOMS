/** 보낸 일이 끝났는지 몇 초마다 묻는다. */
import { safeId } from '../lib/dom';
import { paneToken } from './load';
import { POST_REFRESH_TIMEOUT_MS, lockPaneActions, softRefresh } from './refresh';

/** 집의 워커 처리 표식만 묻는 읽기 전용 경로(폴링 대상). */
const STATE_URL = '/admin/naver-ingest/triage/fulfillment-state';
/** 폴링 주기·마감. **끝이 있어야 한다** — 무한 폴링 금지(nav 뱃지 부하와 겹친다). */
export const POLL_INTERVAL_MS = 2000;
export const POLL_TIMEOUT_MS = 25000;

/**
 * 폴링 경합 토큰과 타이머.
 * 집을 연속으로 조작하면 앞 폴링이 아직 돌고 있다. 늦게 온 폴링이 새 조작의 결과를
 * 덮으면 화면이 방금 누른 것과 다른 집·다른 작업을 말한다.
 */
let pollToken = 0;
let pollTimer: number | null = null;

/** 돌고 있는 폴링을 끊는다(새 조작·완료·마감). */
function stopWatch() {
    pollToken += 1;
    if (pollTimer !== null) {
        window.clearTimeout(pollTimer);
        pollTimer = null;
    }
}

/**
 * 불가역 작업의 결과를 기다렸다가 화면을 다시 그린다.
 *
 * @param {string} linkId 조작한 집의 대표 링크 id.
 * @param {string} baseRev POST 응답이 준 **enqueue 직전** 지문.
 * @param {string} label 사람이 읽는 작업 이름(발주확인·발송처리·취소).
 */
export function watchFulfillment(linkId: string, baseRev, label: string, baseErrorAt: string, baseSyncAt: string) {
    const id = safeId(linkId);
    if (!id) {
        return;
    }
    stopWatch();
    const mine = pollToken;
    // 시작 시점의 pane 을 기억한다 — 사용자가 다른 집을 열면 이 폴링은 남의 일이 된다.
    const paneAt = paneToken;
    let deadline = Date.now() + POLL_TIMEOUT_MS;
    // 2026-09-04: 조작 표식이 뒤집힌 것만 보고 손을 떼면 **한 박자 이르다**.
    // 조작 뒤 자동 다시 읽기(jobs.tasks._enqueue_refresh_after)가 **별도 잡**이라,
    // 그 잡이 raw_snapshot 을 갈아 끼우기 전 화면에서 폴링이 끝났다. 그래서 반품
    // 접수 직후 pane 에 `반품 승인` 버튼이 안 떴다(승인 술어 is_return_approvable 은
    // 우리 표식이 아니라 스냅샷의 클레임 상태를 본다) — 사람이 새로고침해야 나타났다.
    // 이제 조작 표식(rev)을 본 뒤 **다시 읽기 시각(sync_at)까지** 한 박자 더 본다.
    const baseSync = baseSyncAt || '';
    let sawAction = false;
    lockPaneActions();
    setPaneAck(label + ' 요청을 보냈습니다. 네이버 응답을 기다리는 중…');
    pollTimer = window.setTimeout(tick, POLL_INTERVAL_MS);

    /** 지금 상태가 조작 뒤 자동 다시 읽기까지 끝냈는가. */
    function synced(state: string) {
        return !!(state && state.sync_at && state.sync_at !== baseSync);
    }

    async function tick() {
        if (mine !== pollToken || paneAt !== paneToken) {
            return;
        }
        const state = await readFulfillmentState(id);
        if (mine !== pollToken || paneAt !== paneToken) {
            return;
        }
        if (!sawAction && state && state.rev && state.rev !== baseRev) {
            sawAction = true;
            await softRefresh();
            // 옛 실패가 남아 있는 주문에서 이번 동작을 실패로 말하지 않는다.
            // **모든 호출이 누르기 직전의 실패 시각을 넘긴다**(2026-09-04). 예전에는
            // `다시 읽기` 하나만 넘기고 나머지 여섯 갈래는 폴백으로 옛 동작을 남겼는데,
            // 그 유예 때문에 취소 승인이 **성공한** 직후 화면이 옛 취소 실패를
            // "네이버 취소 실패"라고 다시 말했다(사용자 2차 신고).
            const freshError = state.last_error
                && state.last_error_at !== (baseErrorAt || '');
            if (freshError) {
                // 실패한 조작에는 이어질 상태 변화가 없다 — 여기서 접는다.
                stopWatch();
                setPaneAck('네이버 ' + (state.action_label || label) + ' 실패: '
                    + state.last_error, true);
                return;
            }
            if (synced(state)) {
                // `다시 읽기` 처럼 조작 자체가 스냅샷을 갈아 끼우는 갈래다 — 끝.
                stopWatch();
                setPaneAck('네이버 ' + label + ' 완료.');
                return;
            }
            // 조작은 끝났다. 화면은 이미 그렸고 버튼도 풀렸다 — 남은 것은 네이버
            // 상태를 다시 읽어 오는 잡뿐이라 **잠그지 않고** 안내만 남긴다.
            setPaneAck('네이버 ' + label + ' 완료 — 최신 상태를 받아오는 중…');
            deadline = Date.now() + POST_REFRESH_TIMEOUT_MS;
        } else if (sawAction && synced(state)) {
            stopWatch();
            await softRefresh();
            setPaneAck('네이버 ' + label + ' 완료.');
            return;
        }
        if (Date.now() >= deadline) {
            // 무한 폴링 금지. 지금 시점의 서버 사실로 한 번 맞추고 접는다 — 버튼이
            // 다시 열려도 두 번 나가지 않는다(워커 서비스가 멱등을 지킨다).
            stopWatch();
            await softRefresh();
            if (sawAction) {
                // 조작은 성공했다. 못 받은 것은 **최신 스냅샷**뿐이라 그렇게 말한다 —
                // "결과가 안 왔다"고 하면 나간 조작을 안 나간 것처럼 읽는다.
                // 다시 읽기 버튼이 같은 화면에 있어 사용법은 뺐다.
                setPaneAck('네이버 ' + label + ' 완료 — 최신 상태 반영이 늦어지고 있습니다.');
            } else {
                // 화면이 스스로 폴링·재렌더한다 — 다시 확인 훈수를 뺐다.
                setPaneAck(label + ' 결과가 아직 안 왔습니다 — 네이버 응답 지연.');
            }
            return;
        }
        pollTimer = window.setTimeout(tick, POLL_INTERVAL_MS);
    }
}

/**
 * 집의 처리 표식을 읽는다. 일시 오류는 null 로 삼키고 다음 회차에 다시 묻는다 —
 * 마감은 `deadline` 이 쥐고 있어서 여기서 멈추면 오히려 결과를 못 본다.
 */
export async function readFulfillmentState(linkId: string) {
    try {
        const response = await fetch(STATE_URL + '?link_id=' + linkId, {
            credentials: 'same-origin',
            headers: { 'X-Requested-With': 'XMLHttpRequest' }
        });
        if (!response.ok) {
            return null;
        }
        const data = await response.json();
        return data && data.success ? data.data : null;
    } catch (error) {
        return null;
    }
}

/**
 * 큐에 넣은 줄이 그 사실을 말하게 한다 — 두 번 누르는 자리를 막는다.
 *
 * 띠 자체를 다시 그리지 않는 이유는 `전부 다시 읽기` 와 같다: 워커가 읽기 전에는
 * 아직 옛 값이라, 지금 새로 그리면 화면이 "아직 살아 있다"고 다시 말한다.
 *
 * 2026-09-07: 정리 계획 카드의 승인 버튼도 같은 말을 해야 해서 선택자와 문장을
 * 받도록 넓혔다(:func:`watchOriginAct` 와 한 벌). 기본값이 그대로라 기존 두 호출부는
 * 인자를 안 넘기고 같은 동작을 한다.
 *
 * @param {number} linkId 처리한 링크 id.
 * @param {string} label 사람이 읽는 동작 이름.
 * @param {string} [selector] 글자를 바꿀 버튼의 선택자 앞부분(기본 `.wb-origin-act`).
 * @param {string} [queuedText] 버튼에 쓸 문장(기본 `label + ' 보냄 — 끝나면 화면이 스스로 갱신됩니다'`).
 */
export function markOriginActQueued(linkId: string, label: string, selector: string, queuedText: string) {
    const btn = document.querySelector<HTMLButtonElement>(
        (selector || '.wb-origin-act') + '[data-link-id="' + linkId + '"]');
    if (!btn) {
        return;
    }
    btn.disabled = true;
    btn.textContent = queuedText || (label + ' 보냄 — 끝나면 화면이 스스로 갱신됩니다');
}

/**
 * pane 성공 문구를 채운다 — 실패는 화면 위 `#wb-result` 띠가 받는다.
 *
 * @param {string} message 사람이 읽는 문장.
 * @param {boolean} [isError] 참이면 위험색으로.
 */
function setPaneAck(message: string, isError: boolean) {
    const box = document.getElementById('wb-pane-ack');
    if (!box) {
        return;
    }
    box.textContent = message || '';
    box.classList.toggle('wb-pane__ack--err', !!isError);
}
