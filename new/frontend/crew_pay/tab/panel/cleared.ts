/** 시공자를 지워 시공비에서 뺀 품목의 흐린 줄. 원래 맡았던 기사님 내역의 그날 자리에 남는다. */

import { add, chip, make } from '../dom';
import type { ClearedLine } from '../line-types';
import { canWrite } from '../state';
import type { Tab } from '../state';
import type { Person } from '../types';
import { shortDay } from '../words';
import { editedNote } from './edited';
import { undoButton } from './picks';

/** 날을 고른 화면이면 그날 것만, 날짜 차례로 준다. */
export function clearedOf({ state }: Tab, { cleared = [] }: Person): ClearedLine[] {
  const only = state.mode === 'day' ? state.day : '';
  return cleared.filter(({ day }) => !only || day === only)
    .sort((one, other) => Number(one.day > other.day) - Number(one.day < other.day));
}

export function clearedRow(tab: Tab, person: Person, line: ClearedLine, columns: number): HTMLTableRowElement {
  const { day, customer_name: customer, item_name: item, workers = [], record, entry_id: entryId } = line;
  const text = `${customer ? `${customer} · ` : ''}시공자 지움: ${item || '(이름 없음)'} (원래 ${workers.join(' · ') || person.worker})`;
  const cell = make('td');
  cell.colSpan = columns;
  return add(make('tr', 's-ipp-row s-ipp-cleared'), add(cell, add(make('div', 's-ipp-pickrow'),
    make('span', 's-ipp-cleared-day', shortDay(day)),
    chip('시공비에서 뺌', 'org', '시공자를 지워 이 품목은 시공비 · 운임에 넣지 않습니다.'),
    make('span', 's-ipp-cleared-what', text),
    editedNote([{ record, what: '품목 뺌' }]),
    canWrite(tab, day) && !!entryId && undoButton(tab, person, day, entryId, 'cleared'))));
}
