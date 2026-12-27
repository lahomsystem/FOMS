/** 아래 창을 뒤로 가기로 닫을 수 있게 방문 기록에 표시한다. 셸은 fomsShellKeep 이 있는 기록에서는 화면을 다시 받지 않는다. */
import { changeQuery } from './address';

type HistoryState = Record<string, unknown>;

/** 기록에 적힌 주문 번호. 없으면 빈 글. */
export function sheetIn(state: unknown): string {
  const id = state && typeof state === 'object' ? (state as HistoryState).measSheet : '';
  return id ? String(id) : '';
}

/** 지금 기록에서 아래 창 표시만 바꾼 사본. 번호를 안 주면 표시를 뺀다. */
export function stateWith(id: string | null): HistoryState {
  const now: unknown = window.history.state;
  const next: HistoryState = now && typeof now === 'object' ? { ...now } : {};
  delete next.measSheet;
  delete next.fomsShellKeep;
  return id ? { ...next, measSheet: id, fomsShellKeep: 1 } : next;
}

/** 아래 창을 열기 바로 앞 기록. 뒤로 가기로 여기에 돌아와도 화면을 다시 받지 않는다. */
export function keepBase(): void {
  window.history.replaceState({ ...stateWith(null), fomsShellKeep: 1 }, '');
}

/** 짧은 사이에 너무 많이 고치면 사파리가 막는다. 그래도 화면은 그대로 쓸 수 있다. */
export function replaceSheet(id: string | null): void {
  try {
    window.history.replaceState(stateWith(id), '');
  } catch (error) {
    console.warn('방문 기록을 고치지 못했습니다.', error);
  }
}

export function unkeep(): void {
  replaceSheet(null);
}

/** 주소의 focus_order 는 한 번만 쓴다. 남겨 두면 이 화면에 돌아올 때마다 아래 창이 다시 열린다. */
export function dropFocusParam(): void {
  changeQuery((params) => params.delete('focus_order'));
}
