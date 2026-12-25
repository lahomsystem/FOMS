/** 네이버 주문을 모두 다시 읽고 얼마나 됐는지 보여 준다. */
import { safeId } from '../lib/dom';
import { BASE, postJson, readState } from '../lib/net';
import { softRefresh } from '../pane/refresh';

const REFRESH_PROGRESS_URL = '/admin/naver-ingest/triage/refresh-progress';
const REFRESH_RUNNING_URL = '/admin/naver-ingest/triage/refresh-running';
/** 한 집에 1초쯤 걸린다. 200집까지 읽으므로 넉넉히 기다린다. */
const REFRESH_POLL_INTERVAL_MS = 3000;
const REFRESH_POLL_TIMEOUT_MS = 300000;

/** 다시 읽게 한 결과. 읽지 않은 집은 까닭별로 센다. */
interface Queued {
    queued?: number;
    skipped_done?: number;
    skipped_recent?: number;
    link_ids?: number[];
    since?: string;
}

interface Progress {
    pending?: boolean;
    total: number;
    done: number;
}

interface Running {
    running?: boolean;
    total: number;
    done: number;
    actor?: string | null;
}

/** 내가 누른 것과 다른 사람이 누른 것을 따로 지켜본다. */
let refreshAllToken = 0;
let refreshAllTimer: number | null = null;
let refreshRunningToken = 0;
let refreshRunningTimer: number | null = null;

/** 받아 둔 집을 모두 네이버에서 다시 읽는다. 한꺼번에 많이 나가고 알림도 갈 수 있어 몇 집인지 알리고 묻는다. */
export async function submitRefreshAll(button: HTMLButtonElement) {
    if (!window.confirm(refreshAllQuestion(button))) {
        return;
    }
    button.disabled = true;
    const label = button.textContent;
    const result = await postJson<Queued>(BASE + 'refresh-all', {});
    if (!result.ok) {
        window.alert(result.error);
        button.disabled = false;
        button.textContent = label;
        return;
    }
    const data = result.data || {};
    if (!data.queued) {
        button.textContent = skipNote(data) || '다시 읽을 주문 없음';
        return;
    }
    button.textContent = '다시 읽는 중 — ' + data.queued + '주문';
    watchRefreshAll(data, 'wb-refresh-all');
}

function refreshAllQuestion(button: HTMLButtonElement): string {
    const count = safeId(button.dataset.count) || '';
    const eta = (button.dataset.eta || '').trim();
    return '아직 변할 수 있는 ' + (count || '전체') + '개 주문을 네이버에서 다시 읽습니다.\n'
        + (eta ? eta + ' 걸립니다.\n' : '')
        + '조회만 하며 네이버에는 아무것도 보내지 않습니다.\n'
        + '취소·반품이 처음 발견되면 담당자·관리자에게 알림이 갑니다.';
}

/** 읽지 않은 집이 몇이고 왜인지 적는다. 모두 읽은 줄 알지 않게 한다. */
function skipNote(data: Queued): string {
    const parts: string[] = [];
    if (data.skipped_done) {
        parts.push('끝난 주문 ' + data.skipped_done + '건');
    }
    if (data.skipped_recent) {
        parts.push('방금 읽은 주문 ' + data.skipped_recent + '건');
    }
    return parts.length ? parts.join(' · ') + ' 제외' : '';
}

/** 다 읽을 때까지 단추에 몇 집째인지 적고, 끝나면 화면을 새로 그린다. */
function watchRefreshAll(data: Queued, buttonId: string) {
    const button = document.getElementById(buttonId);
    const ids = data.link_ids || [];
    const since = data.since || '';
    if (!ids.length || !since) {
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
        const progress = await readState<Progress>(REFRESH_PROGRESS_URL + '?link_ids=' + ids.join(',')
            + '&since=' + encodeURIComponent(since));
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
            stopRefreshAllWatch();
            await softRefresh();
            return;
        }
        refreshAllTimer = window.setTimeout(tick, REFRESH_POLL_INTERVAL_MS);
    }
}

/** 다른 사람이 눌러 놓은 다시 읽기도 따라간다. 서버가 읽는 중이라는 띠를 그렸을 때만 지켜본다. */
export function syncRefreshRunning() {
    stopRefreshRunningWatch();
    const initialChip = document.getElementById('wb-refresh-all-running');
    if (!initialChip) {
        return;
    }
    // 처음 물을 때까지 3초 동안 0% 로 보이지 않게 서버가 적어 준 값으로 먼저 그린다.
    paintRefreshProgress(initialChip, initialChip.dataset.total, initialChip.dataset.done);
    const mine = refreshRunningToken;
    const deadline = Date.now() + REFRESH_POLL_TIMEOUT_MS;
    refreshRunningTimer = window.setTimeout(tick, REFRESH_POLL_INTERVAL_MS);

    async function tick() {
        if (mine !== refreshRunningToken) {
            return;
        }
        const state = await readState<Running>(REFRESH_RUNNING_URL);
        if (mine !== refreshRunningToken) {
            return;
        }
        if (state && !state.running) {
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
            stopRefreshRunningWatch();
            await softRefresh();
            return;
        }
        refreshRunningTimer = window.setTimeout(tick, REFRESH_POLL_INTERVAL_MS);
    }
}

/** 얼마나 읽었는지 막대로 그린다. 너비는 CSS 가 이 값을 보고 정한다. */
function paintRefreshProgress(chip: HTMLElement, total: unknown, done: unknown) {
    const t = Number(total || 0);
    const d = Number(done || 0);
    const pct = t > 0 ? Math.max(0, Math.min(100, Math.round(d * 100 / t))) : 0;
    chip.style.setProperty('--wb-prog', String(pct));
}

function stopRefreshRunningWatch() {
    refreshRunningToken += 1;
    if (refreshRunningTimer !== null) {
        window.clearTimeout(refreshRunningTimer);
        refreshRunningTimer = null;
    }
}

function stopRefreshAllWatch() {
    refreshAllToken += 1;
    if (refreshAllTimer !== null) {
        window.clearTimeout(refreshAllTimer);
        refreshAllTimer = null;
    }
}

/** 정리를 기다리는 옛 주문을 모두 다시 읽는다. 읽기만 하므로 묻지 않는다. 어느 집인지는 서버가 정한다. */
export async function submitOriginRefreshAll(button: HTMLButtonElement) {
    button.disabled = true;
    const result = await postJson<Queued>(BASE + 'origin-cleanup/refresh', {});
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
    watchRefreshAll(data, 'wb-origin-refresh-all');
}
