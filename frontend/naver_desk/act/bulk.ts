/** 고른 집들을 한꺼번에 보내고 끝나기를 기다린다. */
import { safeId } from '../lib/dom';
import { hideModal } from '../lib/modals';
import { BASE, postJson } from '../lib/net';
import { chosenBoxes, syncBulk } from '../list/picks';
import { softRefresh } from '../pane/refresh';

/** 재시도는 폴링하지 않는다(집 수만큼 곱해진다) — 한 번만 늦게 갱신한다. */
export const BULK_REFRESH_MS = 15000;
/** 벌크 진행 조회(집 수와 무관하게 서버 조회 2회). */
const PROGRESS_URL = '/admin/naver-ingest/triage/fulfillment-progress';
/** 벌크는 워커가 집을 하나씩 처리한다 — 단건보다 창이 넓어야 끝을 본다. */
const BULK_POLL_INTERVAL_MS = 3000;
const BULK_POLL_TIMEOUT_MS = 90000;

/** 벌크 폴링 토큰·타이머(단건과 따로 — 서로를 끊지 않는다). */
let bulkToken = 0;
let bulkTimer: number | null = null;

/**
 * 벌크 발주확인 — 모달이 재진술한 **그 체크박스들**에만 보낸다.
 *
 * 대상 집 키는 체크박스의 `data-group-id`(대표 link id, 행의 `data-link-id` 와 같은
 * 값)에서만 나온다. "선택 없으면 전체" 패턴은 쓰지 않는다(2026-08-14 일괄 완료처리
 * AS 증발 사고가 그 패턴에서 났다).
 */
export async function submitBulk(btn: HTMLButtonElement) {
    const chosen = chosenBoxes();
    if (!chosen.length) {
        return;
    }
    btn.disabled = true;
    const failures = [];
    const ids = [];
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
        // 사유는 삼키지 않는다. 실패 띠(#wb-result)에도 서버가 다시 남긴다.
        window.alert('실패 ' + failures.length + '주문' + String.fromCharCode(10)
            + failures.join(String.fromCharCode(10)));
    }
    await hideModal(document.getElementById('wb-modal-bulk'));
    // 집마다 폴링하지 않는다 — 조회가 집 수만큼 곱해진다(33집이면 회차마다 66회).
    // 진행 조회는 묶음키로 한 번에 걷어 **집 수와 무관하게 조회 2회**다.
    watchBulk(ids, chosen.length);
}

/**
 * 벌크 결과를 기다린다 — 남은 상품주문 건수가 줄어드는 것을 진행으로 보여준다.
 *
 * 워커는 집을 **하나씩** 처리한다. 단건과 같은 25초 창으로는 33집이 끝나기 전에
 * 접히므로 창을 넓히고(90초) 대신 주기를 늘렸다(3초). 조회는 집 수와 무관하게
 * 회차마다 2회다(서버가 묶음키로 한 번에 걷는다).
 *
 * @param {string[]} ids 벌크로 보낸 집들의 대표 링크 id.
 * @param {number} houses 사람이 읽을 집 수(재진술용).
 */
function watchBulk(ids: string[], houses) {
    if (!ids.length) {
        return;
    }
    stopBulkWatch();
    const mine = bulkToken;
    const deadline = Date.now() + BULK_POLL_TIMEOUT_MS;
    let base = null;                 // 첫 회차에서 잡는 '보내기 전 남은 건수'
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
            // 무한 폴링 금지. 지금 시점의 서버 사실로 한 번 맞추고 접는다.
            stopBulkWatch();
            await softRefresh();
            // 진행 중이라는 사실만 남긴다.
            setBulkNote('아직 처리 중입니다.');
            return;
        }
        bulkTimer = window.setTimeout(tick, BULK_POLL_INTERVAL_MS);
    }
}

/** 돌고 있는 벌크 폴링을 끊는다(새 벌크·완료·마감). */
function stopBulkWatch() {
    bulkToken += 1;
    if (bulkTimer !== null) {
        window.clearTimeout(bulkTimer);
        bulkTimer = null;
    }
}

/** 벌크 대상 전체의 남은 건수를 읽는다(일시 오류는 다음 회차에 다시 묻는다). */
async function readBulkProgress(ids: string[]) {
    try {
        const response = await fetch(PROGRESS_URL + '?link_ids=' + ids.join(','), {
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

/** 벌크 바 상태 문구 — 문구가 있으면 바는 선택 0 이어도 열린 채 남는다. */
function setBulkNote(message: string) {
    const box = document.getElementById('wb-bulk-note');
    if (box) {
        box.textContent = message || '';
    }
    syncBulk();
}
