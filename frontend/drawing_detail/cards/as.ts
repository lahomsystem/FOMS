/** AS 도면 카드의 단추. 시공이 끝난 주문의 AS 도면을 시작하고, 보내고, 확인하고, 고쳐 달라고 하고, 그만둔다. */
import { ask } from '../../shell/hub';
import { base, card, type Done, lock, orderId, post, pushChannel, reloadSoon, setStatus } from './as-card';
import { start } from './as-start';

/** AS 도면을 채널톡 도면방으로 보내는 공용 스크립트. 보냈으면 참이다. */
interface RoomPush {
  send(orderId: string | null, options: { toast: (text: string, options?: { error?: boolean }) => void }): Promise<boolean>;
}

/** 누르면 할 일. 직원이 그만두었거나 할 수 없으면 null 이다. */
type Run = (button: Element) => Promise<Done> | null;

function askRevision(): Promise<Done> | null {
  const field = card()?.querySelector<HTMLTextAreaElement>('#dw-as-revision-reason');
  const reason = field?.value.trim();
  if (reason) return post(`${base()}/drawing/as/request-revision`, { reason });
  setStatus('무엇을 고쳐야 하는지 적어 주세요.', false);
  field?.focus();
  return null;
}

async function pushRoom(push: RoomPush): Promise<Done> {
  const isSent = await push.send(orderId(), { toast: (text, options) => setStatus(text, !options?.error) });
  // 보내지 못한 까닭은 위에서 이미 적었다.
  return isSent ? { ok: true, data: {} } : { ok: false, message: '' };
}

const ACTIONS: Record<string, Run | undefined> = {
  transfer: (button) => {
    const count = button.getAttribute('data-count') || '';
    if (!window.confirm(`AS 도면 ${count}장을 영업 담당과 AS 담당에게 보내요.\n원래 최종 도면은 그대로예요.`)) return null;
    return post(`${base()}/drawing/as/transfer`, {});
  },
  confirm: () => {
    if (!window.confirm('이 AS 도면을 확인했어요. 도면팀에 알려요.')) return null;
    return post(`${base()}/drawing/as/confirm`, {});
  },
  revision: askRevision,
  cancel: () => {
    if (!window.confirm('AS 도면을 그만둬요. 함께 만든 AS 접수는 남아요.')) return null;
    return post(`${base()}/drawing/as/cancel`, {});
  },
  channel: () => pushChannel(orderId() ?? ''),
  room: () => {
    const push = ask<RoomPush>('FomsAsRoomPush');
    return push && pushRoom(push);
  },
};

const DONE_TEXT: Record<string, string | undefined> = {
  confirm: '확인했어요.',
  revision: '고쳐 달라고 보냈어요.',
  cancel: 'AS 도면을 그만뒀어요.',
  channel: '채널톡 AS방에 접수를 올렸어요.',
  room: '도면방에 [AS] AS 도면을 보냈어요.',
};

/** 화면을 새로 읽기 전에 카드 머리의 상태와 안내부터 바꾼다. */
function showSent(shown: Element): void {
  const state = shown.querySelector('[data-dw-as-state]');
  if (state) {
    state.textContent = '보냈어요 · 확인 기다림';
    state.className = 'dw-as-status is-transferred';
  }
  const note = shown.querySelector('[data-dw-as-note]');
  if (note) note.textContent = '보냈습니다. 요청 알림에 ‘완료’로 표시되고, 주문 이미지 섹션 AS와 생산 탭에 나옵니다.';
}

function openRevision(): void {
  const form = card()?.querySelector('[data-dw-as-revision-form]');
  form?.classList.remove('d-none');
  form?.querySelector('textarea')?.focus();
}

/** 보낸 뒤의 카드를 보이고 새로 읽는다. 그사이 카드가 없는 화면으로 옮겼으면 그 화면을 그대로 둔다. */
function finishTransfer(): void {
  setStatus('', true);
  const shown = card();
  if (!shown) return;
  showSent(shown);
  reloadSoon(1500);
}

async function act(name: string, button: Element): Promise<void> {
  if (name === 'revision-open') {
    openRevision();
    return;
  }
  const pending = ACTIONS[name]?.(button);
  if (!pending) return;
  lock(true);
  const result = await pending;
  if (!result.ok) {
    lock(false);
    if (result.message) setStatus(result.message, false);
    return;
  }
  if (name === 'transfer') {
    finishTransfer();
    return;
  }
  setStatus(DONE_TEXT[name] || '저장했어요.', true);
  reloadSoon(900);
}

function openStart(event: Event): void {
  const shown = card();
  const form = shown?.querySelector('[data-dw-as-start-form]');
  if (!shown || !form) return;
  event.preventDefault();
  form.classList.remove('d-none');
  shown.scrollIntoView({ block: 'nearest' });
  form.querySelector<HTMLElement>('textarea, input')?.focus();
}

/** 사진을 작업실의 이미지 보기로 크게 연다. 그 창이 없으면 새 탭에 연다. */
function openPhoto(photo: Element): void {
  const view = ask<(group: string, index: number) => void>('openDrawingGatewayImageViewer');
  if (view) view('as_media', Number(photo.getAttribute('data-dw-as-media')) || 0);
  else window.open(photo.getAttribute('data-view-url') || '', '_blank', 'noopener');
}

/** 카드 안에 있는 것만 맡는다. */
function onCardClick(event: Event, target: Element): void {
  const photo = target.closest('[data-dw-as-media]');
  if (photo) {
    event.preventDefault();
    openPhoto(photo);
    return;
  }
  const button = target.closest('[data-dw-as-act]');
  if (!button) return;
  event.preventDefault();
  void act(button.getAttribute('data-dw-as-act') || '', button);
}

function onClick(event: Event): void {
  const { target } = event;
  if (!(target instanceof Element)) return;
  const closer = target.closest('[data-dw-as-start-close]');
  if (target.closest('[data-dw-as-start-open]')) openStart(event);
  else if (closer) closer.closest('[data-dw-as-start-form]')?.classList.add('d-none');
  else if (target.closest('#dw-as-card')) onCardClick(event, target);
}

function onSubmit(event: Event): void {
  const form = event.target instanceof Element ? event.target.closest('[data-dw-as-start-form]') : null;
  if (!form) return;
  event.preventDefault();
  const button = form.querySelector<HTMLButtonElement>('button[type="submit"]');
  if (button && !button.disabled) void start(form, button);
}

export function startAsCard(): void {
  document.addEventListener('click', onClick);
  document.addEventListener('submit', onSubmit);
}
