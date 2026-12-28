/**
 * 되돌리기와 다시 하기.
 * 바뀔 때마다 판에 새 번호를 매기고, 되돌리면 그때의 번호로 돌아간다. 저장한 번호와 다르면 저장할 것이 있는 것이다.
 */
import { type Desk, paint } from './ink-board';
import type { Board, Snapshot } from './types';

const MAX_STEPS = 50;

export const clone = <T>(value: T): T => JSON.parse(JSON.stringify(value)) as T;

/** 한 번 넣은 기록은 고치지 않으므로 목록만 베껴 둔다. */
const snapshot = (s: Board): Snapshot => ({ objs: s.objs.slice(), rev: s.rev });

function restore(s: Board, { objs, rev }: Snapshot): void {
  s.objs = clone(objs);
  s.rev = rev;
}

/** 바꾸기 바로 전에 부른다. */
export function remember(s: Board): void {
  s.hist.push(snapshot(s));
  if (s.hist.length > MAX_STEPS) s.hist.shift();
  s.redo = [];
  s.seq += 1;
  s.rev = s.seq;
}

/** 방금 쓴 것을 없던 일로 한다. 다시 하기에도 남기지 않는다. */
export function discard(s: Board): void {
  restore(s, s.hist.pop() ?? { objs: [], rev: 0 });
}

function travel(desk: Desk, from: Snapshot[], to: Snapshot[]): void {
  const target = desk.s.active ? undefined : from.pop();
  if (!target) return;
  to.push(snapshot(desk.s));
  restore(desk.s, target);
  paint(desk);
}

export const undo = (desk: Desk): void => travel(desk, desk.s.hist, desk.s.redo);
export const redo = (desk: Desk): void => travel(desk, desk.s.redo, desk.s.hist);
