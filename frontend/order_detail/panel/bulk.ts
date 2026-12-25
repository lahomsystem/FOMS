/** 목록에서 주문을 여럿 골라 한꺼번에 상태를 바꾸거나 복사한다. */
import { ask } from '../../shell/hub';
import { copyPicked } from './bulk-copy';
import { postJson } from './post';

interface PickedOrder {
  orderId: string;
  fromStage: string;
}

/** 단계 바꾸기 창(다른 구역이 내놓는다). 까닭을 받아야 하는 주문이 섞여 있으면 참을 주고 스스로 처리한다. */
interface StageOverride {
  interceptBulkStatusChange?: (orders: PickedOrder[], status: string, handlers: {
    applyNormal(orderIds: string[]): void;
    onDone(): void;
  }) => boolean;
}

interface BulkAnswer {
  success?: boolean;
  message?: string;
  blocked_override_required?: number[];
  blocked_command_required?: number[];
  blocked_steps_incomplete?: number[];
  blocked_as_orders?: { order_id: number }[];
}

/** 주문을 고르면 나타나는 막대와 목록. */
interface BulkBar {
  grid: HTMLElement;
  bar: HTMLElement;
  count: HTMLElement;
  status: HTMLSelectElement;
  apply: HTMLButtonElement;
  all: HTMLInputElement | null;
}

const CHECK = '.erp-grid-order-check';

function pickedOrders(grid: HTMLElement): PickedOrder[] {
  return [...grid.querySelectorAll(`${CHECK}:checked`)].map((check) => {
    const row = check.closest('tr');
    const read = (name: string): string => check.getAttribute(name) || row?.getAttribute(name) || '';
    return { orderId: read('data-order-id'), fromStage: read('data-stage') };
  }).filter((order) => order.orderId);
}

function showPickedCount({ grid, bar, count, all }: BulkBar): void {
  const picked = grid.querySelectorAll(`${CHECK}:checked`).length;
  count.textContent = String(picked);
  bar.classList.toggle('d-none', picked === 0);
  bar.classList.toggle('d-flex', picked > 0);
  if (all) all.checked = picked > 0 && grid.querySelectorAll(CHECK).length === picked;
}

/** 체크 칸이 작아 그 칸의 빈 곳을 눌러도 골라지게 한다. */
function toggleByCell(bulk: BulkBar, target: Element): void {
  if (target.closest(`${CHECK}, a, button, select, textarea, label`)) return;
  const check = target.closest('td[data-label="경보"]')?.querySelector<HTMLInputElement>(CHECK);
  if (!check) return;
  check.checked = !check.checked;
  showPickedCount(bulk);
}

function wirePicking(bulk: BulkBar): void {
  const { grid, all } = bulk;
  all?.addEventListener('change', () => {
    grid.querySelectorAll<HTMLInputElement>(CHECK).forEach((check) => { check.checked = all.checked; });
    showPickedCount(bulk);
  });
  grid.addEventListener('change', ({ target }) => {
    if (target instanceof Element && target.matches(CHECK)) showPickedCount(bulk);
  });
  grid.addEventListener('click', ({ target }) => {
    if (target instanceof Element) toggleByCell(bulk, target);
  });
}

/** 일부만 막혀도 바꾸지 않은 주문을 알린다. 말없이 넘기면 왜 그대로인지 알 수 없다. */
function tellBlocked(answer: BulkAnswer): void {
  const { blocked_override_required: needReason, blocked_command_required: needButton } = answer;
  const { blocked_steps_incomplete: needSteps, blocked_as_orders: inService } = answer;
  if (needReason?.length) alert(`${answer.message || ''}\n차단 ID: ${needReason.join(', ')}`);
  if (needButton?.length) {
    alert(`전용 버튼(고객컨펌 완료 / 생산으로 넘기기)으로만 넘길 수 있어 바꾸지 않은 주문 ${needButton.length}건: #${needButton.join(', #')}`);
  }
  if (needSteps?.length) {
    alert(`검수까지 끝나지 않아 바꾸지 않은 주문 ${needSteps.length}건: #${needSteps.join(', #')}\n공정(재단 · 조립 · 검수)을 먼저 체크해 주세요.`);
  }
  if (inService?.length) {
    alert(`AS 상태라 제외한 주문 ${inService.length}건: ${inService.map((order) => `#${order.order_id}`).join(', ')}\nAS 대시보드에서 사라지지 않도록 제외했습니다. 필요하면 주문별로 변경하세요.`);
  }
}

async function saveStatus(orderIds: string[], status: string, apply: HTMLButtonElement): Promise<void> {
  try {
    const { data } = await postJson<BulkAnswer>('/api/bulk_update_order_status', { order_ids: orderIds, status });
    if (data.success) {
      tellBlocked(data);
      window.location.reload();
    } else {
      alert(data.message || '상태 변경에 실패했습니다.');
    }
  } catch {
    alert('요청 중 오류가 발생했습니다.');
  } finally {
    apply.disabled = false;
  }
}

function changeStatus({ grid, status: select, apply }: BulkBar): void {
  const status = select.value.trim();
  if (!status) {
    alert('변경할 상태를 선택하세요.');
    return;
  }
  const orders = pickedOrders(grid);
  if (orders.length === 0) {
    alert('주문을 선택하세요.');
    return;
  }
  apply.disabled = true;
  const taken = ask<StageOverride>('FOMS_STAGE_OVERRIDE')?.interceptBulkStatusChange?.(orders, status, {
    applyNormal: (orderIds) => { void saveStatus(orderIds, status, apply); },
    onDone: () => { apply.disabled = false; }
  });
  if (!taken) void saveStatus(orders.map((order) => order.orderId), status, apply);
}

function findBulkBar(): BulkBar | null {
  const grid = document.getElementById('erp-grid');
  const bar = document.getElementById('erp-grid-bulk-bar');
  const count = document.getElementById('erp-grid-selected-count');
  const status = document.querySelector<HTMLSelectElement>('#erp-grid-bulk-status');
  const apply = document.querySelector<HTMLButtonElement>('#erp-grid-bulk-apply');
  if (!grid || !bar || !count || !status || !apply) return null;
  return { grid, bar, count, status, apply, all: document.querySelector<HTMLInputElement>('#erp-grid-select-all') };
}

/** 고칠 권한이 없는 사람의 화면에는 막대가 없다. */
export function wireBulkBar(): void {
  const bulk = findBulkBar();
  if (!bulk) return;
  wirePicking(bulk);
  const { grid, apply } = bulk;
  if (apply.getAttribute('data-bound') !== '1') {
    apply.setAttribute('data-bound', '1');
    apply.addEventListener('click', () => changeStatus(bulk));
  }
  const copy = document.querySelector<HTMLButtonElement>('#erp-grid-copy-selected');
  copy?.addEventListener('click', () => { void copyPicked(copy, pickedOrders(grid).map((order) => order.orderId)); });
}
