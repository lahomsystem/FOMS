/** 새 화면(v2)의 여러 파일이 함께 쓰는 타입. 칸을 묶은 것 · 배치에 넣는 값 · 재 본 틀 · 화면이 주고받는 것. */
import type { RawObject } from '../core/raw-types';
import type { Box, ImageObject, MeasurePhoto, PartLabel, Point, Product, Sheet, SheetObject, Size, TextObject, ToolMode, WizardState } from '../core/types';
import type { LayoutPicture } from '../part/layout-groups';
import type { Area, Member } from '../part/pack';

/* ---- 칸 ---- */

/** 그림이 드는 칸. 사진 · 큰 그림(정면) · 입체(주방만) · 상세 · 평면 · 종류를 고르기 전 그림. */
export type PicSlot = 'photo' | 'main' | 'iso' | 'detail' | 'plan' | 'unsorted';

/** 그림 칸에 자재표 · 특이 사항 · 강조 문구를 더한 것. */
export type SlotKey = PicSlot | 'bom' | 'notes' | 'stamp';

/** 위 띠형과 왼쪽 기둥형. */
export type Template = 'band' | 'column';

/** 주 그림을 크게 놓는지, 고르게 놓는지. */
export type Style = 'hero' | 'even';

/** 제품 종류. */
export type Kind = 'closet' | 'kitchen' | 'fridge' | 'other';

/** AI 가 칸까지만 짐작한 것. f 정면 · i 입체 · d 상세. */
export type Family = 'f' | 'i' | 'd';
export interface Guess { fam: Family; conf: number }

/** 이름이 들어 있으면 해당한다. */
export type IdSet = Record<string, true>;

/** 시트에 올린 것을 칸으로 묶은 것. */
export interface Grouped extends Record<PicSlot, ImageObject[]> {
  bom: TextObject[];
  notes: TextObject[];
  stamp: TextObject | null;
  /** 칸에 들지 않는 글자 · 도형 · 펜. */
  free: SheetObject[];
  /** 배치가 옮기지 않는 그림. */
  fixed: IdSet;
  /** 배치가 옮기지 않는 자재표 · 특이 사항 · 강조 문구. */
  stay: IdSet;
  /** `stay` 가운데 손으로 옮겨 고정한 것. '고정' 표시를 단다. */
  pins: IdSet;
  /** 화면에 보이는 이름표. */
  labels: Record<string, PartLabel>;
  /** 칸과 짝을 정한 이름표. 짐작으로 칸에 놓았으면 그 칸의 대표 이름표다. */
  lay: Record<string, PartLabel>;
  guess: Record<string, Guess>;
}

/** 칸에 붙이는 글자 딱지. A 부터다. */
export type Letters = Partial<Record<PicSlot, string>>;

/* ---- 배치에 넣는 값 ---- */

/** 배치할 그림. `tx` 는 원본에서 잰 치수 글자 높이(px)이고 0 이면 모른다. */
export interface Pic extends Member { tx: number }

/** 떨어지지 않게 함께 놓는 그림들. */
export interface Unit { members: Pic[] }

/** 큰 그림 칸에 놓는 묶음. */
export interface BigUnit extends Unit { slot: 'main' | 'iso' }

/** 칸 하나에 놓을 묶음들. */
export interface Group { key: SlotKey; units: Unit[] }

/** 이름이 있는 네모. 놓을 글자의 크기와 놓은 자리를 적는다. */
export interface NamedSize extends Size { id: string }
export interface Move extends Box { id: string }

/** 비켜 갈 자리. `corner` 는 종이 오른쪽 위에 붙박인 발주 리스트 칸이다. */
export interface Obstacle extends Box { corner?: true }

/** 그림 id 마다의 크기. 예전 화면의 자동 배치로 놓았을 때의 것이고 배율을 견주는 기준이다. */
export type BaseSizes = Record<string, Size>;

export interface LayoutInput {
  photo: Pic[];
  detail: Pic[];
  plan: Pic[];
  unsorted: Pic[];
  units: BigUnit[];
  bom: NamedSize[];
  notes: NamedSize[];
  stamp: NamedSize | null;
  base: BaseSizes;
  obstacles: Obstacle[];
}

