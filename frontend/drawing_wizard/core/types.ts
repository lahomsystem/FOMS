/** 마법사가 함께 쓰는 타입. 서버가 저장하고 화면이 실제로 쓰는 칸만 적는다. */
import type { RawForm, RawState } from './raw-types';

/* ---- 시트에 올리는 것 ---- */

export type TextAlign = 'left' | 'center';

/** 글자마다 모양이 다른 글의 한 조각. `t` 글, `c` 색(#rrggbb), `b` 굵게. */
export interface TextRun { t: string; c: string; b: boolean }

export type PartLabel =
  | '정면·내부' | '정면·도어' | '입체·내부' | '입체·도어' | '평면·상판' | '서랍 단면'
  | '부품 상세' | '사진' | '그림 아님' | '탑뷰' | '사이드뷰' | '미분류';

/** [x, y, 폭, 높이] */
export type PlacedBox = [number, number, number, number];

/** 그림 종류 이름표. */
export interface Part {
  label: PartLabel;
  /** 누가 붙였는지. */
  src: 'ai' | 'user';
  /** AI 가 짐작한 종류. */
  ai?: PartLabel;
  /** AI 의 확신. 0에서 1까지. */
  conf?: number;
  /** 종류를 가린 AI 모델의 판 이름. */
  head?: string;
  /** 자동 배치가 놓은 자리. 지금 자리와 견주어 사람이 옮겼는지 안다. */
  arr?: PlacedBox;
}

interface AnyObject {
  id: string;
  rotation: number;
  /** 잠그지 않은 것에는 이 칸이 없다. */
  locked?: true;
}

/** 자리와 크기로 놓는 것. */
interface BoxObject extends AnyObject { x: number; y: number; w: number; points?: undefined }

/** 점으로 놓는 것. 자리와 크기 칸이 없지만, 예전에 저장한 도면에는 있을 수 있다. */
interface PointObject extends AnyObject { points: number[]; x?: number; y?: number; w?: number; h?: number }

export interface Stroke { stroke: string; strokeWidth: number }

export interface TextObject extends BoxObject {
  type: 'text';
  /** 사람이 폭을 정하면 그때의 높이가 남는다. 저장하지는 않는다. */
  h?: number;
  text: string;
  size: number;
  color: string;
  bold: boolean;
  align: TextAlign;
  /** 없으면 글 전체가 한 모양이다. 있으면 이어 붙인 글이 `text` 와 같다. */
  runs?: TextRun[];
  /** `false` 면 정한 폭에서 줄을 바꾸고, 그 밖에는 글에 맞춰 폭이 늘어난다. */
  autoWidth?: boolean;
}

export interface ImageObject extends BoxObject {
  type: 'image';
  h: number;
  key: string;
  natural_w: number;
  natural_h: number;
  flipX?: true;
  flipY?: true;
  part?: Part;
}

export interface ShapeObject extends BoxObject, Stroke { type: 'rect' | 'ellipse'; h: number }

/** 화살표와 선. 점은 [x1, y1, x2, y2] 다. */
export interface LineObject extends PointObject, Stroke { type: 'arrow' | 'line' }

/** 손으로 그은 획. 점은 [x, y, x, y, …] 다. */
export interface PenObject extends PointObject, Stroke {
  type: 'pen';
  /** 형광펜에만 있다. */
  opacity?: number;
}

export type SheetObject = TextObject | ImageObject | ShapeObject | LineObject | PenObject;
export type ObjectType = SheetObject['type'];

/* ---- 양식 ---- */

export type CheckKey = 'd_site' | 'd_double' | 'd_order' | 'p_prod' | 'p_glass' | 'p_light' | 'p_handle' | 'p_etc';

/** 아래 표의 줄 자리. */
export interface TableLayout {
  /** 세로줄 여덟 개의 x. */
  cols: number[];
  /** 주소 칸 이름의 오른쪽 줄 x. */
  addr: number;
  /** 가로줄 세 개의 y. */
  rows: number[];
  /** 표 윗줄의 y. */
  top: number;
}

/** 끌어서 옮기는 표의 줄 하나. `idx` 는 `cols` · `rows` 에서 몇째인지, `span` 은 손잡이가 덮는 범위다. */
export interface Divider { kind: 'col' | 'row' | 'addr' | 'top'; idx?: number; span?: 'ab' | 'full' | 'partial' }

/** 양식에서 글로 채우는 칸. */
export type FormField =
  | 'customer_name' | 'construction_date' | 'phone' | 'address' | 'product_name' | 'color' | 'site_spec' | 'spec_w300'
  | 'handle' | 'drawer' | 'misc' | 'sales_manager' | 'manager_phone' | 'logo' | 'drew' | 'page_no' | 'order_list'
  /** '1' 이면 발주 리스트 칸을 보인다. */
  | 'order_list_on'
  /** '1' 이면 자재 자리표 줄을 이미 맨 위에 놓은 시트다. */
  | 'bom_row'
  | 'v2_ai' | 'v2_hero_size' | 'v2_kind' | 'v2_layout' | 'v2_photo' | 'v2_pick' | 'v2_pin' | 'v2_style';

export type FormTexts = { [field in FormField]?: string };

