/** 도면 담당자를 바꾸는 창. */
import { reasonText } from '../../shell/api';
import { showModal } from '../../shell/shared-scripts';
import { notify } from './notice';
import { byId, checkedValues, type Detail } from './page';
import { postJson } from './upload';

interface Member {
  id: number;
  name?: string;
  team?: string;
}

const MODAL = 'detailAssignModal';
/** 안내 글을 읽을 틈을 두고 화면을 새로 읽는다. */
const RELOAD_AFTER = 800;

/** 도면팀 직원. 창을 다시 열 때 또 받지 않는다. */
let members: Member[] | null = null;

function memberRow({ id, name, team }: Member, isChosen: boolean): HTMLElement {
  const label = document.createElement('label');
  label.className = 'list-group-item d-flex gap-2';
  const box = document.createElement('input');
  box.className = 'form-check-input flex-shrink-0';
  box.type = 'checkbox';
  box.value = String(Number(id));
  box.name = 'detail_draftsman_user';
  box.checked = isChosen;
  const strong = document.createElement('strong');
  strong.textContent = name || '';
  const small = document.createElement('small');
  small.className = 'text-muted ms-1';
  small.textContent = `(${team || ''})`;
  const words = document.createElement('span');
  words.append(strong, ' ', small);
  label.append(box, words);
  return label;
}

async function loadMembers(): Promise<Member[] | null> {
  const response = await fetch('/erp/api/users?team=DRAWING');
  const answer = await response.json() as { success?: boolean; users?: Member[] };
  return answer.success ? answer.users ?? null : null;
}

export async function openAssign({ assigneeIds }: Detail): Promise<void> {
  const modal = byId(MODAL);
  const list = byId('detail-draftsman-list');
  if (!modal || !list) return;
  showModal(modal);
  try {
    members ??= await loadMembers();
  } catch (error) {
    console.error(error);
    list.innerHTML = '<div class="text-danger">사용자 목록 로드 실패</div>';
    return;
  }
  if (!members?.length) {
    list.innerHTML = '<div class="text-muted text-center">도면팀 사용자가 없습니다.</div>';
    return;
  }
  list.textContent = '';
  list.append(...members.filter((member) => Number.isInteger(Number(member?.id))).map((member) => memberRow(member, assigneeIds.includes(member.id))));
}

/** 저장하는 사이 다른 화면으로 갔으면 닫을 창이 없다. 그때는 오류를 던져 그 화면을 새로 읽지 않는다. */
function closeModal(): void {
  const element = byId(MODAL);
  const modal = element && window.bootstrap?.Modal?.getInstance(element);
  if (!modal) throw new Error('담당자 창이 닫혀 있습니다.');
  modal.hide();
}

export async function saveAssign({ orderId }: Detail): Promise<void> {
  const ids = checkedValues('input[name="detail_draftsman_user"]').map((value) => parseInt(value, 10));
  if (!ids.length) {
    notify('최소 한 명 이상의 담당자를 선택해주세요.', 'error');
    return;
  }
  try {
    const response = await postJson(`/api/orders/${orderId}/assign-draftsman`, { user_ids: ids });
    const { success, message } = await response.json() as { success?: boolean; message?: unknown };
    if (!success) {
      notify(reasonText(message) || '저장 실패', 'error');
      return;
    }
    notify(reasonText(message), 'success');
    closeModal();
    setTimeout(() => window.location.reload(), RELOAD_AFTER);
  } catch (error) {
    console.error(error);
    notify('저장 중 오류가 발생했습니다.', 'error');
  }
}
