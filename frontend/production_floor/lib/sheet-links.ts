/** 작업 시트의 부품이 서로 찾는 자리. */
import { ask } from '../../shell/hub';

/** 첫 화면에 끼워 여는 작업 시트. */
export interface SheetPage {
  init: () => void;
}
export const sheetPage = (): SheetPage | null => ask<SheetPage>('FomsProductionSheetPage');

/** 공정을 체크하기 전에 묻는 창과 안내 글. */
export interface SheetParts {
  beforeToggle: (page: HTMLElement, button: HTMLElement, done: boolean, go: (...values: unknown[]) => void, no?: () => void) => boolean;
  refused: (page: HTMLElement, result: unknown) => boolean;
  render: (page: HTMLElement, payload: unknown) => void;
  why: (page: HTMLElement) => string;
  showWhy: (status: Element, text: string) => void;
  renderLog: (list: Element, items: unknown[], keys?: unknown, gone?: unknown) => void;
  confirm: (options: Record<string, unknown>) => void;
}
export const sheetParts = (): SheetParts | null => ask<SheetParts>('FomsSheetParts');
