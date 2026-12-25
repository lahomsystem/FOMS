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

/** 단추 이름과 할 일. */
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
    'wb-layer-prev': stepLayer,
    'wb-layer-next': stepLayer,
    'wb-more-open': openMoreSheet,
    'wb-more-close': function () { closeSheet('wb-more'); },
    'wb-more-dismiss': function () { closeSheet('wb-more'); },
    'wb-asheet-open': openAdminSheet,
    'wb-asheet-close': function () { closeSheet('wb-asheet'); },
    'wb-asheet-dismiss': function () { closeSheet('wb-asheet'); },
    'wb-ask-go': runAsk,
    'wb-ask-cancel': function () { closeSheet('wb-ask'); },
    'wb-refresh-all-phone': function () { clickOriginal('wb-refresh-all'); },
    // 커서는 옮기지 않는다. 찾는 칸에 두면 아이폰 자판이 올라온다.
    'wb-totop': function () { window.scrollTo({ top: 0, behavior: 'smooth' }); }
};

/** 아래 막대에 올릴 단추의 차례. 지금 누를 수 있는 첫 번째를 올린다. */
const PRIMARY_ORDER = ['wb-confirm', 'wb-create', 'wb-dispatch'];

/** 옮겨 둔 단추로 연 창이 닫히면 커서를 돌려줄 곳. */
let proxyReturn: HTMLElement | null = null;

/** 막대에 올릴 단추의 이름. 누를 수 있는 것이 없으면 빈 글이다. */
function pickPrimaryId(lookup: (id: string) => HTMLButtonElement | null): string {
    for (const id of PRIMARY_ORDER) {
        const el = lookup(id);
        if (el && !el.disabled) {
            return id;
        }
    }
    return '';
}

/** 옆 창의 처리 단추만 찾는다. */
export function paneActionButton(id: string): HTMLButtonElement | null {
    const el = document.getElementById(id) as HTMLButtonElement | null;
    return el && el.closest<HTMLElement>('#wb-pane .wb-acts') ? el : null;
}

export function buttonLabel(btn: HTMLElement | null) {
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
 * 옮겨 둔 단추를 누르면 본래 단추를 대신 누른다. 그래서 묻는 창도 처리도 컴퓨터 화면과 같다.
 * 그사이 본래 단추가 잠겼으면 누르지 않고 막대만 다시 그린다.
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
        // 이 창이 열려 있으면 묻는 창이 뒤에 깔린다. 먼저 닫는다.
        closeSheet('wb-more');
        // 묻지 않고 바로 나가던 일은 폰에서 어느 집인지 한 번 묻는다.
        if (askForPaneAction(target)) {
            return;
        }
    }
    target.click();
}

export function onProxyModalHidden() {
    const back = proxyReturn;
    proxyReturn = null;
    if (back && back.isConnected && !back.hidden && back.offsetParent !== null) {
        focusQuietly(back);
    }
}
