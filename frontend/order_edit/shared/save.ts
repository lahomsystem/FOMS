/** 주문서를 저장하고 알맞은 화면으로 옮긴다. */
import { erpSetStatus } from './notice';
import { ERP_ORDER_ENABLED } from './order-id';
import { erpSaveStructuredOnce } from './save-once';

/**
 * 서버만 쓰는 알림톡 발송 이력 키 — 화면 사본에는 남기되 저장 PUT 에는 싣지 않는다.
 *
 * 2026-09-23 사용자 제보: 저장(자동 저장 포함) 직후 화면 사본을 폼 수집본으로 갈아끼우면서
 * 이 두 키가 빠져, 발송 흔적 칩이 새로고침 전까지 '아직 안 보냄'으로 되돌아갔다.
 * ERP_PRESERVED_TOP_LEVEL_KEYS(PUT 에 되실어 보내는 목록)에 넣지 **않는** 이유: 서버는 폼이 보낸
 * 값을 그대로 받으므로, 저장 왕복 사이에 서버가 새로 쓴 이력(자동 발송 등)을 화면의 낡은
 * 사본이 덮는다. alimtalk_measurement 는 중복 발송 멱등 판정(dedupe_key)이 서 있는 자리라
 * 덮이면 같은 예약 안내가 한 번 더 나간다. 서버 쪽 보존은 _OPERATIONAL_TOP_LEVEL_KEYS 와
 * structured_form_projection.preserve_non_form_keys 가 한다(키가 빠져 오면 옛 값을 되살림).
 */
// channeltalk_push*: PUSH 기록은 보낼 때 서버가 적고 폼 저장에서는 잠근다. 화면은 '보냈다'만 알고 어느 글로 나갔는지는
// 모르므로 PUT 에 싣지 않고, 화면 사본에만 남겨 PUSH 흔적 칩이 저장 뒤에도 사라지지 않게 한다.
// 도면 축·퀘스트·고객확인(2026-09-29 도면 결함 2차 M1): 서버가 폼 저장에서 잠그는 키라 PUT 에 싣지
// 않는다(실으면 폼을 연 뒤 도면팀이 바꾼 상태를 낡은 사본으로 되돌리려 한다). 화면 사본에서만 유지한다.
const ERP_LOCAL_ONLY_TRACE_KEYS = ['alimtalk_measurement', 'alimtalk_share',
    'channeltalk_push', 'channeltalk_push_drawing', 'channeltalk_push_estimate', 'channeltalk_push_as',
    'channeltalk_push_measure_room', 'channeltalk_push_drawing_room',
    'quests', 'drawing', 'blueprint', 'drawing_status', 'drawing_transferred', 'drawing_confirmed_at',
    'drawing_confirmed_by', 'drawing_current_files', 'drawing_transfer_history', 'last_drawing_transfer',
    'drawing_assignees'];

/**
 * 저장 직후 새 화면 사본(next)에 직전 사본(prev)의 서버 소유 발송 이력을 옮겨 담는다.
 *
 * @param {Object} next 저장에 쓴 폼 수집본(새 화면 사본이 된다, in-place).
 * @param {Object|null} prev 저장 완료 시점의 화면 사본(그 사이 발송 응답이 갱신했을 수 있다).
 */
export function erpCarryLocalOnlyKeys(next, prev) {
    if (!next || typeof next !== 'object' || !prev || typeof prev !== 'object') return;
    ERP_LOCAL_ONLY_TRACE_KEYS.forEach(function (key) {
        if (prev[key] == null || Object.prototype.hasOwnProperty.call(next, key)) return;
        next[key] = prev[key];
    });
}

/**
 * ERP Order 구조화 데이터 저장.
 * @param {Object} opts - 옵션
 * @param {boolean} [opts.redirect=true] - 저장 성공 후 리다이렉트 여부
 * @returns {Promise<{success: boolean, message?: string}>}
 */
export async function erpSaveStructured(opts = {}) {
    if (opts && typeof opts.preventDefault === 'function') {
        opts.preventDefault();
        if (typeof opts.stopPropagation === 'function') opts.stopPropagation();
        opts = {};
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

let _erpSaveStructuredInFlight = null;

function erpSetSaveButtonBusy(isBusy) {
    const btn = document.getElementById('erp-save-btn');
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

export function erpFocusWithoutScroll(el) {
    if (!el || typeof el.focus !== 'function') return;
    try {
        el.focus({ preventScroll: true });
    } catch (e) {
        el.focus();
    }
}

export function erpAppendFocusOrderParam(targetUrl, orderId) {
    // 저장 복귀를 방금 저장한 행으로 정렬(focus_order 딥링크 재사용: 스크롤+하이라이트).
    // 대시보드 복귀가 그리드(erp-grid-scroll-wrap) 스크롤을 0으로 되돌려
    // "저장 누르면 스크롤 업" 으로 보이던 문제의 근본 수정 — px 위치 복원 대신
    // 행 기준 복귀라 저장 후 재정렬·필터 상태에도 안전하다.
    if (!orderId || orderId <= 0) return targetUrl;
    try {
        const u = new URL(targetUrl, window.location.origin);
        if (u.origin !== window.location.origin) return targetUrl;
        // focus_order 소비자가 배선된 복귀처만 부여(주문·실측 대시보드).
        if (u.pathname !== '/erp/dashboard' && u.pathname !== '/erp/measurement') return targetUrl;
        u.searchParams.set('focus_order', String(orderId));
        return u.pathname + u.search + u.hash;
    } catch (e) {
        return targetUrl;
    }
}

/**
 * 새 주문 화면(`/add`, 모바일에선 마법사) 주소인가.
 * @param {string} url 비교할 주소(절대·상대).
 * @returns {boolean} 경로가 정확히 `/add` 면 true.
 */
export function erpIsNewOrderWizardUrl(url) {
    try {
        return new URL(url, window.location.origin).pathname === '/add';
    } catch (e) {
        return false;
    }
}

/** 대시보드 나눠 보기의 옆 칸(?pane=1)에 열린 주문 화면인가. */
function erpInDashboardPane() {
    return document.body.classList.contains('foms-edit-pane');
}

/** 저장한 뒤 다른 화면으로 간다. 옆 칸에서 저장했으면 칸이 아니라 바깥 창을 옮긴다. */
export function erpLeaveTo(url) {
    (erpInDashboardPane() ? window.parent : window).location.href = url;
}

export function erpNavigateAfterStructuredSave(targetUrl) {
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

    try {
        const ref = document.referrer ? new URL(document.referrer) : null;
        if (
            ref &&
            ref.origin === window.location.origin &&
            target.origin === window.location.origin &&
            ref.pathname === target.pathname &&
            ref.search === target.search &&
            ref.hash === target.hash &&
            target.pathname !== window.location.pathname &&
            !erpInDashboardPane() &&
            window.history &&
            window.history.length > 1
        ) {
            try {
                sessionStorage.setItem('foms:reload-order-list-after-erp-save', target.href);
            } catch (e) {
                // sessionStorage may be unavailable in hardened browser modes.
            }
            window.history.back();
            return;
        }
    } catch (e) {
        // Fall through to normal navigation when referrer parsing is unavailable.
    }

    erpLeaveTo(target.href);
}