/** 그림이 어느 칸의 것인지와 원본 크기. */
export interface Known extends Omit<Pic, 'id'> { slot: PicSlot }

/** 셈하는 동안의 입력. */
export interface Inputs extends LayoutInput {
  /** 지금 틀을 재는 칸. */
  area: Area;
  /** 종이 칸 전체. */
  full: Area;
  byId: Record<string, Known>;
}

export interface LayoutOptions {
  /** 한 칸의 그림을 같은 배율로 놓는다. 적지 않으면 켠 것이다. */
  sameScale?: boolean;
  /** 실측 사진을 맨 앞에 놓는다. 적지 않으면 켠 것이다. */
  photoFirst?: boolean;
  /** 주 그림을 크게 놓는다. 적지 않으면 켠 것이다. */
  hero?: boolean;
  /** 막대로 정한 주 그림 크기(%). 0 이면 저절로 정한다. */
  heroSize?: number;
  /** 사람이 고른 틀. */
  prefer?: Template | '';
  /** 읽을 수 있는 가장 작은 치수 글자(px). */
  minText?: number;
  /** 빈자리를 점수에서 빼지 않는다. */
  raw?: boolean;
  /** 막대의 끝을 재지 않는다. */
  quick?: boolean;
}

/* ---- 재 본 틀 ---- */

export interface SlotBox extends Box { key: SlotKey }

/** 자리를 모두 잡은 틀. */
export interface Draft {
  template: Template;
  moves: Move[];
  slots: SlotBox[];
  /** 큰 그림 칸의 자리. */
  big?: Box;
  /** 큰 그림 칸의 빈자리로 옮겨 넣은 칸과, 그 빈자리를 찾은 곳. */
  fillKeys?: PicSlot[];
  fillRoom?: Box;
  /** 크게 놓은 주 그림들. */
  hero?: string[];
  /** 가장 큰 빈자리가 종이 칸에서 차지하는 몫. */
  blank?: number;
}

/** 주 그림 크기 막대. */
export interface HeroSize { min: number; max: number; pct: number; manual: boolean }

/** 주 그림을 키운 모습이 나은지 견줄 때 보는 것. */
export interface Look {
  mainPct: number | null;
  minPct: number | null;
  minText: number | null;
  score: number;
  /** 가장 낮은 실측 사진의 높이. 사진이 없으면 Infinity 다. */
  photoH: number;
  /** 상세와 평면 가운데 가장 큰 비율. */
  smallMax: number;
}

/** 고르지 않은 크기 스타일로 놓으면 어떤 모습인지. */
export type Preview = { style: 'even'; slots: SlotBox[]; mainPct: number | null } | ({ style: 'hero'; slots: SlotBox[] } & Look);

/** 점수를 매긴 틀. 크기는 모두 기준에 견준 비율(1 = 100%)이다. */
export interface Scored extends Draft {
  pct: Record<string, number>;
  /** 비율의 기준. 예전 화면의 자동 배치 또는 원본. */
  pctBase: 'v1' | 'natural';
  minPct: number | null;
  minId: string | null;
  mainPct: number | null;
  minText: number | null;
  score: number;
  /** 그림이나 글자가 너무 작아 시트를 나누라고 권한다. */
  crowded: boolean;
  alt?: Preview | null;
  size?: HeroSize | null;
  photoH?: number;
  smallMax?: number;
}

/** 주 그림을 키울 때 쓰는 것. `cands` 는 견주어 볼 틀이다. */
export interface HeroKit {
  groups: Group[];
  score(draft: Draft): Scored;
  cands: Record<Template, (Draft | null)[]>;
}

/** 틀 두 가지를 재 본 결과. 놓지 못한 틀은 null 이다. */
export interface Layouts extends Record<Template, Scored | null> {
  /** 점수가 높아 추천하는 틀. */
  rec: Template | '';
  /** 붙일 틀. 사람이 고른 틀이 놓이면 그것이고, 아니면 추천 틀이다. */
  best: Template | '';
}

/* ---- 시트의 배치 계획 ---- */

