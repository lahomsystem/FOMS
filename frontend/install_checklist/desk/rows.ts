/** 도면팀이 적는 체크리스트 줄을 더하고 고치고 세는 일. 화면은 건드리지 않는다. */
import type { Spot } from '../paper';

export const MOST_ROWS = 30;
export const MOST_LETTERS = 200;

/** 자리를 표시하지 않은 줄에는 x · y 가 없다. */
export interface Row extends Partial<Spot> { id: string; text: string }

export interface Sheet { id: string; product_index?: number; checklist?: Row[] }

export const rowsOf = (sheet: Sheet | null | undefined): Row[] => sheet?.checklist ?? [];

/** 글이 있는 줄. 기사님께는 이것만 보인다. */
export const written = (sheet: Sheet | null | undefined): Row[] => rowsOf(sheet).filter((row) => row.text.trim() !== '');

export const isPlaced = (row: Row): row is Row & Spot => row.x !== undefined && row.y !== undefined;

/** 줄을 더한다. 한도까지 찼으면 더하지 않고 거짓을 준다. */
export function addRow(sheet: Sheet, row: Row): boolean {
  if (rowsOf(sheet).length >= MOST_ROWS) return false;
  sheet.checklist = [...rowsOf(sheet), row];
  return true;
}

/** 줄을 지운다. 다 지워도 빈 목록을 남긴다. 칸이 아예 없으면 서버는 저장된 줄을 지키기 때문이다. */
export function removeRow(sheet: Sheet, id: string): void {
  sheet.checklist = rowsOf(sheet).filter((row) => row.id !== id);
}

/** 지금 시트의 글을 같은 글이 없는 다른 시트에 넣는다. 위치는 넣지 않는다. 넣은 줄 수와, 자리가 모자라 못 넣은 줄 수를 준다. */
export function copyToOthers(from: Sheet, sheets: readonly Sheet[], newId: () => string): { added: number; left: number } {
  let added = 0, left = 0;
  for (const sheet of sheets) {
    if (sheet === from) continue;
    for (const { text } of written(from)) {
      const isThere = rowsOf(sheet).some((row) => row.text.trim() === text.trim());
      if (isThere) continue;
      if (addRow(sheet, { id: newId(), text })) added += 1;
      else left += 1;
    }
  }
  return { added, left };
}
