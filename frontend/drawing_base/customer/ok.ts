/**
 * '고객컨펌 완료' 창과 [생산으로 넘기기] 확인 창.
 *
 * 확정은 고객컨펌 완료까지만 하고, 생산으로 넘기는 것은 따로 부탁한다. 최종 도면이 덜 올라왔으면 서버 글(남은 장 수가 들어 있다)을 창 안에 그대로 보인다.
 */
import { offer } from '../../shell/hub';
import { toast } from '../../shell/shared-scripts';
import { type Answer, type Refusal, attr, newKey, openerOf, postJson, q, reasonOf, setDisabled, show, startOnce, targetOf, typed } from './dom';
import { finished, waiting } from './signal';

interface Approval extends Refusal {
  code?: string;
  auto_transitioned?: unknown;
  next_stage?: unknown;
  all_approved?: boolean;
  missing_teams?: string[];
  /** 협력사 주문이면 발주방에 보낸 결과 한 줄. */
  push_note?: string;
}

type Handed = { ok: true; text: string } | { ok: false; text: string; code: string };

declare global {
  interface Window {
    fomsDrawingRevisionExtras?: () => object;
  }
}

const OK_ID = 'dwCustomerOkModal';
const HANDOVER_ID = 'dwHandoverModal';
const PENDING = 'FINAL_DRAWING_PENDING';
const LEFT_AS_IS = 'LEFT_AS_IS';
const DONE_TEXT = '고객컨펌을 마쳤어요. 도면팀이 최종 도면을 올리고 생산으로 넘겨요.';
let busy = false;

function stayUrl(orderId: string): string {
  return `/erp/drawing-workbench/${encodeURIComponent(orderId)}?tab=timeline`;
}

function approvedText(data: Approval): string {
  if (data.auto_transitioned || data.next_stage) return ['생산으로 넘겼어요', data.push_note].filter(Boolean).join('. ');
  if (data.all_approved !== false) return '고객 컨펌을 승인했어요';
  const teams = Array.isArray(data.missing_teams) ? data.missing_teams.join(', ') : '';
  return `승인 기록됨 · 남은 팀: ${teams || '-'}`;
}

function readApproval(answer: Answer<Approval>): Handed {
  const data = answer.data ?? {};
  if (answer.status === 409 && data.code === 'ALREADY_TRANSITIONED') return { ok: true, text: '이미 생산으로 넘어갔어요' };
  if (data.success) return { ok: true, text: approvedText(data) };
  if (data.left_as_is) return { ok: false, code: LEFT_AS_IS, text: '' };
  return { ok: false, code: String(data.code || ''), text: reasonOf(answer) };
}

/** 고객컨펌 단계를 승인한다. 곧 생산으로 넘기는 일이다. */
async function approve(orderId: string): Promise<Handed> {
  return readApproval(await postJson<Approval>(`/api/orders/${encodeURIComponent(orderId)}/quest/approve`, { idempotency_key: newKey('dwok') }));
}

function okMode(root: Element, opener: Element | null): string {
  const mode = attr(opener, 'data-customer-ok-mode') || attr(root, 'data-mode');
  return mode === 'no_customer' ? 'no_customer' : 'customer';
}

function resetOk(root: Element, opener: Element | null): void {
  busy = false;
  root.setAttribute('data-mode', okMode(root, opener));
  const title = q(root, '[data-ok-title]');
  if (title) title.textContent = '고객컨펌 완료';
  const note = q<HTMLTextAreaElement>(root, '#dw-ok-note');
  if (note) note.value = '';
  setDisabled(q<HTMLButtonElement>(root, '[data-ok-submit]'), false);
  show(q(root, '[data-ok-error]'), '');
  window.fomsDrawingOkScope?.reset(root);
}

async function confirmReceipt(root: Element, picks: object): Promise<Answer<Refusal>> {
  waiting(root, true);
  const answer = await postJson<Refusal>(`/api/orders/${encodeURIComponent(attr(root, 'data-order-id'))}/confirm-drawing-receipt`, {
    customer_ok: attr(root, 'data-mode') === 'customer',
    customer_ok_note: typed(root, '#dw-ok-note').slice(0, 200) || null,
    ...picks,
  });
  waiting(root, false);
  return answer;
}

