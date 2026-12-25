/** 지난 기간의 주문을 받아오고, 네이버 연결 만료일을 적는다. */
import { setText } from '../lib/dom';
import { postJson } from '../lib/net';
import { softRefresh } from '../pane/refresh';

/** 소급 수집(백필) 실행·진행 경로. 실행은 큐에 넣기만 한다(HTTP 는 WORKER). */
const BACKFILL_URL = '/admin/naver-ingest/backfill';
const BACKFILL_STATE_URL = '/admin/naver-ingest/backfill-state';
/** 백필은 하루 창을 순서대로 훑는다 — 90일이면 몇 분이라 창을 아주 넓게 잡는다. */
const BACKFILL_POLL_INTERVAL_MS = 5000;
const BACKFILL_POLL_TIMEOUT_MS = 900000;

/**
 * 과거 주문 소급 수집(백필) — 구간을 보내고 **끝날 때까지 지켜본다**.
 *
 * 워터마크는 앞으로만 가므로 첫 수집 이전 주문은 원본이 아예 없다. 이 버튼이 그
 * 구멍을 메우는 유일한 길이다. 실행은 큐에 넣기만 하고 네이버 HTTP 는 WORKER 가 낸다.
 *
 * 끝을 말하지 않으면 사람은 멈춘 줄 알고 다시 누른다(전체 다시 읽기에서 이미 겪었다).
 * 그래서 진행 상태를 폴링해 창 진척을 그대로 보여준다.
 *
 * @param {HTMLElement} btn 눌린 버튼.
 */
export async function submitBackfill(btn: HTMLButtonElement) {
    const from = document.getElementById('wb-backfill-from') as HTMLInputElement | null;
    const to = document.getElementById('wb-backfill-to') as HTMLInputElement | null;
    const fromValue = from ? String(from.value || '') : '';
    const toValue = to ? String(to.value || '') : '';
    if (!fromValue || !toValue) {
        setBackfillNote('시작일과 종료일을 모두 골라 주세요.');
        return;
    }
    btn.disabled = true;
    setBackfillNote('지난 기간 수집 요청을 보내는 중…');
    const result = await postJson(BACKFILL_URL, { from: fromValue, to: toValue });
    if (!result.ok) {
        // 구간 오류·워커 없음·큐 장애 — 넣지 못했으니 기다릴 결과가 없다.
        setBackfillNote(result.error);
        enableBackfill();
        return;
    }
    watchBackfill(String((result.data && result.data.rev) || ''));
}

/**
 * 소급 수집 진행을 지켜본다. 끝나면 화면을 다시 받는다.
 *
 * @param {string} baseRev 큐에 넣기 직전 상태 지문(바뀌면 워커가 손댔다는 뜻).
 */
function watchBackfill(baseRev) {
    const deadline = Date.now() + BACKFILL_POLL_TIMEOUT_MS;
    setBackfillNote('과거 구간을 긁는 중입니다. 하루씩 훑기 때문에 몇 분 걸립니다…');
    window.setTimeout(tick, BACKFILL_POLL_INTERVAL_MS);

    async function tick() {
        const state = await readBackfillState();
        if (state && !state.running && String(state.rev || '') !== baseRev) {
            const summary = state.last_summary || {};
            // 갱신을 **먼저** 한다 — softRefresh 가 문구 칸을 서버가 준 빈 칸으로 간다.
            await softRefresh();
            if (state.last_error) {
                setBackfillNote('소급 수집이 중간에 멈췄습니다: ' + state.last_error
                    + ' (' + (state.done_through || '시작 지점') + ' 까지는 남아 있습니다)');
            } else {
                setBackfillNote('소급 수집 완료 — 새로 받은 주문 '
                    + (summary.collected || 0) + '건 · 이미 있던 것 '
                    + (summary.skipped || 0) + '건 · 보류 '
                    + (summary.pending_review || 0) + '건. '
                    + '붙이기는 처리 탭 후보 화면에서 사람이 고릅니다.');
            }
            enableBackfill();
            return;
        }
        if (state && state.running) {
            setBackfillNote('과거 구간을 긁는 중입니다 — '
                + (state.done_through ? state.done_through.slice(0, 10) + ' 까지 마쳤습니다.'
                    : '첫 구간을 훑는 중입니다.'));
        }
        if (Date.now() >= deadline) {
            // 진척은 위 줄이 따로 말한다.
            setBackfillNote('아직 돌고 있습니다.');
            enableBackfill();
            return;
        }
        window.setTimeout(tick, BACKFILL_POLL_INTERVAL_MS);
    }
}

/** 소급 수집 진행 상태를 읽는다(실패하면 null — 폴링이 죽지 않게). */
async function readBackfillState() {
    try {
        const response = await fetch(BACKFILL_STATE_URL, {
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

/** 소급 수집 안내 문구. */
function setBackfillNote(message: string) {
    setText('wb-backfill-note', message || '');
}

/** 소급 수집 버튼을 다시 연다(갱신을 거치지 않은 끝맺음에서 필요). */
function enableBackfill() {
    const btn = document.getElementById('wb-backfill-run') as HTMLButtonElement | null;
    if (btn) {
        btn.disabled = false;
    }
}

/**
 * 수집 안내 문구를 쓴다. 요소는 **쓸 때마다 다시 찾는다** — softRefresh 가 화면
 * 루트를 갈면 들고 있던 요소는 문서 밖이라, 거기 쓴 글자는 아무 데도 안 보인다.
 * @param {string} message 사람이 읽는 문장.
 */
/**
 * 만료일 칸을 펼치고 달력을 연다 — 등록면은 이 버튼 하나뿐이다.
 *
 * `showPicker()` 가 있으면 클릭 한 번으로 달력까지 뜬다(크롬·엣지). 없으면
 * 포커스만 준다 — 그 브라우저에서도 칸을 눌러 고르면 그만이다.
 *
 * @param {HTMLElement} btn 눌린 `수정`(또는 `등록`) 버튼.
 */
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
            /* 사용자 제스처 밖 호출은 브라우저가 막는다 — 포커스만으로 충분하다. */
        }
    }
}

/**
 * 커머스API 인증 만료일 저장 — 날짜를 **고르는 순간** 나간다.
 *
 * 저장하면 카드 문구(남은 일수·D-7 경고)가 서버 판정으로 바뀌어야 하므로 **부분
 * 갱신**으로 다시 그린다. 통째 이동은 하지 않는다(찾기 낱말·글자 배율·스크롤을 잃는다).
 *
 * @param {HTMLInputElement} input 날짜 칸.
 */
export async function submitExpiry(input: HTMLElement) {
    const value = String(input.value || '').trim();
    if (!value) {
        return;
    }
    input.disabled = true;
    setExpiryNote('저장하는 중…');
    const result = await postJson('/admin/naver-ingest/app-expiry', { expires_on: value });
    if (!result.ok) {
        setExpiryNote(result.error);
        input.disabled = false;
        return;
    }
    // 문구는 **갱신 뒤에** 쓴다: softRefresh 가 이 칸을 서버가 준 것으로 갈아 끼우므로
    // 먼저 쓰면 그 자리에서 지워진다(지금 수집 버튼과 같은 순서 함정).
    await softRefresh();
    setExpiryNote('만료일을 ' + result.data.expires_on + ' 로 저장했습니다'
        + (result.data.days_left === null ? '.' : ' (' + result.data.days_left + '일 남음).'));
}

/** 만료일 칸 안내 문구. */
function setExpiryNote(message: string) {
    setText('wb-expiry-note', message || '');
}
