/** 휴대폰 현황판 하나의 자리와 지금 상태. 달력과 그날 현장 시트가 함께 쓴다. */

declare global {
  interface Window {
    /** '내 작업만 보기' 단추. */
    FOMS_ERP_MINE_ONLY?: { isActive(): boolean };
  }
}

export interface Tower {
  root: HTMLElement;
  /** 그날 현장 시트. */
  sheet: HTMLElement;
  /** 달력이 들어가는 자리. */
  calendar: HTMLElement | null;
  /** 시트에서 보는 날. */
  iso: string;
  /** 시트에서 고른 현장 종류. */
  field: string;
  /** 내 작업만 보는 중인가. */
  mine: boolean;
  /** 시트를 연 단추. 닫으면 여기로 돌아간다. */
  opener: HTMLElement | null;
  /** 그날 목록을 부른 횟수. 가장 나중에 부른 답만 화면에 보인다. */
  seq: number;
}

export function isMineOnly(): boolean {
  return !!(window.FOMS_ERP_MINE_ONLY && window.FOMS_ERP_MINE_ONLY.isActive());
}

export function readTower(root: HTMLElement, sheet: HTMLElement): Tower {
  return {
    root,
    sheet,
    calendar: root.querySelector<HTMLElement>('[data-foms-cal-root]'),
    iso: sheet.getAttribute('data-day-iso') || '',
    field: 'all',
    mine: isMineOnly() || sheet.getAttribute('data-tower-mine') === '1',
    opener: null,
    seq: 0,
  };
}

export function mineQuery(tower: Tower): string {
  return tower.mine ? '&tower_mine=1' : '';
}
