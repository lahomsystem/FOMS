/** 지금 바로 수집을 시키고 끝나기를 기다린다. */
import { setText } from '../lib/dom';
import { postJson, readState } from '../lib/net';
import { softRefresh } from '../pane/refresh';

const RUN_STATE_URL = '/admin/naver-ingest/run-state';
/** 받아올 것이 많으면 한참 걸려 넉넉히 기다린다. */
const RUN_POLL_INTERVAL_MS = 3000;
const RUN_POLL_TIMEOUT_MS = 90000;

/** 수집이 어디까지 됐는지. `rev` 는 한 번 돌고 나면 바뀐다. */
interface RunState {
    rev?: string | null;
    last_error?: string | null;
    last_summary?: string | null;
}

/** 집 하나나 여러 집을 지켜보는 것과 따로 센다. 함께 쓰면 하나를 시작할 때 다른 것이 멈춘다. */
let runToken = 0;
let runTimer: number | null = null;

/** 수집을 시키고 한 번 돌 때까지 지켜본다. */
export async function submitRunNow(btn: HTMLButtonElement) {
    btn.disabled = true;
    setRunNote('수집 요청을 보내는 중…');
    const result = await postJson<{ rev?: string | null }>('/admin/naver-ingest/run', {});
    if (!result.ok) {
        setRunNote(result.error);
        enableRunNow();
        return;
    }
    const rev = result.data && result.data.rev;
    if (!rev) {
        // 견줄 값이 없으면 끝났는지 알 수 없다.
        setRunNote('수집을 요청했습니다. 잠시 뒤 새로고침하면 결과가 이력에 나타납니다.');
        enableRunNow();
        return;
    }
    watchRun(rev);
}

/** 수집이 끝나기를 기다렸다가 화면을 다시 그린다. 실패해도 `rev` 는 바뀐다. */
function watchRun(baseRev: string) {
    stopRunWatch();
    const mine = runToken;
    const deadline = Date.now() + RUN_POLL_TIMEOUT_MS;
    setRunNote('수집을 요청했습니다. 결과를 기다리는 중…');
    runTimer = window.setTimeout(tick, RUN_POLL_INTERVAL_MS);

    async function tick() {
        if (mine !== runToken) {
            return;
        }
        const state = await readState<RunState>(RUN_STATE_URL);
        if (mine !== runToken) {
            return;
        }
        if (state && state.rev && state.rev !== baseRev) {
            stopRunWatch();
            // 화면을 새로 그리면 글이 지워지니 그다음에 적는다.
            await softRefresh();
            setRunNote(state.last_error
                ? '수집 실패: ' + state.last_error
                // 5분마다 저절로 도는 수집이 먼저 끝났을 수도 있어 누른 것이 끝났다고 적지 않는다.
                : '수집 상태가 갱신되었습니다 — '
                    + (state.last_summary || '결과 요약이 비어 있습니다.'));
            return;
        }
        if (Date.now() >= deadline) {
            // 이어서 받는 방식이라 한 번 더 눌러도 두 번 들어오지 않는다.
            stopRunWatch();
            setRunNote('아직 처리 중입니다.');
            enableRunNow();
            return;
        }
        runTimer = window.setTimeout(tick, RUN_POLL_INTERVAL_MS);
    }
}

/** 지켜보기를 그만둔다. */
function stopRunWatch() {
    runToken += 1;
    if (runTimer !== null) {
        window.clearTimeout(runTimer);
        runTimer = null;
    }
}

function setRunNote(message: string) {
    setText('wb-run-result', message || '');
}

/** 화면을 새로 그리지 않고 끝날 때만 단추를 다시 연다. 새로 그리면 이미 열려 있다. */
function enableRunNow() {
    const btn = document.getElementById('wb-run-now') as HTMLButtonElement | null;
    if (btn) {
        btn.disabled = false;
    }
}
