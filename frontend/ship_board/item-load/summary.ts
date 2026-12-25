/** 상차 요약 줄의 숫자를 화면에 있는 줄로 다시 센다. */
import { NOTHING, html, setHtml } from '../../shell/html';
import { all, orderOf } from './buttons';
import { chipsHtml } from './repaint';

/** 집 수, 제품 수, 1공장에 들르는 집, 2공장에 들르는 집, 두 곳 모두 들르는 집. */
interface Counts {
  homes: number;
  items: number;
  one: number;
  two: number;
  both: number;
}

/** 집마다 한 번만 센다. 상차지가 없는 줄(AS 나 제품이 없는 주문)은 빼고 센다. */
function countRows(rows: readonly Element[]): Counts {
  const seen = new Set<string>();
  const counts = { homes: 0, items: 0, one: 0, two: 0, both: 0 };
  for (const row of rows) {
    const places = (row.getAttribute('data-load-places') ?? '').split(',').filter(Boolean).map(Number);
    if (!places.length || seen.has(orderOf(row))) continue;
    seen.add(orderOf(row));
    counts.homes += 1;
    counts.items += Number(row.getAttribute('data-load-n')) || 0;
    counts.one += Number(places.includes(1));
    counts.two += Number(places.includes(2));
    counts.both += Number(places.length > 1);
  }
  return counts;
}

function recountTable(summary: Element): void {
  const counts = new Map<string | null, number>(Object.entries(countRows(all('tr.shipment-row[data-load-places]'))));
  for (const slot of all('[data-ls]', summary)) slot.textContent = String(counts.get(slot.getAttribute('data-ls')) ?? 0);
}

function recountPhone(summary: Element): void {
  const { one, two, both } = countRows(all('.ship-ph-row__ld[data-load-places]'));
  const dot = html`<i aria-hidden="true">·</i>`;
  const inPlace = (place: number, count: number) => (count ? html` ${chipsHtml([place])} <b>${count}건</b>` : NOTHING);
  const mixed = html`${dot}<span class="ship-ph-sum__mix"><span class="ship-ph-sum__dot" aria-hidden="true"></span>두 곳 <b>${both}</b></span>`;
  setHtml(summary, html`상차${inPlace(1, one)}${one && two ? dot : NOTHING}${inPlace(2, two)}${both ? mixed : NOTHING}`);
}

/** PC 의 상차 요약과 휴대폰의 하루 요약을 고친다. 태블릿 표에는 요약 줄이 없다. */
export function recount(): void {
  const table = document.querySelector('[data-load-summary]');
  if (table) recountTable(table);
  const phone = document.querySelector('[data-ship-day-load]');
  if (phone) recountPhone(phone);
}
