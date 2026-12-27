/** AS방에 보내기 전 확인 창. 나갈 글과 파일을 보여 주고, 확인하면 보낸다. 주문 화면도 같은 창과 같은 보내기 약속을 쓴다. */
import { ask, offer, oldScriptRan } from '../shell/hub';
import { closestOf } from './listen';
import type { PushResult } from './outside';
import {
  onCheck, onDragOver, onDragStart, onDrop, onNudge, renderPushFiles, selectedPushIds, type PushFile,
} from './push-files';

const NAME = 'fomsConfirmAndSendAsPush';
/** 처음 켠 화면이 새로 그려진 창에 일을 달아 주는 함수의 이름. */
const WIRE = 'fomsAsPushConfirmWire';
/** 옛 스크립트가 켜지며 적는 표시. 이것이 있으면 보내기는 옛 스크립트가 맡는다. */
const OLD_MARK = '__AS_PUSH_CONFIRM_BOUND';

export interface PushRequest {
  orderId?: string | number;
  changeNote?: string | null;
}

type Send = (options?: PushRequest) => Promise<PushResult | undefined>;

interface Modal {
  show(): void;
  hide(): void;
}

interface Bootstrap {
  Modal?: {
    getInstance(element: Element): Modal | null;
    getOrCreateInstance(element: Element): Modal;
  };
}

interface Preview {
  success?: boolean;
  message?: string;
  text?: string;
  files?: PushFile[];
}

/*
 * 아래 값들은 이 문서에서 처음 켠 화면의 것을 계속 쓴다. 뒤에 켠 화면은 함수를 다시 내놓지 않으므로,
 * 화면을 옮겼다 와도 옛 화면처럼 기다리던 보내기가 이어진다.
 */
let pendingResolve: ((value: PushResult) => void) | null = null;
let resolvedBySend = false;
let activeOrderId: string | number | null = null;
let presetChangeNote: string | null = null;
/** 이벤트를 이미 단 창. 화면마다 창이 새로 그려진다. */
const wired = new WeakSet<Element>();

const bootstrapModal = (): Bootstrap['Modal'] => ask<Bootstrap>('bootstrap')?.Modal;

function finishPending(value: PushResult): void {
  if (!pendingResolve) return;
  const resolve = pendingResolve;
  pendingResolve = null;
  resolve(value);
}

async function postPush(orderId: string | number, attachmentIds: number[], changeNote: string | null): Promise<PushResult> {
  const payload: Record<string, unknown> = { order_id: Number(orderId), push_kind: 'as', attachment_ids: attachmentIds };
  if (changeNote) payload.change_note = changeNote;
  const resp = await fetch('/api/channel/push-manual', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'same-origin',
    body: JSON.stringify(payload),
  });
  return resp.json();
}

/** 보낸다. 이미 보낸 건이라는 답이면 변경 내용을 물어 한 번 더 보낸다. 묻다가 그만두면 null 이다. */
async function send(orderId: string | number, ids: number[]): Promise<PushResult | null> {
  const data = await postPush(orderId, ids, presetChangeNote);
  if (data.success) return data;
  const msg = data.error || data.message || '알 수 없는 오류';
  if (msg.indexOf('재전송 시 변경 내용') < 0 || presetChangeNote) return data;
  const note = (window.prompt(
    '이미 전송한 AS PUSH입니다. 변경 내용을 입력하면 채널톡 메시지 상단에 [수정]으로 표시됩니다.',
  ) || '').trim();
  return note ? postPush(orderId, ids, note) : null;
}

/** 보냈으면 창을 닫는다. 어느 쪽이든 기다리던 쪽에 답을 준다. */
function deliver(data: PushResult): void {
  if (data.success) {
    resolvedBySend = true;
    const modal = document.getElementById('asPushConfirmModal');
    if (modal) bootstrapModal()?.getInstance(modal)?.hide();
  }
  finishPending(data);
}