export interface SheetForm extends FormTexts {
  checks: Partial<Record<CheckKey, boolean>>;
  layout: TableLayout;
  /** 표 글자 크기(px). */
  cell_font: number;
}

/* ---- 시트와 저장 값 ---- */

/** 자재표 계산 칸에 넣은 장 하나. */
export interface CalcModule { w: number; doors: number; drawers: number; rods: number }

/** 자재표 계산 칸에 넣은 값. */
export interface CalcInputs {
  line: 'mold' | 'nomold' | 'slide' | 'other';
  handle: 'phoenix' | 'other';
  nomold: 'ceiling' | 'std';
  W: number; D: number; H: number;
  zone: number;
  door_h: number;
  ep: number;
  sr_l: number;
  sr_r: number;
  mods: CalcModule[];
}

/** 시트에 남기는 자재표 계산. */
export interface SheetCalc {
  in: CalcInputs;
  mode: 'shadow' | 'insert';
  /** 계산할 때 쓴 규칙의 판 이름. */
  rules?: string;
  /** 계산해 낸 글. */
  out?: string;
}

/** 검수 메모 기록. 끈 메모와 이미 보인 메모의 이름. */
export interface ReviewNotes { off?: string[]; seen?: string[] }

/** 시공 기사님이 확인할 내용 한 줄. x · y 는 도면 종이 위의 자리이고, 자리를 표시하지 않은 줄에는 없다. */
export interface ChecklistRow { id: string; text: string; x?: number; y?: number }

export interface Sheet {
  id: string;
  name: string;
  form: SheetForm;
  objects: SheetObject[];
  /** 이어진 제품이 주문에서 몇째인지(0부터). */
  product_index?: number;
  attachment_id?: number;
  /** 자재 자리표를 한 번 깔았다. 지운 자리표가 다시 생기지 않게 한다. */
  presets_seeded?: true;
  calc?: SheetCalc;
  review?: ReviewNotes;
  checklist?: ChecklistRow[];
}

export interface WizardState { v: 1; sheets: Sheet[] }

/* ---- 화면이 받는 값 ---- */

/** 주문 제품. 왼쪽 목록이 보여 준다. */
export interface Product {
  index: number;
  name: string;
  spec: string;
  price: number | null;
  /** 도면을 그리지 않는 품목에만 있다. */
  no_drawing?: true;
}

/** 실측 사진. */
export interface MeasurePhoto { key: string; filename: string; item_index: number | null; thumb_url: string }

/** 로고 창에 뜨는 발주사. `key` 는 'orderer:' 로 시작한다. */
export interface LogoOption { key: string; name: string; src: string }

/** 도면을 불러올 때 받는 답. */
export interface LoadedWizard {
  order_id: number;
  customer_name: string;
  state: RawState | null;
  defaults: RawForm;
  products: Product[];
  measure_photos: MeasurePhoto[];
  drew_assignee_en: string | null;
  can_save: boolean;
  drew_default: string;
  pending_count: number;
  /** 2공장 시트만 들어 있다. */
  factory_by_sheet: Record<string, number>;
  logo_options: LogoOption[];
}

/** 끝난 주문의 AS 도면. */
export interface AsDrawing {
  round: { round_id: string; no: number; status: string; opened_at: string; memo: string } | null;
  as_received_date: string;
  original_construction_date: string;
  locked_sheet_ids: string[];
}

/** [저장] 창이 칸을 숨기고 잠그는 데 쓰는 값. */
export interface SaveSendConfig {
  user_id: number;
  can_transfer: boolean;
  hotfix_stage: boolean;
  is_partner: boolean;
  can_set_factory: boolean;
}

/** 서버가 화면에 적어 둔 설정. 읽지 못하면 비어 있다. */
export interface WizardConfig {
  order_id?: number;
  can_save?: boolean;
  ui?: 'v1' | 'v2';
  /** 그림 종류 기억을 켰는지. 남기기 · 따라 하기 · 비슷한 그림에 퍼뜨리기. */
  part_memory?: { store: boolean; follow: boolean; spread: boolean };
  save_send?: SaveSendConfig;
  as_drawing?: AsDrawing | null;
  factory?: { can_set: boolean; by_sheet: Record<string, number> } | null;
}

/* ---- 화면 상태 ---- */

/** 되돌리기 한 칸. 고치기 바로 앞의 시트를 통째로 베껴 둔 것이다. */
export type UndoStep = Sheet;

/** 시트 하나의 되돌리기와 다시 하기. */
export interface SheetHistory { undo: UndoStep[]; redo: UndoStep[] }

/** 도구. `eraser` 는 획을 지운다. */
export type ToolMode = 'select' | 'text' | 'rect' | 'ellipse' | 'arrow' | 'line' | 'pen' | 'eraser';

export interface Point { x: number; y: number }
export interface Size { w: number; h: number }
/** 도면 좌표로 잰 네모. */
export interface Box extends Point, Size {}

/** 그림판에 올린 노드. 시트의 것 하나에 노드 하나가 있고, 글은 모양이 여럿이면 묶음(Group)이 된다. */
export type AnnoNode = Konva.Text | Konva.Group | Konva.Image | Konva.Rect | Konva.Ellipse | Konva.Arrow | Konva.Line;
