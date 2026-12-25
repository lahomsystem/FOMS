/** 서버에서 주문 값을 받아 온다. */
import { ask } from '../../shell/hub';
import { erpMaybeOpenAsReintakeFromUrl } from './as-receive';
import { erpApplyAttachmentPermissionsFromBootstrap } from './attachment-rights';
import { erpLoadAttachments } from './attachments';
import { erpFillOrderForm, type OrderFormData } from './fill';
import { erpRenderItemAttachmentPanels } from './item-attachments';
import { erpBindAutosizeTextareas } from './item-rows';
import { erpLoadDeferredSurfaceDecorations } from './mount';
import { erpSetStatus } from './notice';
import { ERP_ORDER_ENABLED, ORDER_ID } from './order-id';
import { erpNormalizePaymentData, erpUpdatePaymentConfirmUI } from './payment-marks';
import type { FlagValue, OrderDocument } from './types';

/** 주문 한 건을 달라고 했을 때의 답. 화면 틀에 미리 적어 두는 값도 모양이 같다. */
export interface OrderAnswer extends OrderFormData {
    success?: boolean;
    message?: string | null;
    mutation_version?: number | null;
    /** AS 접수 건. 다시 접수하는 창이 제목과 지난 접수를 여기서 읽는다. */
    as_cycle?: object | null;
    attachment_permissions?: {
        current_user_id?: number | string | null;
        is_admin?: FlagValue;
        is_order_manager?: FlagValue;
    } | null;
}

/** 주문을 받아 올 때 window 에 적어 두는 값. 옛 스크립트도 읽는다. */
export type LoadedPage = Window & {
    __erpStructuredLoadSucceeded?: boolean;
    __erpShippingScheduledDate?: string;
    __erpAsCycle?: object | null;
};

/** 화면 틀에 적혀 온 주문을 읽고 지운다. 같은 값을 두 번 채우지 않게 한 번만 읽는다. */
export function erpConsumeBootstrap(): OrderAnswer | null {
    const el = document.getElementById('erp-order-bootstrap');
    if (!el) return null;
    const text = el.textContent || '';
    el.remove();
    try {
        const payload: OrderAnswer | null = JSON.parse(text);
        return payload && payload.success !== false ? payload : null;
    } catch (_e) {
        // 비었거나 깨져 있으면 서버에 다시 묻게 한다.
        return null;
    }
}

/** 받은 주문을 화면 사본으로 적어 두고, 받았다고 알린다. */
function erpRememberLoaded(data: OrderAnswer, sd: OrderDocument): void {
    // 단계 바꾸기는 서버에 저장된 단계에서 출발한다. 발주사 · 실측일에 맞춰 화면의 단계가 먼저 바뀌어 있을 수 있다.
    ask<{ noteServerStage?: (stage: string) => void }>('FOMS_STAGE_OVERRIDE')?.noteServerStage?.(sd.workflow?.stage || '');
    // 지방주문 AS 의 다시 싣기 창이 쓸 상차일과 AS 접수 건은 주문 문서 밖에 있어 따로 적어 둔다.
    (window as LoadedPage).__erpShippingScheduledDate = data.shipping_scheduled_date || ''; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    (window as LoadedPage).__erpAsCycle = data.as_cycle && typeof data.as_cycle === 'object' ? data.as_cycle : null; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽는다

    erpSetStatus('불러오기 완료');
    const paymentData = erpNormalizePaymentData(sd);
    sd.payment = paymentData;
    window.__erpLastStructuredData = sd; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    (window as LoadedPage).__erpStructuredLoadSucceeded = true; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    // 이 값만 읽고 그리는 곳(알림톡을 보냈는지 보여 주는 표시 따위)이 어느 쪽이 먼저 실리든 다시 그리게 한다.
    document.dispatchEvent(new CustomEvent('foms:erp-structured-loaded'));
    erpUpdatePaymentConfirmUI('deposit', paymentData);
    erpUpdatePaymentConfirmUI('balance', paymentData);
}

/** 주문을 받아 화면을 채운다. 받아 둔 값이 있으면 서버에 묻지 않는다. `deferAttachments` 를 켜면 사진 목록은 기다리지 않는다. */
export async function erpLoadStructured(received?: OrderAnswer | null, options?: { deferAttachments?: boolean }): Promise<void> {
    if (!ERP_ORDER_ENABLED) return;
    if (!ORDER_ID) return;

    // 앞 주문에서 고른 파일이 남지 않게 한다.
    const fileInput = document.querySelector<HTMLInputElement>('#erp-attachments-input');
    if (fileInput) fileInput.value = '';

    (window as LoadedPage).__erpStructuredLoadSucceeded = false; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    let data = received || null;
    if (!data) {
        erpSetStatus('불러오는 중...');
        const res = await fetch(`/api/orders/${ORDER_ID}/structured`);
        data = await res.json();
    }
    if (!data || !data.success) {
        erpSetStatus((data && data.message) || '불러오기 실패', true);
        return;
    }

    // 저장하거나 단계를 바꿀 때 이 번호를 함께 보내야 서버가 그사이 다른 사람이 고쳤는지 안다. 숫자가 아니면 보내지 않는다.
    window.__erpLastMutationVersion = typeof data.mutation_version === 'number' ? data.mutation_version : null; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다

    erpApplyAttachmentPermissionsFromBootstrap(data);
    const sd = data.structured_data || {};
    erpFillOrderForm(data);
    erpRememberLoaded(data, sd);

    if (options?.deferAttachments !== true) await erpLoadAttachments();
    erpRenderItemAttachmentPanels();
    erpBindAutosizeTextareas(document.getElementById('erp-order') || document);
    // AS 접수 건을 적어 둔 뒤에 불러야 다시 접수하는 창이 맞는 모양으로 열린다.
    erpMaybeOpenAsReintakeFromUrl();
}

/**
 * AS 를 접수한 뒤, 고치던 것이 없는 화면을 서버의 최신 내용으로 바꾼다. 화면 내용을 다시 저장하면 그사이 다른 직원이
 * 고친 것이 옛 내용으로 되돌아간다. 못 읽어도 접수는 끝난 일이라 화면을 그대로 둔다.
 */
export async function erpShowLatestAfterAsRegister(orderId: number): Promise<void> {
    // 자동 저장은 주문서와 늘 함께 실린다. 없으면 아래에서 멈추고 화면을 그대로 둔다.
    const autosave = ask<{ hasUnsavedEdits(): boolean; recaptureBaseline(): void }>('fomsErpAutosave')!;
    try {
        const res = await fetch(`/api/orders/${orderId}/structured`);
        const latest: OrderAnswer = await res.json();
        if (!latest.success || autosave.hasUnsavedEdits()) return; // 읽는 사이 쓰기 시작한 글을 덮지 않는다
        await erpLoadStructured(latest, { deferAttachments: true });
        autosave.recaptureBaseline(); // 사진 목록을 기다리는 동안 쓴 글은 고친 것이라, 기다리기 전에 잡는다
        ask<() => void>('erpInvalidateEstimateCache')?.();
        erpLoadDeferredSurfaceDecorations();
    } catch (e) {
        console.error(e);
    }
}
