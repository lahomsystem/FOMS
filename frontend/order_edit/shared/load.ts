/** 서버에서 주문 값을 받아 온다. */
import { erpMaybeOpenAsReintakeFromUrl } from './as-receive';
import { erpApplyAttachmentPermissionsFromBootstrap } from './attachment-rights';
import { erpLoadAttachments } from './attachments';
import { erpFillOrderForm } from './fill';
import { erpRenderItemAttachmentPanels } from './item-attachments';
import { erpBindAutosizeTextareas } from './item-rows';
import { _erpLoadDeferredSurfaceDecorations } from './mount';
import { erpSetStatus } from './notice';
import { ERP_ORDER_ENABLED, ORDER_ID } from './order-id';
import { _erpNormalizePaymentData, _erpUpdatePaymentConfirmUI } from './payment-marks';

export function _erpConsumeBootstrap() {
    // 서버 렌더 시점 주입된 인라인 JSON 부트스트랩을 1회만 소비한다.
    // (동일 페이로드를 반복 적용하지 않도록 파싱 후 즉시 엘리먼트 제거)
    if (typeof document === 'undefined') return null;
    const el = document.getElementById('erp-order-bootstrap');
    if (!el) return null;
    try {
        const text = el.textContent || '';
        el.parentNode && el.parentNode.removeChild(el);
        if (!text.trim()) return null;
        const payload = JSON.parse(text);
        if (!payload || payload.success === false) return null;
        return payload;
    } catch (_e) {
        try { el.parentNode && el.parentNode.removeChild(el); } catch (_e2) { }
        return null;
    }
}

export async function erpLoadStructured(bootstrapData, options) {
    if (!ERP_ORDER_ENABLED) return;
    if (!ORDER_ID) return;
    const opts = options && typeof options === 'object' ? options : {};
    const deferAttachments = opts.deferAttachments === true;

    // 주문이 변경될 때 파일 input 초기화 (이전 주문의 파일이 남아있지 않도록)
    const fileInput = document.getElementById('erp-attachments-input');
    if (fileInput) {
        fileInput.value = '';
    }

    window.__erpStructuredLoadSucceeded = false;
    let data = bootstrapData || null;
    if (!data) {
        erpSetStatus('불러오는 중...');
        const res = await fetch(`/api/orders/${ORDER_ID}/structured`);
        data = await res.json();
    }
    if (!data || !data.success) {
        erpSetStatus((data && data.message) || '불러오기 실패', true);
        return;
    }

    // DATA-01 낙관 잠금 토큰. 저장·단계 override 가 If-Match 로 되돌려 보내는 SSOT
    // (erp-stage-override.js 와 공유). 숫자가 아니면 null — 구버전 서버(필드 없음)에서는
    // If-Match 를 생략해 기존 동작을 유지한다(graceful degradation).
    window.__erpLastMutationVersion =
        typeof data.mutation_version === 'number' ? data.mutation_version : null;

    erpApplyAttachmentPermissionsFromBootstrap(data);

    const sd = data.structured_data || {};
    erpFillOrderForm(data);
    // 단계 강제 변경 가드의 base = **서버에 저장된** 단계. 아래 발주사/실측일 동기화가
    // select 를 미리 앞당겨 놓아도 override 요청은 저장값 기준으로 나가야 한다.
    if (window.FOMS_STAGE_OVERRIDE &&
            typeof window.FOMS_STAGE_OVERRIDE.noteServerStage === 'function') {
        window.FOMS_STAGE_OVERRIDE.noteServerStage(sd?.workflow?.stage || '');
    }
    // 지방주문 AS 재상차 모달 prefill용 flat 컬럼값 보관(structured_data에 없어 GET 응답에서 전달).
    window.__erpShippingScheduledDate = data.shipping_scheduled_date || '';
    // AS 건(cycle) 투영 — 재접수 모달의 모드·제목·지난 건 요약 정본(서버 as_cycle_view SSOT).
    // structured_data 가 아니라 payload 루트라 여기서 따로 보관한다. 부트스트랩과
    // GET /structured 가 같은 shape 라 첫 페인트와 새로고침 후 모달이 갈리지 않는다.
    window.__erpAsCycle = (data.as_cycle && typeof data.as_cycle === 'object') ? data.as_cycle : null;

    erpSetStatus('불러오기 완료');
    const paymentData = _erpNormalizePaymentData(sd);
    sd.payment = paymentData;
    window.__erpLastStructuredData = sd;
    window.__erpStructuredLoadSucceeded = true;
    // 구조화 데이터가 도착했다는 신호. 이 데이터만 읽고 그리는 화면 조각(알림톡 발송 흔적
    // 칩 등)이 로드 순서에 상관없이 다시 그릴 수 있게 한다.
    document.dispatchEvent(new CustomEvent('foms:erp-structured-loaded'));
    _erpUpdatePaymentConfirmUI('deposit', paymentData);
    _erpUpdatePaymentConfirmUI('balance', paymentData);

    // 첨부는 편집 본문(first paint)과 별개의 부가 패널이다.
    // 초기 active ERP 탭에서는 구조화 필드만 먼저 채운 뒤 surface를 공개하고,
    // 첨부는 후속 비동기로 붙여 흰 화면 체류 시간을 줄인다.
    if (!deferAttachments && typeof erpLoadAttachments === 'function') {
        await erpLoadAttachments();
    }
    if (typeof erpRenderItemAttachmentPanels === 'function') {
        erpRenderItemAttachmentPanels();
    }
    erpBindAutosizeTextareas(document.getElementById('erp-order') || document);
    // as_cycle 이 채워진 뒤라야 재접수 모달이 옳은 모드로 열린다 — 로드 끝에서 1회 소비.
    erpMaybeOpenAsReintakeFromUrl();
}

/**
 * AS 를 접수한 뒤, 고치던 것이 없는 화면을 서버의 최신 내용으로 바꾼다. 화면 내용을 다시 저장하면 그사이 다른 직원이
 * 고친 것이 옛 내용으로 되돌아간다. 못 읽어도 접수는 끝난 일이라 화면을 그대로 둔다.
 */
export async function erpShowLatestAfterAsRegister(orderId) {
    const autosave = window.fomsErpAutosave;
    try {
        const res = await fetch(`/api/orders/${orderId}/structured`);
        const latest = await res.json();
        if (!latest.success || autosave.hasUnsavedEdits()) return; // 읽는 사이 쓰기 시작한 글을 덮지 않는다
        await erpLoadStructured(latest, { deferAttachments: true });
        autosave.recaptureBaseline(); // 사진 목록을 기다리는 동안 쓴 글은 고친 것이라, 기다리기 전에 잡는다
        if (typeof window.erpInvalidateEstimateCache === 'function') window.erpInvalidateEstimateCache();
        _erpLoadDeferredSurfaceDecorations();
    } catch (e) {
        console.error(e);
    }
}
