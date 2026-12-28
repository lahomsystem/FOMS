/** AS 를 닫는 두 단추(접수 취소 · 방문 없이 종료)가 함께 쓰는 것. 누름 듣기, 창 닫기, 까닭 묻기, 요청 보내기. */
import { askReason, type ReasonOptions } from '../shell/bridges/reason-sheet';
import { ask, offer, oldScriptRan } from '../shell/hub';
import { closestOf, listen } from './listen';

const REASON_MAX = 500;
const DRAFT_CLEAR_WAIT_MS = 1500;

interface Modal {
  hide(): void;
}

interface Bootstrap {
  Modal?: { getInstance?: (element: Element) => Modal | null };
}

interface DraftStore {
  clear?: (orderId: number) => unknown;
}

interface EndButton {
  /** 옛 스크립트가 켜지며 적는 표시. 있으면 그 스크립트가 누름을 맡는다. */
  oldMark: string;
  selector: string;
  orderIdOf: (button: HTMLElement) => number;
  run: (button: HTMLButtonElement, orderId: number) => void;
}

export interface EndRequest {
  /** 주문 번호 뒤에 붙는 요청 주소. */
  path: 'cancel' | 'close-no-visit';
  tooLong: (max: number) => string;
  failText: string;
}

export function listenEndButton({ oldMark, selector, orderIdOf, run }: EndButton): void {
  listen(document, 'click', (event) => {
    if (oldScriptRan(oldMark)) return;
    const button = closestOf<HTMLButtonElement>(event, selector);
    if (!button) return;
    event.preventDefault();
    const orderId = orderIdOf(button);
    if (orderId) run(button, orderId);
  });
}

/** 단추가 열린 Bootstrap 창 안에 있으면 그 창을 닫은 뒤 `then` 을 부른다(창 밖이면 바로). */
export function closeHostModal(button: HTMLElement, then: () => void): void {
  const modal = button.closest('.modal');
  const api = ask<Bootstrap>('bootstrap')?.Modal;
  const instance = modal && api && typeof api.getInstance === 'function' ? api.getInstance(modal) : null;
  if (!modal || !instance || !modal.classList.contains('show')) {
    then();
    return;
  }
  modal.addEventListener('hidden.bs.modal', () => then(), { once: true });
  instance.hide();
}

/** 까닭을 묻는다. 적으면 `onReason` 을 부르고, 그만두면 아무것도 부르지 않는다. */
export function askEndReason(
  sheet: Omit<ReasonOptions, 'onSubmit'>,
  asked: { prompt: string; empty: string },
  onReason: (reason: string) => void,
): void {
  if (askReason({ ...sheet, onSubmit: (_code, detail) => onReason(String(detail || '').trim()) })) return;
  const typed = window.prompt(asked.prompt, '');
  if (typed === null) return;
  const reason = String(typed).trim();
  if (!reason) {
    window.alert(asked.empty);
    return;
  }
  onReason(reason);
}

/**
 * 그 주문의 AS 접수 초안(모든 창 모드)을 지운다. 초안 저장소가 없는 화면이면 아무것도 안 한다.
 * 지우기가 끝나기 전에 화면을 다시 읽으면 초안이 남으므로 끝나기를 잠깐 기다린다.
 */
function clearReceiveDraft(orderId: number): Promise<void> {
  // 초안 열쇠를 비워 두면 뒤늦은 창 닫힘 저장이 옛 글을 다시 넣지 않는다(as-receive-draft.js 의 saveNow).
  offer('__erpAsReceiveDraftKey', '', { forOldScripts: true });
  const store = ask<DraftStore>('fomsAsReceiveDraft');
  if (!store || typeof store.clear !== 'function') return Promise.resolve();
  let done: Promise<unknown>;
  try {
    done = Promise.resolve(store.clear(orderId)).catch(() => null);
  } catch (error) {
    console.warn('AS 접수 초안을 지우지 못했습니다.', error);
    return Promise.resolve();
  }
  const timeout = new Promise((resolve) => { setTimeout(resolve, DRAFT_CLEAR_WAIT_MS); });
  return Promise.race([done, timeout]).then(() => undefined);
}

async function postEnd(orderId: number, request: EndRequest, reason: string): Promise<void> {
  const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/as/' + request.path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    credentials: 'same-origin',
    body: JSON.stringify({ reason }),
  });
  let data: { success?: boolean; error?: string; message?: string } | null;
  try {
    data = await res.json();
  } catch (error) {
    console.warn('AS 를 닫는 답이 JSON 이 아닙니다.', error);
    data = null;
  }
  if (!data || !data.success) throw new Error((data && (data.error || data.message)) || request.failText);
}

/** 요청을 보낸다. 성공하면 초안을 지우고 화면을 다시 읽고, 실패하면 서버 글을 그대로 보인다. */
export async function sendEnd(button: HTMLButtonElement, orderId: number, reason: string, request: EndRequest): Promise<void> {
  if (button.getAttribute('data-busy') === '1') return;
  if (reason.length > REASON_MAX) {
    window.alert(request.tooLong(REASON_MAX));
    return;
  }
  button.setAttribute('data-busy', '1');
  button.disabled = true;
  try {
    await postEnd(orderId, request, reason);
    await clearReceiveDraft(orderId);
    window.location.reload();
  } catch (err) {
    window.alert(String((err as Error | null)?.message || err || request.failText));
    button.removeAttribute('data-busy');
    button.disabled = false;
  }
}
