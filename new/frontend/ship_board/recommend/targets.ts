/** 추천의 기준이 되는, 화면에 보이는 시공 주문을 고른다. */
import { compareRowKeys } from '../board/row-order';

/** 서버에 한 번에 물어보는 주문 수. */
const CHUNK = 5;

/** 휴대폰에는 PC 표가 없어 서버가 자리표에 [번호, 첫 시공자, 담당자] 를 적어 둔다. AS 는 서버가 뺐다. */
function listedWithoutTable(): unknown[] {
  const text = document.querySelector('[data-ship-pc-table-deferred]')?.getAttribute('data-ship-as-rec-rows');
  try {
    const listed: unknown = JSON.parse(text || '[]');
    return Array.isArray(listed) ? listed : [];
  } catch {
    // 읽을 수 없는 자리표는 주문이 없는 것과 같다.
    return [];
  }
}

/** PC 표의 줄과 같은 차례로 세워 같은 주문을 같은 순서로 보낸다. */
function targetsWithoutTable(): number[] {
  return listedWithoutTable()
    .filter((row): row is unknown[] => Array.isArray(row) && parseInt(row[0], 10) > 0)
    .map(([id, worker, manager]) => ({
      as: 0,
      worker: String(worker || '').trim(),
      manager: String(manager || ''),
      id: parseInt(String(id), 10),
    }))
    .sort(compareRowKeys)
    .map(({ id }) => id);
}

export function targetOrderIds(): number[] {
  const body = document.querySelector('#shipment-dashboard-table tbody') ?? document.querySelector('.shipment-table tbody');
  if (!body) return targetsWithoutTable();
  return [...body.querySelectorAll('tr.shipment-row[data-order-id]')]
    .filter((row) => (row.getAttribute('data-as') || '0') === '0')
    .map((row) => parseInt(row.getAttribute('data-order-id') ?? '', 10))
    .filter(Boolean);
}

export function inChunks(ids: number[]): number[][] {
  const chunks: number[][] = [];
  for (let from = 0; from < ids.length; from += CHUNK) chunks.push(ids.slice(from, from + CHUNK));
  return chunks;
}

function pageDate(): string | null {
  return document.getElementById('shipment-dashboard-config')?.getAttribute('data-selected-date')?.trim() || null;
}

/** 추천 주소에 본문을 보낸다. */
export function post(path: string, body: object): Promise<Response> {
  return fetch(`/api/erp/shipment/as-recommendations${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    body: JSON.stringify(body),
  });
}

/** 주문 몇 개의 추천을 묻는다. 기준 날짜는 화면에 고른 날이다. */
export function askFor(path: string, ids: number[]): Promise<Response> {
  return post(path, { order_ids: ids, selected_date: pageDate() });
}
