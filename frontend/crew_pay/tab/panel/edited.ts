/** 줄마다 누가 언제 무엇을 왜 고쳤는지 보이는 작은 글. */

import { add, make } from '../dom';
import type { EditRecord } from '../line-types';
import { shortDay } from '../words';

export interface Edit {
  record: EditRecord | null | undefined;
  /** 무엇을 했는지. "시공비 고침"처럼 쓴다. */
  what?: string;
}

interface Note {
  text: string;
  reason: string;
  at: string;
}

/** 해와 초를 뗀 시각. 시각이 없으면 날짜만, 읽지 못하면 빈 글이다. */
export function shortTime(at: string): string {
  const found = /^(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}))?/.exec(at);
  if (!found) return '';
  return shortDay(found[1]) + (found[2] ? ` ${found[2]}` : '');
}

/** 이름이나 시각 가운데 아는 것만 쓴다. 둘 다 모르면 빈 글이다. */
function noteText(record: EditRecord, what: string): string {
  const who = (record.created_by ?? '').trim();
  const at = shortTime(record.created_at ?? '');
  if (!who && !at) return '';
  return `${who ? `${who} · ` : ''}${at ? `${at} ` : ''}${what}`;
}

function noteOf({ record, what }: Edit): Note {
  return {
    text: record ? noteText(record, what || '고침') : '',
    reason: record?.reason ?? '',
    at: record?.created_at ?? '',
  };
}

function byTime(one: Note, other: Note): number {
  if (one.at === other.at) return 0;
  return one.at < other.at ? -1 : 1;
}

/** 먼저 고친 것부터 한 줄씩 적는다. 보일 기록이 없으면 null 이다. */
export function editedNote(edits: readonly Edit[]): HTMLSpanElement | null {
  const notes = edits.map(noteOf).filter((note) => note.text).sort(byTime);
  if (!notes.length) return null;
  return add(make('span', 's-ipp-edited'), ...notes.flatMap(({ text, reason }) => [
    make('span', 's-ipp-edited-row', text),
    reason ? make('span', 's-ipp-edited-why', `까닭: ${reason}`) : null,
  ]));
}

/** 품목 줄에서 고친 것이 자수인지 시공비인지. */
export function lineEditVerb(line: { units_overridden?: boolean; override_mode?: string | null }): string {
  return line.units_overridden && line.override_mode !== 'AMOUNT' ? '자수 고침' : '시공비 고침';
}
