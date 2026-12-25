/** AS 표에서 줄의 차례를 바꾸고, 바뀐 차례를 저장한다. */
import { toast } from '../../shell/shared-scripts';
import { saveShipment } from './save';

/** 시각을 못 읽은 줄은 맨 뒤로 보낸다. */
const NO_TIME = 100000;

const table = (): HTMLElement | null => document.getElementById('shipment-dashboard-table');

const orderId = (row: Element): string => row.getAttribute('data-order-id') ?? '';

const groupOf = (row: Element): string => row.getAttribute('data-as-grp') ?? '';

function asRows(): Element[] {
  return [...table()?.querySelectorAll('tr.shipment-row[data-as="1"]') ?? []];
}

/** "오후 2시 30분" · "14:30" · "10시" 를 분으로 바꾼다. */
function timeKey(text: string): number {
  const found = /(\d{1,2})\s*[:시]\s*(\d{1,2})?/.exec(text) ?? /(\d{1,2})/.exec(text);
  if (!found) return NO_TIME;
  const hour = Number(found[1]);
  const afternoon = text.includes('오후') && hour < 12 ? 12 : 0;
  return (hour + afternoon) * 60 + Number(found[2] ?? 0);
}

/** 묶음마다 1번부터 번호를 매겨 한 줄씩 저장하고 화면을 새로 연다. */
async function saveOrder(groups: Element[][], date: string): Promise<void> {
  const numbered = groups.flatMap((rows) => rows.map((row, index) => ({ row, n: index + 1 })));
  let fails = 0;
  for (const { row, n } of numbered) {
    if (await saveShipment(orderId(row), { as_seq: { date, n } })) fails += 1;
  }
  if (fails) toast(`AS 순서 ${fails}건을 저장하지 못했어요`);
  window.location.reload();
}

function selectedDate(): string {
  return document.getElementById('shipment-dashboard-config')?.getAttribute('data-selected-date') ?? '';
}

/** [▲] [▼] 를 누르면 같은 시공자의 줄끼리 자리를 바꾼다. */
export function moveRow(button: HTMLElement): void {
  const row = button.closest('tr.shipment-row');
  const date = selectedDate();
  if (!row || !date) return;
  const rows = asRows().filter((other) => groupOf(other) === groupOf(row));
  const from = rows.indexOf(row);
  const to = from + Number(button.getAttribute('data-as-seq-move'));
  if (from < 0 || !(to >= 0 && to < rows.length)) return;
  rows.splice(to, 0, ...rows.splice(from, 1));
  for (const arrow of document.querySelectorAll<HTMLButtonElement>('[data-as-seq-move]')) arrow.disabled = true;
  void saveOrder([rows], date);
}

/** [빠른 순]을 누르면 시공자마다 이른 시각부터 세운다. */
export function sortFast(button: HTMLButtonElement): void {
  const groups = new Map<string, Element[]>();
  for (const row of asRows()) groups.set(groupOf(row), [...groups.get(groupOf(row)) ?? [], row]);
  if (!groups.size) {
    toast('이 날은 AS 가 없어요');
    return;
  }
  button.disabled = true;
  const time = (row: Element): number => timeKey(row.getAttribute('data-ship-time') ?? '');
  const sorted = [...groups.values()].map((rows) => rows.sort((a, b) => time(a) - time(b)));
  void saveOrder(sorted, button.getAttribute('data-date') || selectedDate());
}

/** 지도에 찍을 `주문번호-줄번호`. AS 는 끝에 a 를 붙인다. */
function mapMark(row: Element, index: number): string {
  const no = parseInt(row.querySelector('.shipment-card-no')?.textContent ?? '', 10);
  return `${orderId(row)}-${Number.isNaN(no) ? index + 1 : no}${row.getAttribute('data-as') === '1' ? 'a' : ''}`;
}

export function openMap(button: HTMLElement): void {
  const marks = [...table()?.querySelectorAll('tr.shipment-row[data-order-id]') ?? []].map(mapMark);
  const params = new URLSearchParams({ dashboard: 'shipment', date: button.getAttribute('data-date') || selectedDate() });
  if (marks.length) params.set('o', marks.join(','));
  window.open(`/map_view?${params}`, '_blank', 'noopener');
}
