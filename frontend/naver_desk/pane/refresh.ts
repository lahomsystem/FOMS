/** 보낸 일이 끝나면 목록과 창을 새로 받는다. */
import { syncChipsEnd } from '../chrome/chips';
import { syncStickyHead } from '../chrome/head_offset';
import { applyAlertsOpen, applyFontScale, applyPhonePlaceholders, readAlertsOpen, readFontScale } from '../chrome/look';
import { teardownModals } from '../lib/modals';
import { captureFind, restoreFind } from '../list/find';
import { syncBulk } from '../list/picks';
import { syncRefreshRunning } from '../manage/refresh_all';
import { readOfflistFlag, setPaneOfflist } from './offlist';
import { afterRefreshLayer, syncLayer } from '../phone/layer';
import { openAdminSheet } from '../phone/sheets';

// 조작이 끝난 뒤 **자동 다시 읽기**(jobs.tasks._enqueue_refresh_after)를 더 기다리는 창.
// 워커가 1대라 재읽기 잡이 다른 잡 뒤에 설 수 있어 조작 창과 따로 준다.
export const POST_REFRESH_TIMEOUT_MS = 20000;

/**
 * 응답을 기다리는 동안 불가역 버튼을 잠근다 — 되돌릴 수 없는 호출에서 재클릭은
 * 그 자체가 사고 경로다. 다시 여는 것은 우리가 하지 않는다: 화면을 다시 받으면
 * 서버 판정대로 열린다(잠금 판정 SSOT 는 서버 하나다).
 */
export function lockPaneActions() {
    // 반품 접수·거부·승인 2종까지 잠근다(NVCLAIM-PARTIAL-01) — 부분 선택이 붙어 재클릭
    // 표면이 커졌고, 같은 집에 다른 부분집합 job 이 겹치면 재진술과 처리가 갈린다.
    ['wb-confirm', 'wb-dispatch', 'wb-cancel', 'wb-create',
     'wb-return', 'wb-return-reject', 'wb-cancel-approve', 'wb-return-approve-btn'].forEach(function (id) {
        const btn = document.getElementById(id) as HTMLButtonElement | null;
        if (btn) {
            btn.disabled = true;
        }
    });
    // 폰 아래 막대의 주 버튼도 지금 사실(잠김)로 — 대리 버튼이 열린 채 남지 않게.
    syncLayer();
}

/**
 * 지금 주소를 다시 받아 `.naver-workbench` 를 통째로 갈아 끼운다.
 *
 * pane 만 갈면 왼쪽 목록 행의 `발주확인 전` 배지·칩 숫자·탭 숫자가 낡은 채 남아
 * 한 화면이 두 말을 한다. 이 파일의 배선은 전부 document 위임(규율 ①)이라 하위
 * 트리를 통째로 바꿔도 죽는 핸들러가 없다 — 그래서 통째 교체가 가능하고,
 * `location.reload()` 와 달리 스크롤·글자 배율·열린 탭을 잃지 않는다.
 *
 * 조각이 아닌 응답(로그인 리다이렉트·오류 페이지)이면 전체 왕복으로 되돌린다.
 */
export async function softRefresh() {
    if (!document.querySelector<HTMLElement>('.naver-workbench')) {
        window.location.reload();
        return false;
    }
    try {
        const response = await fetch(window.location.href, {
            credentials: 'same-origin',
            headers: { 'X-Requested-With': 'XMLHttpRequest' }
        });
        if (!response.ok) {
            throw new Error('HTTP ' + response.status);
        }
        const html = await response.text();
        const next = new DOMParser().parseFromString(html, 'text/html')
            .querySelector<HTMLElement>('.naver-workbench');
        const current = document.querySelector<HTMLElement>('.naver-workbench');
        if (!next || !current) {
            throw new Error('workbench root missing');
        }
        // 교체 **직전**에 뜬다. 응답을 기다리는 동안 사용자가 더 스크롤했거나
        // 낱말을 더 쳤을 수 있다 — 되돌릴 값은 그 최신 상태여야 한다.
        const find = captureFind();
        const alertsOpen = readAlertsOpen();
        // 폰 층 안 스크롤·열린 수집 관리 시트 — 루트를 갈면 둘 다 처음으로 돌아간다.
        const layerEl = document.getElementById('wb-layer');
        const layerScroll = layerEl ? layerEl.scrollTop : 0;
        const adminSheet = document.getElementById('wb-asheet') as HTMLDetailsElement | null;
        const adminOpen = !!(adminSheet && adminSheet.open);
        const scrollX = window.scrollX;
        const scrollY = window.scrollY;
        teardownModals(current);
        current.replaceWith(next);
        // 폰 요약 띠를 펼쳐 둔 채 갱신되면 펼침을 지킨다 — 접히면 보던 띠가 사라진다.
        applyAlertsOpen(alertsOpen);
        // 교체로 잃는 것만 되돌린다. 목록 밖 판정은 전체 렌더가 서버에서 다시
        // 내려주므로 들고 다니던 값 대신 서버 값을 읽는다(이 쪽이 더 정확하다).
        applyFontScale(readFontScale());
        syncBulk();
        // 새 루트에는 머리 고정 값이 없다 — 다시 잰다(N-06).
        syncStickyHead(next);
        // 폰 자리표시·칩 끝 흐림도 새 루트에 다시 건다(P2 · N-31·N-32).
        applyPhonePlaceholders(next);
        syncChipsEnd(next.querySelector<HTMLElement>('.wb-chips'));
        // 새로 받은 화면에 진행 띠가 있으면 폴링을 다시 건다(교체로 끊긴다).
        syncRefreshRunning();
        setPaneOfflist(readOfflistFlag());
        restoreFind(find);
        afterRefreshLayer(layerScroll);
        if (adminOpen) {
            // 지금 수집·만료일 저장 결과는 시트 안 줄(#wb-run-result·#wb-expiry-note)에 쓰인다 —
            // 새 카드를 다시 시트로 옮겨 연다(옛 시트는 루트와 함께 떨어져 나갔다).
            openAdminSheet();
        }
        // 새 목록이 더 짧으면(집 하나가 큐에서 빠지면) 문서가 줄어 브라우저가 스크롤을
        // 위로 당긴다. 훑던 자리를 그대로 돌려준다 — 그게 통째 이동과의 차이다.
        // behavior 를 못박는다 — 전역 CSS 가 나중에 smooth 를 켜면 갱신마다
        // 화면이 미끄러지며 되돌아간다(움직임 자체가 새 통증이 된다).
        window.scrollTo({ left: scrollX, top: scrollY, behavior: 'auto' });
        return true;
    } catch (error) {
        window.location.reload();
        return false;
    }
}
