/** 도면을 그릴 사람을 정하는 창. */
import { loadOrderDetail } from './detail';
import { needed } from './needed';
import type { OrderId } from './types';

interface DrawingUser {
  id?: unknown;
  name?: string | null;
  team?: string | null;
}

type Users = (DrawingUser | null)[];

let currentAssignOrderId: OrderId | null = null;
let drawingUsersCache: Users | null = null;

function draftsmanRow(id: number, user: DrawingUser, name: string, checked: boolean): HTMLElement {
  const row = document.createElement('label');
  row.className = 'list-group-item d-flex gap-2';
  const input = document.createElement('input');
  input.className = 'form-check-input flex-shrink-0';
  input.type = 'checkbox';
  input.value = String(id);
  input.name = name;
  if (checked) input.checked = true;
  const strong = document.createElement('strong');
  strong.textContent = user.name || '';
  const small = document.createElement('small');
  small.className = 'text-muted ms-1';
  small.textContent = `(${user.team || ''})`;
  const text = document.createElement('span');
  text.append(strong, document.createTextNode(' '), small);
  row.append(input, text);
  return row;
}

/** 이름과 팀은 직원이 스스로 고칠 수 있는 글이라 HTML 로 넣지 않는다. */
function renderErpDraftsmanCheckboxList(listEl: HTMLElement, users: Users, checkboxName: string, checkedIds: unknown[]): void {
  listEl.textContent = '';
  for (const user of users) {
    const id = Number(user?.id);
    if (user && Number.isInteger(id)) listEl.appendChild(draftsmanRow(id, user, checkboxName, checkedIds.includes(user.id)));
  }
}

/** 도면팀 사람들. 한 번 받으면 새로고침할 때까지 다시 받지 않는다. */
async function loadDrawingUsers(): Promise<Users> {
  if (!drawingUsersCache) {
    const res = await fetch('/erp/api/users?team=DRAWING');
    const data = (await res.json()) as { success?: boolean; users?: Users | null };
    if (data.success) drawingUsersCache = data.users ?? null;
  }
  return drawingUsersCache || [];
}

/** 이미 정해 둔 사람. 못 받으면 아무도 고르지 않은 채로 보인다. */
async function assignedIds(orderId: OrderId): Promise<unknown[]> {
  try {
    const res = await fetch(`/api/orders/${orderId}/structured`);
    if (!res.ok) return [];
    const data = (await res.json()) as {
      success?: boolean;
      structured_data?: { assignments?: { drawing_assignee_user_ids?: unknown[] | null } | null } | null;
    };
    return (data.success && data.structured_data?.assignments?.drawing_assignee_user_ids) || [];
  } catch (e) {
    console.error('Failed to fetch current assignees:', e);
    return [];
  }
}

export async function openDraftsmanAssignModal(orderId: OrderId): Promise<void> {
  currentAssignOrderId = orderId;
  const modalEl = needed(document.getElementById('erpDraftsmanAssignModal'), 'erpDraftsmanAssignModal');
  const found = document.getElementById('erp-draftsman-list');
  const Modal = needed(window.bootstrap?.Modal, 'bootstrap');
  needed(Modal.getOrCreateInstance?.(modalEl), 'bootstrap').show();

  let users: Users;
  try {
    users = await loadDrawingUsers();
  } catch (e) {
    console.error(e);
    needed(found, 'erp-draftsman-list').innerHTML = '<div class="text-danger">사용자 목록 로드 실패</div>';
    return;
  }
  const checkedIds = await assignedIds(orderId);
  const listEl = needed(found, 'erp-draftsman-list');
  if (users.length === 0) listEl.innerHTML = '<div class="text-muted text-center">도면팀 사용자가 없습니다.</div>';
  else renderErpDraftsmanCheckboxList(listEl, users, 'draftsman_user', checkedIds);
}

async function saveAssignees(orderId: OrderId, userIds: number[]): Promise<void> {
  const res = await fetch(`/api/orders/${orderId}/assign-draftsman`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ user_ids: userIds }),
  });
  const data = (await res.json()) as { success?: boolean; message?: string };
  if (!data.success) {
    alert('오류: ' + data.message);
    return;
  }
  alert(data.message);
  const modalEl = needed(document.getElementById('erpDraftsmanAssignModal'), 'erpDraftsmanAssignModal');
  needed(window.bootstrap?.Modal?.getInstance(modalEl), 'erpDraftsmanAssignModal').hide();
  void loadOrderDetail(currentAssignOrderId ?? orderId);
}

export async function saveDraftsmanAssignment(): Promise<void> {
  if (!currentAssignOrderId) return;
  const checked = document.querySelectorAll<HTMLInputElement>('input[name="draftsman_user"]:checked');
  const userIds = Array.from(checked).map((one) => parseInt(one.value, 10));
  if (userIds.length === 0) {
    alert('최소 한 명 이상의 담당자를 선택해주세요.');
    return;
  }
  try {
    await saveAssignees(currentAssignOrderId, userIds);
  } catch (e) {
    console.error(e);
    alert('저장 중 오류가 발생했습니다.');
  }
}
