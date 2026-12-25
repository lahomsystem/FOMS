/** 목록과 창에서 일어난 누름 · 고침 · 글쇠를 맡은 곳으로 보낸다. */
import { refreshClaimPlan } from '../act/claim_plan';
import { submitPlanClaimApprove } from '../act/claims';
import { submitGhostDiscard, submitGhostRepayExpected, submitGhostRepaySettled } from '../act/ghost';
import { openOrigin, openOriginAct } from '../act/origin';
import { applyPlanFork, closePlan, openReconcilePlan, submitReconcile } from '../act/reconcile';
import { dropRejectTemplate, fillRejectReason, syncRejectEcho } from '../act/return_reject';
import { submitSeek, submitSeekAttach } from '../act/seek';
import { submitAck } from '../act/send';
import { closeMenuFromBackdrop, syncChipsEnd } from '../chrome/chips';
import { syncNavOffset } from '../chrome/head_offset';
import { applyFontScale, applyPhonePlaceholders, foldMemberNos, readFontScale } from '../chrome/look';
import { replacePaneState } from '../lib/address';
import { safeId } from '../lib/dom';
import { applyFind, isHistoryTab, restoreFindFromUrl } from './find';
import { syncBulk, togglePickAll } from './picks';
import { onPickClick, onRowClick } from './rows';
import { submitExpiry } from '../manage/backfill';
import { syncRefreshRunning } from '../manage/refresh_all';
import { openHistoryDetail } from '../pane/load';
import { readOfflistFlag, setPaneOfflist } from '../pane/offlist';
import { initLayerOnPhone } from '../phone/layer';
import { ACTIONS, proxyClick } from '../phone/primary';
import { SHEETS, backdropHit, closeHistSheet, closeSheet, sheetTapTooSoon } from '../phone/sheets';

export function init() {
    applyFontScale(readFontScale());
    syncNavOffset();
    syncBulk();
    foldMemberNos(document);
    applyPhonePlaceholders(document);
    syncChipsEnd(document.querySelector('.wb-chips'));
    restoreFindFromUrl();
    // 서버가 "남이 돌리는 중" 이라 그렸으면 여기서도 따라간다 — 끝나면 스스로 새로 그린다.
    syncRefreshRunning();
    // 서버가 전체 렌더에서 내린 "목록 밖 집" 판정을 첫 화면에서 읽어 둔다 —
    // 이후 조각 교체는 이 값을 옮겨 붙인다(applyOfflistFlag).
    setPaneOfflist(readOfflistFlag());
    // 첫 화면도 우리 상태로 남긴다 — 뒤로가기가 여기로 돌아왔을 때 무엇을 열어야
    // 하는지 알 수 있어야 한다.
    const current = document.querySelector('.wb-row[aria-current="true"]');
    const id = current ? safeId(current.dataset.linkId) : '';
    if (initLayerOnPhone()) {
        return;   // 폰에서 상세를 연 채 들어왔다 — 기록은 initLayerOnPhone 이 세운다.
    }
    replacePaneState(id || null);
}

