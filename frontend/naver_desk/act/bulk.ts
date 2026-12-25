/** 고른 집들을 한꺼번에 보내고 끝나기를 기다린다. */
import { safeId } from '../lib/dom';
import { hideModal } from '../lib/modals';
import { BASE, postJson, readState } from '../lib/net';
import { chosenBoxes, syncBulk } from '../list/picks';
import { softRefresh } from '../pane/refresh';

/** 실패한 것을 다시 보낸 뒤 화면을 새로 받기까지. 주문마다 묻지 않고 이때 한 번만 받는다. */
export const BULK_REFRESH_MS = 15000;
/** 여러 주문이 어디까지 됐는지 한 번에 묻는 주소. */
const PROGRESS_URL = '/admin/naver-ingest/triage/fulfillment-progress';
/** 서버가 주문을 하나씩 보내므로 한 건일 때보다 천천히, 오래 묻는다. */
const BULK_POLL_INTERVAL_MS = 3000;
const BULK_POLL_TIMEOUT_MS = 90000;

/** 지금 기다리는 차례와 다음에 물을 시계. 한 건을 기다리는 것과 따로 둔다. */
let bulkToken = 0;
let bulkTimer: number | null = null;

/**
 * 고른 주문들에 발주확인을 보낸다. 창에 보여 준 바로 그 주문에만 보내고,
 * 아무것도 고르지 않았으면 보내지 않는다. '전부'로 보면 엉뚱한 주문까지 나간다.
 */
export async function submitBulk(btn: HTMLButtonElement) {
    const chosen = chosenBoxes();
    if (!chosen.length) {
        return;
    }
    btn.disabled = true;
    const failures: string[] = [];
    const ids: string[] = [];
    for (const box of chosen) {
        const id = safeId(box.dataset.groupId);
        if (!id) {
            continue;
        }
        ids.push(id);
        const result = await postJson(BASE + id + '/fulfillment', { action: 'confirm' });
        if (!result.ok) {
            failures.push((box.dataset.name || id) + ': ' + result.error);
        }
    }
    if (failures.length) {
        window.alert('실패 ' + failures.length + '주문' + String.fromCharCode(10)
            + failures.join(String.fromCharCode(10)));
    }
    await hideModal(document.getElementById('wb-modal-bulk'));
    // 주문마다 따로 묻지 않고 한 번에 묻는다. 주문이 많으면 묻는 수도 그만큼 는다.
    watchBulk(ids, chosen.length);
}

/** 고른 주문들이 어디까지 됐는지. */
interface BulkProgress {
    place_pending: number;
    failed_links?: number;
}

/**
 * 보낸 뒤 남은 상품주문이 줄어드는 것을 보여 준다. 다 끝나거나 시간이 다 되면
 * 화면을 새로 받고 그만 묻는다.
 */
function watchBulk(ids: string[], houses: number) {
    if (!ids.length) {
        return;
    }
    stopBulkWatch();
    const mine = bulkToken;
    const deadline = Date.now() + BULK_POLL_TIMEOUT_MS;
    let base: number | null = null;                 // 처음 물었을 때 남아 있던 수
    setBulkNote(houses + '주문에 발주확인을 보냈습니다. 네이버 응답을 기다리는 중…');
    bulkTimer = window.setTimeout(tick, BULK_POLL_INTERVAL_MS);

    async function tick() {
        if (mine !== bulkToken) {
            return;
        }
        const data = await readBulkProgress(ids);
        if (mine !== bulkToken) {
            return;
        }
        if (data) {
            if (base === null) {
                base = data.place_pending;
            }
            const done = Math.max(0, base - data.place_pending);
            if (data.place_pending === 0) {
                stopBulkWatch();
                await softRefresh();
                setBulkNote(houses + '주문 발주확인이 끝났습니다'
                    + (data.failed_links ? ' — 실패 ' + data.failed_links
                        + '건은 위 실패 목록을 보세요.' : '.'));
                return;
            }
            setBulkNote('보내는 중… 상품주문 ' + base + '건 중 ' + done + '건 완료'
                + (data.failed_links ? ' · 실패 ' + data.failed_links + '건' : ''));
        }
        if (Date.now() >= deadline) {
            stopBulkWatch();
            await softRefresh();
            setBulkNote('아직 처리 중입니다.');
            return;
        }
        bulkTimer = window.setTimeout(tick, BULK_POLL_INTERVAL_MS);
    }
}

/** 기다리던 것을 그만둔다. */
function stopBulkWatch() {
    bulkToken += 1;
    if (bulkTimer !== null) {
        window.clearTimeout(bulkTimer);
        bulkTimer = null;
    }
}

/** 고른 주문들에 남은 수를 묻는다. 못 받으면 다음 차례에 다시 묻는다. */
function readBulkProgress(ids: string[]) {
    return readState<BulkProgress>(PROGRESS_URL + '?link_ids=' + ids.join(','));
}

/** 아래 띠에 어디까지 됐는지 적는다. 글이 있으면 고른 것이 없어도 띠를 열어 둔다. */
function setBulkNote(message: string) {
    const box = document.getElementById('wb-bulk-note');
    if (box) {
        box.textContent = message || '';
    }
    syncBulk();
}