async function onSend(e: Event): Promise<void> {
  const button = closestOf<HTMLButtonElement>(e, '#as-push-confirm-send');
  if (!button || !activeOrderId) return;
  const ids = selectedPushIds();
  button.disabled = true;
  const originalHtml = button.innerHTML;
  button.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 전송중...';
  try {
    const data = await send(activeOrderId, ids);
    if (data) deliver(data);
  } catch (err) {
    finishPending({ success: false, message: String((err as Error | null)?.message || err || '네트워크 오류') });
  } finally {
    button.disabled = false;
    button.innerHTML = originalHtml;
  }
}

function onHidden(e: Event): void {
  const target = e.target as Element | null;
  // 화면에서 떨어진 창이 늦게 닫히는 것은 치지 않는다. 옛 화면은 문서에서 들어서 받지 못했다.
  if (!target || target.id !== 'asPushConfirmModal' || !target.isConnected) return;
  if (!resolvedBySend) finishPending({ cancelled: true });
  resolvedBySend = false;
  activeOrderId = null;
  presetChangeNote = null;
}

/** 창 안의 일은 창에 단다. 창과 함께 사라지고, 옛 스크립트가 켜진 뒤에는 아무것도 하지 않는다. */
function wire(modal: Element): void {
  if (wired.has(modal)) return;
  wired.add(modal);
  const on = (name: string, handler: (event: Event) => unknown): void => {
    modal.addEventListener(name, (event) => { if (!oldScriptRan(OLD_MARK)) handler(event); });
  };
  on('change', onCheck);
  on('dragstart', onDragStart);
  on('dragover', onDragOver);
  on('drop', onDrop);
  on('click', onNudge);
  on('click', onSend);
  on('hidden.bs.modal', onHidden);
}

/** 창에 글과 파일을 채우고 연다. */
function openWindow(orderId: string | number, preview: Preview, changeNote?: string | null): Promise<PushResult> | PushResult {
  const refused = { success: false, message: '확인창을 열 수 없습니다.' };
  const modal = document.getElementById('asPushConfirmModal');
  const text = document.getElementById('as-push-confirm-text');
  if (!modal) return refused;
  wire(modal);
  activeOrderId = orderId;
  presetChangeNote = changeNote || null;
  if (text) text.textContent = preview.text || '';
  renderPushFiles(preview.files || []);
  const bsModal = bootstrapModal()?.getOrCreateInstance(modal);
  if (!bsModal) return refused;
  resolvedBySend = false;
  return new Promise((resolve) => {
    pendingResolve = resolve;
    bsModal.show();
  });
}

async function confirmAndSend(options: PushRequest = {}): Promise<PushResult | undefined> {
  // 옛 스크립트가 뒤늦게 켜졌으면 창의 이벤트를 그쪽이 듣는다. 여는 것도 그쪽에 맡겨야 두 번 나가지 않는다.
  if (oldScriptRan(OLD_MARK)) return (Reflect.get(window, NAME) as Send)(options);
  const orderId = options.orderId;
  if (!orderId) return { success: false, message: '주문 ID가 없습니다.' };
  if (pendingResolve) return { cancelled: true };
  const res = await fetch(
    '/api/channel/push-preview?order_id=' + encodeURIComponent(orderId) + '&push_kind=as',
    { credentials: 'same-origin' },
  );
  const preview: Preview = await res.json();
  if (!preview.success) return { success: false, message: preview.message || '미리보기 실패' };
  return openWindow(orderId, preview, options.changeNote);
}

/**
 * 옛 스크립트나 앞서 켠 화면이 이미 내놓았으면 그대로 둔다. 새로 그려진 창에는 처음 켠 화면의 일을 단다.
 * 옛 화면은 문서에서 들었으므로, 기다리던 보내기가 있으면 새 창의 버튼으로도 나갔다.
 */
export function offerPushConfirm(): void {
  if (ask(NAME) === null) {
    offer<Send>(NAME, confirmAndSend, { forOldScripts: true });
    offer(WIRE, wire);
  }
  const modal = document.getElementById('asPushConfirmModal');
  if (modal) ask<(element: Element) => void>(WIRE)?.(modal);
}
