/** 아래 창에 지금 어떤 주문이 들어 있는지. */

/** 창이 열려 있다는 표시. html 에 단다. 할일 화면의 단추도 이것을 본다. */
export const OPEN_CLASS = 'foms-meas-sheet-open';

interface OpenSheet {
  id: string | null;
  card: Element | null;
  /** 카드가 원래 있던 자리. */
  marker: Comment | null;
  /** 이 창의 방문 기록을 만들었다. */
  pushed: boolean;
  /** 닫으면서 스스로 뒤로 갔다. 곧 올 뒤로 가기 신호는 직원이 누른 것이 아니다. */
  expectPop: boolean;
}

export const st: OpenSheet = { id: null, card: null, marker: null, pushed: false, expectPop: false };

export function sheetEl(): HTMLElement | null {
  return document.querySelector('[data-meas-sheet]');
}

export function rowOf(id: string): Element | null {
  return document.querySelector(`[data-meas-glance-row="${id.replace(/"/g, '')}"]`);
}

export function rowCheck(id: string): HTMLButtonElement | null {
  return rowOf(id)?.querySelector<HTMLButtonElement>('[data-meas-visit-toggle]') ?? null;
}

export function goOf(id: string): HTMLElement | null {
  return rowOf(id)?.querySelector<HTMLElement>('[data-meas-glance-go]') ?? null;
}

export function managerOf(row: Element): string {
  return row.closest('[data-meas-glance-grp]')?.getAttribute('data-meas-glance-grp') || '';
}

/** 같은 담당의 줄 전부(목록 순서). 한 담당이 두 묶음으로 갈려도 이어서 센다. */
export function siblingsOf(row: Element): Element[] {
  const name = managerOf(row);
  const rows = row.closest('[data-meas-glance]')?.querySelectorAll('[data-meas-glance-row]') ?? [];
  return [...rows].filter((r) => managerOf(r) === name);
}
