/** 보낸 일이 끝나면 목록과 창을 새로 받는다. */
import { syncChipsEnd } from '../chrome/chips';
import { syncStickyHead } from '../chrome/head_offset';
import { applyAlertsOpen, applyFontScale, applyPhonePlaceholders, readAlertsOpen, readFontScale } from '../chrome/look';
import { teardownModals } from '../lib/modals';
import { type FindState, captureFind, restoreFind } from '../list/find';
import { syncBulk } from '../list/picks';
import { syncRefreshRunning } from '../manage/refresh_all';
import { readOfflistFlag, setPaneOfflist } from './offlist';
import { afterRefreshLayer, syncLayer } from '../phone/layer';
import { openAdminSheet } from '../phone/sheets';

/** 보낸 일이 끝난 뒤 네이버에서 다시 읽어 오는 것을 더 기다리는 시간. 앞에 다른 일이 밀려 있을 수 있어 따로 준다. */
export const POST_REFRESH_TIMEOUT_MS = 20000;

/** 답을 기다리는 동안 되돌릴 수 없는 단추를 잠근다. 다시 여는 것은 새로 받은 화면이 한다. */
export function lockPaneActions() {
    ['wb-confirm', 'wb-dispatch', 'wb-cancel', 'wb-create',
     'wb-return', 'wb-return-reject', 'wb-cancel-approve', 'wb-return-approve-btn'].forEach(function (id) {
        const btn = document.getElementById(id) as HTMLButtonElement | null;
        if (btn) {
            btn.disabled = true;
        }
    });
    // 폰 아래 막대의 단추도 함께 잠근다.
    syncLayer();
}

/** 화면을 바꾸면 처음으로 돌아가 버리는 것들. */
interface Kept {
    find: FindState;
    alertsOpen: boolean;
    layerScroll: number;
    adminOpen: boolean;
    left: number;
    top: number;
}

/** 바꾸기 바로 전에 적어 둔다. 답을 기다리는 동안 직원이 더 내리거나 더 쳤을 수 있다. */
function keepScreen(): Kept {
    const layer = document.getElementById('wb-layer');
    const adminSheet = document.getElementById('wb-asheet') as HTMLDialogElement | null;
    return {
        find: captureFind(),
        alertsOpen: readAlertsOpen(),
        layerScroll: layer ? layer.scrollTop : 0,
        adminOpen: !!(adminSheet && adminSheet.open),
        left: window.scrollX,
        top: window.scrollY
    };
}

function restoreScreen(root: HTMLElement, kept: Kept): void {
    applyAlertsOpen(kept.alertsOpen);
    applyFontScale(readFontScale());
    syncBulk();
    syncStickyHead(root);
    applyPhonePlaceholders(root);
    syncChipsEnd(root.querySelector<HTMLElement>('.wb-chips'));
    syncRefreshRunning();
    setPaneOfflist(readOfflistFlag());
    restoreFind(kept.find);
    afterRefreshLayer(kept.layerScroll);
    if (kept.adminOpen) {
        openAdminSheet();
    }
    // 목록이 짧아지면 브라우저가 화면을 위로 당긴다. 보던 자리로 미끄러지지 않고 바로 돌려놓는다.
    window.scrollTo({ left: kept.left, top: kept.top, behavior: 'auto' });
}

/**
 * 지금 주소를 다시 받아 화면을 통째로 바꾼다. 옆 창만 바꾸면 목록의 배지와 숫자가 옛것으로 남는다.
 * 새로고침과 달리 보던 자리와 찾던 말은 지킨다. 받지 못하면 새로고침한다.
 */
export async function softRefresh(): Promise<boolean> {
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
        const kept = keepScreen();
        teardownModals(current);
        current.replaceWith(next);
        restoreScreen(next, kept);
        return true;
    } catch (error) {
        window.location.reload();
        return false;
    }
}
