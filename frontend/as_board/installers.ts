/** 시공자 이름 줄을 그리고 저장한다. */
import { findInOrderScopes, orderIdOf } from './orders';
import type { OrderAnswer } from './save-field';
import { saveOrderFieldDirect } from './save-field';
import { errorText, showFeedback } from './state';

interface WorkerName {
  name?: string;
  text?: string;
  value?: string;
}

interface ShipmentSettings {
  success?: boolean;
  message?: string;
  settings?: { construction_workers?: unknown[]; as_technicians?: unknown[] };
}

let asConstructionWorkerOptions: string[] = [];
let asConstructionWorkerOptionsLoaded = false;

/** 글(쉼표 · 줄바꿈)이나 목록에서 빈칸과 겹친 이름을 빼고 이름만 고른다. */
function normalizeAsConstructionWorkers(value: unknown): string[] {
  const rawValues: unknown[] = Array.isArray(value)
    ? value
    : String(value || '').replace(/\n/g, ',').split(',');
  const workers: string[] = [];
  rawValues.forEach((item) => {
    const named = item && typeof item === 'object' ? (item as WorkerName) : null;
    const rawName = named ? named.name || named.text || named.value || '' : item;
    const name = String(rawName || '').trim();
    if (name && !workers.includes(name)) workers.push(name);
  });
  return workers;
}

export function formatAsConstructionWorkers(value: unknown): string {
  return normalizeAsConstructionWorkers(value).join(', ');
}

function constructionWorkersEqual(a: string[], b: string[]): boolean {
  return a.length === b.length && a.every((value, index) => value === b[index]);
}

export function getConstructionWorkerList(node: Element | null): HTMLElement | null {
  return node ? node.closest<HTMLElement>('.as-construction-worker-list') : null;
}

function getConstructionWorkerListsForOrder(orderId: string): HTMLElement[] {
  return findInOrderScopes(orderId, '.as-construction-worker-list');
}

function getConstructionWorkerRows(list: Element): HTMLElement[] {
  return Array.from(list.querySelectorAll<HTMLElement>('.as-construction-worker-row'));
}

export function syncConstructionWorkerRowState(row: Element): void {
  const input = row.querySelector<HTMLInputElement>('.as-construction-worker-input');
  const view = row.querySelector('.as-construction-worker-view');
  const value = formatAsConstructionWorkers(input ? input.value : '');
  if (view) view.textContent = value;
  if (input) input.value = value;
  row.classList.toggle('has-value', !!value);
  row.classList.toggle('editing', !value);
}

function getConstructionWorkerValuesFromList(list: Element): string[] {
  return normalizeAsConstructionWorkers(
    getConstructionWorkerRows(list).map((row) => {
      const input = row.querySelector<HTMLInputElement>('.as-construction-worker-input');
      return input ? input.value : row.querySelector('.as-construction-worker-view')?.textContent;
    })
  );
}

const WORKER_ROW =
  '<span class="as-construction-worker-view"></span>' +
  '<div class="as-construction-worker-edit">' +
  '<input type="text" class="form-control form-control-sm as-construction-worker-input">' +
  '<div class="as-construction-worker-action-stack">' +
  '<button type="button" class="btn btn-sm btn-outline-secondary as-btn-load-saved-worker" title="저장된 값 불러오기"><i class="fas fa-list"></i></button>' +
  '<button type="button" class="btn btn-sm btn-outline-danger as-btn-remove-construction-worker" title="삭제">&times;</button>' +
  '</div></div>';

export function buildAsConstructionWorkerRow(list: HTMLElement, value: string, editing = false): HTMLLIElement {
  const name = formatAsConstructionWorkers(value);
  const li = document.createElement('li');
  li.className = 'as-construction-worker-row' + (name && !editing ? ' has-value' : ' editing');
  li.innerHTML = WORKER_ROW;
  const view = li.querySelector('.as-construction-worker-view');
  if (view) view.textContent = name;
  const input = li.querySelector('.as-construction-worker-input');
  Object.entries({
    'data-order-id': orderIdOf(list),
    'data-field': 'construction_workers',
    value: name,
    placeholder: list.dataset.placeholder || '시공자',
    ...(list.dataset.datalistId ? { list: list.dataset.datalistId } : {}),
    lang: 'ko',
  }).forEach(([attribute, text]) => input?.setAttribute(attribute, text));
  return li;
}

