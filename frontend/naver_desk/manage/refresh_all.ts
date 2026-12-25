/** 네이버 주문을 모두 다시 읽고 얼마나 됐는지 보여 준다. */
import { safeId } from '../lib/dom';
import { BASE, postJson } from '../lib/net';
import { softRefresh } from '../pane/refresh';

/** 전체 다시 읽기 진행 조회(집 수와 무관하게 서버 조회 1회). */
const REFRESH_PROGRESS_URL = '/admin/naver-ingest/triage/refresh-progress';
const REFRESH_RUNNING_URL = '/admin/naver-ingest/triage/refresh-running';
/** 운영 실측 2026-08-30: 58집 62초. 캡 200집이면 그 3배 남짓이라 창을 여유 있게. */
const REFRESH_POLL_INTERVAL_MS = 3000;
const REFRESH_POLL_TIMEOUT_MS = 300000;

/** 전체 다시 읽기 폴링 토큰·타이머(벌크·단건과 따로 둔다 — 서로를 끊으면 안 된다). */
let refreshAllToken = 0;
let refreshAllTimer: number | null = null;
// 남이 눌러 놓은 다시 읽기를 따라가는 폴링(NVREPAY-05 T1) — 자기 요청 폴링과 별개 축이다.
let refreshRunningToken = 0;
let refreshRunningTimer: number | null = null;

/* ── 유령 주문 취소 처리 (R-2 · 2026-08-25) ──────────────────────────
   네이버 결제가 전부 취소됐는데 살아 있는 ERP 주문을 접는다. soft delete 라
   휴지통에서 복구된다 — 그래서 불가역 4종 세트 모달이 아니라 확인창 1회다.
   (되돌릴 수 없는 것만 모달을 쓴다는 이 화면의 규율.) */
/**
 * **수집된 집 전부**를 네이버에서 다시 읽는다 (NVREPAY-03).
 *
 * 되돌릴 것은 없지만(조회만) 한 번에 수십 집의 호출이 나가고 새로 발견된 취소·반품은
 * 알림으로 나가므로, 몇 집인지 말하고 한 번 묻는다. 단건 `다시 읽기` 가 모달을 두지
 * 않는 것과 다른 이유는 **되돌림이 아니라 규모**다.
 *
 * 결과는 새로고침으로 확인한다 — 워커가 읽고 나면 목록의 상태·금액이 바뀌므로 조각
 * 교체보다 전체 렌더가 정직하다.
 *
 * @param {HTMLElement} button 눌린 버튼(집 수를 물고 있다).
 * @returns {Promise<void>}
 */
export async function submitRefreshAll(button: HTMLButtonElement) {
    const count = safeId(button.dataset.count) || '';
    // 걸리는 시간은 **서버가 만든 값**을 그대로 옮긴다 — 툴팁·모달·진행 라벨이 같은
    // 말을 해야 한다(여기서 다시 계산하면 같은 화면이 두 말을 하는 자리가 된다).
    const eta = (button.dataset.eta || '').trim();
    // 자동으로 일어나는 일은 예고하지 않는다 — 시간만 말한다.
    const message = '아직 변할 수 있는 ' + (count || '전체') + '개 주문을 네이버에서 다시 읽습니다.\n'
        + (eta ? eta + ' 걸립니다.\n' : '')
        + '조회만 하며 네이버에는 아무것도 보내지 않습니다.\n'
        + '취소·반품이 처음 발견되면 담당자·관리자에게 알림이 갑니다.';
    if (!window.confirm(message)) {
        return;
    }
    button.disabled = true;
    const label = button.textContent;
    const result = await postJson(BASE + 'refresh-all', {});
    if (!result.ok) {
        window.alert(result.error);
        button.disabled = false;
        button.textContent = label;
        return;
    }
    const data = result.data || {};
    const queued = data.queued || 0;
    if (!queued) {
        button.textContent = skipNote(data) || '다시 읽을 주문 없음';
        return;
    }
    button.textContent = '다시 읽는 중 — ' + queued + '주문';
    watchRefreshAll(data);
}

/**
 * 대상에서 뺀 집을 사람이 읽는 한 마디로 만든다.
 *
 * **조용히 줄이지 않는다** — "전체"라 적고 덜 읽으면 그게 거짓말이다. 뺀 이유가
 * 둘(종결·쿨다운)이라 각각 이름을 준다.
 *
 * @param {object} data refresh-all 응답의 data.
 * @returns {string} 뺀 게 없으면 빈 문자열.
 */
function skipNote(data: Record<string, unknown>) {
    const parts = [];
    if (data.skipped_done) {
        parts.push('끝난 주문 ' + data.skipped_done + '건');
    }
    if (data.skipped_recent) {
        parts.push('방금 읽은 주문 ' + data.skipped_recent + '건');
    }
    return parts.length ? parts.join(' · ') + ' 제외' : '';
}

