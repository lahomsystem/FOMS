/** 지난 기간의 주문을 받아오고, 네이버 연결 만료일을 적는다. */
import { setText } from '../lib/dom';
import { postJson, readState } from '../lib/net';
import { softRefresh } from '../pane/refresh';

const BACKFILL_URL = '/admin/naver-ingest/backfill';
const BACKFILL_STATE_URL = '/admin/naver-ingest/backfill-state';
/** 하루씩 차례로 받아 90일이면 몇 분이 걸린다. */
const BACKFILL_POLL_INTERVAL_MS = 5000;
const BACKFILL_POLL_TIMEOUT_MS = 900000;

/** 지난 주문을 어디까지 받았는지. `rev` 는 서버가 손을 대면 바뀐다. */
interface BackfillState {
    rev?: string | null;
    running?: boolean;
    done_through?: string | null;
    last_error?: string | null;
    last_summary?: { collected?: number; skipped?: number; pending_review?: number } | null;
}

/** 칸에 적힌 시작일과 종료일. 안 적었으면 빈 글이다. */
export function readRange() {
    const from = document.getElementById('wb-backfill-from') as HTMLInputElement | null;
    const to = document.getElementById('wb-backfill-to') as HTMLInputElement | null;
    const fromValue = from ? String(from.value || '') : '';
    const toValue = to ? String(to.value || '') : '';
    return { fromValue, toValue };
}

/** 고른 기간의 지난 주문을 받아오게 하고 끝날 때까지 지켜본다. */
export async function submitBackfill(btn: HTMLButtonElement) {
    const { fromValue, toValue } = readRange();
    if (!fromValue || !toValue) {
        setBackfillNote('시작일과 종료일을 모두 골라 주세요.');
        return;
    }
    btn.disabled = true;
    setBackfillNote('지난 기간 수집 요청을 보내는 중…');
    const result = await postJson<{ rev?: string | null }>(BACKFILL_URL, { from: fromValue, to: toValue });
    if (!result.ok) {
        setBackfillNote(result.error);
        enableBackfill();
        return;
    }
    watchBackfill(String((result.data && result.data.rev) || ''));
}

function watchBackfill(baseRev: string) {
    const deadline = Date.now() + BACKFILL_POLL_TIMEOUT_MS;
    setBackfillNote('과거 구간을 긁는 중입니다. 하루씩 훑기 때문에 몇 분 걸립니다…');
    window.setTimeout(tick, BACKFILL_POLL_INTERVAL_MS);

    async function tick() {
        const state = await readState<BackfillState>(BACKFILL_STATE_URL);
        if (state && !state.running && String(state.rev || '') !== baseRev) {
            // 화면을 새로 그리면 글이 지워지니 그다음에 적는다.
            await softRefresh();
            setBackfillNote(endedText(state));
            enableBackfill();
            return;
        }
        if (state && state.running) {
            setBackfillNote('과거 구간을 긁는 중입니다 — '
                + (state.done_through ? state.done_through.slice(0, 10) + ' 까지 마쳤습니다.'
                    : '첫 구간을 훑는 중입니다.'));
        }
        if (Date.now() >= deadline) {
            setBackfillNote('아직 돌고 있습니다.');
            enableBackfill();
            return;
        }
        window.setTimeout(tick, BACKFILL_POLL_INTERVAL_MS);
    }
}

function endedText(state: BackfillState): string {
    if (state.last_error) {
        return '소급 수집이 중간에 멈췄습니다: ' + state.last_error
            + ' (' + (state.done_through || '시작 지점') + ' 까지는 남아 있습니다)';
    }
    const summary = state.last_summary || {};
    return '소급 수집 완료 — 새로 받은 주문 '
        + (summary.collected || 0) + '건 · 이미 있던 것 '
        + (summary.skipped || 0) + '건 · 보류 '
        + (summary.pending_review || 0) + '건. '
        + '붙이기는 처리 탭 후보 화면에서 사람이 고릅니다.';
}

function setBackfillNote(message: string) {
    setText('wb-backfill-note', message || '');
}

/** 화면을 새로 그리지 않고 끝날 때 단추를 다시 연다. */
function enableBackfill() {
    const btn = document.getElementById('wb-backfill-run') as HTMLButtonElement | null;
    if (btn) {
        btn.disabled = false;
    }
}

/** 만료일 칸을 펼치고 달력까지 연다. 달력을 열 수 없는 브라우저면 커서만 둔다. */
export function toggleExpiryEdit(btn: HTMLButtonElement) {
    const input = document.getElementById('wb-expiry-input') as HTMLInputElement | null;
    if (!input) {
        return;
    }
    const opening = input.classList.contains('d-none');
    input.classList.toggle('d-none', !opening);
    btn.setAttribute('aria-expanded', opening ? 'true' : 'false');
    if (!opening) {
        return;
    }
    input.focus();
    if (typeof input.showPicker === 'function') {
        try {
            input.showPicker();
        } catch (error) {
            /* 직원이 누른 것이 아니면 브라우저가 막는다. 커서만 둔다. */
        }
    }
}

/** 네이버 연결 만료일을 고르자마자 저장한다. 남은 날과 경고는 서버가 정하므로 화면을 새로 그린다. */
export async function submitExpiry(input: HTMLInputElement) {
    const value = String(input.value || '').trim();
    if (!value) {
        return;
    }
    input.disabled = true;
    setExpiryNote('저장하는 중…');
    const result = await postJson<{ expires_on: string; days_left: number | null }>('/admin/naver-ingest/app-expiry', { expires_on: value });
    if (!result.ok) {
        setExpiryNote(result.error);
        input.disabled = false;
        return;
    }
    // 화면을 새로 그리면 글이 지워지니 그다음에 적는다.
    await softRefresh();
    setExpiryNote('만료일을 ' + result.data.expires_on + ' 로 저장했습니다'
        + (result.data.days_left === null ? '.' : ' (' + result.data.days_left + '일 남음).'));
}

function setExpiryNote(message: string) {
    setText('wb-expiry-note', message || '');
}