export function onClick(event) {
    const target = event.target;
    if (!target || !target.closest) {
        return;
    }

    // 시트 바탕(::backdrop)을 누르면 닫는다. 판정은 좌표다 — 손잡이 줄처럼 안쪽 상자가
    // 못 덮은 시트 가장자리도 `dialog` 로 잡힌다(N-44).
    if (target.tagName === 'DIALOG') {
        if (!backdropHit(target.getBoundingClientRect(), event.clientX, event.clientY)) {
            return;   // 시트 가장자리 — 아무 일 없음
        }
        if (target.id === 'wb-hsheet') {
            closeHistSheet();
            return;
        }
        if (Object.prototype.hasOwnProperty.call(SHEETS, target.id)) {
            closeSheet(target.id);
            return;
        }
    }

    // 폰 전체 메뉴 층이 열린 채 바탕을 누르면 닫는다(P2 · N-23).
    if (closeMenuFromBackdrop(target)) {
        event.preventDefault();
        return;
    }

    // 체크박스는 a.wb-row **안**에 있다. 먼저 가로채지 않으면 행이 열린다.
    const box = target.closest('input.wb-pick');
    if (box) {
        onPickClick(event, box);
        return;
    }

    const btn = target.closest('button');
    if (btn) {
        // 시트가 막 열렸으면(SHEET_ARM_MS) 안의 조작 누름은 버린다 — 여는 누름을 두 번 하면 둘째가
        // 그 자리에 뜬 항목을 누른다(N-01).
        if (sheetTapTooSoon(btn)) {
            event.preventDefault();
            return;
        }
        // 폰 층의 대리 버튼(주 버튼·더 할 일 시트) — pane 원래 버튼을 대신 누른다.
        if (btn.hasAttribute('data-proxy-for')) {
            proxyClick(btn);
            return;
        }
        if (Object.prototype.hasOwnProperty.call(ACTIONS, btn.id)) {
            ACTIONS[btn.id](btn);
            return;
        }
        if (btn.classList.contains('wb-ack')) {
            submitAck(btn);
            return;
        }
        // 유령 띠의 줄 버튼(휴지통·재결제 예정) — 줄마다 나와 id 대신 클래스로 문다(감사 원장 N-35).
        // pane 의 같은 버튼은 한 벌이라 id 로 위 ACTIONS 가 맡는다. 핸들러는 같은 함수다.
        if (btn.classList.contains('wb-ghost-discard')) {
            submitGhostDiscard(btn);
            return;
        }
        if (btn.classList.contains('wb-ghost-repay-expected')) {
            submitGhostRepayExpected(btn);
            return;
        }
        if (btn.classList.contains('wb-ghost-repay-settled')) {
            submitGhostRepaySettled(btn);
            return;
        }

        // 후보 버튼은 후보 수만큼 나온다 — id 를 달면 문서에 중복이 생긴다(절대 규칙 1).
        // R-3 부터 이 버튼은 바로 붙이지 않고 **정리 계획 카드**를 연다.
        if (btn.classList.contains('wb-attach')) {
            openReconcilePlan(btn);
            return;
        }
        if (btn.classList.contains('wb-plan-run')) {
            submitReconcile(btn);
            return;
        }
        // 정리 계획 카드에서 쏘는 **옛 결제 승인**(2026-09-07). 후보·집 수만큼
        // 나오므로 id 가 아니라 클래스로 문다(절대 규칙 1). 모달을 **여는** 쪽
        // (`wb-plan-approve`)은 가로채지 않는다 — 그건 Bootstrap 이 맡는다.
        if (btn.classList.contains('wb-plan-approve-confirm')) {
            submitPlanClaimApprove(btn);
            return;
        }
        // 찾은 주문에 붙이는 버튼(T2). 결과 줄 수만큼 나오므로 id 가 아니라
        // 클래스로 문다(절대 규칙 1).
        if (btn.classList.contains('wb-seek-attach')) {
            submitSeekAttach(btn);
            return;
        }
        // 거부 상용구 채우기(T8-S3). 문장 수만큼 나오므로 클래스로 문다(절대 규칙 1).
        // **채워 넣기만 한다** — 넣은 뒤 그 자리에서 고칠 수 있어야 자유 입력이다.
        if (btn.classList.contains('wb-reject-fill')) {
            fillRejectReason(btn.dataset.text || '');
            return;
        }
        // 목록에서 지우기(관리자만 보인다). 지우면 **모두에게** 적용된다.
        if (btn.classList.contains('wb-reject-drop')) {
            dropRejectTemplate(btn.dataset.label || '');
            return;
        }
        if (btn.classList.contains('wb-plan-close')) {
            closePlan(btn.closest('.wb-plan'));
            return;
        }
        // 옛 주문이 여럿일 수 있어 id 를 달면 문서에 중복이 생긴다(절대 규칙 1).
        if (btn.classList.contains('wb-origin-open')) {
            openOrigin(btn);
            return;
        }
        // 띠에서 바로 쏘는 불가역(2026-09-01). 줄마다 나오므로 클래스로 문다.
        if (btn.classList.contains('wb-origin-act')) {
            openOriginAct(btn);
            return;
        }
        // 나머지 버튼(모달 열기·닫기)은 Bootstrap 이 맡는다.
    }

    // 이력 '원본 보기' — 평범한 링크다(이력 절대 규칙 3). JS 가 있을 때만 가로채
    // 모달로 띄우고, 없으면 그 조각이 그대로 열린다. 행 수만큼 나오므로 id 가 아니라
    // 클래스로 문다(절대 규칙 1).
    const detailLink = target.closest('a.wb-hist-detail');
    if (detailLink) {
        event.preventDefault();
        openHistoryDetail(detailLink);
        return;
    }

    const row = target.closest('a.wb-row');
    if (row) {
        onRowClick(event, row);
    }
}

