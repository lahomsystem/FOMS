/** 주문 글을 채널톡 방으로 보낸다. */
import { ask, offer } from '../../shell/hub';
import {
    erpHasPriorChannelPush,
    erpIsChannelPushResendNoteRequired,
    erpMarkChannelPushSent,
    erpPromptChannelPushKind,
    erpPromptChannelPushResendNote,
} from '../panels/push-confirm';
import { erpGenerateConversionText } from './message';
import { erpSliceConversionTextForChannelPush } from './message-parts';
import { erpSetStatus } from './notice';
import { ORDER_ID, erpCanUsePersistedOrderAction, erpFollowRecordVersion, erpIsDraftBackedOrder } from './order-id';
import { erpSaveStructured } from './save';

/** 다시 보낼 때 이어 쓰는 값. 이것을 주면 이미 저장한 것으로 본다. */
interface RetryState {
    resendRecoveryUsed: boolean;
    changeNote?: string | null;
}

interface PushAnswer {
    success?: boolean;
    cancelled?: boolean;
    error?: string;
    message?: string;
    base_mutation_version?: number | null;
    mutation_version?: number | null;
}

type AskAsPush = (options: { orderId: number; changeNote: string | null }) => Promise<PushAnswer | null | undefined>;

const PUSH_BUTTONS = {
    'erp-channeltalk-push-btn': 'measurement',
    'erp-channeltalk-push-drawing-btn': 'drawing',
    'erp-channeltalk-push-as-btn': 'as',
    'erp-channeltalk-push-measure-btn': 'measure_room',
};

/** 보낸 뒤 초록으로 바꿀 단추 색. 앞의 것부터 찾는다. */
const BUTTON_COLORS = [
    'erp-push-btn--drawing', 'btn-warning', 'btn-primary', 'erp-push-btn--measure-room', 'btn-info',
    'foms-btn--warning', 'foms-btn--primary', 'erp-mobile-push-btn--pastel', 'foms-btn--secondary',
];

const DONE_SHOWN_MS = 3000;

/** 바뀐 내용을 받는다. 그만두면 빈 값이다. */
const askNote = (pushKind: string) => erpPromptChannelPushResendNote(pushKind) as Promise<string | null>;

const hasUnsaved = (): boolean => !!ask<{ isDirty?: () => boolean }>('fomsErpAutosave')?.isDirty?.();

/** 글은 화면에서 만들므로 저장하지 않은 것이 있으면 먼저 저장한다. 그래야 보낸 글과 저장된 주문이 같다. */
async function saveBeforePush(dirty: boolean): Promise<boolean> {
    erpSetStatus(dirty ? '저장되지 않은 변경이 있습니다. 저장 후 푸시합니다...' : '푸시 전 주문을 저장합니다...');
    const saved = await erpSaveStructured({ redirect: false });
    return saved?.success === true;
}

/** 보낼 글. AS 글은 서버가 저장된 주문으로 만든다. 실측방에만 실측 날짜와 시각이 든 글을 그대로 보낸다. */
function pushText(pushKind: string): string {
    if (pushKind === 'as') return '';
    erpGenerateConversionText();
    const text = document.querySelector<HTMLTextAreaElement>('#erp-conversion-text')?.value || '';
    return pushKind === 'measure_room' ? text.trim() : erpSliceConversionTextForChannelPush(text);
}

/** 단추를 '전송중'으로 바꾸고, 되돌리는 일과 다 보냈다고 보여 주는 일을 준다. */
function showSending(btn: HTMLButtonElement) {
    const color = BUTTON_COLORS.find((name) => btn.classList.contains(name));
    const doneColor = btn.classList.contains('foms-btn') ? 'foms-btn--success' : 'btn-success';
    const before = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 전송중...';
    const restore = (): void => {
        btn.innerHTML = before;
        btn.disabled = false;
    };
    const done = (): void => {
        btn.innerHTML = '<i class="fas fa-check"></i> 전송완료';
        if (color) btn.classList.replace(color, doneColor);
        setTimeout(() => {
            if (color) btn.classList.replace(doneColor, color);
            restore();
        }, DONE_SHOWN_MS);
    };
    return { restore, done };
}

type Sending = ReturnType<typeof showSending>;

function finish(orderId: number, pushKind: string, answer: PushAnswer, sending: Sending): void {
    erpFollowRecordVersion(orderId, answer);
    erpMarkChannelPushSent(pushKind, new Date().toISOString());
    sending.done();
}

const failReason = (answer: PushAnswer): string => answer.error || answer.message || '알 수 없는 오류';

function showFailure(text: string, sending: Sending): void {
    alert(text);
    sending.restore();
}

const showNetworkError = (error: unknown, sending: Sending): void =>
    showFailure(`네트워크 오류: ${(error as Error).message}`, sending);

