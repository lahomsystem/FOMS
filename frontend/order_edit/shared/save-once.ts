/** 주문서를 서버에 한 번 저장한다. */
import { ask } from '../../shell/hub';
import { erpOpenAsReceiveModal } from './as-receive';
import { erpCollectStructured } from './collect';
import type { LoadedPage, OrderAnswer } from './load';
import { erpSetStatus } from './notice';
import {
  erpRequireOrderIdOrWarn,
  erpResolveCurrentOrderId,
  isErpOrderDraftMode,
  setErpOrderDraftMode,
} from './order-id';
import { erpGetPartnerLoadDate, erpGetRegionalConstructionType } from './orderer';
import { paymentTogglePending } from './payment-toggle';
import {
  erpAppendFocusOrderParam,
  erpCarryLocalOnlyKeys,
  erpFocusWithoutScroll,
  erpIsNewOrderWizardUrl,
  erpLeaveTo,
  erpNavigateAfterStructuredSave,
} from './save';
import type { OrderDocument } from './types';
import { erpConfirmConstructionWorkerOverwrite } from './workers';

export interface SaveOptions {
    /** 끄면 저장한 뒤 화면을 옮기지 않는다. */
    redirect?: boolean;
    redirectUrl?: string;
    /** 자동 저장처럼 사람이 누르지 않은 저장은 빈 칸을 묻지 않는다. */
    _skipValidation?: boolean;
    /** 다른 사람이 먼저 고친 주문을 덮어쓰기로 했을 때, 서버의 지금 번호. */
    overwriteVersion?: number;
}

export interface SaveResult {
    success: boolean;
    message?: string;
    /** 다른 사람이 먼저 고친 것을 보고 저장하지 않기로 했다. */
    declined?: boolean;
}

interface SaveAnswer {
    success?: boolean;
    message?: string | null;
    mutation_version?: number | null;
    /** 다른 사람이 먼저 고쳤을 때, 서버의 지금 상태. */
    current?: { mutation_version?: number | null } | null;
    change_reason_required?: boolean;
    change_set?: object | null;
    draft_cleared?: boolean;
}

interface ReasonRequest {
    orderId: number;
    changeSet: object;
    mode: 'full';
}

type FormCell = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;

const cell = <T extends HTMLElement = FormCell>(id: string): T | null => document.querySelector<T>(`#${id}`);
const textOf = (id: string): string => (cell(id)?.value || '').trim();
const isChecked = (id: string): boolean => cell<HTMLInputElement>(id)?.checked === true;
const fail = (message: string): SaveResult => ({ success: false, message });

/** 비어 있는 필수 칸을 화면 차례대로 찾는다. */
function erpFindMissing(): { label: string; el: HTMLElement | null }[] {
    const missing: { label: string; el: HTMLElement | null }[] = [];
    // 지방주문의 구분은 서버도 꼭 받는다. 여기서 알리지 않으면 까닭 없이 저장만 안 된다.
    if (isChecked('erp-regional-order') && !erpGetRegionalConstructionType()) {
        missing.push({ label: '지방주문 구분 (하우드/협력사)', el: cell('erp-regional-construction-type') });
    }
    if (!textOf('erp-customer-name')) missing.push({ label: '고객명', el: cell('erp-customer-name') });
    if (!textOf('erp-customer-phone')) missing.push({ label: '전화번호', el: cell('erp-customer-phone') });
    if (!textOf('erp-address')) missing.push({ label: '주소', el: cell('erp-address') });
    const hasProductName = Array.from(document.querySelectorAll('#erp-items .erp-item-row'))
        .some(row => !!row.querySelector<HTMLInputElement>('[data-erp="product_name"]')?.value.trim());
    if (!hasProductName) {
        missing.push({
            label: '제품명 (최소 1개)',
            el: document.querySelector<HTMLElement>('#erp-items .erp-item-row [data-erp="product_name"]'),
        });
    }
    return missing;
}

