/** 주문 상세의 '담당' 카드. 실측 · 도면 · 시공을 누가 맡았는지 보여 준다. */
import { page } from './detail-files';

type Person = string | number | { id?: number | string | null; name?: string | null } | null | undefined;
type ManagerValue = { name?: string | null; names?: unknown } | string | null | undefined;

/** 주문 내용. 담당자를 찾을 때 읽는 칸만 적는다. */
interface OrderPeople {
  assignments?: { sales_assignee_user_ids?: unknown; drawing_assignee_user_ids?: unknown } | null;
  shipment?: {
    drawing_manager?: string | null;
    drawing_managers?: unknown;
    construction_workers?: Person[] | string | null;
    construction_worker?: Person[] | string | null;
  } | null;
  parties?: { manager?: ManagerValue } | null;
  drawing_assignees?: unknown;
}

export interface RoleAssignees {
  measurement_assignee?: string | null;
  drawing_assignee?: string | null;
  construction_assignee?: string | null;
}

const listOf = <T>(value: unknown): T[] => (Array.isArray(value) ? value as T[] : []);
const trimmed = (names: unknown[]): string[] => names.map((name) => String(name || '').trim()).filter(Boolean);
const joined = (names: unknown[]): string => trimmed(names).join(', ') || '-';
const numbersIn = (ids: unknown[]): number[] => ids.map(Number).filter(Number.isFinite);
/** 번호만 알고 이름을 모를 때는 몇 명인지만 보여 준다. */
const headCount = (ids: number[]): string[] => (ids.length ? [`${ids.length}명 지정`] : []);

function workerName(worker: Person): string {
  if (worker === null || worker === undefined) return '';
  return String(typeof worker === 'object' ? worker.name || '' : worker).trim();
}

export function erpNormalizeConstructionWorkerNames(value: Person[] | string | null | undefined): string[] {
  if (!value) return [];
  const names = (Array.isArray(value) ? value : String(value).split(/[,，、]/)).map(workerName).filter(Boolean);
  return [...new Set(names)];
}

/** 담당자 모두의 이름. 대표 한 사람이 명단에도 있으면 대표를 맨 앞에 두고 명단을 쓴다. 아니면 대표 칸에 적힌 이름만 쓴다. */
function managerNames(manager: ManagerValue): unknown[] {
  const saved: { name?: string | null; names?: unknown } = manager && typeof manager === 'object' ? manager : { name: manager };
  const written = trimmed(String(saved.name || '').split(/[,/\n]/));
  const [first] = written;
  const names = listOf<unknown>(saved.names);
  if (written.length !== 1 || !names.includes(first)) return written;
  return [first, ...names.filter((name) => name !== first)];
}

function measurementNames(sd: OrderPeople): unknown[] {
  const chosen = headCount(numbersIn(listOf(sd.assignments?.sales_assignee_user_ids)));
  return chosen.length ? chosen : managerNames(sd.parties?.manager).filter((name) => name !== '-');
}

/** 고른 사람의 이름, 고른 사람의 수, 출고 칸에 적은 이름 차례로 찾는다. */
function drawingNames(sd: OrderPeople): unknown[] {
  const people = listOf<{ id?: unknown; name?: unknown } | null>(sd.drawing_assignees);
  const names = people.map((person) => person?.name).filter(Boolean);
  if (names.length) return names;
  // 이름을 모르면 번호로 센다. 숫자로 읽히지 않는 것은 뺀다.
  const ids = numbersIn([...people.map((person) => (person ? person.id : person)), ...listOf(sd.assignments?.drawing_assignee_user_ids)]);
  if (ids.length) return headCount(ids);
  const manager = String(sd.shipment?.drawing_manager || '').trim();
  return manager ? [manager] : listOf(sd.shipment?.drawing_managers);
}

/** 서버가 담당자를 함께 보냈으면 그것을 쓰고, 아니면 주문 내용에서 찾는다. */
export function resolveOrderRoleAssignees(
  structured: (OrderPeople & { structured_data?: OrderPeople | null }) | null | undefined,
  preloadedPayload?: { role_assignees?: RoleAssignees | null } | null,
): RoleAssignees {
  const sent = preloadedPayload?.role_assignees;
  if (sent && typeof sent === 'object') return sent;
  const sd = structured?.structured_data || structured || {};
  return {
    measurement_assignee: joined(measurementNames(sd)),
    drawing_assignee: joined(drawingNames(sd)),
    construction_assignee: joined(erpNormalizeConstructionWorkerNames(sd.shipment?.construction_workers || sd.shipment?.construction_worker)),
  };
}

const MARKS: Record<string, string> = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const escapedHere = (text: unknown): string => String(text || '').replace(/[&<>"']/g, (mark) => MARKS[mark] ?? mark);

export function buildOrderRoleAssigneesHtml(roleAssignees: RoleAssignees | null | undefined): string {
  const roles = roleAssignees || {};
  const escape = typeof page.escapeHtml === 'function' ? page.escapeHtml : escapedHere;
  const line = (label: string, name: string | null | undefined, gap: string): string =>
    `<div class="${gap}"><strong class="erp-detail-label">${label}:</strong> <span class="erp-detail-value">${escape(name || '-')}</span></div>`;
  return '<div class="col-12"><div class="card"><div class="card-body">'
    + '<h5 class="card-title fw-bold"><i class="fas fa-user-tag text-primary"></i> 담당</h5><div class="erp-detail-text">'
    + line('실측 담당', roles.measurement_assignee, 'mb-3')
    + line('도면 담당', roles.drawing_assignee, 'mb-3')
    + line('시공 담당', roles.construction_assignee, 'mb-0')
    + '</div></div></div></div>';
}