/**
 * 전체 다시 읽기가 끝나는 것을 기다렸다가 **화면을 스스로 새로 그린다**.
 *
 * 왜: 예전에는 라벨을 `다시 읽는 중 … (끝나면 새로고침)` 으로 바꿔 두고 끝났는지는
 * 아무도 말하지 않았다. 사람은 그걸 멈춘 걸로 읽는다 — 운영 2026-08-30 에 28초
 * 간격으로 두 번 눌렸고 두 번째는 통째로 낭비였다.
 *
 * 배선은 벌크 발주확인(:func:`watchBulk`)과 **같은 모양**이다. 서버 조회는 집 수와
 * 무관하게 회차당 1회이고, 마감이 있다(무한 폴링 금지).
 *
 * @param {object} data refresh-all 응답의 data(`link_ids`·`since`).
 * @param {string} [buttonId] 진행을 적을 버튼 id(기본 `wb-refresh-all`). 옛 주문
 *     일괄 다시 읽기가 같은 감시를 자기 버튼으로 쓴다.
 * @returns {void}
 */
function watchRefreshAll(data: Record<string, unknown>, buttonId: string) {
    const button = document.getElementById(buttonId || 'wb-refresh-all');
    const ids = data.link_ids || [];
    if (!ids.length || !data.since) {
        return;
    }
    stopRefreshAllWatch();
    const mine = refreshAllToken;
    const deadline = Date.now() + REFRESH_POLL_TIMEOUT_MS;
    refreshAllTimer = window.setTimeout(tick, REFRESH_POLL_INTERVAL_MS);

    async function tick() {
        if (mine !== refreshAllToken) {
            return;
        }
        const progress = await readRefreshProgress(ids, data.since);
        if (mine !== refreshAllToken) {
            return;
        }
        if (progress) {
            if (!progress.pending) {
                stopRefreshAllWatch();
                await softRefresh();
                return;
            }
            if (button) {
                button.textContent = '다시 읽는 중 — ' + progress.total + '주문 중 '
                    + progress.done + '주문 완료';
                paintRefreshProgress(button, progress.total, progress.done);
            }
        }
        if (Date.now() >= deadline) {
            // 무한 폴링 금지. 지금 시점의 서버 사실로 한 번 맞추고 접는다.
            stopRefreshAllWatch();
            await softRefresh();
            return;
        }
        refreshAllTimer = window.setTimeout(tick, REFRESH_POLL_INTERVAL_MS);
    }
}

/**
 * **남이 눌러 놓은** 전체 다시 읽기를 이 화면에서도 따라간다 (NVREPAY-05 T1).
 *
 * 왜: :func:`watchRefreshAll` 은 자기가 방금 큐에 넣은 링크 id 를 들고 있어야 돈다.
 * 그래서 진행 표시가 누른 브라우저 안에만 있었고, 다른 관리자에게는 돌고 있는 중에도
 * `다시 읽기 45주문` 이라 적혀 있었다 — 그래서 또 누른다.
 *
 * 서버가 띠를 그렸을 때만 돈다(`#wb-refresh-all-running`). 끝나면 화면을 스스로 새로
 * 그린다 — 그 순간이 버튼이 돌아오는 순간이다. 조회는 회차당 1회, 마감이 있다.
 *
 * @returns {void}
 */
export function syncRefreshRunning() {
    stopRefreshRunningWatch();
    const initialChip = document.getElementById('wb-refresh-all-running');
    if (!initialChip) {
        return;
    }
    // 서버가 이미 total·done 을 data 속성으로 실어 보냈다 — 첫 폴링(3초)을 기다리지 않고
    // 그 값으로 막대를 먼저 그린다. 안 그리면 3초 동안 0% 로 보인다.
    paintRefreshProgress(initialChip, initialChip.dataset.total, initialChip.dataset.done);
    const mine = refreshRunningToken;
    const deadline = Date.now() + REFRESH_POLL_TIMEOUT_MS;
    refreshRunningTimer = window.setTimeout(tick, REFRESH_POLL_INTERVAL_MS);

    async function tick() {
        if (mine !== refreshRunningToken) {
            return;
        }
        const state = await readRefreshRunning();
        if (mine !== refreshRunningToken) {
            return;
        }
        if (state && !state.running) {
            // 끝났다 — 남의 요청이라도 결과는 이 화면의 목록에 그대로 들어온다.
            stopRefreshRunningWatch();
            await softRefresh();
            return;
        }
        const chip = document.getElementById('wb-refresh-all-running');
        if (state && chip) {
            chip.innerHTML = '';
            chip.appendChild(document.createTextNode(
                '다시 읽는 중 — ' + state.total + '주문 중 ' + state.done + '주문 완료 · '
                + (state.actor || '다른 관리자') + ' 시작'));
            paintRefreshProgress(chip, state.total, state.done);
        }
        if (Date.now() >= deadline) {
            // 무한 폴링 금지. 서버 창(5분)과 같은 마감이라 여기서 접어도 띠는 사라진다.
            stopRefreshRunningWatch();
            await softRefresh();
            return;
        }
        refreshRunningTimer = window.setTimeout(tick, REFRESH_POLL_INTERVAL_MS);
    }
}

