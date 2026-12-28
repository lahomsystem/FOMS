/** 새 화면(v2)이 마법사 본체에서 받아 쓰는 창구의 타입. */
import type { RawObject } from '../core/raw-types';
import type { ImageObject, MeasurePhoto, PartLabel, Point, Product, Sheet, SheetObject, ToolMode, WizardState } from '../core/types';
import type { CoreEvent, PlanContext } from './types';

/** `core/core.ts` 가 내놓는 창구 가운데 새 화면이 쓰는 것. */
export interface V2Core {
  ui: 'v1' | 'v2';
  state(): Pick<WizardState, 'sheets'>;
  sheet(): Sheet | null;
  products(): Product[];
  photos(): MeasurePhoto[];
  /** 지금 시트에서 보일 실측 사진인지. */
  photoVisible(photo: MeasurePhoto): boolean;
  customer(): string;
  productText(): string;
  canSave(): boolean;
  recordUndo(): void;
  markDirty(): void;
  redraw(): void;
  editing(): boolean;
  dragging(): boolean;
  viewUrl(key: string): string;
  on(name: string, listener: (event?: CoreEvent) => void): void;
  undo(): void;
  select(ids: string[]): void;
  setTool(mode: ToolMode): void;
  setPartLabel(id: string, label: PartLabel): void;
  /** 칸보다 긴 글의 글씨를 줄인다. */
  fitCell(cell: HTMLElement): void;
  addFiles(files: FileList): void;
  pickFiles(): void;
  /** 실측 사진을 종이에 올린다. 올렸는지를 준다. */
  importPhoto(photo: MeasurePhoto, at: Point | null): Promise<boolean>;
  /** 불러온 그림. 아직 뜨지 않았으면 비어 있다. */
  image(id: string): unknown;
  /** 그림에 빗금이 얼마나 있는지. 재지 못했으면 숫자가 아니다. */
  hatch(o: ImageObject): number | null | undefined;
  /** AI 짐작을 믿는 가장 낮은 확신. */
  threshold(): number;
  items: PlanContext['items'];
  baseline: PlanContext['baseline'];
  /** 그림 묶음마다 새 시트를 만들어 옮기고, 만든 시트를 준다. */
  split(groups: string[][], place: (sheet: Sheet) => void): Sheet[];
  /** 자재표의 빈칸을 넣고 id 를 준다. */
  addPresets(): string[];
  rid(prefix: string): string;
  normalize(o: RawObject): SheetObject;
  toast(message: string): void;
  zoom(): number;
  setZoom(zoom: number): void;
  fitZoom(): void;
}
