/** 주문서를 저장하고 알맞은 화면으로 옮긴다. */
import { erpSetStatus } from './notice';
import { ERP_ORDER_ENABLED } from './order-id';
import { erpSaveStructuredOnce, type SaveOptions, type SaveResult } from './save-once';

/**
 * 서버만 고치는 기록. 화면 사본에는 남기고, 저장할 때는 보내지 않는다.
 *
 * 화면 사본에서 빠지면 '보냈다' 표시가 새로고침할 때까지 '아직 안 보냄'으로 돌아간다. 그렇다고 저장할 때 보내면,
 * 저장하는 사이 서버가 새로 적은 기록(저절로 나간 알림톡 · 도면팀이 바꾼 상태)을 화면의 옛 사본이 덮는다.
 * `alimtalk_measurement` 가 덮이면 같은 예약 안내가 한 번 더 나간다. 보내지 않은 칸은 서버가 옛 값을 그대로 지킨다.
 */
const ERP_LOCAL_ONLY_TRACE_KEYS = ['alimtalk_measurement', 'alimtalk_share',
    'channeltalk_push', 'channeltalk_push_drawing', 'channeltalk_push_estimate', 'channeltalk_push_as',
    'channeltalk_push_measure_room', 'channeltalk_push_drawing_room',
    'quests', 'drawing', 'blueprint', 'drawing_status', 'drawing_transferred', 'drawing_confirmed_at',
    'drawing_confirmed_by', 'drawing_current_files', 'drawing_transfer_history', 'last_drawing_transfer',
    'drawing_assignees'] as const;

type LocalOnlyParts = Partial<Record<(typeof ERP_LOCAL_ONLY_TRACE_KEYS)[number], unknown>>;

/** 방금 저장한 내용(next)에, 서버만 고치는 기록을 앞선 화면 사본(prev)에서 옮겨 담는다. next 를 바로 고친다. */
export function erpCarryLocalOnlyKeys(next: LocalOnlyParts | null | undefined, prev: LocalOnlyParts | null | undefined): void {
    if (!next || typeof next !== 'object' || !prev || typeof prev !== 'object') return;
    ERP_LOCAL_ONLY_TRACE_KEYS.forEach(function (key) {
        if (prev[key] == null || Object.prototype.hasOwnProperty.call(next, key)) return;
        next[key] = prev[key];
    });
}

/** 주문서를 저장한다. 저장하는 사이 또 부르면 새로 보내지 않고 먼저 보낸 저장의 결과를 준다. 단추에 바로 걸 수 있게 누름 이벤트도 받는다. */
export async function erpSaveStructured(given: SaveOptions | Event = {}): Promise<SaveResult> {
    let opts: SaveOptions = {};
    if (given && 'preventDefault' in given) {
        given.preventDefault();
        given.stopPropagation();
    } else {
        opts = given;
    }
    if (!ERP_ORDER_ENABLED) return { success: false, message: 'ERP Order 비활성' };
    if (_erpSaveStructuredInFlight) {
        erpSetStatus('저장 중...');
        return _erpSaveStructuredInFlight;
    }

    erpSetStatus('저장 중...');
    erpSetSaveButtonBusy(true);
    _erpSaveStructuredInFlight = erpSaveStructuredOnce(opts);
    try {
        return await _erpSaveStructuredInFlight;
    } finally {
        _erpSaveStructuredInFlight = null;
        erpSetSaveButtonBusy(false);
    }
}

let _erpSaveStructuredInFlight: Promise<SaveResult> | null = null;

function erpSetSaveButtonBusy(isBusy: boolean): void {
    const btn = document.querySelector<HTMLButtonElement>('#erp-save-btn');
    if (!btn) return;

    if (isBusy) {
        if (!btn.dataset.erpOriginalHtml) {
            btn.dataset.erpOriginalHtml = btn.innerHTML;
        }
        btn.disabled = true;
        btn.setAttribute('aria-busy', 'true');
        btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1" role="status" aria-hidden="true"></span>저장 중...';
        return;
    }

    btn.disabled = false;
    btn.removeAttribute('aria-busy');
    if (btn.dataset.erpOriginalHtml) {
        btn.innerHTML = btn.dataset.erpOriginalHtml;
        delete btn.dataset.erpOriginalHtml;
    }
}

export function erpFocusWithoutScroll(el: HTMLElement | null | undefined): void {
    if (!el) return;
    try {
        el.focus({ preventScroll: true });
    } catch (e) {
        el.focus();
    }
}

export function erpAppendFocusOrderParam(targetUrl: string, orderId: number): string {
    // 저장하고 목록으로 돌아가면 방금 저장한 줄이 보이게 한다. 이 값이 없으면 목록이 맨 위로 올라가 버린다.
    if (!orderId || orderId <= 0) return targetUrl;
    try {
        const u = new URL(targetUrl, window.location.origin);
        if (u.origin !== window.location.origin) return targetUrl;
        // 이 값을 읽는 화면은 주문 · 실측 대시보드뿐이다.
        if (u.pathname !== '/erp/dashboard' && u.pathname !== '/erp/measurement') return targetUrl;
        u.searchParams.set('focus_order', String(orderId));
        return u.pathname + u.search + u.hash;
    } catch (e) {
        return targetUrl;
    }
}

/** 새 주문 화면(`/add`) 주소인가. 휴대폰에서는 이 주소가 단계별 입력 화면이다. */
export function erpIsNewOrderWizardUrl(url: string): boolean {
    try {
        return new URL(url, window.location.origin).pathname === '/add';
    } catch (e) {
        return false;
    }
}

/** 대시보드 나눠 보기의 옆 칸(?pane=1)에 열린 주문 화면인가. */
function erpInDashboardPane(): boolean {
    return document.body.classList.contains('foms-edit-pane');
}

/** 저장한 뒤 다른 화면으로 간다. 옆 칸에서 저장했으면 칸이 아니라 바깥 창을 옮긴다. */
export function erpLeaveTo(url: string): void {
    (erpInDashboardPane() ? window.parent : window).location.href = url;
}

/** 저장하고 갈 곳이 바로 앞 화면인가. 그러면 새로 열지 않고 뒤로 간다. */
function erpCameFrom(target: URL): boolean {
    try {
        const ref = new URL(document.referrer);
        return (
            ref.origin === window.location.origin &&
            target.origin === window.location.origin &&
            ref.pathname === target.pathname &&
            ref.search === target.search &&
            ref.hash === target.hash &&
            target.pathname !== window.location.pathname &&
            !erpInDashboardPane() &&
            window.history.length > 1
        );
    } catch (e) {
        // 앞 화면의 주소가 없거나 읽을 수 없으면 새로 연다.
        return false;
    }
}

export function erpNavigateAfterStructuredSave(targetUrl: string): void {
    if (!targetUrl) {
        erpLeaveTo('/erp/dashboard');
        return;
    }

    let target;
    try {
        target = new URL(targetUrl, window.location.origin);
    } catch (e) {
        erpLeaveTo(targetUrl);
        return;
    }

    if (!erpCameFrom(target)) {
        erpLeaveTo(target.href);
        return;
    }
    try {
        sessionStorage.setItem('foms:reload-order-list-after-erp-save', target.href);
    } catch (e) {
        // 브라우저가 저장소를 막아도 뒤로는 간다. 목록만 새로 읽지 않는다.
    }
    window.history.back();
}