/**
 * 진행 칩을 막대로 만든다 — 폭은 CSS 커스텀 프로퍼티로 넘긴다(인라인 style 금지 규율).
 *
 * 글자만으로는 "45주문 중 12주문 완료" 를 눈으로 재야 한다. 같은 사실을 폭으로도
 * 말하면 끝났는지 아닌지를 안 읽고 안다.
 */
function paintRefreshProgress(chip: HTMLElement, total: number, done: boolean) {
    if (!chip) {
        return;
    }
    const t = Number(total || 0);
    const d = Number(done || 0);
    const pct = t > 0 ? Math.max(0, Math.min(100, Math.round(d * 100 / t))) : 0;
    chip.style.setProperty('--wb-prog', String(pct));
}

/** 남의 다시 읽기 진행을 읽는다(일시 오류는 다음 회차에 다시 묻는다). */
async function readRefreshRunning() {
    try {
        const response = await fetch(REFRESH_RUNNING_URL, {
            credentials: 'same-origin',
            headers: { 'X-Requested-With': 'XMLHttpRequest' }
        });
        if (!response.ok) {
            return null;
        }
        const payload = await response.json();
        return payload && payload.success ? (payload.data || null) : null;
    } catch (error) {
        return null;
    }
}

/** 남의 다시 읽기 폴링을 끊는다(완료·마감·화면 교체). */
function stopRefreshRunningWatch() {
    refreshRunningToken += 1;
    if (refreshRunningTimer !== null) {
        window.clearTimeout(refreshRunningTimer);
        refreshRunningTimer = null;
    }
}

/** 돌고 있는 전체 다시 읽기 폴링을 끊는다(완료·마감·다시 누름). */
function stopRefreshAllWatch() {
    refreshAllToken += 1;
    if (refreshAllTimer !== null) {
        window.clearTimeout(refreshAllTimer);
        refreshAllTimer = null;
    }
}

/** 전체 다시 읽기 진행을 읽는다(일시 오류는 다음 회차에 다시 묻는다). */
async function readRefreshProgress(ids: string[], since: string) {
    try {
        const response = await fetch(REFRESH_PROGRESS_URL + '?link_ids=' + ids.join(',')
            + '&since=' + encodeURIComponent(since), {
            credentials: 'same-origin',
            headers: { 'X-Requested-With': 'XMLHttpRequest' }
        });
        if (!response.ok) {
            return null;
        }
        const payload = await response.json();
        return payload && payload.success ? payload.data : null;
    } catch (error) {
        return null;
    }
}

/**
 * 정리 대기 중인 **옛 주문 전부**를 네이버에서 다시 읽는다 (NVREPAY-02).
 *
 * 확인 모달을 두지 않는다 — 나가는 호출이 상세 조회뿐이라 되돌릴 것이 없다(단건
 * `다시 읽기` 와 같은 규율). 대신 **대상을 여기서 고르지 않는다**: 서버가 정리 대기
 * 집을 다시 세어 그 집들만 큐에 넣는다.
 *
 * 결과는 새로고침으로 확인한다 — 워커가 읽고 나면 이 띠의 건수 자체가 바뀌므로
 * 조각 교체보다 전체 렌더가 정직하다. 큐에 넣은 직후에는 아직 옛 값이라 **바로
 * 새로고침하지 않고** 무엇을 기다리는지 말한다.
 *
 * @param {HTMLElement} button 눌린 버튼.
 * @returns {Promise<void>}
 */
export async function submitOriginRefreshAll(button: HTMLButtonElement) {
    button.disabled = true;
    const result = await postJson(BASE + 'origin-cleanup/refresh', {});
    if (!result.ok) {
        window.alert(result.error);
        button.disabled = false;
        return;
    }
    const data = result.data || {};
    const queued = data.queued || 0;
    if (!queued) {
        button.textContent = '다시 읽을 집 없음';
        return;
    }
    button.textContent = '다시 읽는 중 — ' + queued + '집';
    // **끝나면 화면을 스스로 새로 그린다**(2026-09-22 사용자 보고). 예전에는 라벨에만
    // `(끝나면 새로고침)` 이라 적어 두고 아무도 새로 그리지 않아, 다 읽은 뒤에도 띠가
    // 옛 사실을 계속 말했다. 감시는 전체 다시 읽기와 **같은 함수**다 — 두 벌로 두면
    // 한쪽만 고쳐진다.
    watchRefreshAll(data, 'wb-origin-refresh-all');
}