function setConstructionWorkerLists(orderId: string, workers: string[]): void {
  const savedText = workers.join(', ');
  getConstructionWorkerListsForOrder(orderId).forEach((list) => {
    getConstructionWorkerRows(list).forEach((row) => row.remove());
    const actionsRow = list.querySelector('.as-construction-worker-actions-row');
    workers.forEach((worker) => {
      list.insertBefore(buildAsConstructionWorkerRow(list, worker, false), actionsRow || null);
    });
    list.dataset.savedValue = savedText;
    list.classList.remove('show-add-actions');
  });
}

function updateConstructionWorkerDatalist(): void {
  const datalist = document.getElementById('datalist-construction-workers');
  if (!datalist) return;
  datalist.innerHTML = '';
  asConstructionWorkerOptions.forEach((name) => {
    const option = document.createElement('option');
    option.value = name;
    datalist.appendChild(option);
  });
}

export async function loadConstructionWorkerOptions(): Promise<string[]> {
  if (asConstructionWorkerOptionsLoaded) return asConstructionWorkerOptions;
  const res = await fetch('/api/erp/shipment-settings', { headers: { Accept: 'application/json' } });
  const data = (await res.json()) as ShipmentSettings;
  if (!data.success) {
    throw new Error(data.message || '저장된 시공자 목록을 불러오지 못했습니다.');
  }
  // AS 는 시공자와 AS 기사(출고 설정에 따로 둔 이름)가 다 갈 수 있다.
  asConstructionWorkerOptions = normalizeAsConstructionWorkers([
    ...(data.settings?.construction_workers || []),
    ...(data.settings?.as_technicians || []),
  ]);
  asConstructionWorkerOptionsLoaded = true;
  updateConstructionWorkerDatalist();
  return asConstructionWorkerOptions;
}

function setDisabled(lists: HTMLElement[], disabled: boolean): void {
  lists.forEach((list) => {
    list.querySelectorAll<HTMLInputElement | HTMLButtonElement>('input, button').forEach((el) => {
      el.disabled = disabled;
    });
  });
}

function agreesToChange(previousWorkers: string[], nextWorkers: string[]): boolean {
  if (!previousWorkers.length) return true;
  const nextLabel = nextWorkers.length ? nextWorkers.join(', ') : '공란';
  return window.confirm(
    `현재 출고 대시보드 시공자: ${previousWorkers.join(', ')}. ${nextLabel}(으)로 변경하시겠습니까?`,
  );
}

/** 서버가 저장했다고 알려 준 이름. 알려 주지 않으면 보낸 이름이다. */
function savedWorkersOf(data: OrderAnswer, sent: string[]): string[] {
  if ('construction_workers' in data) return normalizeAsConstructionWorkers(data.construction_workers);
  return normalizeAsConstructionWorkers('normalized_value' in data ? data.normalized_value : sent);
}

/** 바뀐 이름을 저장한다. 이미 이름이 있던 주문은 먼저 묻고, 그만두면 앞의 이름으로 되돌린다. */
export async function saveConstructionWorkersList(list: HTMLElement): Promise<void> {
  const orderId = orderIdOf(list);
  if (!orderId) return;
  const previousWorkers = normalizeAsConstructionWorkers(list.dataset.savedValue || '');
  const nextWorkers = getConstructionWorkerValuesFromList(list);
  const isSame = constructionWorkersEqual(previousWorkers, nextWorkers);
  if (isSame || !agreesToChange(previousWorkers, nextWorkers)) {
    setConstructionWorkerLists(orderId, previousWorkers);
    return;
  }
  const relatedLists = getConstructionWorkerListsForOrder(orderId);
  setDisabled(relatedLists, true);
  try {
    const data = await saveOrderFieldDirect(orderId, 'construction_workers', nextWorkers);
    setConstructionWorkerLists(orderId, savedWorkersOf(data, nextWorkers));
    showFeedback('시공자가 저장되었습니다.');
  } catch (err) {
    setConstructionWorkerLists(orderId, previousWorkers);
    showFeedback('저장 실패: ' + errorText(err), true);
    throw err;
  } finally {
    setDisabled(relatedLists, false);
  }
}