/** 필수 칸이 비었으면 알리고 그 칸으로 보낸다. 다 찼으면 null 이다. */
function erpStopOnMissing(): SaveResult | null {
    const missing = erpFindMissing();
    const first = missing[0];
    if (!first) return null;
    const labels = missing.map(m => m.label);
    // 먼저 띄운 '저장 중...'이 남지 않게 바꾼다.
    erpSetStatus(`필수 항목 미입력: ${labels.join(', ')}`, true);
    alert(`다음 필수 항목을 입력해주세요:\n\n• ${labels.join('\n• ')}`);
    erpFocusWithoutScroll(first.el);
    return fail('필수 항목 미입력');
}

/** 입금 확인을 저장하는 중이면 끝날 때까지 기다린다. 3초가 지나면 그냥 간다. */
async function erpWaitPaymentToggle(): Promise<void> {
    if (!paymentTogglePending) return;
    await new Promise<void>(resolve => {
        const deadline = Date.now() + 3000;
        const iv = setInterval(() => {
            if (paymentTogglePending && Date.now() < deadline) return;
            clearInterval(iv);
            resolve();
        }, 50);
    });
}

/** 저장할 주문의 번호. 새 주문이면 번호부터 받는다. 번호가 없으면 저장하지 않는 까닭을 준다. */
async function erpTargetOrderId(): Promise<number | SaveResult> {
    let targetId = erpResolveCurrentOrderId();
    if (isErpOrderDraftMode() && targetId <= 0) {
        targetId = await erpRequireOrderIdOrWarn('저장:');
        if (!targetId) return fail('주문번호 생성 실패');
    }
    if (targetId > 0) return targetId;
    erpSetStatus('주문 ID를 찾을 수 없습니다.', true);
    return fail('주문 ID를 찾을 수 없습니다.');
}

/** AS 접수로 막 바꾼 주문이면 저장하지 않고 접수 창을 연다. 이미 AS 접수인 주문은 그대로 저장한다. */
function erpStopForAsReceive(targetId: number, structured: OrderDocument): SaveResult | null {
    const nextStage = (structured.workflow?.stage || '').trim();
    const prevStage = (window.__erpLastStructuredData?.workflow?.stage || '').trim();
    if (nextStage !== 'AS_RECEIVED' || prevStage === 'AS_RECEIVED') return null;
    if (!isErpOrderDraftMode() && !(window as LoadedPage).__erpStructuredLoadSucceeded) {
        erpSetStatus('먼저 주문 정보를 불러온 뒤 저장해주세요.', true);
        return fail('주문 정보를 불러온 뒤 다시 시도해주세요.');
    }
    // 저절로 하는 저장에서도 창을 띄운다. 안 띄우면 까닭 없이 저장에 실패했다는 글만 나온다.
    erpOpenAsReceiveModal(targetId, prevStage);
    erpSetStatus('AS 접수 내용을 입력해주세요.');
    return fail('AS 접수 단계로 변경 시 내용 입력 후 접수를 완료해주세요.');
}

function erpPutOrder(targetId: number, structured: OrderDocument, partnerLoadDate: string | null, opts: SaveOptions): Promise<Response> {
    const isRegional = isChecked('erp-regional-order');
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    // 받아 둔 번호를 함께 보내야 그사이 다른 사람이 고친 것을 서버가 알아채고 막는다.
    const version = typeof opts.overwriteVersion === 'number' ? opts.overwriteVersion : window.__erpLastMutationVersion;
    if (typeof version === 'number') headers['If-Match'] = String(version);
    return fetch(`/api/orders/${targetId}/structured`, {
        method: 'PUT',
        headers,
        body: JSON.stringify({
            structured_data: structured,
            received_date: textOf('erp-received-date') || undefined,
            received_time: textOf('erp-received-time') || undefined,
            // 비고는 비었어도 보낸다. 빼고 보내면 서버가 옛 비고를 그대로 두어 지워지지 않는다.
            notes: textOf('erp-notes'),
            is_self_measurement: isChecked('erp-self-measurement'),
            is_regional: isRegional,
            construction_type: isRegional ? erpGetRegionalConstructionType() : '',
            // 협력사 지방주문만 보낸다. 안 보내면 서버 값이 그대로 남는다.
            shipping_scheduled_date: partnerLoadDate ?? undefined,
        }),
    });
}

