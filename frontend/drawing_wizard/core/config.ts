// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 화면이 받은 설정과 늘 같은 값. */

/* ========================================================================
 * [1] config / api
 * ====================================================================== */
export const root = document.getElementById('dws-root');

export const ORDER_ID = parseInt(root.getAttribute('data-order-id'), 10) || 0;
export const CONFIG = readConfig();

/** 서버가 화면에 적어 둔 설정. 깨져 있으면 빈 설정으로 본다. */
function readConfig() {
  try {
    const box = document.getElementById('drawing-wizard-config');
    return box ? (JSON.parse(box.textContent || '{}') || {}) : {};
  } catch (error) {
    console.warn('[dws] config parse 실패', error);
    return {};
  }
}

export const API_BASE = '/api/orders/' + ORDER_ID;
/* 화면 갈래 — 'v2' 면 칸 자동 배치 화면(v2-*.js, 설계서 docs/plans/2026-10-26-drawing-wizard-v2-spec.md). 엔진은 같다. */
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
/* 프리핸드 펜(손그림) — 굵기 허용 범위와 스트로크 좌표 상한(백엔드 _PEN_MAX_POINTS 정합). */
export const PEN_WIDTH_DEFAULT = 4;
export const PEN_MIN_WIDTH = 1;
export const PEN_MAX_WIDTH = 20;
export const PEN_MAX_COORDS = 400; // 스트로크 좌표(x,y 쌍) 상한 = 200점(64KB·200객체 보호)
export const PEN_MIN_STEP_SQ = 4; // 점 단순화: 직전 점과 논리거리² < 4(=2px) 이면 skip
export const PEN_TENSION = 0.4; // Konva.Line 곡선 장력(손그림 부드럽게)
/* 형광펜(highlighter) — 펜 인프라 확장: 반투명(opacity) + 굵은 폭 + 형광 색. 굵기는 백엔드
   펜 상한(1~20) 이내로 유지한다(초과분은 penWidthOrDefault 가 클램프). */
export const HI_WIDTH_DEFAULT = 16; // 형광펜 기본 굵기(px) — 펜 상한 20 이내
export const HI_COLOR_DEFAULT = '#ffd400'; // 형광펜 기본 색(노랑)
export const HI_OPACITY = 0.35; // 형광펜 반투명도(0<x≤1)
export const CHECK_KEYS = ['d_site', 'd_double', 'd_order', 'p_prod', 'p_glass', 'p_light', 'p_handle', 'p_etc'];
export const PRESETS = { SR: '[SR]', EP: '[EP]', DOOR: '[DOOR]', ROD: '[옷봉]', MAIDA: '[마이다]' };
/* 새 시트에 미리 깔리는 기본 프리셋 자리 — 시트 맨 위 한 줄(왼쪽은 현장 사진 자리), 오른쪽 끝은 발주 리스트 칸(x 1074) 앞 24px,
   칸 사이는 글자 크기의 3배(11-03 사용자가 보낸 그림을 잰 값 — 그림은 칸에 붙어 있어 띄워 달라고 함).
   라벨만 있는 텍스트(= 자리표)는 클릭하면 바로 아랫줄 입력, 손대지 않은 자리표는 Delete 로 지운다. */
export const PRESET_TOP_Y = 52;
export const PRESET_ROW_RIGHT = 1050;
export const PRESET_ROW_LEFT = 60; // 줄이 이보다 왼쪽으로 가면 간격을 줄이고, 그래도 넘치면 옮기지 않는다
export const PRESET_SEED_Y = 120; // 예전 자리(체크리스트 아래) — 손대지 않고 남은 자리표를 맨 위로 옮길 때 알아본다
export const PRESET_SEED_GAP = 170;
export const PRESET_SEED_LAST_W = 100; // 예전 오른쪽 자리: 마지막 자리표 시작~오른쪽 끝 여유
export const ANNO_FONT = '"Malgun Gothic","맑은 고딕","Dotum","돋움",sans-serif';

/* 하단 표 지오메트리(§6 v3) — 외곽 고정, 내부 경계는 form.layout 로 승격.
   cols = A/B 열 내부 x 경계 8개[c1..c8], addr = 주소라벨 경계, rows = 내부 y 경계 3개[r1..r3]. */
export const TBL_X0 = 40;
export const TBL_X1 = 1440;
export const TBL_Y1 = 1000;
export const COL_MIN_GAP = 24;
export const ROW_MIN_GAP = 18;
export const TOP_MIN = 120;
export const TOP_MAX = 940; // 하단 표 상단선(top) 이동 범위(헤더 아래 ~ r1-18 위)
export const LAYOUT_DEFAULT = { cols: [123, 211, 310, 399, 728, 820, 1227, 1330], addr: 89, rows: [924, 949, 974], top: 899 };
export const CELL_FONT_DEFAULT = 16;
export const CELL_FONT_MIN = 12;
export const CELL_FONT_MAX = 24;
/* 경계 드래그 정의: col 8 + addr 1 + row 3 + top 1 = 13. span = 히트존 세로/가로 범위. */
export const DIVIDERS = [
  { kind: 'col', idx: 0, span: 'ab' }, { kind: 'col', idx: 1, span: 'ab' },
  { kind: 'col', idx: 2, span: 'full' }, { kind: 'col', idx: 3, span: 'full' },
  { kind: 'col', idx: 4, span: 'full' }, { kind: 'col', idx: 5, span: 'full' },
  { kind: 'col', idx: 6, span: 'full' }, { kind: 'col', idx: 7, span: 'ab' },
  { kind: 'addr' },
  { kind: 'row', idx: 0, span: 'full' }, { kind: 'row', idx: 1, span: 'full' },
  { kind: 'row', idx: 2, span: 'partial' },
  { kind: 'top' }
];

export const PHOTO_DRAG_TYPE = 'application/x-dws-photo'; // 실측 사진 내부 드래그 식별용 dataTransfer 타입

export const AUTOSAVE_INTERVAL_MS = 45000; // 자동 저장 주기(45초)
