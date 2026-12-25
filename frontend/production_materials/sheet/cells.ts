/** 카드 · 날짜 줄의 자재 칸. 칸은 `data-foms-mat="<주문 번호>"` 로 찾는다. */
import { T } from '../lib/words';
import type { OrderSheets } from './types';

type Answer = Partial<OrderSheets>;

const dayOf = (data: Answer, day: string | null) => (day && data.days?.[day]) || null;

/** 날짜 줄에서 열면 그 날 도면부터 보인다. 아직 안 넣은 도면이 먼저다. */
export function firstOf(data: Answer, day: string | null): number {
  const mine = dayOf(data, day);
  const sheets = data.sheets || [];
  if (!mine) return 0;
  const keys = sheets.filter((sheet) => mine.keys.includes(sheet.key));
  const first = keys.find((sheet) => sheet.state === 'EMPTY') ?? keys[0];
  return first ? sheets.indexOf(first) : 0;
}

function cellText(done: number, total: number, summary: string | null | undefined): string {
  if (done >= total) return summary || T('다 넣음');
  return done ? T('도면 {k}/{n} 넣음', { k: done, n: total }) : T('미입력 · 도면 0/{n}', { n: total });
}

/** 저장한 뒤 목록의 자재 칸을 새 셈으로 바꾼다. 날짜 줄의 칸은 그 날 몫만 센다. */
export function paintCells(oid: string, data: Answer): void {
  document.querySelectorAll('[data-foms-mat="' + oid + '"]').forEach((cell) => {
    const v = dayOf(data, cell.getAttribute('data-foms-mat-day')) || data;
    const done = v.done || 0;
    const total = v.total || 0;
    cell.classList.toggle('is-ok', done >= total);
    const small = cell.querySelector('small');
    if (small) small.textContent = cellText(done, total, v.summary);
  });
}