export function onChange(event) {
    const target = event.target;
    if (!target || !target.closest) {
        return;
    }
    if (target.id === 'wb-pick-all') {
        togglePickAll(target.checked);
        return;
    }
    if (target.closest('input.wb-pick')) {
        syncBulk();
        return;
    }
    // 부분 선택 체크(NVCLAIM-PARTIAL-01) — 바뀔 때마다 서버 미리보기로 재진술을 다시 받는다.
    // 위임으로 붙이는 이유는 아래 승인 체크와 같다(pane 프래그먼트가 교체된다).
    if (target.classList.contains('wb-scope-pick')) {
        const scope = target.closest('[data-wb-scope]');
        if (scope) {
            refreshClaimPlan(scope.dataset.wbScope);
        }
        return;
    }
    // 승인 체크를 켜면 빨간 띠가 한 줄 더 말한다 — 접수보다 무겁다(환불이 나간다).
    // 위임으로 붙이는 이유: 이 모달은 pane 프래그먼트라 교체될 때마다 다시 그려진다.
    if (target.id === 'wb-return-approve') {
        const warn = document.getElementById('wb-return-approve-warn');
        if (warn) {
            warn.hidden = !target.checked;
        }
        return;
    }
    // 띠 모달의 같은 체크. pane 과 id 를 나눠 둔 이유는 두 모달이 한 문서에 함께
    // 살아서다 — 같은 id 면 어느 쪽 경고를 켜는지 갈린다.
    if (target.id === 'wb-origin-return-approve') {
        const originWarn = document.getElementById('wb-origin-return-approve-warn');
        if (originWarn) {
            originWarn.hidden = !target.checked;
        }
        return;
    }
    // 갈래(승계/취소 처리)를 바꾸면 1번 칸의 안내 문장이 달라진다 — 취소 처리는 붙이지
    // 않기 때문이다. 계획과 실제 동작이 어긋난 채로 실행 버튼을 누르는 자리를 막는다.
    if (target.classList.contains('wb-fork__pick')) {
        applyPlanFork(target.closest('.wb-plan'));
        return;
    }
    // 만료일은 **고르는 순간 저장**한다 — 저장 버튼을 따로 두면 상태 카드가 폼이 된다.
    if (target.id === 'wb-expiry-input') {
        submitExpiry(target);
    }
}

/**
 * 목록 안 찾기 — **처리 탭 전용**이다. 지금 화면에 있는 줄만 즉시 좁힌다.
 *
 * 서버로 보내지 않는 이유: 처리 탭 목록은 이미 한 번에 다 와 있고(캡 500집),
 * 왕복을 넣으면 한 글자마다 조회가 나간다. 대신 **범위를 화면에 못 박는다** —
 * 확인 완료로 큐에서 빠진 집은 목록에 없으므로 여기서도 안 나온다.
 *
 * 이력 탭은 반대다(2026-09-02): 서버가 쪽수로 자른 목록이라 화면 필터가 닿는 데가
 * 지금 쪽 50집뿐이었고, 16쪽짜리 이력에서 이름을 쳐도 0주문이 나왔다. 그래서 그 탭의
 * 찾기 칸은 GET 폼이고 서버가 좁힌다 — 여기서는 손대지 않는다.
 *
 * 정렬은 반대로 서버가 한다: 캡보다 먼저 돌아야 캡이 자를 집이 달라진다.
 */
export function onInput(event) {
    if (!event.target) {
        return;
    }
    // 거부 사유는 **보낼 문장을 그대로 되읽어 준다**. 입력칸을 보고 있으면서도 오타를
    // 못 보는 자리라, 보낼 값을 한 번 더 따로 보여 준다(불가역 4종 세트의 재진술).
    if (event.target.id === 'wb-reject-reason') {
        syncRejectEcho();
        return;
    }
    if (event.target.id !== 'wb-find') {
        return;
    }
    if (isHistoryTab()) {
        // 이력 탭 찾기는 서버가 한다(폼 제출). 여기서 행을 숨기면 서버가 준 결과 위에
        // 화면 필터가 한 겹 더 얹혀, 서버 note 가 말하는 숫자와 보이는 줄이 갈린다.
        return;
    }
    applyFind(event.target.value);
}

/**
 * 붙일 주문 검색칸에서 Enter — 찾기 버튼과 같은 일을 한다.
 *
 * `#wb-find`(목록 안 찾기)와 **다른 칸**이다. 그쪽은 입력할 때마다 화면에서 걸러내고
 * 서버로 나가지 않는다. 이쪽은 서버 조회라 사람이 끝냈다고 말할 때만 나간다.
 */
export function onKeydown(event) {
    if (!event.target || event.target.id !== 'wb-seek-q' || event.key !== 'Enter') {
        return;
    }
    event.preventDefault();
    const run = document.getElementById('wb-seek-run');
    if (run) {
        submitSeek(run);
    }
}
