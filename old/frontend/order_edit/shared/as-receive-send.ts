/** AS 접수를 보내고, 접수가 바꾼 값을 화면에 맞춘 뒤 고치던 주문도 저장한다. */
import { ask } from '../../shell/hub';
import { hideModal } from '../../shell/shared-scripts';
import { asReceiveFilesToSend } from './as-receive-files';
import { selectedBillingType } from './as-receive-billing';
import { uploadAsFiles } from './as-receive-upload';
import { erpAsReceiveWorkerNames, erpAsReceiveWorkersKept } from './as-receive-workers';
import { erpShowLatestAfterAsRegister } from './load';
import { erpNotifyAsReceiveResult, erpSetStatus } from './notice';
import { erpShowRegisteredAsStatus } from './orderer';
import { erpFocusWithoutScroll, erpSaveStructured } from './save';
import { erpApplyAsOwnersAfterRegister, erpApplyAsRegisterWorkers } from './workers';
import type { WorkerNames } from './types';

/** 창을 처음 묶을 때 찾아 둔 칸. 보내는 동안 화면이 바뀌어도 이 칸을 쓴다. */
export interface SendParts {
    modal: HTMLElement | null;
    content: HTMLTextAreaElement | null;
    files: HTMLInputElement | null;
    amount: HTMLInputElement | null;
}

type FinishAnswer = 'yes' | 'no' | 'cancel';

/** 시공일이 지난 주문이면 시공 완료도 함께 할지 묻는 창(as-finish-ask.js). */
interface FinishAsk {
    ask: (orderId: number, host: HTMLElement | null) => Promise<FinishAnswer>;
    resultNote: (answer: FinishAnswer, data: RegisterAnswer) => string;
}

interface Autosave {
    hasUnsavedEdits: () => boolean;
    recaptureBaseline: () => void;
}

interface RegisterBody {
    as_content: string;
    finish_construction?: true;
    billing_type?: string;
    amount?: number;
    recurrence?: true;
    installer_fault?: true;
    drawing_request?: { memo: string };
    as_worker_names?: string[];
    shipping_scheduled_date?: string;
}

interface RegisterAnswer {
    success?: boolean;
    message?: string;
    mutation_version?: number | null;
    /** 접수하기 바로 앞의 저장 번호. */
    base_mutation_version?: number | null;
    construction_workers?: WorkerNames;
    as_main_names?: string[] | null;
    as_history_line?: string | null;
    /** 서버가 시공 완료까지 함께 처리했다. */
    main_flow_closed?: boolean;
    reception_log_id?: number | string | null;
    new_status?: string | null;
    as_drawing?: string | null;
}

interface SaveAnswer {
    success?: boolean;
    /** 다른 사람이 고친 것을 덮어쓸지 물었을 때 그만두었다. */
    declined?: boolean;
}

const inputById = (id: string) => document.querySelector<HTMLInputElement>(`#${id}`);

/** 체크할 수 있는 칸이 켜져 있는지 본다. */
const isChecked = (id: string): boolean => inputById(id)?.checked === true;

/** 지방 주문에서 적은 상차일. 지방 주문이 아니면 빈 글이다. */
function typedShippingDate(): string {
    return isChecked('erp-regional-order') ? (inputById('as-receive-shipping-date')?.value || '').trim() : '';
}

function addBilling(body: RegisterBody, amountEl: HTMLInputElement | null): void {
    body.billing_type = selectedBillingType();
    if (body.billing_type !== 'paid') return;
    const amount = parseInt(amountEl?.value || '', 10);
    if (amount >= 0) body.amount = amount;
}

/** 새 접수에만 붙는 표시들. 열린 접수를 고칠 때는 서버도 받지 않는다. */
function addMarks(body: RegisterBody): void {
    const mode = window.__erpAsReceiveMode;
    if (mode === 'reintake' && isChecked('as-receive-recurrence')) body.recurrence = true;
    if (mode !== 'edit' && isChecked('as-receive-installer-fault')) body.installer_fault = true;
    const drawing = inputById('as-receive-drawing-request');
    if (drawing?.checked && !drawing.disabled) {
        body.drawing_request = { memo: (inputById('as-receive-drawing-memo')?.value || '').trim() };
    }
    const workers = mode === 'edit' || erpAsReceiveWorkersKept() ? [] : erpAsReceiveWorkerNames();
    if (workers.length) body.as_worker_names = workers;
}

