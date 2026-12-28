/** 월간 현장 달력. 달을 넘기면 달력만 새로 받아 갈아 끼운다. */
import { getJson, warn } from './load';
import { mineQuery, type Tower } from './tower';

/** 시트가 열려 있으면 보고 있는 날의 칸을 눈에 띄게 한다. */
export function markActiveCell({ root, sheet, iso }: Tower): void {
  root.querySelectorAll('.foms-tower__cal-cell[data-iso]').forEach(function (cell) {
    cell.classList.toggle('is-active', !sheet.hidden && cell.getAttribute('data-iso') === iso);
  });
}

/** `month` 가 비었으면 이번 달을 받는다. */
export async function loadMonth(tower: Tower, month: string | null): Promise<void> {
  const { calendar } = tower;
  if (!calendar) {
    return;
  }
  const endpoint = calendar.getAttribute('data-foms-cal-endpoint') || '/erp/dashboard/field-calendar';
  const url = endpoint + '?month=' + encodeURIComponent(month || '') + mineQuery(tower);
  calendar.classList.add('is-loading');
  try {
    const data = await getJson<{ html: string }>(url);
    calendar.innerHTML = data.html;
    markActiveCell(tower);
  } catch {
    warn(url);
  } finally {
    calendar.classList.remove('is-loading');
  }
}

/** 보고 있는 달을 다시 받는다. */
export function reloadMonth(tower: Tower): void {
  const shown = tower.calendar && tower.calendar.querySelector('[data-foms-cal]');
  void loadMonth(tower, shown ? shown.getAttribute('data-month') : '');
}