async function erpLatestVersion(targetId: number, data: SaveAnswer | null): Promise<number | null> {
    const told = data?.current?.mutation_version;
    if (typeof told === 'number') return told;
    try {
        const res = await fetch(`/api/orders/${targetId}/structured`);
        const latest: OrderAnswer | null = await res.json();
        const version = latest?.success ? latest.mutation_version : null;
        return typeof version === 'number' ? version : null;
    } catch (_e) {
        // 못 읽으면 덮어쓸지 묻지 않고, 저장하지 않았다고 알린다.
        return null;
    }
}

/** 다른 사람이 먼저 고친 주문이다. 덮어쓸지 묻고, 적던 글은 어느 쪽이든 건드리지 않는다. */
async function erpAskOverwrite(targetId: number, status: number, data: SaveAnswer | null, opts: SaveOptions): Promise<SaveResult> {
    const latestVersion = await erpLatestVersion(targetId, data);
    if (latestVersion === null) {
        erpSetStatus('최신 주문 상태를 확인하지 못해 저장하지 않았습니다. 입력한 내용은 그대로 남아 있습니다.', true);
        return fail('최신 주문 상태를 확인하지 못했습니다.');
    }
    const wantsOverwrite = confirm(
        (status === 428
            ? '다른 사용자가 이 주문을 먼저 수정했을 수 있습니다.\n'
            : '다른 사용자가 이 주문을 먼저 수정했습니다.\n') +
        '내 입력으로 덮어쓸까요?\n\n' +
        '(취소하면 저장하지 않고 입력한 내용을 그대로 둡니다)\n' +
        '(도면·퀘스트·고객확인 정보는 서버가 지키므로 덮어써도 바뀌지 않습니다)'
    );
    if (!wantsOverwrite) {
        erpSetStatus('저장하지 않았습니다. 입력한 내용은 그대로 남아 있습니다.', true);
        return { success: false, declined: true, message: '다른 사용자의 수정과 충돌해 저장하지 않았습니다.' };
    }
    // 그사이 또 누가 고쳤으면 같은 물음이 한 번 더 뜬다.
    return await erpSaveStructuredOnce({ ...opts, overwriteVersion: latestVersion });
}

/** 저장된 번호와 단계를 적어 둔다. 다음 저장과 단계 바꾸기가 여기서 출발한다. */
function erpRememberServerState(data: SaveAnswer, partnerLoadDate: string | null): void {
    if (partnerLoadDate !== null) (window as LoadedPage).__erpShippingScheduledDate = partnerLoadDate; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    window.__erpLastMutationVersion = typeof data.mutation_version === 'number' ? data.mutation_version : null; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    const stageEl = cell('erp-workflow-stage');
    if (stageEl) ask<{ noteServerStage?: (stage: string) => void }>('FOMS_STAGE_OVERRIDE')?.noteServerStage?.(stageEl.value);
}

/** 금액 · 일정 · 단계가 바뀌었다고 서버가 알리면 까닭을 묻는다. 화면을 옮기면 창이 사라지므로 답할 때까지 기다린다. */
async function erpAskChangeReason(targetId: number, data: SaveAnswer): Promise<void> {
    if (data.change_reason_required !== true || !data.change_set) return;
    const detail: ReasonRequest = { orderId: targetId, changeSet: data.change_set, mode: 'full' };
    const reason = ask<{ prompt?: (request: ReasonRequest) => unknown }>('FomsChangeReason');
    try {
        if (reason?.prompt) await reason.prompt(detail);
        else document.dispatchEvent(new CustomEvent('foms:change-reason-required', { detail }));
    } catch (_e) {
        // 저장은 이미 끝났다. 까닭을 못 물어도 저장이 안 된 것처럼 보이지 않게 넘어간다.
    }
}

