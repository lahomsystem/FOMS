/** 할 일과 일정. 여기서 한 번만 받아 휴대폰 창과 PC 서랍, 처리 단추가 나누어 쓴다. */
import { saveCounts, savedCounts } from './counts-cache';
import type { AsDrawing, Build, Confirm, Counts, MyTasks } from './types';

export interface Board {
  status: 'loading' | 'ready' | 'failed';
  /** 받은 목록. 다시 받는 동안에도, 다시 받다가 실패해도 앞서 받은 것이 그대로 있다. */
  data: MyTasks | null;
  /** 단추에 적을 숫자. 모르면 null 이고, 이때 단추에는 숫자를 적지 않는다. */
  counts: Counts | null;
}

const ADDRESS = '/api/my-tasks';
const STALE_MS = 60_000;

let board: Board = { status: 'loading', data: null, counts: null };
let user = '';
let asked = 0;
let answered = 0;
let answeredAt = 0;
/** 날짜를 고르는 동안 바뀌어 아직 못 알린 것이 있다. */
let hasMissed = false;
const listeners: (() => void)[] = [];

export function currentBoard(): Board {
  return board;
}

/** 목록이나 숫자가 바뀔 때마다 부른다. */
export function watchBoard(listener: () => void): void {
  listeners.push(listener);
}

/** 날짜를 고르는 동안 목록을 다시 그리면 고르던 것이 사라진다. */
function isPickingDay(): boolean {
  return document.activeElement?.hasAttribute('data-mytask-date') ?? false;
}

function change(next: Board): void {
  board = next;
  hasMissed = isPickingDay();
  if (!hasMissed) listeners.forEach((listener) => listener());
}

/** 날짜를 고르느라 미뤄 둔 것을 알린다. */
export function tellMissed(): void {
  if (hasMissed) change(board);
}

async function ask(): Promise<MyTasks | null> {
  try {
    const response = await fetch(ADDRESS, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
    const answer = await response.json() as { success?: boolean; data?: MyTasks | null };
    return answer.success ? answer.data ?? null : null;
  } catch (error) {
    console.warn('my tasks not loaded', error);
    return null;
  }
}

/** 목록을 새로 받는다. 겹쳐 부르면 마지막에 부른 것만 화면에 쓴다. */
export async function refreshBoard(): Promise<void> {
  const mine = ++asked;
  if (!board.data) change({ ...board, status: 'loading' });
  const data = await ask();
  if (mine !== asked) return;
  answered = mine;
  if (!data) {
    change({ ...board, status: 'failed', counts: board.data && board.counts });
    return;
  }
  answeredAt = Date.now();
  saveCounts(user, data.counts);
  change({ status: 'ready', data, counts: data.counts });
}

/** 창을 열 때 새로 받는다. 벌써 받는 중이면 그것을 기다린다. */
export function refreshOnOpen(): void {
  if (asked === answered) void refreshBoard();
}

/** 받은 지 1분이 지났으면 새로 받는다. */
export function refreshIfStale(): void {
  if (asked === answered && Date.now() - answeredAt > STALE_MS) void refreshBoard();
}

/** 이 사람의 목록을 연다. 방금 받은 숫자가 있으면 그것부터 보이고, 목록은 창을 열 때 받는다. */
export function openBoard(userId: string): void {
  user = userId;
  const saved = savedCounts(user);
  if (!saved) {
    void refreshBoard();
    return;
  }
  answeredAt = saved.at;
  change({ ...board, counts: saved.counts });
}

export function asDrawingOf(id: number): AsDrawing | undefined {
  return board.data?.as_drawings.find((row) => row.id === id);
}

export function buildOf(id: number): Build | undefined {
  return [...board.data?.builds ?? [], ...board.data?.unbuilt ?? []].find((row) => row.id === id);
}

export function confirmOf(id: number): Confirm | undefined {
  return board.data?.confirms.find((row) => row.id === id);
}