function registerBody(
    content: string, answer: FinishAnswer, amountEl: HTMLInputElement | null, shippingDate: string,
): RegisterBody {
    const body: RegisterBody = { as_content: content };
    if (answer === 'yes') body.finish_construction = true;
    addBilling(body, amountEl);
    addMarks(body);
    if (shippingDate) body.shipping_scheduled_date = shippingDate;
    return body;
}

async function register(orderId: number, body: RegisterBody): Promise<RegisterAnswer> {
    const res = await fetch(`/api/orders/${orderId}/as/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
    });
    const data = await res.json() as RegisterAnswer;
    if (!data.success) throw new Error(data.message || 'AS 접수 등록 실패');
    return data;
}

/**
 * 이 화면이 본 번호 바로 다음에 접수했으면 새 번호를 이어받는다.
 * 그 사이 다른 사람이 고쳤으면 옛 번호를 둔다. 그래야 저장할 때 서버가 덮어쓸지 묻는다.
 */
function takeVersion(data: RegisterAnswer): void {
    if (typeof data.mutation_version !== 'number') return;
    if (data.base_mutation_version !== window.__erpLastMutationVersion) return;
    window.__erpLastMutationVersion = data.mutation_version; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
}

function showShippingDate(shippingDate: string): void {
    if (!shippingDate) return;
    window.__erpShippingScheduledDate = shippingDate; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    const loadDateEl = inputById('erp-partner-load-date');
    if (loadDateEl) loadDateEl.value = shippingDate;
}

const isObject = (value: unknown): boolean => !!value && typeof value === 'object';

function keepInDocument(content: string, closed: boolean, stageInput: HTMLSelectElement | null): void {
    if (!isObject(window.__erpLastStructuredData)) window.__erpLastStructuredData = {}; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    const doc = window.__erpLastStructuredData!; // 바로 윗줄에서 채웠다
    const workflow = doc.workflow && isObject(doc.workflow) ? doc.workflow : (doc.workflow = {});
    if (closed) {
        workflow.stage = 'COMPLETED';
        window.__erpAsReceivePreviousStage = 'COMPLETED'; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
        if (stageInput) stageInput.value = 'COMPLETED';
        ask<{ noteServerStage?: (stage: string) => void }>('FOMS_STAGE_OVERRIDE')?.noteServerStage?.('COMPLETED');
    }
    const shipment = doc.shipment && isObject(doc.shipment) ? doc.shipment : (doc.shipment = {});
    shipment.as_content = content;
}

/**
 * 접수가 바꾼 시공자 · 상차일 · 단계 · 접수 내용을 화면에도 맞춘다.
 * 맞추지 않으면 이어지는 저장이 화면에 남은 옛 시공자를 다시 써 넣는다.
 */
function showRegistered(
    data: RegisterAnswer, content: string, shippingDate: string, stageInput: HTMLSelectElement | null,
): void {
    erpApplyAsRegisterWorkers(data.construction_workers);
    erpApplyAsOwnersAfterRegister(data);
    const workerEl = inputById('as-receive-worker-names');
    if (workerEl) workerEl.value = '';
    showShippingDate(shippingDate);
    keepInDocument(content, data.main_flow_closed === true, stageInput);
}

function closeModal(modal: HTMLElement | null, orderId: number, data: RegisterAnswer, stageInput: HTMLElement | null): void {
    window.__erpAsReceiveSubmitted = true; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    window.__erpAsReceiveDraftKey = ''; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    ask<{ clear: (id: number) => void }>('fomsAsReceiveDraft')?.clear(orderId);
    erpShowRegisteredAsStatus(stageInput, data.new_status);
    if (modal) hideModal(modal);
}

/** 고치던 주문을 저장하고, 못 했으면 알릴 글을 준다. 고치던 것이 없으면 새 값만 받아 온다. */
async function saveRest(orderId: number, autosave: Autosave | null): Promise<string> {
    if (autosave && !autosave.hasUnsavedEdits()) {
        await erpShowLatestAfterAsRegister(orderId);
        return '';
    }
    const saved = await erpSaveStructured({ redirect: false }) as SaveAnswer | undefined;
    if (saved?.success === true) return '';
    return saved?.declined
        ? 'AS 접수는 됐습니다. 고치던 내용은 아직 저장하지 않았고 화면에 그대로 있습니다.'
        : 'AS 접수는 등록됐지만 주문 저장에 실패했습니다. 저장을 다시 눌러 주세요.';
}

function drawingNote(result: string | null | undefined): string {
    if (result === 'opened') return ' · 도면팀에 AS 도면을 부탁했어요';
    return result === 'already_open' ? ' · 도면팀이 이미 AS 도면을 그리고 있어요' : '';
}

/** 접수한 뒤에도 이 화면에 머문다. 여기서 이어서 손님에게 알림을 보낸다. */
function tellResult(failed: string, answer: FinishAnswer, data: RegisterAnswer): void {
    if (failed) {
        erpSetStatus(failed, true);
        alert(failed);
        return;
    }
    erpSetStatus('AS 등록 완료');
    const finishNote = ask<FinishAsk>('FomsAsFinishAsk')?.resultNote(answer, data) ?? '';
    erpNotifyAsReceiveResult('AS 접수 완료' + finishNote + drawingNote(data.as_drawing));
}

async function sendAll(parts: SendParts, orderId: number, body: RegisterBody, answer: FinishAnswer): Promise<void> {
    const data = await register(orderId, body);
    takeVersion(data);
    // 이 스크립트를 받지 못한 화면에서는 고치던 것이 있다고 본다.
    const autosave = ask<Autosave>('fomsErpAutosave');
    const nothingEdited = !!autosave && !autosave.hasUnsavedEdits();
    const stageInput = document.querySelector<HTMLSelectElement>('#erp-workflow-stage');
    showRegistered(data, body.as_content, body.shipping_scheduled_date || '', stageInput);
    // 접수가 바꾼 칸은 사람이 고친 것이 아니므로 자동 저장의 기준을 여기로 옮긴다.
    if (nothingEdited) autosave.recaptureBaseline();
    await uploadAsFiles({ orderId, files: asReceiveFilesToSend(parts.files), logId: data.reception_log_id || '' });
    closeModal(parts.modal, orderId, data, stageInput);
    erpSetStatus('AS 접수 저장 중...');
    tellResult(await saveRest(orderId, autosave), answer, data);
}

/** 보내기 단추를 눌렀을 때. 시공 완료를 묻는 창을 닫으면 접수도 하지 않는다. */
export async function sendAsReceive(parts: SendParts, submitBtn: HTMLButtonElement): Promise<void> {
    const content = (parts.content?.value || '').trim();
    if (!content) {
        alert('AS 내용을 입력해주세요.');
        erpFocusWithoutScroll(parts.content);
        return;
    }
    const orderId = window.__erpAsReceiveTargetId;
    if (!orderId || orderId <= 0) {
        alert('주문 ID를 찾을 수 없습니다.');
        return;
    }
    submitBtn.disabled = true;
    const finish = ask<FinishAsk>('FomsAsFinishAsk');
    const answer = finish ? await finish.ask(orderId, parts.modal) : 'no';
    if (answer === 'cancel') {
        submitBtn.disabled = false;
        return;
    }
    const origHtml = submitBtn.innerHTML;
    submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-1" role="status"></span> 처리 중...';
    const body = registerBody(content, answer, parts.amount, typedShippingDate());
    try {
        await sendAll(parts, orderId, body, answer);
    } catch (e) {
        console.error(e);
        alert((e as { message?: string } | null)?.message || 'AS 접수 처리 중 오류가 발생했습니다.');
    } finally {
        submitBtn.disabled = false;
        submitBtn.innerHTML = origHtml;
    }
}