/** 방금 저장한 내용을 화면 사본으로 삼는다. */
function erpKeepSavedCopy(structured: OrderDocument, data: SaveAnswer): void {
    const wasDraftMode = isErpOrderDraftMode();
    if (wasDraftMode) setErpOrderDraftMode(false); // 떠날 때 저장 안 했다고 묻지 않게 한다
    if (!structured.meta || typeof structured.meta !== 'object') structured.meta = {};
    if (wasDraftMode || data.draft_cleared) structured.meta.draft = false;
    erpCarryLocalOnlyKeys(structured, window.__erpLastStructuredData);
    window.__erpLastStructuredData = structured; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    ask<() => void>('erpInvalidateEstimateCache')?.();
}

function erpLeaveAfterSave(targetId: number, redirectUrl: string): void {
    if (redirectUrl) {
        erpLeaveTo(redirectUrl);
        return;
    }
    const referrerInput = document.querySelector<HTMLInputElement>('input[name="referrer"]');
    let targetUrl = referrerInput ? referrerInput.value : document.referrer;
    // 새 주문 화면으로 되돌아가면 빈 주문이 또 생긴다.
    if (!targetUrl || targetUrl.includes(window.location.pathname) || erpIsNewOrderWizardUrl(targetUrl)) targetUrl = '/erp/dashboard';
    erpNavigateAfterStructuredSave(erpAppendFocusOrderParam(targetUrl, targetId));
}

async function erpCollectAndSend(targetId: number, opts: SaveOptions): Promise<SaveResult> {
    const structured = erpCollectStructured();
    const partnerLoadDate = erpGetPartnerLoadDate();
    // 사람이 누른 저장은 앞에서 걸렀고, 여기서는 저절로 하는 저장을 막는다.
    if (isChecked('erp-regional-order') && !erpGetRegionalConstructionType()) {
        erpSetStatus('지방주문 구분(하우드/협력사)을 선택해주세요.', true);
        erpFocusWithoutScroll(cell('erp-regional-construction-type'));
        return fail('지방주문 구분을 선택해주세요.');
    }
    const stopped = erpStopForAsReceive(targetId, structured);
    if (stopped) return stopped;

    const res = await erpPutOrder(targetId, structured, partnerLoadDate, opts);
    const data: SaveAnswer = await res.json();
    if (res.status === 409 || res.status === 428) return await erpAskOverwrite(targetId, res.status, data, opts);
    if (!data.success) {
        erpSetStatus(data.message || '저장 실패', true);
        return fail(data.message || '저장 실패');
    }
    const doRedirect = opts.redirect !== false;
    erpRememberServerState(data, partnerLoadDate);
    erpSetStatus(doRedirect ? '저장 완료! 이동합니다...' : '저장 완료');
    document.dispatchEvent(new Event('erp:order-saved')); // 자동 저장이 남겨 둔 글을 치운다
    await erpAskChangeReason(targetId, data);
    erpKeepSavedCopy(structured, data);
    if (doRedirect) {
        await ask<(orderId: number) => Promise<void>>('fomsSplitAsk')?.(targetId); // 제품마다 시공일이 다르면 그날 도면을 묻는다
        erpLeaveAfterSave(targetId, (opts.redirectUrl || '').trim());
    }
    return { success: true };
}

export async function erpSaveStructuredOnce(opts: SaveOptions = {}): Promise<SaveResult> {
    const missing = opts._skipValidation === true ? null : erpStopOnMissing();
    if (missing) return missing;
    await erpWaitPaymentToggle();
    const targetId = await erpTargetOrderId();
    if (typeof targetId !== 'number') return targetId;
    if (!erpConfirmConstructionWorkerOverwrite()) return fail('시공 담당자 변경이 취소되었습니다.');

    erpSetStatus('저장 중...');
    // 자동 저장이 뒤늦게 돌면 방금 저장한 주문이 작성 중으로 되돌아가 목록에서 사라진다. 먼저 알려 멈추게 한다.
    document.dispatchEvent(new Event('erp:order-saving'));
    try {
        return await erpCollectAndSend(targetId, opts);
    } catch (e) {
        console.error(e);
        const message = e instanceof Error ? e.message || String(e) : String(e);
        erpSetStatus(`저장 실패: ${message}`, true);
        return fail(message);
    }
}
