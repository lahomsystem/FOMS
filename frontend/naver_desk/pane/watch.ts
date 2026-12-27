/** 보낸 일이 끝났는지 몇 초마다 묻는다. */
import { safeId } from '../lib/dom';
import { readState } from '../lib/net';
import { paneToken } from './load';
import { POST_REFRESH_TIMEOUT_MS, lockPaneActions, softRefresh } from './refresh';

const STATE_URL = '/admin/naver-ingest/triage/fulfillment-state';
/** 몇 초마다 묻고 언제까지 기다리는지. 끝없이 묻지 않는다. */
export const POLL_INTERVAL_MS = 2000;
export const POLL_TIMEOUT_MS = 25000;

/** 보낸 일을 서버가 받아 두고 돌려주는 답. 그 뒤 바뀌었는지를 이 값과 견줘 안다. */
export interface Queued {
    rev?: string | null;
    err_at?: string | null;
    sync_at?: string | null;
}

/** 서버가 알려 주는 집의 처리 상태. `rev` 는 처리가 끝나면 바뀌고 `sync_at` 은 네이버에서 다시 읽으면 바뀐다. */
export interface FulfillmentState {
    rev?: string | null;
    sync_at?: string | null;
    last_error?: string | null;
    last_error_at?: string | null;
    action_label?: string | null;
}

/** 지켜보는 일 하나. `base` 로 시작하는 값은 누르기 바로 전의 값이다. */
interface Watch {
    id: string;
    label: string;
    baseRev: string | null | undefined;
    baseErrorAt: string;
    baseSync: string;
    /** 이 둘이 바뀌면 다른 일을 시작했거나 다른 집을 연 것이다. */
    mine: number;
    paneAt: number;
    deadline: number;
    sawAction: boolean;
}

let pollToken = 0;
let pollTimer: number | null = null;

/** 지켜보기를 그만둔다. 아직 오지 않은 답이 와도 쓰지 않는다. */
function stopWatch() {
    pollToken += 1;
    if (pollTimer !== null) {
        window.clearTimeout(pollTimer);
        pollTimer = null;
    }
}

/**
 * 되돌릴 수 없는 일을 보낸 뒤 결과를 기다렸다가 화면을 다시 그린다.
 *
 * 처리가 끝나도 네이버에서 다시 읽어 온 것이 와야 다음 단추가 바르게 뜬다. 그래서 두 번 본다.
 */
export function watchFulfillment(linkId: string, baseRev: string | null | undefined, label: string,
    baseErrorAt?: string | null, baseSyncAt?: string | null) {
    const id = safeId(linkId);
    if (!id) {
        return;
    }
    stopWatch();
    const watch: Watch = {
        id: id,
        label: label,
        baseRev: baseRev,
        baseErrorAt: baseErrorAt || '',
        baseSync: baseSyncAt || '',
        mine: pollToken,
        paneAt: paneToken,
        deadline: Date.now() + POLL_TIMEOUT_MS,
        sawAction: false
    };
    lockPaneActions();
    setPaneAck(label + ' 요청을 보냈습니다. 네이버 응답을 기다리는 중…');
    askLater(watch);
}

function askLater(watch: Watch): void {
    pollTimer = window.setTimeout(function () { return ask(watch); }, POLL_INTERVAL_MS);
}

function isLeft(watch: Watch): boolean {
    return watch.mine !== pollToken || watch.paneAt !== paneToken;
}

/** 네이버에서 다시 읽어 온 것까지 왔는지. */
function isSynced(watch: Watch, state: FulfillmentState | null): boolean {
    return !!(state && state.sync_at && state.sync_at !== watch.baseSync);
}

async function ask(watch: Watch): Promise<void> {
    if (isLeft(watch)) {
        return;
    }
    const state = await readFulfillmentState(watch.id);
    if (isLeft(watch)) {
        return;
    }
    if (!watch.sawAction && state && state.rev && state.rev !== watch.baseRev) {
        watch.sawAction = true;
        if (await onActionDone(watch, state)) {
            return;
        }
    } else if (watch.sawAction && isSynced(watch, state)) {
        stopWatch();
        await softRefresh();
        setPaneAck('네이버 ' + watch.label + ' 완료.');
        return;
    }
    if (Date.now() >= watch.deadline) {
        await giveUp(watch);
        return;
    }
    askLater(watch);
}

/** 처리가 끝난 것을 처음 보았다. 더 지켜볼 것이 없으면 참이다. */
async function onActionDone(watch: Watch, state: FulfillmentState): Promise<boolean> {
    await softRefresh();
    // 누르기 전부터 있던 실패를 이번 일의 실패로 적지 않는다.
    if (state.last_error && state.last_error_at !== watch.baseErrorAt) {
        stopWatch();
        setPaneAck('네이버 ' + (state.action_label || watch.label) + ' 실패: ' + state.last_error, true);
        return true;
    }
    if (isSynced(watch, state)) {
        stopWatch();
        setPaneAck('네이버 ' + watch.label + ' 완료.');
        return true;
    }
    setPaneAck('네이버 ' + watch.label + ' 완료 — 최신 상태를 받아오는 중…');
    watch.deadline = Date.now() + POST_REFRESH_TIMEOUT_MS;
    return false;
}

/** 기다릴 만큼 기다렸다. 지금 서버에 있는 대로 한 번 그리고 그만둔다. 단추가 다시 열려도 서버가 두 번 보내지 않는다. */
async function giveUp(watch: Watch): Promise<void> {
    stopWatch();
    await softRefresh();
    if (watch.sawAction) {
        setPaneAck('네이버 ' + watch.label + ' 완료 — 최신 상태 반영이 늦어지고 있습니다.');
    } else {
        setPaneAck(watch.label + ' 결과가 아직 안 왔습니다 — 네이버 응답 지연.');
    }
}

/** 집의 처리 상태를 묻는다. 못 받으면 null 이고, 부르는 쪽이 다음 차례에 다시 묻는다. */
export function readFulfillmentState(linkId: string): Promise<FulfillmentState | null> {
    return readState<FulfillmentState>(STATE_URL + '?link_id=' + linkId);
}

/** 보낸 줄의 단추를 잠그고 보냈다고 적는다. 띠를 다시 그리면 아직 옛 상태라 보내지 않은 것처럼 보인다. */
export function markOriginActQueued(linkId: string, label: string, selector?: string, queuedText?: string) {
    const btn = document.querySelector<HTMLButtonElement>(
        (selector || '.wb-origin-act') + '[data-link-id="' + linkId + '"]');
    if (!btn) {
        return;
    }
    btn.disabled = true;
    btn.textContent = queuedText || (label + ' 보냄 — 끝나면 화면이 스스로 갱신됩니다');
}

/** 옆 창에 지금 어디까지 됐는지 적는다. */
function setPaneAck(message: string, isError?: boolean) {
    const box = document.getElementById('wb-pane-ack');
    if (!box) {
        return;
    }
    box.textContent = message || '';
    box.classList.toggle('wb-pane__ack--err', !!isError);
}
