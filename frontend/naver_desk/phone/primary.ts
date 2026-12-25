/** 휴대폰 아래 막대에 지금 할 일 하나를 옮겨 둔다. */
import { submitBulk } from '../act/bulk';
import { submitCancel, submitCancelApprove, submitReturn, submitReturnApprove } from '../act/claims';
import {
  submitGhostDiscard,
  submitGhostRepayExpected,
  submitGhostRepaySettled,
  submitPaneGhostDiscard,
} from '../act/ghost';
import { submitOriginCancel, submitOriginReturn } from '../act/origin';
import { saveRejectTemplate, submitReturnReject } from '../act/return_reject';
import { submitSeek } from '../act/seek';
import {
  submitConfirm,
  submitCreateOrder,
  submitDetach,
  submitDispatch,
  submitRefresh,
  submitRetry,
  submitReviewDone,
} from '../act/send';
import { clickOriginal, stepFontScale, toggleAlerts } from '../chrome/look';
import { focusQuietly } from '../lib/dom';
import { clearPicks } from '../list/picks';
import { toggleExpiryEdit } from '../manage/backfill';
import { submitOriginRefreshAll, submitRefreshAll } from '../manage/refresh_all';
import { askBackfill, askForPaneAction, askRunNow, runAsk } from './ask';
import { backToList, syncLayer } from './layer';
import { openMoreSheet } from './more';
import { closeHistSheet, closeSheet, openAdminSheet, openHistSheet } from './sheets';
import { stepLayer } from './steps';

/** id → 핸들러. 버튼 하나가 라우트 하나를 문다. */
export const ACTIONS: Record<string, (btn: HTMLButtonElement) => unknown> = {
    'wb-create-order': submitCreateOrder,
    'wb-fs-up': function () { stepFontScale(1); },
    'wb-fs-down': function () { stepFontScale(-1); },
    'wb-confirm-submit': submitConfirm,
    'wb-dispatch-confirm': submitDispatch,
    'wb-cancel-confirm': submitCancel,
    'wb-return-confirm': submitReturn,
    'wb-reject-confirm': submitReturnReject,
    'wb-cancel-approve-confirm': submitCancelApprove,
    'wb-return-approve-confirm': submitReturnApprove,
    'wb-reject-save': saveRejectTemplate,
    'wb-review-done': submitReviewDone,
    'wb-refresh': submitRefresh,
    'wb-detach': submitDetach,
    'wb-bulk-confirm': submitBulk,
    'wb-bulk-clear': clearPicks,
    'wb-retry-failed': submitRetry,
    'wb-run-now': askRunNow,
    'wb-backfill-run': askBackfill,
    'wb-expiry-edit': toggleExpiryEdit,
    'wb-ghost-discard': submitGhostDiscard,
    'wb-pane-ghost-discard': submitPaneGhostDiscard,
    'wb-ghost-repay-expected': submitGhostRepayExpected,
    'wb-ghost-repay-settled': submitGhostRepaySettled,
    'wb-origin-refresh-all': submitOriginRefreshAll,
    'wb-origin-cancel-confirm': submitOriginCancel,
    'wb-origin-return-confirm': submitOriginReturn,
    'wb-refresh-all': submitRefreshAll,
    'wb-seek-run': submitSeek,
    'wb-alerts-toggle': toggleAlerts,
    'wb-pane-back': backToList,
    'wb-hsheet-open': openHistSheet,
    'wb-hsheet-close': closeHistSheet,
    'wb-layer-prev': function (btn: HTMLButtonElement) { stepLayer(btn); },
    'wb-layer-next': function (btn: HTMLButtonElement) { stepLayer(btn); },
    'wb-more-open': openMoreSheet,
    'wb-more-close': function () { closeSheet('wb-more'); },
    'wb-more-dismiss': function () { closeSheet('wb-more'); },
    'wb-asheet-open': openAdminSheet,
    'wb-asheet-close': function () { closeSheet('wb-asheet'); },
    'wb-asheet-dismiss': function () { closeSheet('wb-asheet'); },
    'wb-ask-go': runAsk,
    'wb-ask-cancel': function () { closeSheet('wb-ask'); },
    // 폰 목록 끝 글자 버튼(P2 · N-03) — 머리줄의 원래 버튼(확인창·진행 표시 한 벌)을 누른다.
    'wb-refresh-all-phone': function () { clickOriginal('wb-refresh-all'); },
    // 폰 목록 `맨 위로`(감사 원장 N-06). 초점은 옮기지 않는다 — 찾기 칸에 주면 아이폰 자판이 올라온다.
    'wb-totop': function () { window.scrollTo({ top: 0, behavior: 'smooth' }); }
};