async function submitOk(root: Element | null): Promise<void> {
  if (busy || !root) return;
  const button = q<HTMLButtonElement>(root, '[data-ok-submit]');
  const errorLine = q(root, '[data-ok-error]');
  const picks = window.fomsDrawingOkScope?.collect(root) ?? { body: {} };
  if ('error' in picks) {
    show(errorLine, picks.error);
    return;
  }
  busy = true;
  setDisabled(button, true);
  show(errorLine, '');
  const answer = await confirmReceipt(root, picks.body);
  if (!answer.data?.success) {
    show(errorLine, answer.data?.left_as_is ? '' : `확정하지 못했어요 — ${reasonOf(answer)}`);
    // 그새 다른 주문의 창으로 갈아 끼웠으면 새 창의 잠금은 풀지 않는다.
    if (document.getElementById(OK_ID) === root) busy = false;
    setDisabled(button, false);
    return;
  }
  const orderId = attr(root, 'data-order-id');
  if (finished(root, { orderId, dialog: 'ok', message: DONE_TEXT })) return;
  toast(DONE_TEXT);
  window.location.href = stayUrl(orderId);
}

function failText(result: { text: string; code: string }): string {
  return [PENDING, LEFT_AS_IS].includes(result.code) ? result.text : `생산으로 넘기지 못했어요 — ${result.text}`;
}

/** 확인 창을 연다. 창이나 부트스트랩이 없으면 거짓이다. */
function openHandover(root: Element | null): boolean {
  const Modal = window.bootstrap?.Modal;
  if (!root || typeof Modal?.getOrCreateInstance !== 'function') return false;
  busy = false;
  setDisabled(q<HTMLButtonElement>(root, '[data-handover-submit]'), false);
  show(q(root, '[data-handover-error]'), '');
  Modal.getOrCreateInstance(root).show();
  return true;
}

async function submitHandover(root: Element | null): Promise<void> {
  if (busy || !root) return;
  const orderId = attr(root, 'data-order-id');
  const button = q<HTMLButtonElement>(root, '[data-handover-submit]');
  const errorLine = q(root, '[data-handover-error]');
  busy = true;
  setDisabled(button, true);
  show(errorLine, '');
  const result = await approve(orderId);
  if (!result.ok) {
    show(errorLine, failText(result));
    busy = false;
    setDisabled(button, false);
    return;
  }
  toast(result.text);
  window.location.href = stayUrl(orderId);
}

/** 바의 [생산으로 넘기기]. 확인 창이 없을 때만 브라우저 확인창으로 묻는다. */
async function approveFromBar(button: HTMLButtonElement): Promise<void> {
  if (button.disabled || openHandover(document.getElementById(HANDOVER_ID))) return;
  if (!window.confirm('최종 도면을 다 올렸나요? 생산으로 넘기면 영업 담당에게 알림이 가요.')) return;
  const orderId = attr(button, 'data-order-id');
  button.disabled = true;
  const result = await approve(orderId);
  if (!result.ok) {
    if (result.code !== LEFT_AS_IS) window.alert(failText(result));
    button.disabled = false;
    return;
  }
  toast(result.text);
  window.location.href = stayUrl(orderId);
}

function onOpen(event: Event): void {
  const root = targetOf(event);
  if (root?.id === OK_ID) resetOk(root, openerOf(event));
}

function onClick(event: Event): void {
  const target = targetOf(event);
  const approveButton = target?.closest<HTMLButtonElement>('[data-customer-approve]');
  if (target?.closest('[data-ok-submit]')) void submitOk(document.getElementById(OK_ID));
  else if (target?.closest('[data-handover-submit]')) void submitHandover(document.getElementById(HANDOVER_ID));
  else if (approveButton) void approveFromBar(approveButton);
  else return;
  event.preventDefault();
}

export function startOk(): void {
  startOnce('__FOMS_DRAWING_CUSTOMER_OK_BOUND', () => {
    // 수정 요청을 보내는 쪽이 이 이름을 부른다. 더할 값이 없어 늘 빈 묶음을 준다.
    offer('fomsDrawingRevisionExtras', () => ({}), { forOldScripts: true });
    document.addEventListener('show.bs.modal', onOpen);
    document.addEventListener('click', onClick);
  });
}