/** 오른쪽 칸에서 켜고 끄는 배치 설정. */
export interface V2Settings {
  /** AI 확신이 낮은 그림은 종류를 정하지 않고 둔다. */
  lowToUnsorted: boolean;
  photoFirst: boolean;
  sameScale: boolean;
  /** 손으로 옮긴 것은 그 자리에 둔다. */
  lockMoved: boolean;
}

/** 계획을 세울 때 마법사에서 받는 것. */
export interface PlanContext {
  items(imgs: ImageObject[]): LayoutPicture[];
  baseline(imgs: ImageObject[]): BaseSizes;
  productText: string;
  settings: V2Settings;
}

export interface Plan {
  g: Grouped;
  kind: string;
  /** 제품 이름으로 짐작한 종류. */
  kindAuto: Kind;
  kitchen: boolean;
  letters: Letters;
  input: LayoutInput;
  out: Layouts;
  base: BaseSizes;
  settings: V2Settings;
  /** 칸으로 한 번 정리한 시트다. */
  laid: boolean;
  /** 지금 놓여 있는 틀. */
  template: string;
  pick: Template | '';
  style: Style;
  items: Record<string, LayoutPicture>;
  /** 배치가 비켜 가는 그림 밖 글자 · 도형 · 펜의 수. */
  stay: number;
}

/** 그림 id 마다 지금 크기의 비율. */
export type Percents = Record<string, number>;

/* ---- 화면끼리 주고받는 것 ---- */

/** 마법사가 알리는 일에 딸려 오는 것. 일마다 쓰는 칸이 다르다. */
export interface CoreEvent {
  id?: string;
  ids?: string[];
  images?: number;
  batch?: boolean;
  by?: string;
  fam?: string;
  famConf?: number;
  fromUpload?: boolean;
}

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

/** 저절로 놓기와 손으로 놓기. */
export type Mode = 'auto' | 'free';

/** 배치를 다시 할 때 고르는 것. */
export interface ArrangeOptions {
  /** 되돌리기를 따로 한 번 남긴다. */
  undo?: boolean;
  /** 실측 사진을 저절로 놓는다. */
  photo?: boolean;
  template?: Template | '';
  /** 겹쳐서 고정을 푼 그림 수. */
  freed?: number;
}

/** 새 화면의 조각들이 `v2/shell.ts` 에서 받는 것. */
export interface V2Api {
  core: V2Core;
  arrange(reason: string, options: ArrangeOptions): unknown;
  settings(): V2Settings;
  setSetting(name: keyof V2Settings, on: boolean): void;
  mode(): Mode;
  /** 앱바 단추를 눌러 바꾸면 `fromUser` 가 참이다. */
  setMode(mode: Mode, fromUser?: boolean): void;
  /** 화면을 잠시 뒤 한 번 다시 그린다. */
  refresh(): void;
  /** 마지막으로 그린 계획. */
  plan(): Plan | null;
  relabel(id: string, label: PartLabel): void;
  selectIds(ids: string[]): void;
  /** 시트를 2장으로 나눈다. */
  split(): void;
  /** 빈 글자를 주면 고른 틀을 풀고 추천 틀로 돌아간다. */
  pickTemplate(template: Template | ''): void;
  /** 고정을 모두 풀고 다시 놓는다. */
  unpinAll(): void;
}

/** 다시 그릴 때 받는 지금 시트와 계획. */
export interface CheckView { sheet: Sheet | null; plan: Plan | null }

/** 화면을 그릴 때 조각마다 받는 것. */
export interface View extends CheckView {
  pct: Percents;
  /** 가장 작게 줄어든 그림. 사진과 종류를 고르기 전 그림은 치지 않는다. */
  minId: string | null;
  minPct: number | null;
  /** 저절로 고른 실측 사진. */
  autoPhoto: IdSet;
  /** 시트의 수. */
  sheets: number;
  mode: Mode;
  settings: V2Settings;
  /** 마지막으로 배치한 시트의 id. 아직 없으면 빈 글자다. */
  arrangedOn: string;
  /** 종이에 함께 찍히는 자리. */
  layer: HTMLElement | null;
  /** 화면에만 보이는 자리. */
  badges: HTMLElement | null;
  pageTotal: HTMLElement | null;
}

/** 시트를 열어 계획까지 세운 화면. */
export interface ReadyView extends View { sheet: Sheet; plan: Plan }
