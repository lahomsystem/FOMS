/** 지금 바로 수집을 시키고 끝나기를 기다린다. */
import { setText } from '../lib/dom';
import { postJson } from '../lib/net';
import { softRefresh } from '../pane/refresh';

/** 수집 워터마크만 묻는 읽기 전용 경로('지금 수집' 결과 폴링 대상). */
const RUN_STATE_URL = '/admin/naver-ingest/run-state';
/** 수집 한 바퀴는 집 조작 하나보다 오래 걸린다(네이버 여러 페이지) — 창을 넓게 잡는다. */
const RUN_POLL_INTERVAL_MS = 3000;
const RUN_POLL_TIMEOUT_MS = 90000;

/** 수집 폴링 토큰·타이머. 단건(pollToken)·벌크(bulkToken)와 **따로 둔다** —
    하나를 나눠 쓰면 '지금 수집' 을 누른 순간 돌고 있던 집 조작 폴링이 끊기고(그
    반대도 마찬가지) 끊긴 쪽은 결과를 영영 못 본다. */
let runToken = 0;
let runTimer: number | null = null;

/**
 * 지금 수집 — 큐에 넣고 **워커가 한 바퀴 돌 때까지 지켜본다**.
 *
 * 네이버 HTTP 는 WORKER 에서만 나간다(호출 IP 한도 3). 예전에는 큐에 넣은 뒤
 * "잠시 뒤 새로고침하면 이력에 나타납니다"로 끝냈다 — 사용자가 F5 를 누르기 전까지
 * 화면은 영원히 그대로였고, 돌고 있는지 실패했는지 알 길이 없었다.
 * 이제 수집 워터마크 지문(rev)이 뒤집히는 것만 보고, 뒤집히면 화면을 조용히 다시 받는다.
 */
export async function submitRunNow(btn: HTMLButtonElement) {
    btn.disabled = true;
    setRunNote('수집 요청을 보내는 중…');
    const result = await postJson('/admin/naver-ingest/run', {});
    if (!result.ok) {
        // 워커가 하나도 없으면 서버가 503 + 사유를 준다. 넣지도 못했으니 기다릴 결과가
        // 없다 — 폴링하지 않고 사유를 그대로 띄우고 버튼을 다시 연다.
        setRunNote(result.error);
        enableRunNow();
        return;
    }
    const rev = result.data && result.data.rev;
    if (!rev) {
        // 기준 지문이 없으면 무엇이 바뀌었는지 판정할 수 없다. 없는 기준으로 90초를
        // 도는 대신 예전 안내로 정직하게 끝낸다(폴링을 흉내 내지 않는다).
        setRunNote('수집을 요청했습니다. 잠시 뒤 새로고침하면 결과가 이력에 나타납니다.');
        enableRunNow();
        return;
    }
    watchRun(rev);
}

/**
 * 수집 결과를 기다렸다가 화면을 다시 그린다.
 *
 * 성공도 실패도 같은 신호로 잡힌다 — 워커는 성공하면 요약을, 실패하면 사유를 남기고
 * 둘 다 워터마크 지문을 바꾼다.
 *
 * @param {string} baseRev POST 응답이 준 **큐에 넣기 직전** 워터마크 지문.
 */
function watchRun(baseRev) {
    stopRunWatch();
    const mine = runToken;
    const deadline = Date.now() + RUN_POLL_TIMEOUT_MS;
    setRunNote('수집을 요청했습니다. 결과를 기다리는 중…');
    runTimer = window.setTimeout(tick, RUN_POLL_INTERVAL_MS);

    async function tick() {
        if (mine !== runToken) {
            return;
        }
        const state = await readRunState();
        if (mine !== runToken) {
            return;
        }
        if (state && state.rev && state.rev !== baseRev) {
            stopRunWatch();
            // 갱신을 **먼저** 한다: softRefresh 가 `#wb-run-result` 를 서버가 준 빈
            // 칸으로 갈아 끼우므로, 문구를 먼저 쓰면 그 자리에서 지워진다.
            await softRefresh();
            setRunNote(state.last_error
                ? '수집 실패: ' + state.last_error
                // 지문은 **전역** 워터마크다 — 5분 주기 자동 스윕이 이 창 안에 끝나면
                // 그 결과로 뒤집힌다. 그래서 "당신이 누른 그 수집이 끝났다"고 말하지
                // 않는다. 화면이 말할 수 있는 사실은 "상태가 갱신됐고 지금 값은 이것"뿐이다.
                : '수집 상태가 갱신되었습니다 — '
                    + (state.last_summary || '결과 요약이 비어 있습니다.'));
            return;
        }
        if (Date.now() >= deadline) {
            // 무한 폴링 금지. 지문이 그대로면 새로 그릴 것도 없다 — 문구만 남기고
            // 버튼을 다시 연다(수집은 워터마크로 이어 받아 두 번 돌아도 겹치지 않는다).
            stopRunWatch();
            setRunNote('아직 처리 중입니다.');
            enableRunNow();
            return;
        }
        runTimer = window.setTimeout(tick, RUN_POLL_INTERVAL_MS);
    }
}

/** 돌고 있는 수집 폴링을 끊는다(새 수집·완료·마감). */
function stopRunWatch() {
    runToken += 1;
    if (runTimer !== null) {
        window.clearTimeout(runTimer);
        runTimer = null;
    }
}

/**
 * 수집 워터마크를 읽는다(읽기 전용 경로). 일시 오류는 null 로 삼키고 다음 회차에
 * 다시 묻는다 — 마감은 `deadline` 이 쥐고 있어서 여기서 멈추면 결과를 못 본다.
 */
async function readRunState() {
    try {
        const response = await fetch(RUN_STATE_URL, {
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

function setRunNote(message: string) {
    setText('wb-run-result', message || '');
}

/** 수집 버튼을 다시 연다 — 갱신을 거치지 않은 끝맺음에서만 필요하다
    (갱신을 거치면 서버가 준 새 버튼이 이미 열려 있다). */
function enableRunNow() {
    const btn = document.getElementById('wb-run-now') as HTMLButtonElement | null;
    if (btn) {
        btn.disabled = false;
    }
}
