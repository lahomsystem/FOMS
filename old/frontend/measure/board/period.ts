/** 기간 조회는 시작 날짜부터 정해진 날수(석 달)까지만 고를 수 있다. 넘게 적으면 마지막 날로 고친다. */

const DEFAULT_DAYS = '92';

function dayText(day: Date): string {
  const month = String(day.getMonth() + 1).padStart(2, '0');
  return `${day.getFullYear()}-${month}-${String(day.getDate()).padStart(2, '0')}`;
}

function limitEnd(from: HTMLInputElement, to: HTMLInputElement): void {
  if (!from.value) {
    to.removeAttribute('max');
    return;
  }
  const last = new Date(`${from.value}T00:00:00`);
  if (Number.isNaN(last.getTime())) return;
  last.setDate(last.getDate() + parseInt(from.dataset.rangeMaxDays || DEFAULT_DAYS, 10));
  const lastText = dayText(last);
  to.setAttribute('max', lastText);
  if (to.value > lastText) to.value = lastText;
}

export function startPeriod(root: HTMLElement): void {
  const from = root.querySelector<HTMLInputElement>('#measurement-date-from');
  const to = root.querySelector<HTMLInputElement>('#measurement-date-to');
  if (!from || !to) return;
  from.addEventListener('change', () => limitEnd(from, to));
  limitEnd(from, to);
}
