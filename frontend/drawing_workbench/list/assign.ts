/** 도면 담당을 정하는 창 둘. 하나는 고른 주문 모두에, 하나는 주문 하나에 정한다. */
import { reasonText } from '../../shell/api';
import { html, setHtml } from '../../shell/html';
import { showModal } from '../../shell/shared-scripts';
import { getSelectedOrderIds } from './pick-rows';

const BATCH_MODAL = 'batchAssignModal';
const SINGLE_MODAL = 'singleAssignModal';
const BATCH_BOX = 'batch_draftsman_user';
const SINGLE_BOX = 'single_draftsman_user';

interface User {
  id: number;
  name?: string | null;
  team?: string | null;
}

interface UsersAnswer {
  success?: boolean;
  users?: User[];
}

interface StructuredAnswer {
  success?: boolean;
  structured_data?: { assignments?: { drawing_assignee_user_ids?: number[] | null } | null } | null;
}

interface SaveAnswer {
  success?: boolean;
  message?: unknown;
}

interface Save {
  url: string;
  body: object;
  modalId: string;
  /** 서버가 거절했을 때 보일 까닭. */
  refusal(message: unknown): string;
}

/** 한 번 받은 도면팀 목록. 목록 화면을 새로 열면 다시 받는다. */
let drawingUsersCache: User[] | null | undefined = null;
let singleAssignOrderId = 0;

/** 목록을 새로 열었을 때 부른다. */
export function forgetDraftsmen(): void { drawingUsersCache = null; }

function draftsmanRow(user: User, uid: number, checkboxName: string, checked: boolean): HTMLElement {
  const label = document.createElement('label');
  label.className = 'list-group-item d-flex gap-2';
  setHtml(label, html`<input class="form-check-input flex-shrink-0" type="checkbox" value="${uid}" name="${checkboxName}"><span><strong>${user.name}</strong> <small class="text-muted ms-1">(${user.team})</small></span>`);
  if (checked) label.querySelector('input')!.checked = true;
  return label;
}

/** 이름과 팀은 직원이 스스로 고칠 수 있는 글이라 늘 글자로만 넣는다. 번호가 정수가 아닌 줄은 뺀다. */
function renderDraftsmanCheckboxList(listEl: HTMLElement, users: readonly User[], checkboxName: string, checkedIds: readonly number[]): void {
  listEl.textContent = '';
  users.forEach((user) => {
    const uid = Number(user.id);
    if (Number.isInteger(uid)) listEl.appendChild(draftsmanRow(user, uid, checkboxName, checkedIds.includes(user.id)));
  });
}

/** 도면팀 목록을 창에 채운다. 못 받으면 못 받았다고 적는다. */
async function fillList(listEl: HTMLElement, checkboxName: string, checkedIds: readonly number[]): Promise<void> {
  if (!drawingUsersCache) {
    try {
      const res = await fetch('/erp/api/users?team=DRAWING');
      const data = await res.json() as UsersAnswer;
      if (data.success) drawingUsersCache = data.users;
    } catch (e) {
      console.error(e);
      setHtml(listEl, html`<div class="text-danger">사용자 목록 로드 실패</div>`);
      return;
    }
  }
  const users = drawingUsersCache || [];
  if (users.length === 0) setHtml(listEl, html`<div class="text-muted text-center">도면팀 사용자가 없습니다.</div>`);
  else renderDraftsmanCheckboxList(listEl, users, checkboxName, checkedIds);
}

/** 창을 띄우고 목록이 들어갈 자리를 돌려준다. 창이 없는 화면이면 null 이다. */
function openModal(modalId: string, listId: string, loading: boolean): HTMLElement | null {
  const modalEl = document.getElementById(modalId);
  const listEl = document.getElementById(listId);
  if (!modalEl || !listEl || !window.bootstrap) return null;
  if (loading) setHtml(listEl, html`<div class="text-center text-muted">로딩 중...</div>`);
  showModal(modalEl);
  return listEl;
}

export async function openBatchAssignModal(): Promise<void> {
  if (getSelectedOrderIds().length === 0) {
    window.alert('주문을 선택해주세요.');
    return;
  }
  const listEl = openModal(BATCH_MODAL, 'batch-draftsman-list', false);
  if (listEl) await fillList(listEl, BATCH_BOX, []);
}

/** 지금 이 주문을 맡은 사람들. 못 받아도 창은 쓸 수 있게 빈 목록을 돌려준다. */
async function currentAssignees(orderId: number): Promise<number[]> {
  try {
    const res = await fetch(`/api/orders/${orderId}/structured`);
    if (!res.ok) return [];
    const data = await res.json() as StructuredAnswer;
    return (data.success && data.structured_data?.assignments?.drawing_assignee_user_ids) || [];
  } catch (e) {
    console.error(e);
    return [];
  }
}

export async function openSingleAssignModal(orderId: number): Promise<void> {
  singleAssignOrderId = orderId;
  const listEl = openModal(SINGLE_MODAL, 'single-draftsman-list', true);
  if (listEl) await fillList(listEl, SINGLE_BOX, await currentAssignees(orderId));
}

function checkedUserIds(checkboxName: string): number[] {
  return Array.from(document.querySelectorAll<HTMLInputElement>(`input[name="${checkboxName}"]:checked`), (box) => parseInt(box.value, 10));
}

/** 저장하는 사이 다른 화면으로 갔으면 창이 없다. 그때는 여기서 오류가 나고, 부른 쪽이 저장 중 오류로 알린다. */
function closeModal(modalId: string): void {
  window.bootstrap!.Modal!.getInstance(document.getElementById(modalId)!)!.hide();
}

/** 저장하고 화면을 새로 읽는다. 목록이 새로 켜져 `signal` 로 거둔 저장은 아무것도 알리지 않는다. */
async function save({ url, body, modalId, refusal }: Save, signal: AbortSignal): Promise<void> {
  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: signal,
    });
    const data = await res.json() as SaveAnswer;
    if (!data.success) {
      window.alert('오류: ' + refusal(data.message));
      return;
    }
    window.alert(data.message);
    closeModal(modalId);
    window.location.reload();
  } catch (err) {
    if ((err as Error | null)?.name === 'AbortError') return;
    console.error(err);
    window.alert('저장 중 오류가 발생했습니다.');
  }
}

export async function saveBatchAssign(signal: AbortSignal): Promise<void> {
  const orderIds = getSelectedOrderIds();
  const userIds = checkedUserIds(BATCH_BOX);
  if (orderIds.length === 0) {
    window.alert('주문을 선택해주세요.');
    return;
  }
  if (userIds.length === 0) {
    window.alert('최소 한 명 이상의 담당자를 선택해주세요.');
    return;
  }
  if (!window.confirm('선택한 ' + orderIds.length + '건의 주문에 담당자를 일괄 지정하시겠습니까?')) return;
  await save({
    url: '/api/orders/batch-assign-draftsman',
    body: { order_ids: orderIds, user_ids: userIds },
    modalId: BATCH_MODAL,
    refusal: (message) => reasonText(message) || String(message),
  }, signal);
}

export async function saveSingleAssign(signal: AbortSignal): Promise<void> {
  if (!singleAssignOrderId) return;
  const userIds = checkedUserIds(SINGLE_BOX);
  if (userIds.length === 0) {
    window.alert('최소 한 명 이상의 담당자를 선택해주세요.');
    return;
  }
  await save({
    url: `/api/orders/${singleAssignOrderId}/assign-draftsman`,
    body: { user_ids: userIds },
    modalId: SINGLE_MODAL,
    refusal: (message) => reasonText(message) || '저장 실패',
  }, signal);
}
