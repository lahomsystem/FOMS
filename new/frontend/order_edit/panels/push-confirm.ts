/** 같은 안내를 또 보낼 때 까닭을 묻는다. */
import { offer } from '../../shell/hub';

declare global {
    interface Window {
        __ERP_CHANNEL_PUSH_RESEND_BOUND?: boolean;
        __ERP_CHANNEL_PUSH_PICKER_BOUND?: boolean;
    }
}

/** 주문 문서에 종류마다 남는 보낸 기록. */
interface PushRecord {
    pushed?: boolean;
    sent_at?: string;
    is_modified?: boolean;
}

type PushRecords = Record<string, PushRecord | undefined>;

const MIN_NOTE_LEN = 1;
const HISTORY_KEYS: Record<string, string> = {
    measurement: 'channeltalk_push',
    measure_room: 'channeltalk_push_measure_room',
    drawing: 'channeltalk_push_drawing',
    estimate: 'channeltalk_push_estimate',
    as: 'channeltalk_push_as',
};
const PUSH_LABELS: Record<string, string> = {
    measurement: '영발 PUSH',
    measure_room: '실측 PUSH',
    drawing: '발주 PUSH',
    estimate: '견적서 PUSH',
    as: 'AS PUSH',
};
const PUSH_BUTTON_IDS = [
    'erp-channeltalk-push-btn',
    'erp-channeltalk-push-measure-btn',
    'erp-channeltalk-push-drawing-btn',
    'erp-channeltalk-push-as-btn',
    'erp-channeltalk-push-picker-btn',
];

/** 주문 문서에서 그 종류의 보낸 기록이 있는 자리 이름. */
function erpChannelPushHistoryKey(pushKind: string): string {
    // 영발 자리는 위 표에 늘 있다.
    return HISTORY_KEYS[pushKind] || HISTORY_KEYS.measurement!;
}

/** 같은 종류로 보낸 적이 있는지. */
export function erpHasPriorChannelPush(pushKind: string): boolean {
    const sd = window.__erpLastStructuredData as PushRecords | null | undefined;
    if (!sd || typeof sd !== 'object') return false;
    const rec = sd[erpChannelPushHistoryKey(pushKind)];
    return !!(rec && rec.pushed);
}

/** 다시 보낼 때는 바뀐 내용을 적으라는 서버의 거절인지. */
export function erpIsChannelPushResendNoteRequired(message: unknown): boolean {
    return String(message || '').indexOf('재전송 시 변경 내용') >= 0;
}

/**
 * 보낸 뒤 화면이 들고 있는 주문 문서에 '보냄'을 적고 발송 기록 칩을 다시 그리게 한다.
 *
 * `sentAt` 은 방금 실제로 보냈을 때만 넘긴다. '바뀐 내용을 적으라'는 답은 전에 보낸 적이 있다는 뜻일 뿐이라,
 * 시각까지 바꾸면 칩이 보내지 않은 시각을 보여 준다.
 */
export function erpMarkChannelPushSent(pushKind: string, sentAt?: string): void {
    const key = erpChannelPushHistoryKey(pushKind);
    if (!window.__erpLastStructuredData || typeof window.__erpLastStructuredData !== 'object') {
        window.__erpLastStructuredData = {}; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    }
    const sd = window.__erpLastStructuredData as PushRecords;
    const prev: PushRecord = sd[key] || {};
    const next: PushRecord = Object.assign({}, prev, { pushed: true });
    if (sentAt) {
        next.sent_at = sentAt;
        next.is_modified = !!prev.pushed;
    }
    sd[key] = next;
    document.dispatchEvent(new CustomEvent('foms:channel-push-trace-update', {
        detail: { pushKind: pushKind },
    }));
}

let _pendingResolve: ((note: string | null) => void) | null = null;
let _resolvedBySend = false;

function _finishPending(value: string | null): void {
    if (typeof _pendingResolve !== 'function') return;
    const resolve = _pendingResolve;
    _pendingResolve = null;
    resolve(value);
}

/** 묻는 창이 열려 있는 동안 PUSH 단추를 또 누르지 못하게 잠근다. */
function _setChannelPushButtonsLocked(locked: boolean): void {
    PUSH_BUTTON_IDS.forEach(function (id) {
        const el = document.getElementById(id) as HTMLButtonElement | null;
        if (el) el.disabled = !!locked;
    });
}

// 부트스트랩 5 의 창에는 getOrCreateInstance 가 늘 있어 `!` 를 붙였다.
const newOrSameModal = (el: Element) => (window.bootstrap && window.bootstrap.Modal
    ? window.bootstrap.Modal.getOrCreateInstance!(el)
    : null);
const openedModal = (el: Element) => (window.bootstrap && window.bootstrap.Modal
    ? window.bootstrap.Modal.getInstance(el)
    : null);

/** 묻는 창의 보내기와 닫힘을 한 번만 묶는다. */
export function erpMountChannelPushResendModal(): void {
    if (window.__ERP_CHANNEL_PUSH_RESEND_BOUND) return;
    window.__ERP_CHANNEL_PUSH_RESEND_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 함께 보는 '한 번만 묶기' 표시

    const modalEl = document.getElementById('erpChannelPushResendModal');
    const textarea = document.getElementById('erp-channel-push-resend-note') as HTMLTextAreaElement | null;
    const sendBtn = document.getElementById('erp-channel-push-resend-send-btn');
    if (!modalEl || !textarea || !sendBtn) return;

    sendBtn.addEventListener('click', function () {
        const trimmed = (textarea.value || '').trim();
        if (trimmed.length < MIN_NOTE_LEN) {
            alert('변경 내용을 입력해주세요.');
            textarea.focus();
            return;
        }
        const bsModal = openedModal(modalEl);
        _resolvedBySend = true;
        _finishPending(trimmed);
        if (bsModal) bsModal.hide();
    });

    modalEl.addEventListener('hidden.bs.modal', function () {
        _setChannelPushButtonsLocked(false);
        if (!_resolvedBySend && typeof _pendingResolve === 'function') {
            _finishPending(null);
        }
        _resolvedBySend = false;
    });
}

