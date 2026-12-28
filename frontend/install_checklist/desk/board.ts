/** 마법사에서 받은 창구와, 지금 고른 줄처럼 체크리스트 칸들이 함께 보는 값. */
import type { Row, Sheet } from './rows';

/** 마법사가 내놓는 창구에서 쓰는 것만 적었다. */
export interface Wizard {
  orderId: number | string;
  on(name: string, listener: () => void): void;
  state(): { sheets: Sheet[] };
  sheet(): Sheet | null | undefined;
  canSave(): boolean;
  hydrated(): boolean;
  markDirty(): void;
  rid(prefix: string): string;
  setTool(tool: string): void;
  zoom(): number;
  /** 도면을 지금 폭에 맞춘다. */
  fitZoom(): void;
  toast(text: string): void;
}

/** 자리를 받는 중인 줄. `new` 는 도구 줄 [체크]로 새 줄을 만들려는 것이다. */
type Waiting = string | null;
export const NEW = 'new';

interface Board { selected: string | null; waiting: Waiting; isFolded: boolean }

export const board: Board = { selected: null, waiting: null, isFolded: false };

export type Redraw = () => void;

export function findRow(wizard: Wizard, id: string | null | undefined): Row | undefined {
  return wizard.sheet()?.checklist?.find((row) => row.id === id);
}
