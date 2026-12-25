/** 표의 줄을 시공자끼리 모아 세우고, 시공자 칸을 사람마다 다른 색으로 칠한다. */
import { compareRowKeys } from './row-order';

const COLORS = ['#B8D4E3', '#FFE5CC', '#E8D5E9', '#D5E9D5', '#F0D5D5', '#D5D5E9', '#FFF0D5', '#D5E9E5', '#F5D5E5', '#E9E5D5'];
const NO_WORKER_COLOR = '#E9ECEF';

const numberOn = (text: string | undefined): number => parseInt(text ?? '', 10) || 0;

/** 고칠 수 있으면 입력 칸에서, 보기만 하는 표면 적힌 글에서 첫 시공자를 읽는다. */
function firstWorker(row: Element): string {
  const list = row.querySelector('.shipment-workers-list');
  if (!list) return '';
  const inputs = [...list.querySelectorAll<HTMLInputElement>('input[data-field="construction_workers"]')];
  const shown = [...list.querySelectorAll('.worker-view')];
  return [...inputs.map(({ value }) => value), ...shown.map(({ textContent }) => textContent ?? '')]
    .map((name) => name.trim()).find(Boolean) ?? '';
}

/**
 * 넓은 화면의 카드 표는 서버가 줄 차례와 색을 정하고, 시공자도 이름판에서 고친 뒤 화면을 다시 받는다. 그래서 건드리지 않는다.
 * 카드 모양을 켜는 CSS 와 같은 조건이다.
 */
function isCardTable(): boolean {
  const table = document.getElementById('shipment-dashboard-table');
  return Boolean(table?.hasAttribute('data-ship-card')) && window.matchMedia('(min-width: 992px) and (pointer: fine)').matches;
}

/** 태블릿에서 보이는 묶음 머리를 그 묶음의 첫 줄 앞에 끼운다. */
function withGroupHeads(tbody: Element, rows: HTMLElement[]): Element[] {
  const heads = new Map<string, Element>();
  for (const head of tbody.querySelectorAll('tr.shipment-grp-row')) heads.set(head.getAttribute('data-grp-key') ?? '', head);
  const groups = rows.map((row) => `${numberOn(row.dataset.as)}|${firstWorker(row).toLowerCase()}`);
  return rows.flatMap((row, index) => {
    const group = groups[index] ?? '';
    const head = group === groups[index - 1] ? undefined : heads.get(group);
    return head ? [head, row] : [row];
  });
}

/** 이미 제 차례면 옮기지 않는다. 단추를 누르는 사이에 줄을 옮기면 브라우저가 그 누름을 버린다. */
function putInOrder(tbody: Element, wanted: Element[]): void {
  const ours = new Set(wanted);
  const now = [...tbody.querySelectorAll('tr.shipment-row, tr.shipment-grp-row')].filter((row) => ours.has(row));
  if (now.length === wanted.length && now.every((row, index) => row === wanted[index])) return;
  tbody.append(...wanted);
}

function paintWorkers(rows: HTMLElement[]): void {
  const workers = [...new Set(rows.map((row) => firstWorker(row).toLowerCase()).filter(Boolean))];
  for (const row of rows) {
    const cell = row.querySelector<HTMLElement>('td.shipment-worker-cell');
    if (!cell) continue;
    const color = COLORS[workers.indexOf(firstWorker(row).toLowerCase()) % COLORS.length] ?? NO_WORKER_COLOR;
    cell.style.setProperty('--worker-bg-color', color);
    cell.style.backgroundColor = color;
    cell.style.color = '#000000';
    cell.setAttribute('data-worker-bg-color', color);
  }
}

export function sortRows(): void {
  const tbody = document.querySelector('.shipment-table tbody');
  if (!tbody || isCardTable()) return;
  const rows = [...tbody.querySelectorAll<HTMLElement>('tr.shipment-row')];
  const keys = new Map(rows.map((row) => [row, {
    as: numberOn(row.dataset.as), worker: firstWorker(row), manager: row.dataset.manager ?? '', id: numberOn(row.dataset.orderId),
  }]));
  const sorted = [...keys].sort(([, a], [, b]) => compareRowKeys(a, b)).map(([row]) => row);
  putInOrder(tbody, withGroupHeads(tbody, sorted));
  paintWorkers(sorted);
}

/** 지금 듣는 일이 모두 끝난 뒤에 세운다. */
export function sortRowsSoon(): void {
  setTimeout(sortRows, 0);
}

/** 서버가 칸에 적어 준 색을 입힌다. */
export function paintFromServer(): void {
  for (const cell of document.querySelectorAll<HTMLElement>('.shipment-worker-cell[data-worker-bg-color]')) {
    const { workerBgColor, workerTextColor } = cell.dataset;
    if (workerBgColor) {
      cell.style.setProperty('--worker-bg-color', workerBgColor);
      cell.style.backgroundColor = workerBgColor;
    }
    if (workerTextColor) cell.style.color = workerTextColor;
  }
}