/* 폰 3·4단계(2026-09-29) 상태 — **init() 보다 위에 둔다**(FONT_STEPS 와 같은 이유: defer 라
   init 이 곧바로 돌고, 폰에서 상세를 연 채 들어오면 init 이 층을 열며 이 값들을 읽는다). */
/** 아래 막대 주 버튼 후보 순서(pane 원래 버튼 id). 지금 열린 첫 번째가 주 버튼이다. */
const PRIMARY_ORDER = ['wb-confirm', 'wb-create', 'wb-dispatch'];

/** 대리 버튼으로 연 모달이 닫히면 초점을 돌려줄 곳. */
let proxyReturn = null;

/**
 * 주 버튼 id — PRIMARY_ORDER(발주확인 → 주문 만들기 → 발송처리)에서 **pane 에 있고 disabled 가
 * 아닌** 첫 번째. 없으면 ''(주 버튼 없이 더보기만). 잠금 판정은 서버가 렌더한 disabled 뿐이다.
 * 순수 함수 — Node 로 돌려 본다.
 *
 * @param {function(string): ?{disabled: boolean}} lookup id → pane 액션 버튼(없으면 null).
 * @returns {string}
 */
function pickPrimaryId(lookup) {
    for (let index = 0; index < PRIMARY_ORDER.length; index += 1) {
        const el = lookup(PRIMARY_ORDER[index]);
        if (el && !el.disabled) {
            return PRIMARY_ORDER[index];
        }
    }
    return '';
}

/** pane 액션 줄 안의 원래 버튼만 — 같은 id 가 다른 곳에 있어도 잡지 않는다. */
export function paneActionButton(id: string) {
    const el = document.getElementById(id);
    return el && el.closest<HTMLElement>('#wb-pane .wb-acts') ? el : null;
}

export function buttonLabel(btn: HTMLButtonElement) {
    return String((btn && btn.textContent) || '').replace(/\s+/g, ' ').trim();
}

export function paintPrimary() {
    const primary = document.getElementById('wb-layer-primary');
    if (!primary) {
        return;
    }
    const id = pickPrimaryId(paneActionButton);
    if (!id) {
        primary.hidden = true;
        primary.removeAttribute('data-proxy-for');
        primary.textContent = '';
        return;
    }
    primary.hidden = false;
    primary.setAttribute('data-proxy-for', id);
    primary.textContent = buttonLabel(document.getElementById(id));
}

/**
 * 대리 버튼 → 원래 버튼. 원래 버튼의 click 을 그대로 부르므로 모달 열기(data-bs-toggle)와
 * 바로 하는 조작(ACTIONS: 다시 읽기·확인 완료)이 데스크톱과 같은 길로 간다.
 * 원래 버튼이 그새 잠겼으면(조작 중 lockPaneActions) 누르지 않고 막대를 지금 사실로 다시 그린다.
 */
export function proxyClick(proxy: HTMLButtonElement) {
    if (proxy.getAttribute('aria-disabled') === 'true') {
        return;
    }
    const target = paneActionButton(proxy.getAttribute('data-proxy-for') || '');
    if (!target || target.disabled) {
        syncLayer();
        return;
    }
    const inSheet = !!proxy.closest<HTMLElement>('dialog');
    proxyReturn = target.getAttribute('data-bs-toggle') === 'modal'
        ? (inSheet ? document.getElementById('wb-more-open') : proxy) : null;
    if (inSheet) {
        // 모달 <dialog> 가 열린 채면 Bootstrap 모달이 inert 밑에 뜬다 — 시트부터 닫는다.
        closeSheet('wb-more');
        // 모달 없이 바로 나가던 두 조작(확인 완료·다시 읽기)은 주문 이름을 단 확인 시트를 거친다(N-01).
        if (askForPaneAction(target)) {
            return;
        }
    }
    target.click();
}

/** 대리 버튼으로 연 모달이 닫히면 그 대리 버튼(시트였으면 더보기)으로 초점을 돌려준다. */
export function onProxyModalHidden() {
    const back = proxyReturn;
    proxyReturn = null;
    if (back && back.isConnected && !back.hidden && back.offsetParent !== null) {
        focusQuietly(back);
    }
}
