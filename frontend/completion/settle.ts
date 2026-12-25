/** 비용 청구 창. 창의 틀은 템플릿에 있고 여기서는 열고, 채우고, 보낸다. */
import { hideModal, showModal } from '../shell/shared-scripts';

/** 부서를 고르면 그 부서 사람까지 고를 수 있는 곳. */
const TEAMS_WITH_MEMBERS = ['SALES', 'DRAWING', 'PRODUCTION', 'CONSTRUCTION'];
const TEAM_ONLY_OPTION = '<option value="">부서만</option>';

function field<T extends HTMLElement = HTMLInputElement>(name: string): T | null {
  return document.getElementById(`erp-settlement-${name}`) as T | null;
}

function valueOf(name: string): string {
  return field(name)?.value || '';
}

function setValue(name: string, value: string): void {
  const input = field(name);
  if (input) input.value = value;
}

export function openSettlement(orderId: string | null): void {
  const modal = field<HTMLElement>('modal');
  if (!modal || !field('order-id') || !orderId) return;
  bindOnce(modal);
  setValue('order-id', orderId);
  setValue('department', '');
  setValue('amount', '');
  setValue('reason', '');
  hideMembers();
  showModal(modal);
}

function hideMembers(): void {
  const select = field<HTMLSelectElement>('charge-to-user');
  if (select) select.innerHTML = TEAM_ONLY_OPTION;
  field<HTMLElement>('charge-to-wrapper')?.classList.add('d-none');
}

/** 창은 여러 번 열리므로 처음 한 번만 단추를 잇는다. */
function bindOnce(modal: HTMLElement): void {
  if (modal.dataset.cmpBound === '1') return;
  modal.dataset.cmpBound = '1';
  field('department')?.addEventListener('change', onTeamChange);
  const button = field<HTMLButtonElement>('submit');
  button?.addEventListener('click', () => { void submit(modal, button); });
}

function onTeamChange(): void {
  const team = valueOf('department').trim();
  if (!TEAMS_WITH_MEMBERS.includes(team)) {
    hideMembers();
    return;
  }
  field<HTMLElement>('charge-to-wrapper')?.classList.remove('d-none');
  void loadMembers(team);
}

async function loadMembers(team: string): Promise<void> {
  const select = field<HTMLSelectElement>('charge-to-user');
  if (!select) return;
  select.innerHTML = TEAM_ONLY_OPTION;
  try {
    const response = await fetch(`/erp/api/users?team=${encodeURIComponent(team)}`, { credentials: 'same-origin' });
    const result = await response.json();
    if (!result.success || !Array.isArray(result.users)) return;
    for (const { id, name } of result.users as { id: number; name?: string }[]) {
      select.add(new Option(name || `#${id}`, String(id)));
    }
  } catch (error) {
    console.error('settlement team members load error', error);
  }
}

async function submit(modal: HTMLElement, button: HTMLButtonElement): Promise<void> {
  const orderId = valueOf('order-id');
  const department = valueOf('department');
  const amount = valueOf('amount');
  const reason = valueOf('reason').trim();
  if (!orderId || !department || !amount || !reason) {
    alert('귀속 부서, 금액, 사유를 모두 입력해주세요.');
    return;
  }
  const member = valueOf('charge-to-user');
  const chargeTo = /^\d+$/.test(member) ? { charge_to_user_id: parseInt(member, 10) } : {};
  button.disabled = true;
  try {
    const error = await sendCharge(orderId, {
      department, amount: -Math.abs(parseInt(amount, 10) || 0), reason, ...chargeTo,
    });
    if (error) {
      alert(error);
      return;
    }
    hideModal(modal);
    alert('비용 청구가 등록되었습니다.');
    setValue('order-id', '');
  } catch (error) {
    console.error(error);
    alert('요청 중 오류가 발생했습니다.');
  } finally {
    button.disabled = false;
  }
}

interface Charge {
  department: string;
  /** 청구하는 돈이라 늘 0 이하로 보낸다. */
  amount: number;
  reason: string;
  charge_to_user_id?: number;
}

/** 서버가 거절하면 보여 줄 글을, 저장되면 빈 글자를 돌려준다. */
async function sendCharge(orderId: string, charge: Charge): Promise<string> {
  const response = await fetch(`/api/orders/${orderId}/settlement/issue`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(charge),
  });
  const result = await response.json();
  return result.success ? '' : result.message || '등록에 실패했습니다.';
}
