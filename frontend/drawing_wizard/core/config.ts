/** 화면이 받은 설정과 늘 같은 값. 다른 파일이 맨 위에서 읽으므로 여기서는 타입 말고 아무것도 가져오지 않는다. */
import type { CheckKey, Divider, TableLayout, WizardConfig } from './types';

/** 마법사 화면의 뿌리. 마법사가 아닌 화면이면 null 이고, 그때는 `main.ts` 가 아무것도 시작하지 않는다. */
export const root = document.getElementById('dws-root');

export const ORDER_ID = parseInt(root?.getAttribute('data-order-id') ?? '', 10) || 0;
export const CONFIG = readConfig();

/** 서버가 화면에 적어 둔 설정. 깨져 있으면 빈 설정으로 본다. */
function readConfig(): WizardConfig {
  try {
    const box = document.getElementById('drawing-wizard-config');
    return box ? (JSON.parse(box.textContent || '{}') || {}) : {};
  } catch (error) {
    console.warn('[dws] config parse 실패', error);
    return {};
  }
}

export const API_BASE = '/api/orders/' + ORDER_ID;
/** 화면 갈래. 'v2' 는 그림을 칸에 저절로 놓는 화면이고, 그림판과 저장은 'v1' 과 같다. */
export const UI = CONFIG.ui === 'v2' ? 'v2' : 'v1';

export const HTML2CANVAS_SRC = 'https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js';

export const STAGE_W = 1478;
export const STAGE_H = 1040;
export const PRESET_RIGHT_EDGE = STAGE_W - 70; // 프리셋 삽입 시 오른쪽 끝 x(도면 테두리 안쪽)
export const ALLOWED_SIZES = [14, 17, 20, 24, 28, 32, 36, 40];
// 이 컴퓨터에서 마지막으로 고른 글자 크기 — 새 텍스트의 기본값(브라우저마다 따로 저장).
export const TEXT_SIZE_STORAGE_KEY = 'foms.drawingWizard.textSize';
export const ALLOWED_STROKES = [1, 2, 3];
export const SHAPE_TYPES = ['rect', 'ellipse', 'arrow', 'line'];
/* 손으로 긋는 펜. 굵기와 점 수의 한도는 서버가 저장할 때 살피는 값과 같다. */
export const PEN_WIDTH_DEFAULT = 4;
export const PEN_MIN_WIDTH = 1;
export const PEN_MAX_WIDTH = 20;
export const PEN_MAX_COORDS = 400; // 한 획의 숫자 개수. x · y 두 개씩 200점까지
export const PEN_MIN_STEP_SQ = 4; // 바로 앞 점과 2px 도 안 떨어진 점은 버린다(거리의 제곱으로 견준다)
export const PEN_TENSION = 0.4; // 획을 부드럽게 휘는 정도
/* 형광펜은 굵고 비치는 펜이다. 굵기는 펜과 같은 한도를 지킨다. */
export const HI_WIDTH_DEFAULT = 16; // 형광펜 기본 굵기(px)
export const HI_COLOR_DEFAULT = '#ffd400'; // 형광펜 기본 색(노랑)
export const HI_OPACITY = 0.35; // 형광펜이 비치는 정도(1 이면 비치지 않는다)
export const CHECK_KEYS: readonly CheckKey[] = ['d_site', 'd_double', 'd_order', 'p_prod', 'p_glass', 'p_light', 'p_handle', 'p_etc'];
export const PRESETS: Record<string, string> = { SR: '[SR]', EP: '[EP]', DOOR: '[DOOR]', ROD: '[옷봉]', MAIDA: '[마이다]' };
/* 새 시트에 미리 깔리는 기본 프리셋 자리 — 시트 맨 위 한 줄(왼쪽은 현장 사진 자리), 오른쪽 끝은 발주 리스트 칸(x 1074) 앞 24px,
   칸 사이는 글자 크기의 3배로 띄운다.
   라벨만 있는 텍스트(= 자리표)는 클릭하면 바로 아랫줄 입력, 손대지 않은 자리표는 Delete 로 지운다. */
export const PRESET_TOP_Y = 52;
export const PRESET_ROW_RIGHT = 1050;
export const PRESET_ROW_LEFT = 60; // 줄이 이보다 왼쪽으로 가면 간격을 줄이고, 그래도 넘치면 옮기지 않는다
export const PRESET_SEED_Y = 120; // 예전 자리(체크리스트 아래) — 손대지 않고 남은 자리표를 맨 위로 옮길 때 알아본다
export const PRESET_SEED_GAP = 170;
export const PRESET_SEED_LAST_W = 100; // 예전 오른쪽 자리: 마지막 자리표 시작~오른쪽 끝 여유
export const ANNO_FONT = '"Malgun Gothic","맑은 고딕","Dotum","돋움",sans-serif';

/* 아래 표의 자리. 바깥 테두리는 움직이지 않고, 안쪽 줄 자리는 시트마다 form.layout 에 저장한다. */
export const TBL_X0 = 40;
export const TBL_X1 = 1440;
export const TBL_Y1 = 1000;
export const COL_MIN_GAP = 24;
export const ROW_MIN_GAP = 18;
export const TOP_MIN = 120;
export const TOP_MAX = 940; // 표 윗줄(top)을 옮길 수 있는 범위
export const LAYOUT_DEFAULT: TableLayout = { cols: [123, 211, 310, 399, 728, 820, 1227, 1330], addr: 89, rows: [924, 949, 974], top: 899 };
export const CELL_FONT_DEFAULT = 16;
export const CELL_FONT_MIN = 12;
export const CELL_FONT_MAX = 24;
/** 끌어서 옮기는 줄 열세 개. */
export const DIVIDERS: readonly Divider[] = [
  { kind: 'col', idx: 0, span: 'ab' }, { kind: 'col', idx: 1, span: 'ab' },
  { kind: 'col', idx: 2, span: 'full' }, { kind: 'col', idx: 3, span: 'full' },
  { kind: 'col', idx: 4, span: 'full' }, { kind: 'col', idx: 5, span: 'full' },
  { kind: 'col', idx: 6, span: 'full' }, { kind: 'col', idx: 7, span: 'ab' },
  { kind: 'addr' },
  { kind: 'row', idx: 0, span: 'full' }, { kind: 'row', idx: 1, span: 'full' },
  { kind: 'row', idx: 2, span: 'partial' },
  { kind: 'top' }
];

export const PHOTO_DRAG_TYPE = 'application/x-dws-photo'; // 화면 안에서 끌어온 실측 사진인지 가리는 이름

export const AUTOSAVE_INTERVAL_MS = 45000; // 자동 저장 주기(45초)
