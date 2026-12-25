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
    syncChipsEnd(document.querySelector<HTMLElement>('.wb-chips'));
    restoreFindFromUrl();
    // 다른 사람이 돌리고 있으면 끝날 때까지 지켜본다.
    syncRefreshRunning();
    // 연 집이 목록에 없는 집인지 서버가 적어 둔 것을 읽어 둔다.
    setPaneOfflist(readOfflistFlag());
    const current = document.querySelector<HTMLElement>('.wb-row[aria-current="true"]');
    const id = current ? safeId(current.dataset.linkId) : '';
    if (initLayerOnPhone()) {
        return; // 폰에서 상세를 연 채 들어왔다. 뒤로가기 기록도 그쪽이 심었다.
    }
    // 뒤로가기로 첫 화면에 돌아왔을 때 무엇을 열지 알 수 있게 적어 둔다.
    replacePaneState(id || null);
}

/** 줄마다 하나씩 있어 이름(id) 대신 클래스로 알아보는 단추. 위에서부터 맞는 것 하나만 부른다. */
const BY_CLASS: [string, (btn: HTMLButtonElement) => void][] = [
    ['wb-ack', submitAck],
    ['wb-ghost-discard', submitGhostDiscard],
    ['wb-ghost-repay-expected', submitGhostRepayExpected],
    ['wb-ghost-repay-settled', submitGhostRepaySettled],
    ['wb-attach', openReconcilePlan],
    ['wb-plan-run', submitReconcile],
    ['wb-plan-approve-confirm', submitPlanClaimApprove],
    ['wb-seek-attach', submitSeekAttach],
    ['wb-reject-fill', function (btn) { fillRejectReason(btn.dataset.text || ''); }],
    ['wb-reject-drop', function (btn) { dropRejectTemplate(btn.dataset.label || ''); }],
    ['wb-plan-close', function (btn) { closePlan(btn.closest<HTMLElement>('.wb-plan')); }],
    ['wb-origin-open', openOrigin],
    ['wb-origin-act', openOriginAct]
];

export function onClick(event: MouseEvent) {
    const target = event.target as HTMLElement | null;
    if (!target || !target.closest) {
        return;
    }
    if (target.tagName === 'DIALOG' && onSheetEdge(target, event)) {
        return;
    }
    if (closeMenuFromBackdrop(target)) {
        event.preventDefault();
        return;
    }
    // 고르는 칸은 줄 안에 있다. 먼저 받지 않으면 줄이 열린다.
    const box = target.closest<HTMLInputElement>('input.wb-pick');
    if (box) {
        onPickClick(event, box);
        return;
    }
    const btn = target.closest<HTMLButtonElement>('button');
    if (btn && onButton(event, btn)) {
        return;
    }
    // 이력의 '원본 보기' 는 보통 링크다. 여기서 받아 창으로 띄운다.
    const detailLink = target.closest<HTMLAnchorElement>('a.wb-hist-detail');
    if (detailLink) {
        event.preventDefault();
        openHistoryDetail(detailLink);
        return;
    }
    const row = target.closest<HTMLAnchorElement>('a.wb-row');
    if (row) {
        onRowClick(event, row);
    }
}

/** 아래에서 올라온 창의 바깥을 누르면 닫는다. 창의 가장자리를 눌러도 같은 요소가 잡히므로 자리로 가린다. 다 처리했으면 참이다. */
function onSheetEdge(target: HTMLElement, event: MouseEvent): boolean {
    if (!backdropHit(target.getBoundingClientRect(), event.clientX, event.clientY)) {
        return true;
    }
    if (target.id === 'wb-hsheet') {
        closeHistSheet();
        return true;
    }
    if (Object.prototype.hasOwnProperty.call(SHEETS, target.id)) {
        closeSheet(target.id);
        return true;
    }
    return false;
}

/** 단추가 할 일을 부른다. 맡은 일이 없는 단추(창을 여닫는 것)는 거짓을 돌려주고 부트스트랩에 맡긴다. */
function onButton(event: Event, btn: HTMLButtonElement): boolean {
    // 창이 막 열렸으면 누름을 버린다. 여는 단추를 두 번 누르면 둘째가 그 자리에 뜬 것을 누른다.
    if (sheetTapTooSoon(btn)) {
        event.preventDefault();
        return true;
    }
    if (btn.hasAttribute('data-proxy-for')) {
        proxyClick(btn);
        return true;
    }
    const action = Object.prototype.hasOwnProperty.call(ACTIONS, btn.id) ? ACTIONS[btn.id] : undefined;
    if (action) {
        action(btn);
        return true;
    }
    for (const [name, run] of BY_CLASS) {
        if (btn.classList.contains(name)) {
            run(btn);
            return true;
        }
    }
    return false;
}

/** 켜고 끄면 경고 줄을 보이고 숨기는 칸. 승인까지 하면 환불이 나가서 한 줄 더 알린다. */
const WARNINGS: Record<string, string> = {
    'wb-return-approve': 'wb-return-approve-warn',
    'wb-origin-return-approve': 'wb-origin-return-approve-warn'
};

export function onChange(event: Event) {
    const target = event.target as HTMLInputElement | null;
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
    if (target.classList.contains('wb-scope-pick')) {
        const scope = target.closest<HTMLElement>('[data-wb-scope]');
        if (scope) {
            refreshClaimPlan(scope.dataset.wbScope as string);
        }
        return;
    }
    const warning = WARNINGS[target.id];
    if (warning) {
        const warn = document.getElementById(warning);
        if (warn) {
            warn.hidden = !target.checked;
        }
        return;
    }
    if (target.classList.contains('wb-fork__pick')) {
        applyPlanFork(target.closest<HTMLElement>('.wb-plan'));
        return;
    }
    // 만료일은 고르자마자 저장한다.
    if (target.id === 'wb-expiry-input') {
        submitExpiry(target);
    }
}

/** 처리 탭의 찾기는 치는 대로 화면의 줄만 좁힌다. 이력 탭은 서버가 찾으므로 여기서 하지 않는다. */
export function onInput(event: Event) {
    const target = event.target as HTMLInputElement | null;
    if (!target) {
        return;
    }
    if (target.id === 'wb-reject-reason') {
        syncRejectEcho();
        return;
    }
    if (target.id !== 'wb-find' || isHistoryTab()) {
        return;
    }
    applyFind(target.value);
}

/** 붙일 주문을 찾는 칸에서 Enter 를 누르면 찾기 단추와 같은 일을 한다. */
export function onKeydown(event: KeyboardEvent) {
    if (!event.target || (event.target as HTMLElement).id !== 'wb-seek-q' || event.key !== 'Enter') {
        return;
    }
    event.preventDefault();
    const run = document.getElementById('wb-seek-run') as HTMLButtonElement | null;
    if (run) {
        submitSeek(run);
    }
}
