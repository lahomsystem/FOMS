/** 서버에서 받은 그대로라 아직 다듬지 않은 값의 타입. `saved-shape.ts` 가 `types.ts` 의 모양으로 바꾼다. */
import type { ChecklistRow, FormTexts, ReviewNotes, SheetCalc, SheetForm, Stroke, TableLayout, TextRun } from './types';

type Loose<T> = { [K in keyof T]?: T[K] | null };

/** 이름은 같지만 값은 아직 살피지 않은 이름표. */
export interface RawPart { label?: string; src?: string; ai?: string; conf?: number; head?: string; arr?: number[] }

/** 글의 모양. */
export interface RawTextStyle { text?: string | null; color?: string; bold?: boolean; runs?: (Partial<TextRun> | null)[] | null }

/** 저장돼 있던 것 하나. 예전에 만든 도면에는 없는 칸이 있고, 종류마다 쓰는 칸도 다르다. */
export interface RawObject extends Loose<Stroke>, RawTextStyle {
  id?: string;
  type?: string;
  x?: number; y?: number; w?: number; h?: number;
  rotation?: number;
  locked?: boolean;
  points?: number[];
  opacity?: number;
  size?: number;
  align?: string;
  autoWidth?: boolean;
  key?: string;
  natural_w?: number; natural_h?: number;
  flipX?: boolean; flipY?: boolean;
  part?: RawPart;
}

/** 저장돼 있던 양식과 서버가 주는 처음 값. */
export interface RawForm extends Loose<FormTexts> {
  checks?: SheetForm['checks'] | null;
  layout?: Partial<TableLayout> | null;
  cell_font?: number | null;
}

/** 저장돼 있던 시트. */
export interface RawSheet {
  id?: string;
  name?: string;
  form?: RawForm | null;
  objects?: (RawObject | null)[] | null;
  product_index?: number | null;
  attachment_id?: number | null;
  presets_seeded?: boolean;
  calc?: SheetCalc | null;
  review?: ReviewNotes | null;
  checklist?: ChecklistRow[] | null;
}

/** 서버가 준 도면. `updated_at` 은 다음 저장 때 그대로 돌려보내, 그 사이 남이 저장했는지 가린다. */
export interface RawState { v?: number; sheets?: RawSheet[] | null; updated_at?: string | null }
