/**
 * 뒤로 가기로 창을 닫게 하는 방문 기록. 다른 화면에 갔다 와도 보던 데서 다시 열리게 무엇을 보고 있었는지도 적는다.
 * 셸은 fomsShellKeep 표시가 있는 기록으로 돌아올 때 화면을 다시 읽지 않는다.
 */

export type Tab = 'todo' | 'schedule';

/** 보고 있던 것. 기록에 남으므로 고객 정보는 적지 않는다. */
export interface View {
  tab: Tab;
  row: string;
  top: number;
}

const MARK = 'mytaskSheet';

/** 닫기 단추를 눌러 우리가 부른 뒤로 가기를 기다리는 중. */
let isLeaving = false;

function stateNow(): Record<string, unknown> {
  const state: unknown = window.history.state;
  return state && typeof state === 'object' ? { ...state } : {};
}

function write(how: 'pushState' | 'replaceState', state: Record<string, unknown>): void {
  try {
    window.history[how](state, '');
  } catch (error) {
    // 기록을 못 남기는 브라우저에서는 닫기 단추로만 닫는다.
    console.warn('my tasks history error', error);
  }
}

/** 지금 기록에 적힌 보던 자리. 창을 연 기록이 아니면 null. */
export function savedView(): View | null {
  const view = stateNow()[MARK] as Partial<View> | undefined;
  if (!view) return null;
  return { tab: view.tab === 'schedule' ? 'schedule' : 'todo', row: String(view.row ?? ''), top: Number(view.top) || 0 };
}

export function pushView(view: View): void {
  const base = { ...stateNow(), fomsShellKeep: 1 };
  write('replaceState', base);
  write('pushState', { ...base, [MARK]: view });
}

export function saveView(view: View): void {
  if (savedView()) write('replaceState', { ...stateNow(), [MARK]: view });
}

/** 단추로 닫았으면 쌓아 둔 기록도 하나 되돌린다. */
export function leaveView(): void {
  if (!savedView()) return;
  isLeaving = true;
  window.history.back();
}

export function isGoingBack(): boolean {
  return isLeaving;
}

/** 창을 열기 앞 기록으로 돌아왔다. 셸이 다음부터 이 기록을 제대로 읽게 표시를 지운다. */
export function arriveAtBase(): void {
  isLeaving = false;
  const { fomsShellKeep, ...rest } = stateNow();
  if (fomsShellKeep) write('replaceState', rest);
}