/** 창을 띄울 도구가 없을 때 브라우저의 입력 창으로 묻는다. */
function askNoteByBrowser(): Promise<string | null> {
    const trimmed = (window.prompt('변경 내용을 입력해주세요') || '').trim();
    return Promise.resolve(trimmed.length >= MIN_NOTE_LEN ? trimmed : null);
}

/** 다시 보낼 때 바뀐 내용을 묻는다. 보내기를 누르면 적은 글을, 그만두면 null 을 돌려준다. */
export function erpPromptChannelPushResendNote(pushKind: string): Promise<string | null> {
    erpMountChannelPushResendModal();

    if (typeof _pendingResolve === 'function') {
        return Promise.resolve(null);
    }

    const modalEl = document.getElementById('erpChannelPushResendModal');
    const textarea = document.getElementById('erp-channel-push-resend-note') as HTMLTextAreaElement | null;
    const titleEl = document.getElementById('erp-channel-push-resend-title');
    if (!modalEl || !textarea) {
        return Promise.resolve(null);
    }

    const label = PUSH_LABELS[pushKind] || 'PUSH';
    if (titleEl) titleEl.textContent = '재전송 확인 · ' + label;
    textarea.value = '';
    _resolvedBySend = false;

    const bsModal = newOrSameModal(modalEl);
    if (!bsModal) return askNoteByBrowser();

    return new Promise(function (resolve) {
        _pendingResolve = resolve;
        _setChannelPushButtonsLocked(true);
        bsModal.show();
        window.setTimeout(function () {
            textarea.focus();
        }, 280);
    });
}

// 종류 고르기 창: 좁은 화면의 아래 막대는 PUSH 단추 하나만 두고 여기서 종류를 고른다.
// 바뀐 내용을 묻는 창과 겹치지 않게, 고른 값은 이 창이 다 닫힌 뒤(hidden.bs.modal)에 돌려준다.
let _pendingKindResolve: ((kind: string | null) => void) | null = null;
let _pickedKind: string | null = null;

function _finishPendingKind(value: string | null): void {
    if (typeof _pendingKindResolve !== 'function') return;
    const resolve = _pendingKindResolve;
    _pendingKindResolve = null;
    resolve(value);
}

/** 고르기 창의 단추와 닫힘을 한 번만 묶는다. */
function erpMountChannelPushPickerModal(): void {
    if (window.__ERP_CHANNEL_PUSH_PICKER_BOUND) return;
    const modalEl = document.getElementById('erpChannelPushPickerModal');
    if (!modalEl) return;
    window.__ERP_CHANNEL_PUSH_PICKER_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 함께 보는 '한 번만 묶기' 표시

    modalEl.querySelectorAll('[data-erp-push-kind]').forEach(function (btn) {
        btn.addEventListener('click', function () {
            _pickedKind = btn.getAttribute('data-erp-push-kind') || null;
            const bsModal = openedModal(modalEl);
            if (bsModal) {
                bsModal.hide();
                return;
            }
            _finishPendingKind(_pickedKind);
            _pickedKind = null;
        });
    });

    modalEl.addEventListener('hidden.bs.modal', function () {
        const picked = _pickedKind;
        _pickedKind = null;
        _finishPendingKind(picked);
    });
}

/** PUSH 종류를 고르게 한다. 고르면 그 종류를, 그냥 닫으면 null 을 돌려준다. */
export function erpPromptChannelPushKind(): Promise<string | null> {
    erpMountChannelPushPickerModal();

    const modalEl = document.getElementById('erpChannelPushPickerModal');
    if (!modalEl || typeof _pendingKindResolve === 'function') {
        return Promise.resolve(null);
    }

    const bsModal = newOrSameModal(modalEl);
    if (!bsModal) {
        return Promise.resolve(null);
    }

    _pickedKind = null;
    return new Promise(function (resolve) {
        _pendingKindResolve = resolve;
        bsModal.show();
    });
}

export function startPushConfirm(): void {
  // 옛 스크립트는 화면에 다시 실릴 때마다 묻던 일을 처음 상태로 되돌렸다. 한 번만 묶는 표시는 그대로 둔다.
  _pendingResolve = null;
  _resolvedBySend = false;
  _pendingKindResolve = null;
  _pickedKind = null;

  offer('erpChannelPushHistoryKey', erpChannelPushHistoryKey, { forOldScripts: true });
  offer('erpHasPriorChannelPush', erpHasPriorChannelPush, { forOldScripts: true });
  offer('erpIsChannelPushResendNoteRequired', erpIsChannelPushResendNoteRequired, { forOldScripts: true });
  offer('erpMarkChannelPushSent', erpMarkChannelPushSent, { forOldScripts: true });
  offer('erpMountChannelPushResendModal', erpMountChannelPushResendModal, { forOldScripts: true });
  offer('erpMountChannelPushPickerModal', erpMountChannelPushPickerModal, { forOldScripts: true });
  offer('erpPromptChannelPushResendNote', erpPromptChannelPushResendNote, { forOldScripts: true });
  offer('erpPromptChannelPushKind', erpPromptChannelPushKind, { forOldScripts: true });
}
