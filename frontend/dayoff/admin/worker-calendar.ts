/** 출고 설정의 시공자 달력에 기다리는 휴무를 표시한다. 달력은 설정 화면이 그린다. */
import { html, setHtml } from '../../shell/html';
import type { DayoffRequest } from './data';

const cleanName = (name: string | undefined): string => (name ?? '').replace(/\s+/g, ' ').trim();

function datesByWorker(waiting: DayoffRequest[]): Map<string, string[]> {
  const byWorker = new Map<string, string[]>();
  waiting.forEach((request) => {
    const name = cleanName(request.worker_name);
    byWorker.set(name, [...byWorker.get(name) ?? [], ...request.dates ?? []]);
  });
  return byWorker;
}

const inputValue = (row: Element, selector: string): string => row.querySelector<HTMLInputElement>(selector)?.value ?? '';

/** 달력에 보이는 달의 기다리는 날만 센다. 이미 휴무로 적힌 날은 뺀다. */
function countShown(row: Element, dates: string[]): number {
  const month = row.querySelector('.worker-cal-label')?.textContent ?? '';
  const offDates = inputValue(row, '.setting-worker-off-dates');
  return dates.filter((date) => date.startsWith(`${month}-`) && !offDates.includes(date)).length;
}

function paintCount(place: Element, count: number): void {
  place.querySelector('[data-fdo-wait-cnt]')?.remove();
  if (!count) return;
  const tail = document.createElement('span');
  tail.setAttribute('data-fdo-wait-cnt', '');
  setHtml(tail, html` · <span class="fdo-cnt-wait">기다림 ${count}일</span>`);
  place.appendChild(tail);
}

function paintWorker(row: Element, dates: string[]): void {
  row.querySelectorAll('.worker-cal-cell[data-date]').forEach((cell) => {
    const waits = dates.includes(cell.getAttribute('data-date') ?? '') && !cell.classList.contains('is-off');
    cell.classList.toggle('fdo-cell-wait', waits);
  });
  const place = row.querySelector('.worker-off-count');
  if (place) paintCount(place, countShown(row, dates));
}

/** 표시하는 함수를 만든다. 설정 화면이 달력을 다시 그리면 스스로 다시 표시한다. */
export function calendarPainter(waiting: () => DayoffRequest[]): () => void {
  const redrawn = new MutationObserver(() => window.requestAnimationFrame(paint));
  function paint(): void {
    const list = document.getElementById('list-construction_workers');
    if (!list || !document.querySelector('[data-fdo-admin-settings]')) return;
    // 표시하면서 바꾼 것을 달력이 바뀐 것으로 알아듣지 않게 잠깐 멈춘다.
    redrawn.disconnect();
    const byWorker = datesByWorker(waiting());
    list.querySelectorAll('li').forEach((row) => {
      paintWorker(row, byWorker.get(cleanName(inputValue(row, '.setting-worker-name'))) ?? []);
    });
    redrawn.observe(list, { childList: true, subtree: true });
  }
  return paint;
}