/** AS 는 확인 창이 직접 보낸다. 다시 보내는 것인지도 그 창이 서버 답을 받아 묻는다. */
async function sendAsPush(orderId: number, changeNote: string | null, sending: Sending): Promise<void> {
    const confirmAndSend = ask<AskAsPush>('fomsConfirmAndSendAsPush');
    if (!confirmAndSend) {
        showFailure('AS 전송 확인창을 불러오지 못했습니다.', sending);
        return;
    }
    try {
        const result = await confirmAndSend({ orderId, changeNote });
        if (!result || result.cancelled) sending.restore();
        else if (result.success) finish(orderId, 'as', result, sending);
        else showFailure(`채널톡 전송 실패:\n${failReason(result)}`, sending);
    } catch (e) {
        showNetworkError(e, sending);
    }
}

/** 보냈으면 true, 바뀐 내용을 적어야 다시 보낼 수 있다는 답이면 'note' 를 준다. */
async function postPush(pushKind: string, orderId: number, text: string, state: RetryState, sending: Sending): Promise<true | 'note' | undefined> {
    const resp = await fetch('/api/channel/push-manual', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ order_id: orderId, text, push_kind: pushKind, ...(state.changeNote ? { change_note: state.changeNote } : {}) }),
    });
    const answer = await resp.json() as PushAnswer;
    if (answer.success) {
        finish(orderId, pushKind, answer, sending);
        return true;
    }
    if (!state.resendRecoveryUsed && erpIsChannelPushResendNoteRequired(failReason(answer))) return 'note';
    showFailure(`채널톡 전송 실패:\n${failReason(answer)}`, sending);
    return undefined;
}

async function sendPush(btn: HTMLButtonElement, pushKind: string, orderId: number, text: string, state: RetryState): Promise<true | undefined> {
    const sending = showSending(btn);
    if (pushKind === 'as') {
        await sendAsPush(orderId, state.changeNote ?? null, sending);
        return undefined;
    }
    let note: string | null;
    try {
        const sent = await postPush(pushKind, orderId, text, state, sending);
        if (sent !== 'note') return sent;
        // 다른 사람이 먼저 보냈다. 보낸 적이 있다고 적고 바뀐 내용을 받아 한 번만 다시 보낸다.
        erpMarkChannelPushSent(pushKind, undefined);
        sending.restore();
        note = await askNote(pushKind);
    } catch (e) {
        showNetworkError(e, sending);
        return undefined;
    }
    return note ? erpRunChannelPush(btn, pushKind, { resendRecoveryUsed: true, changeNote: note }) : undefined;
}

/** 주문을 보낸다. 보냈으면 true 를 준다. AS 는 보내도 아무것도 주지 않는다. */
async function erpRunChannelPush(btn: HTMLButtonElement, pushKind: string, retryState?: RetryState | null): Promise<true | undefined> {
    if (!retryState) {
        const dirty = hasUnsaved();
        // 저장할 것이 없으면 기다리지 않는다. 그래야 누르자마자 단추가 잠겨 두 번 눌리지 않는다.
        const mustSave = dirty || !(ORDER_ID > 0) || erpIsDraftBackedOrder();
        if (mustSave && !await saveBeforePush(dirty)) return undefined;
    }
    const text = pushText(pushKind);
    if (!text && pushKind !== 'as') {
        alert('변환할 내용이 없습니다. 주문 정보를 입력해주세요.');
        return undefined;
    }
    const orderId = ORDER_ID;
    if (!(orderId > 0) || erpIsDraftBackedOrder()) {
        erpCanUsePersistedOrderAction('푸쉬는');
        return undefined;
    }
    let changeNote = retryState?.changeNote || null;
    if (!changeNote && pushKind !== 'as' && erpHasPriorChannelPush(pushKind)) {
        changeNote = await askNote(pushKind);
        if (!changeNote) return undefined;
    }
    return sendPush(btn, pushKind, orderId, text, { resendRecoveryUsed: !!retryState?.resendRecoveryUsed, changeNote });
}

/** 보내기 단추를 묶는다. 휴대폰에는 단추가 하나뿐이라 누르면 어디로 보낼지 먼저 고른다. */
export function bindChannelPush(): void {
    for (const [id, pushKind] of Object.entries(PUSH_BUTTONS)) {
        const btn = document.querySelector<HTMLButtonElement>(`#${id}`);
        btn?.addEventListener('click', () => erpRunChannelPush(btn, pushKind));
    }
    const picker = document.querySelector<HTMLButtonElement>('#erp-channeltalk-push-picker-btn');
    picker?.addEventListener('click', async () => {
        const pushKind = await (erpPromptChannelPushKind() as Promise<string | null>);
        if (pushKind) await erpRunChannelPush(picker, pushKind);
    });
    offer('erpRunChannelPush', erpRunChannelPush, { forOldScripts: true });
}
