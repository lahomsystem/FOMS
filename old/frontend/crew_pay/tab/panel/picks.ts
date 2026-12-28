/** 품목 줄에 이 한 건만 정한 시공자와 분류를 보이고, 시공자를 바꾸거나 품목을 빼는 단추를 단다. */

import { add, chip, make } from '../dom';
import type { DayLine } from '../line-types';
import { canWrite } from '../state';
import type { Tab } from '../state';
import type { Person } from '../types';
import { shortDay } from '../words';
import { editedNote } from './edited';
import { changeWorkers, dropItem, namesWith } from './pick-dialog';
import { textButton } from './small-table';
import { askToUndo } from './undo';

const UNDO = {
  worker: {
    title: '정한 시공자 되돌리기',
    hint: '이 품목에 정해 둔 시공자를 지웁니다. 주문의 시공자 칸으로 돌아가고, 그 칸이 비어 있으면 다시 확인 필요로 갑니다.',
  },
  cleared: {
    title: '뺀 품목 되돌리기',
    hint: '이 품목을 다시 시공비에 넣습니다. 원래 맡았던 시공자로 돌아갑니다.',
  },
  category: {
    title: '정한 분류 되돌리기',
    hint: '이 품목에 정해 둔 분류를 지웁니다. 분류를 다시 못 찾은 줄이 되어 확인 필요로 돌아갑니다.',
  },
};

function smallButton(text: string, label: string, onClick: () => void): HTMLButtonElement {
  const button = textButton('s-ipp-addbtn s-ipp-undo', text, onClick);
  button.setAttribute('aria-label', label);
  return button;
}

/** 줄 안의 되돌리기는 [⋯] 에 모여 무엇을 되돌리는지 적는다. 뺀 품목 줄은 단추가 하나뿐이라 짧게 쓴다. */
export function undoButton(tab: Tab, person: Person, day: string, entryId: number, kind: keyof typeof UNDO): HTMLButtonElement {
  const context = [`${person.worker} · ${shortDay(day)}`];
  return smallButton(kind === 'cleared' ? '되돌리기' : UNDO[kind].title, UNDO[kind].title, () => askToUndo(tab, entryId, { ...UNDO[kind], context, okText: '되돌리기' }));
}

function pickedRow(text: string, undo: HTMLButtonElement | false): HTMLDivElement {
  return add(make('div', 's-ipp-pickrow'), chip(text, 'edit', '이 한 건만 정한 값입니다. 주문의 시공자 칸은 그대로입니다.'), undo);
}

function workerMarks(tab: Tab, person: Person, day: string, line: DayLine): (HTMLElement | null)[] {
  const { workers_picked: isPicked, worker_pick_entry_id: entryId, worker_pick_record: record } = line;
  if (!isPicked || !entryId) return [];
  const names = namesWith(tab, person, (other) => !!other.workers_picked && other.worker_pick_entry_id === entryId);
  return [
    pickedRow(`시공자 정함: ${names.join(' · ')}`, canWrite(tab, day) && undoButton(tab, person, day, entryId, 'worker')),
    editedNote([{ record, what: '시공자 바꿈' }]),
  ];
}

function categoryMarks(tab: Tab, person: Person, day: string, line: DayLine): (HTMLElement | null)[] {
  const { category, category_picked: isPicked, category_pick_entry_id: entryId, category_pick_record: record } = line;
  if (!isPicked || !entryId) return [];
  return [
    pickedRow(`분류 정함: ${category || '—'}`, canWrite(tab, day) && undoButton(tab, person, day, entryId, 'category')),
    editedNote([{ record, what: '분류 정함' }]),
  ];
}

/** 자수를 아는 품목 줄에만 단다. */
function itemButtons(tab: Tab, person: Person, day: string, line: DayLine): HTMLDivElement | null {
  const { item_name: name, item_ref: ref, item_units: itemUnits } = line;
  if (!canWrite(tab, day) || !ref || itemUnits === null || itemUnits === undefined || !name) return null;
  const label = `${name} · ${shortDay(day)}`;
  return add(make('div', 's-ipp-pickrow s-ipp-lineact'),
    smallButton('시공자 바꾸기', `${label} 시공자 바꾸기`, () => { void changeWorkers(tab, person, day, line); }),
    smallButton('이 품목 빼기', `${label} 시공비에서 빼기`, () => dropItem(tab, person, day, line)));
}

export function pickMarks(tab: Tab, person: Person, day: string, line: DayLine): (HTMLElement | null)[] {
  return [
    ...workerMarks(tab, person, day, line),
    ...categoryMarks(tab, person, day, line),
    itemButtons(tab, person, day, line),
  ];
}
