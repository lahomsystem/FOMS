/* ============================================================================
 * 도면 마법사 (Drawing Wizard) — 프론트 에디터 (v2 Konva 주석 엔진)
 *
 * 독립 페이지 에디터. 스테이지(논리 1478x1040) 위에 양식 폼(DOM) + 자유 주석
 * 레이어(Konva Stage)를 배치하고, 상태를 structured_data['drawing_wizard']에 저장한다.
 * 주석은 텍스트/이미지/사각형/원/화살표/선 6종을 지원하며 선택·이동·리사이즈·회전이
 * 가능하다. 내보내기는 폼(html2canvas scale=2) + Konva(toCanvas pixelRatio=2)를 오프스크린
 * 캔버스에 합성해 PNG 생성 → 다운로드. 저장 시 PNG는 '전달 대기함'에 보관되며(도면 탭 저장
 * 아님), 담당자 전달은 도면 작업실의 일괄 전송이 담당한다.
 *
 * 밴드: config/api → state/history → form render → anno(Konva) → toolbar →
 *       save/load → export/version → init
 * ========================================================================== */
(function () {
  'use strict';

  if (window.__DWS_BOUND) { return; }
  window.__DWS_BOUND = true;

  /* ========================================================================
   * [1] config / api
   * ====================================================================== */
  var root = document.getElementById('dws-root');
  if (!root) { return; }

  var ORDER_ID = parseInt(root.getAttribute('data-order-id'), 10) || 0;
  var CONFIG = {};
  try {
    var cfgEl = document.getElementById('drawing-wizard-config');
    CONFIG = cfgEl ? (JSON.parse(cfgEl.textContent || '{}') || {}) : {};
  } catch (e) {
    console.warn('[dws] config parse 실패', e);
    CONFIG = {};
  }

  var API_BASE = '/api/orders/' + ORDER_ID;
  /* 화면 갈래 — 'v2' 면 칸 자동 배치 화면(v2-*.js, 설계서 docs/plans/2026-10-26-drawing-wizard-v2-spec.md). 엔진은 같다. */
  var UI = CONFIG.ui === 'v2' ? 'v2' : 'v1';
  var coreHandlers = {};   // V2 화면 연결 사건 → [처리 함수] (emitCore)
  var HTML2CANVAS_SRC = 'https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js';
  /* 이미지 에셋 1장 상한 — 백엔드 `_MAX_ASSET_BYTES`(10MB)와 본문 제한 가드 캡의 정합값. */
  var MAX_ASSET_BYTES = 10 * 1024 * 1024;
  var STAGE_W = 1478;
  var STAGE_H = 1040;
  var PRESET_RIGHT_EDGE = STAGE_W - 70;   // 프리셋 삽입 시 오른쪽 끝 x(도면 테두리 안쪽)
  var ALLOWED_SIZES = [14, 17, 20, 24, 28, 32, 36, 40];
  // 이 컴퓨터에서 마지막으로 고른 글자 크기 — 새 텍스트의 기본값(브라우저마다 따로 저장).
  var TEXT_SIZE_STORAGE_KEY = 'foms.drawingWizard.textSize';
  var ALLOWED_STROKES = [1, 2, 3];
  var SHAPE_TYPES = ['rect', 'ellipse', 'arrow', 'line'];
  /* 프리핸드 펜(손그림) — 굵기 허용 범위와 스트로크 좌표 상한(백엔드 _PEN_MAX_POINTS 정합). */
  var PEN_WIDTH_DEFAULT = 4, PEN_MIN_WIDTH = 1, PEN_MAX_WIDTH = 20;
  var PEN_MAX_COORDS = 400;            // 스트로크 좌표(x,y 쌍) 상한 = 200점(64KB·200객체 보호)
  var PEN_MIN_STEP_SQ = 4;             // 점 단순화: 직전 점과 논리거리² < 4(=2px) 이면 skip
  var PEN_TENSION = 0.4;               // Konva.Line 곡선 장력(손그림 부드럽게)
  /* 형광펜(highlighter) — 펜 인프라 확장: 반투명(opacity) + 굵은 폭 + 형광 색. 굵기는 백엔드
     펜 상한(1~20) 이내로 유지한다(초과분은 penWidthOrDefault 가 클램프). */
  var HI_WIDTH_DEFAULT = 16;           // 형광펜 기본 굵기(px) — 펜 상한 20 이내
  var HI_COLOR_DEFAULT = '#ffd400';    // 형광펜 기본 색(노랑)
  var HI_OPACITY = 0.35;               // 형광펜 반투명도(0<x≤1)
  var CHECK_KEYS = ['d_site', 'd_double', 'd_order', 'p_prod', 'p_glass', 'p_light', 'p_handle', 'p_etc'];
  var PRESETS = { SR: '[SR]', EP: '[EP]', DOOR: '[DOOR]', ROD: '[옷봉]', MAIDA: '[마이다]' };
  /* 새 시트에 미리 깔리는 기본 프리셋 자리 — 시트 맨 위 한 줄(왼쪽은 현장 사진 자리), 오른쪽 끝은 발주 리스트 칸(x 1074) 앞 24px,
     칸 사이는 글자 크기의 3배(11-03 사용자가 보낸 그림을 잰 값 — 그림은 칸에 붙어 있어 띄워 달라고 함).
     라벨만 있는 텍스트(= 자리표)는 클릭하면 바로 아랫줄 입력, 손대지 않은 자리표는 Delete 로 지운다. */
  var PRESET_TOP_Y = 52;
  var PRESET_ROW_RIGHT = 1050;
  var PRESET_ROW_LEFT = 60;            // 줄이 이보다 왼쪽으로 가면 간격을 줄이고, 그래도 넘치면 옮기지 않는다
  var PRESET_SEED_Y = 120;             // 예전 자리(체크리스트 아래) — 손대지 않고 남은 자리표를 맨 위로 옮길 때 알아본다
  var PRESET_SEED_GAP = 170;
  var PRESET_SEED_LAST_W = 100;        // 예전 오른쪽 자리: 마지막 자리표 시작~오른쪽 끝 여유
  var ANNO_FONT = '"Malgun Gothic","맑은 고딕","Dotum","돋움",sans-serif';
  var _html2canvasPromise = null;

  /* 하단 표 지오메트리(§6 v3) — 외곽 고정, 내부 경계는 form.layout 로 승격.
     cols = A/B 열 내부 x 경계 8개[c1..c8], addr = 주소라벨 경계, rows = 내부 y 경계 3개[r1..r3]. */
  var TBL_X0 = 40, TBL_X1 = 1440, TBL_Y1 = 1000;
  var COL_MIN_GAP = 24, ROW_MIN_GAP = 18;
  var TOP_MIN = 120, TOP_MAX = 940;   // 하단 표 상단선(top) 이동 범위(헤더 아래 ~ r1-18 위)
  var LAYOUT_DEFAULT = { cols: [123, 211, 310, 399, 728, 820, 1227, 1330], addr: 89, rows: [924, 949, 974], top: 899 };
  var CELL_FONT_DEFAULT = 16, CELL_FONT_MIN = 12, CELL_FONT_MAX = 24;
  /* 경계 드래그 정의: col 8 + addr 1 + row 3 + top 1 = 13. span = 히트존 세로/가로 범위. */
  var DIVIDERS = [
    { kind: 'col', idx: 0, span: 'ab' }, { kind: 'col', idx: 1, span: 'ab' },
    { kind: 'col', idx: 2, span: 'full' }, { kind: 'col', idx: 3, span: 'full' },
    { kind: 'col', idx: 4, span: 'full' }, { kind: 'col', idx: 5, span: 'full' },
    { kind: 'col', idx: 6, span: 'full' }, { kind: 'col', idx: 7, span: 'ab' },
    { kind: 'addr' },
    { kind: 'row', idx: 0, span: 'full' }, { kind: 'row', idx: 1, span: 'full' },
    { kind: 'row', idx: 2, span: 'partial' },
    { kind: 'top' }
  ];

  /**
   * fetch → {status, data} 로 정규화. 파싱 실패도 안전 폴백.
   * @param {string} url
   * @param {Object} [opts]
   * @returns {Promise<{status:number, data:Object}>}
   */
  /** 서버 오류 문구 추출: 라우트 핸들러는 `message`, write guard 403 은 `error` 만 채운다.
      한쪽만 읽으면 원인(예: CSRF 재로그인 안내)이 통째로 사라진다. */
  function serverErrorText(r, fallback) {
    var d = (r && r.data) || {};
    var msg = d.message || d.error;
    if (typeof msg === 'object' && msg) { msg = msg.message || ''; }
    return msg || fallback;
  }

  function jsonFetch(url, opts) {
    opts = opts || {};
    opts.credentials = 'same-origin';
    return fetch(url, opts).then(function (resp) {
      return resp.json().then(
        function (data) { return { status: resp.status, data: data || {} }; },
        function () { return { status: resp.status, data: { success: false, message: '응답을 해석할 수 없습니다.' } }; }
      );
    });
  }

  /**
   * 완료 주문 AS 도면(설계서 2026-11-11-as-drawing-after-completion §3-3): 서버가 원래 시트·지난 차수 시트를
   * 저장된 그대로 지켰거나(kept) 새 시트를 버렸으면(dropped) 화면이 서버와 달라졌다. 알리고 다시 읽는다.
   * @returns {boolean} 다시 읽기로 했으면 true(호출자는 이어지는 PNG 저장을 멈춘다).
   */
  function reloadIfSheetsLocked(report) {
    if (!report || !((report.kept || []).length || (report.dropped || []).length)) { return false; }
    dirty = false;
    userDirty = false;
    toast('시공이 끝난 주문이라 원래 도면은 바뀌지 않아요. AS 시트에 그려 주세요. 화면을 다시 불러올게요.');
    window.setTimeout(function () { window.location.reload(); }, 2500);
    return true;
  }

  /** html2canvas lazy-load (image-export.js 패턴 복제, perf guard G2). */
  function ensureHtml2canvas() {
    if (typeof window.html2canvas === 'function') { return Promise.resolve(); }
    if (_html2canvasPromise) { return _html2canvasPromise; }
    _html2canvasPromise = new Promise(function (resolve, reject) {
      var s = document.createElement('script');
      s.src = HTML2CANVAS_SRC;
      s.integrity = 'sha384-ZZ1pncU3bQe8y31yfZdMFdSpttDoPmOZg2wguVK9almUodir1PghgT0eY7Mrty8H';
      s.crossOrigin = 'anonymous';
      s.async = true;
      s.onload = function () {
        if (typeof window.html2canvas === 'function') { resolve(); }
        else { _html2canvasPromise = null; reject(new Error('html2canvas loaded but global missing')); }
      };
      s.onerror = function () { _html2canvasPromise = null; reject(new Error('html2canvas load failed')); };
      document.head.appendChild(s);
    });
    return _html2canvasPromise;
  }

  function viewUrl(key) { return API_BASE + '/drawing-wizard/asset-raw?key=' + encodeURIComponent(key); }
  function rid(prefix) { return prefix + Math.random().toString(36).slice(2, 8) + Date.now().toString(36).slice(-3); }
  function newObjId() { return rid('o-'); }
  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function num(v, def) { return (typeof v === 'number' && isFinite(v)) ? v : (def || 0); }

  /* 주석 필드 정규화 헬퍼(직렬화·역직렬화·노드 생성 공용) */
  function sizeOrDefault(s) { return (ALLOWED_SIZES.indexOf(s) >= 0) ? s : 20; }
  function loadPreferredTextSize() {
    try { return sizeOrDefault(parseInt(window.localStorage.getItem(TEXT_SIZE_STORAGE_KEY), 10)); } catch (e) { return 20; }
  }
  function savePreferredTextSize(size) {
    if (ALLOWED_SIZES.indexOf(size) < 0) { return; }
    try { window.localStorage.setItem(TEXT_SIZE_STORAGE_KEY, String(size)); } catch (e) { /* 저장 불가 브라우저는 무시 */ }
  }
  function colorOrDefault(c) { return /^#[0-9a-fA-F]{6}$/.test(c) ? c : '#000000'; }
  function strokeOrDefault(s) { return (ALLOWED_STROKES.indexOf(s) >= 0) ? s : 2; }
  function clampCoord(v) { return clamp(Math.round(num(v)), -2000, 4000); }
  function clampDim(v) { return clamp(Math.round(num(v, 1)), 1, 3000); }
  function normalizeRotation(r) { r = Math.round(num(r, 0)); return ((r % 360) + 360) % 360; }
  function normalizePoints(pts) {
    var out = [];
    var src = Array.isArray(pts) ? pts : [];
    for (var i = 0; i < 4; i++) { out.push(clamp(Math.round(num(src[i])), -2000, 4000)); }
    return out;
  }
  function isShapeType(t) { return SHAPE_TYPES.indexOf(t) >= 0; }
  function isFiniteNum(v) { return typeof v === 'number' && isFinite(v); }
  /* select 모드 미니툴바·이동에서 pen 을 line 처럼 다루기 위한 판별(그리기 세그/힌트에는 미포함). */
  function isStrokeType(t) { return isShapeType(t) || t === 'pen'; }

  /** 펜 굵기 정규화: 1~20 정수(이상치는 기본 4). 팔레트 2/4/7·도형 편집 1~3 모두 포용. */
  function penWidthOrDefault(w) { return clamp(Math.round(num(w, PEN_WIDTH_DEFAULT)), PEN_MIN_WIDTH, PEN_MAX_WIDTH); }

  /** 펜 불투명도 정규화: 반투명(0<x<1)이면 소수 3자리로 보존, 아니면 null(불투명=필드 생략).
      형광펜은 HI_OPACITY(0.35)로 저장되고 일반 펜은 필드 없음(=1, 하위호환). */
  function penOpacityOrNull(v) {
    if (typeof v === 'number' && isFinite(v) && v > 0 && v < 1) { return Math.round(v * 1000) / 1000; }
    return null;
  }

  /** 펜 획 좌표 정규화: 짝수 길이(불완전 trailing 제거) + 각 좌표 반올림·클램프 + 상한 절단. */
  function normalizePenPoints(pts) {
    var src = Array.isArray(pts) ? pts : [];
    var n = src.length - (src.length % 2);
    if (n > PEN_MAX_COORDS) { n = PEN_MAX_COORDS; }
    var out = [];
    for (var i = 0; i < n; i++) { out.push(clamp(Math.round(num(src[i])), -2000, 4000)); }
    return out;
  }

  /** points(x,y 쌍 나열)를 dx/dy 만큼 평행이동한 새 배열(가변 길이 — pen/arrow/line 공용). */
  function shiftPoints(points, dx, dy) {
    var out = [];
    var src = Array.isArray(points) ? points : [];
    for (var i = 0; i + 1 < src.length; i += 2) { out.push(src[i] + dx, src[i + 1] + dy); }
    return out;
  }

  /** 경계 배열 검증: 길이 정확 + 각 항목 숫자 + 최소간격 오름차순 + 외곽 여유. */
  function validBounds(arr, len, lo, hi, gap) {
    if (!Array.isArray(arr) || arr.length !== len) { return false; }
    var prev = lo;
    for (var i = 0; i < len; i++) {
      if (!isFiniteNum(arr[i]) || arr[i] < prev + gap) { return false; }
      prev = arr[i];
    }
    return prev <= hi - gap;
  }

  /** form.layout → 검증·폴백된 {cols[8], addr, rows[3]}. 이상치는 v3 기본값으로. */
  function sanitizeLayout(raw) {
    var out = { cols: LAYOUT_DEFAULT.cols.slice(), addr: LAYOUT_DEFAULT.addr, rows: LAYOUT_DEFAULT.rows.slice(), top: LAYOUT_DEFAULT.top };
    if (raw && typeof raw === 'object') {
      if (validBounds(raw.cols, 8, TBL_X0, TBL_X1, COL_MIN_GAP)) { out.cols = raw.cols.map(function (v) { return Math.round(v); }); }
      var a = raw.addr;
      if (isFiniteNum(a) && a >= TBL_X0 + COL_MIN_GAP && a <= out.cols[2] - COL_MIN_GAP) { out.addr = Math.round(a); }
      var t = raw.top;   // top 먼저(절대범위 120~940). top↔rows 최소간격은 rows 하한=top 으로 강제.
      if (isFiniteNum(t) && t >= TOP_MIN && t <= TOP_MAX) { out.top = Math.round(t); }
      // rows 는 표 상단선(top) 아래에서만 유효 — 하한을 top 으로 두어 상단선 이동과 정합(레거시=899).
      if (validBounds(raw.rows, 3, out.top, TBL_Y1, ROW_MIN_GAP)) { out.rows = raw.rows.map(function (v) { return Math.round(v); }); }
    }
    // 불변식 강제: top+18 ≤ rows[0] (기본 rows 로 폴백 시 top 이 과도하면 끌어내림).
    if (out.top > out.rows[0] - ROW_MIN_GAP) { out.top = out.rows[0] - ROW_MIN_GAP; }
    return out;
  }

  /** form.cell_font → 12~24 정수(이상치는 16). */
  function sanitizeCellFont(v) {
    if (!isFiniteNum(v)) { return CELL_FONT_DEFAULT; }
    return clamp(Math.round(v), CELL_FONT_MIN, CELL_FONT_MAX);
  }

  /* ========================================================================
   * [2] state / history
   * ====================================================================== */
  var state = { v: 1, sheets: [] };
  var current = 0;
  var dirty = false;
  var hydrated = false;                // load() 가 200 으로 렌더까지 마쳤을 때만 true(하이드레이션 완료)
  var userDirty = false;               // 사용자 조작으로 생긴 변경만 true(자동 저장 대상 판정)
  var autosaveSuspended = false;       // 충돌을 '내 버전 유지'로 넘긴 뒤 자동 저장 금지(사람이 저장 버튼을 눌러야 덮어쓴다)
  var autosaveStopped = false;         // 자동 저장이 실패로 멈췄다 — 사람이 저장 버튼을 눌러야 재개
  var autosaveStopReason = '';         // 멈춘 사유(배너에 그대로 보인다)
  var loadFailed = false;              // load() 가 실패해 하이드레이션이 안 끝났다(저장 차단 사유 구분용)
  var leaving = false;                 // 나가기 버튼 등 의도적 이탈 시 beforeunload 중복 프롬프트 억제
  var baseUpdatedAt = null;
  var canSave = !!CONFIG.can_save;
  var userPresets = [];                // 도면팀 공유 사용자 프리셋 [{label,text}] (전역 SystemSetting)
  var presetsVersion = 0;              // preset SystemSetting optimistic-lock version (GET 로 갱신, 저장 If-Match)
  var defaults = {};
  var logoOptions = [];   // 출고 설정 '발주사 로고' 에 등록한 발주사들 [{key:'orderer:<id>', name, src}]
  var PHOTO_DRAG_TYPE = 'application/x-dws-photo';   // 실측 사진 내부 드래그 식별용 dataTransfer 타입
  var PHOTO_MAX_LONG = 480;                          // 실측 사진 삽입 기본 크기(긴 변 px)
  var photoDragMap = {};                             // 사진 key → {photo, cell}(드롭 시 조회)
  var products = [];                   // 주문 제품 리스트 [{index,name,spec,price}] (좌측 패널 소스)
  var measurePhotos = [];              // 실측 사진 [{key,filename,item_index,thumb_url}] (사이드 참조 소스)
  var customerName = '';
  var selected = null;                 // 주 선택(primary) 주석 객체 id — 단일 선택 경로 호환용(selectedIds 의 마지막)
  var selectedIds = [];                // 다중 선택 id 배열(SSOT). 단일=길이1, 없음=길이0, 그룹=길이≥2
  var zoom = 1;
  var imageRatioLock = true;
  var undoStack = [];
  var redoStack = [];
  var sheetHistories = {};             // 시트 id → {undo:[], redo:[]} — 시트를 오가도 실행 취소 이력 유지
  var lastArrowUndoTs = 0;

  /* 저장 조율 상태 (자동 저장 · 저장+전달 원클릭 공용) */
  var saveInFlight = false;            // 저장 요청 진행 중(중복 저장·자동 저장 억제)
  var dragActive = false;             // 노드 드래그/변형·경계선 드래그 진행 중(자동 저장 억제)
  var shapeDrawActive = false;        // 도형(사각·원·화살표·선) 초안 드래그 진행 중(자동 저장 억제)
  var saveFailed = false;             // 마지막 저장이 실패했다(상태 칩 '저장 실패' — 다음 성공 시 해제)
  var lastSavedAt = null;             // 마지막 저장 성공 시각(Date) — 상태 칩 '자동 저장 HH:MM' 등(save-status.js chip)
  var lastSaveAuto = false;           // 그 저장이 자동 저장(45초)이었나 — [저장]·[일괄 저장]이면 false
  var BACKUP_DEBOUNCE_MS = 2000;      // 로컬 비상 백업 디바운스(2초)
  var BACKUP_MAX_CHARS = 4 * 1024 * 1024;   // 로컬 백업 상한(약 4MB) — 넘으면 백업 생략
  var backupTimer = null;             // 로컬 백업 디바운스 타이머
  var AUTOSAVE_INTERVAL_MS = 45000;   // 자동 저장 주기(45초)
  var autosaveTimer = null;           // setInterval 핸들(단일)
  var autoConflictWarned = false;     // 자동 저장 409 경고 1회성 플래그(성공 시 해제)

  /* Konva 런타임 상태 */
  var konvaStage = null;
  var konvaLayer = null;
  var transformer = null;
  var zoomSharp = null;                // 확대해도 또렷하게 — 배율에 맞춰 캔버스 해상도(zoom-sharp.js)
  var nodeById = {};                   // objId → Konva 노드
  var annoMode = 'select';             // 'select'|'text'|'rect'|'ellipse'|'arrow'|'line'|'pen'|'eraser'
  var lastStrokeColor = '#000000';     // 다음 도형 기본 선 색
  var lastStrokeWidth = 2;             // 다음 도형 기본 선 굵기
  var penColor = '#e11d1d';            // 펜 색(종이 마크업 관례상 빨강 기본)
  var penWidth = PEN_WIDTH_DEFAULT;    // 펜 굵기(px)
  var penMode = 'pen';                 // 펜 팔레트 서브모드 'pen'|'hi'(형광펜) — 색/굵기/반투명 분기
  var hiColor = HI_COLOR_DEFAULT;      // 형광펜 색
  var hiWidth = HI_WIDTH_DEFAULT;      // 형광펜 굵기(px)
  var isDrawingPen = false;            // 프리핸드/지우개 포인터 스트로크 진행 중(터치 팬/핀치 억제 = 팜 리젝션)
  var lastPointerType = 'mouse';       // 최근 스테이지 pointerdown 입력 종류(pen/mouse/touch) — 손가락 드래그 차단용
  var editingTextarea = null;          // 활성 텍스트 오버레이(있으면 편집 중; contenteditable div)
  var editCtx = null;                  // 리치 편집 컨텍스트 {id, area, isNew, size, align}
  var commitActiveEdit = null;         // 활성 편집 즉시 커밋 훅(stage down/save/export 공용)
  var suppressLogoHideUntil = 0;       // 로고 셀 열림 제스처의 같은 native click 억제 창(ms 타임스탬프)
  var textJustOpenedUntil = 0;         // 새 텍스트 오버레이 보호창 — 직후 stage down의 handler-blur 방지
  var lastDownTs = -1000;              // stage mousedown 이중발화 dedupe: 직전 처리 down의 timeStamp
  var lastDownX = -9999;               // 직전 처리 down의 clientX
  var lastDownY = -9999;               // 직전 처리 down의 clientY

  function currentSheet() { return state.sheets[current]; }
  function cloneSheet(s) { return JSON.parse(JSON.stringify(s)); }
  function findObj(id) {
    var cs = currentSheet();
    if (!cs) { return null; }
    var objs = cs.objects || [];
    for (var i = 0; i < objs.length; i++) { if (objs[i].id === id) { return objs[i]; } }
    return null;
  }

  function newSheet(name, d) {
    var form = cloneForm(d);
    form.bom_row = '1';   // 자재표 줄은 새 자리에 깔았다 — 열 때 다시 옮기지 않는다(moveBomRowTop)
    return { id: rid('s-'), name: name, form: form, objects: seedPresetObjects(), presets_seeded: true };
  }

  function seedPresetObjects() {
    // 왼쪽 빈칸은 현장 사진 자리, 오른쪽 위는 발주 리스트 칸 — 자리표 한 줄을 맨 위, 칸 앞에 붙여 깐다.
    var kinds = Object.keys(PRESETS), size = loadPreferredTextSize();
    var objs = kinds.map(function (kind) {
      return {
        id: rid('o-'), type: 'text', x: 0, y: PRESET_TOP_Y, w: 1,
        text: PRESETS[kind] + '\n', size: size, color: '#000000', bold: false, align: 'left', rotation: 0, autoWidth: true
      };
    });
    var boxes = objs.map(bomTextBox), xs = bomRowXs(boxes) || bomRowXs(boxes, true);
    objs.forEach(function (o, i) { o.x = xs[i]; });
    return objs;
  }

  /** 글자 상자 폭 · 높이(가장 긴 줄 폭 · 줄 수 × 1.25) — Konva 와 같은 measureText, 못 재면 글자 수로 어림. */
  function bomTextBox(o) {
    var size = sizeOrDefault(o.size), rows = String(o.text || '').replace(/\n$/, '').split('\n');
    var w = Math.max.apply(null, rows.map(function (r) {
      try { return measureRunWidth(r, size, !!o.bold); } catch (e) { return r.length * size * 0.62; }
    }));
    return { w: Math.ceil(w) + 4, h: Math.round(rows.length * size * 1.25), size: size };
  }

  /** 자재표 줄 x 들 — 오른쪽 끝 PRESET_ROW_RIGHT, 칸 사이 글자 크기 × 3(넘치면 24 까지 줄인다). 그래도 넘치면 null,
      force = 넘쳐도 왼쪽 끝(PRESET_ROW_LEFT)부터 24 간격으로. */
  function bomRowXs(boxes, force) {
    if (!boxes.length) { return []; }
    var size = Math.max.apply(null, boxes.map(function (b) { return b.size; })), wsum = boxes.reduce(function (a, b) { return a + b.w; }, 0);
    var n = boxes.length - 1, room = PRESET_ROW_RIGHT - PRESET_ROW_LEFT - wsum, gap = n ? Math.min(size * 3, room / n) : 0;
    var x = PRESET_ROW_RIGHT - wsum - gap * n;
    if (n ? gap < 24 : x < PRESET_ROW_LEFT) {
      if (!force) { return null; }
      gap = 24;
      x = PRESET_ROW_LEFT;
    }
    return boxes.map(function (b) { var at = Math.round(x); x += b.w + gap; return at; });
  }

  /** 이미 쓴 V1 시트의 자재표([SR] · [EP] · [DOOR] · [옷봉] · [마이다] 머리글 글자 — 치수를 적은 것도)를 맨 위 줄로 옮긴다(11-03 사용자 '둘 다').
      시트마다 한 번(form.bom_row). 옮길 자리에 다른 그림 · 글 · 도형이 걸리거나 줄이 안 들어가면 완성된 도면을 망치지 않게 그대로 둔다.
      V2 로 정리한 시트(v2_layout)는 V2 배치가 놓으니 건드리지 않는다. 옮기면 true. */
  function moveBomRowTop(sheet) {
    var form = sheet.form || (sheet.form = {});
    if (form.bom_row === '1' || form.v2_layout || UI === 'v2') { return false; }
    var labels = Object.keys(PRESETS).map(function (k) { return PRESETS[k]; });
    function kindOf(o) {
      if (!o || o.type !== 'text' || o.locked || normalizeRotation(o.rotation)) { return -1; }
      return labels.indexOf(String(o.text || '').split('\n')[0].trim());
    }
    var boms = (sheet.objects || []).filter(function (o) { return kindOf(o) >= 0; })
      .sort(function (a, b) { return (kindOf(a) - kindOf(b)) || (a.x - b.x); });
    if (!boms.length) { form.bom_row = '1'; return false; }
    var boxes = boms.map(bomTextBox), xs = bomRowXs(boxes);
    if (!xs) { return false; }
    var target = boms.map(function (o, i) { return { x: xs[i], y: PRESET_TOP_Y, w: boxes[i].w, h: boxes[i].h }; });
    var others = (sheet.objects || []).filter(function (o) { return boms.indexOf(o) < 0; }).map(bomObjBox);
    if (others.some(function (r) { return !r; })) { return false; }   // 크기를 모르는 것(돌린 그림 등)이 있으면 손대지 않는다
    others = others.concat(partFormBoxes(sheet));
    if (target.some(function (t) { return others.some(function (r) { return t.x < r.x + r.w && r.x < t.x + t.w && t.y < r.y + r.h && r.y < t.y + t.h; }); })) { return false; }
    var moved = boms.some(function (o, i) { return o.x !== target[i].x || o.y !== target[i].y; });
    boms.forEach(function (o, i) { o.x = target[i].x; o.y = target[i].y; });
    form.bom_row = '1';
    return moved;
  }

  /** 객체 상자(돌리지 않은 것만 — 돌렸으면 null): 글자 = bomTextBox, 선 · 화살표 · 펜 = 점들, 타원 = 가운데 기준, 그림 · 네모 = x y w h. */
  function bomObjBox(o) {
    if (normalizeRotation(o.rotation)) { return null; }
    if (o.type === 'text') { var t = bomTextBox(o); return { x: o.x, y: o.y, w: t.w, h: t.h }; }
    if (o.points && o.points.length >= 2) {
      var xs = [], ys = [];
      for (var i = 0; i + 1 < o.points.length; i += 2) { xs.push(o.points[i] + (o.x || 0)); ys.push(o.points[i + 1] + (o.y || 0)); }
      var x0 = Math.min.apply(null, xs), y0 = Math.min.apply(null, ys);
      return { x: x0, y: y0, w: Math.max.apply(null, xs) - x0 + 1, h: Math.max.apply(null, ys) - y0 + 1 };
    }
    if (o.type === 'ellipse') { return { x: o.x - (o.w || 0) / 2, y: o.y - (o.h || 0) / 2, w: o.w || 0, h: o.h || 0 }; }
    return isFiniteNum(o.w) && isFiniteNum(o.h) ? { x: o.x, y: o.y, w: o.w, h: o.h } : null;
  }

  /** 라벨만 있고 아직 내용을 안 쓴 프리셋 텍스트(자리표)인가. */
  function isPresetPlaceholder(o) {
    if (!o || o.type !== 'text' || o.locked) { return false; }
    var t = String(o.text || '').replace(/\n$/, '');
    return Object.keys(PRESETS).some(function (k) { return PRESETS[k] === t; });
  }

  function cloneForm(d) {
    d = d || {};
    var f = {};
    Object.keys(d).forEach(function (k) {
      if (k === 'checks' || k === 'layout' || k === 'cell_font') { return; }
      f[k] = (d[k] == null) ? '' : String(d[k]);
    });
    var ck = d.checks || {};
    f.checks = {};
    CHECK_KEYS.forEach(function (k) { f.checks[k] = !!ck[k]; });
    f.layout = sanitizeLayout(d.layout);
    f.cell_font = sanitizeCellFont(d.cell_font);
    return f;
  }

  /** 현재 시트의 실행 취소/다시 실행 스택을 undoStack/redoStack 에 연결한다(없으면 새로 만든다). */
  function bindSheetHistory() {
    var cs = currentSheet();
    if (!cs || !cs.id) { undoStack = []; redoStack = []; return; }
    var h = sheetHistories[cs.id];
    if (!h) { h = sheetHistories[cs.id] = { undo: [], redo: [] }; }
    undoStack = h.undo;
    redoStack = h.redo;
  }

  /** 전체 이력 초기화(서버 상태 재로드) — 모든 시트 스택을 버리고 현재 시트에 새로 연결한다. */
  function resetAllHistories() {
    sheetHistories = {};
    bindSheetHistory();
  }

  function pushUndoSnapshot(snap) {
    undoStack.push(snap);
    if (undoStack.length > 50) { undoStack.shift(); }
    redoStack.length = 0;
  }

  function recordUndo() { pushUndoSnapshot(cloneSheet(currentSheet())); }

  /** 되돌리기 이력에서 꺼낸 시트로 바꾼다. 자재표 계산 칸 입력(calc)과 시공 체크리스트(checklist)는 그림 편집 이력이 아니라
      지금 값을 그대로 이어 쓴다(되돌리기가 계산 칸에 친 숫자나 적어 둔 글을 지우지 않게). */
  function swapInHistory(next) {
    var now = currentSheet();
    if (now.calc) { next.calc = now.calc; } else { delete next.calc; }
    if (now.checklist) { next.checklist = now.checklist; } else { delete next.checklist; }
    state.sheets[current] = next;
  }

  function undo() {
    if (!undoStack.length) { partSplitHint(false); return; }   // 나누기로 생긴 시트면 어디서 되돌리는지 알린다
    redoStack.push(cloneSheet(currentSheet()));
    swapInHistory(undoStack.pop());
    partSplitUndone();   // 자동 배치 '시트 나누기'를 되돌렸으면 새 시트로 옮긴 그림도 거둔다(두 시트에 겹치지 않게)
    deselect();
    renderForm();
    rebuildAnno();
    markDirty();
    memoryLabelsChanged();   // 되돌린 이름표도 기억에 맞춘다
  }

  function redo() {
    if (!redoStack.length) { partSplitHint(true); return; }   // 나누기를 막 되돌린 시트면 다시 나누는 길을 알린다
    undoStack.push(cloneSheet(currentSheet()));
    swapInHistory(redoStack.pop());
    deselect();
    renderForm();
    rebuildAnno();
    markDirty();
    memoryLabelsChanged();
  }

  function markDirty() { dirty = true; userDirty = true; updateSaveState(); scheduleBackup(); emitCore('change'); }

  /* ---- 로컬 비상 백업(브라우저 localStorage) --------------------------------
     서버 저장 전에 탭이 죽어도 작업을 되살리도록, 변경 2초 뒤 시트 전체를 이 브라우저에 적어 둔다.
     서버 저장 성공 시 지운다. 열람 전용(canSave=false)이면 백업·복원 모두 하지 않는다. */
  function backupKey() { return 'dws-backup:' + String(ORDER_ID || ''); }

  function scheduleBackup() {
    if (!canSave || !hydrated) { return; }
    if (backupTimer) { clearTimeout(backupTimer); }
    backupTimer = setTimeout(writeBackup, BACKUP_DEBOUNCE_MS);
  }

  function writeBackup() {
    backupTimer = null;
    if (!canSave || !hydrated || !dirty) { return; }
    try {
      var raw = JSON.stringify({ ts: Date.now(), base_updated_at: baseUpdatedAt, sheets: state.sheets });
      if (raw.length > BACKUP_MAX_CHARS) { return; }   // 너무 크면 생략(저장소 한도 초과 방지)
      window.localStorage.setItem(backupKey(), raw);
    } catch (e) { /* 사생활 보호 모드·저장소 가득 참 — 백업만 포기하고 작업은 계속 */ }
  }

  function clearBackup() {
    if (backupTimer) { clearTimeout(backupTimer); backupTimer = null; }
    try { window.localStorage.removeItem(backupKey()); } catch (e) { /* 무시 */ }
  }

  function readBackup() {
    try {
      var raw = window.localStorage.getItem(backupKey());
      if (!raw) { return null; }
      var b = JSON.parse(raw);
      if (!b || !b.sheets || !b.sheets.length) { return null; }
      return b;
    } catch (e) { return null; }
  }

  function hhmm(d) {
    function two(n) { return (n < 10 ? '0' : '') + n; }
    return two(d.getHours()) + ':' + two(d.getMinutes());
  }

  /** 로드 직후 1회: 서버 내용과 다른 백업이 있으면 복원 배너를 띄운다(막지 않는 배너). */
  function offerBackupRestore() {
    if (!els.restoreBanner) { return; }
    els.restoreBanner.hidden = true;
    if (!canSave) { return; }
    var b = readBackup();
    if (!b) { return; }
    var same = false;
    try { same = JSON.stringify(b.sheets) === JSON.stringify(state.sheets); } catch (e) { same = false; }
    if (same) { clearBackup(); return; }   // 서버와 같으면 되살릴 것이 없다
    var d = new Date(b.ts || Date.now());
    if (els.restoreText) {
      els.restoreText.textContent = '저장되지 않은 작업이 있습니다 (' + (d.getMonth() + 1) + '/' + d.getDate() + ' ' + hhmm(d) + ')';
    }
    els.restoreBanner.hidden = false;
  }

  /** 복원: 백업 시트를 불러와 dirty 로 표시(저장은 사람이 하거나 자동 저장이 한다). */
  function restoreBackup() {
    var b = readBackup();
    if (els.restoreBanner) { els.restoreBanner.hidden = true; }
    if (!b || !canSave) { return; }
    state = normalizeState({ v: 1, sheets: b.sheets });
    current = 0;
    resetAllHistories();   // 백업 복원 = 상태 통째 교체 → 시트별 이력 전부 초기화
    deselect();
    renderProducts();
    renderTabs();
    renderForm();
    rebuildAnno();
    markDirty();
    toast('저장되지 않은 작업을 복원했습니다. 저장 버튼을 눌러 서버에 반영하세요.');
  }

  function discardBackup() {
    clearBackup();
    if (els.restoreBanner) { els.restoreBanner.hidden = true; }
  }

  /* ========================================================================
   * [3] form render
   * ====================================================================== */
  var els = {};

  function cacheDom() {
    els.customer = document.getElementById('dws-customer');
    els.readonlyBanner = document.getElementById('dws-readonly-banner');
    els.autosaveBanner = document.getElementById('dws-autosave-banner');
    els.autosaveBannerReason = document.getElementById('dws-autosave-banner-reason');
    els.saveStatus = document.getElementById('dws-save-status');
    els.restoreBanner = document.getElementById('dws-restore-banner');
    els.restoreText = document.getElementById('dws-restore-text');
    els.restoreBtn = document.getElementById('dws-btn-restore');
    els.restoreDiscardBtn = document.getElementById('dws-btn-restore-discard');
    els.products = document.getElementById('dws-products');
    els.productList = document.getElementById('dws-product-list');
    els.productToggle = document.getElementById('dws-products-toggle');
    els.panelBtn = document.getElementById('dws-btn-panel');
    els.productsBackdrop = document.getElementById('dws-products-backdrop');
    els.photos = document.getElementById('dws-photos');
    els.photosTitle = document.getElementById('dws-photos-title');
    els.photosToggle = document.getElementById('dws-photos-toggle');
    els.photoGrid = document.getElementById('dws-photo-grid');
    els.pending = document.getElementById('dws-pending');
    els.pendingTitle = document.getElementById('dws-pending-title');
    els.pendingToggle = document.getElementById('dws-pending-toggle');
    els.pendingGrid = document.getElementById('dws-pending-grid');
    els.delSavedBtn = document.getElementById('dws-btn-delete-saved');
    els.orderToggle = document.getElementById('dws-orderlist-toggle');
    els.orderOn = document.getElementById('dws-orderlist-on');
    els.lightbox = document.getElementById('dws-lightbox');
    els.lightboxImg = document.getElementById('dws-lightbox-img');
    els.lightboxClose = document.getElementById('dws-lightbox-close');
    els.help = document.getElementById('dws-help');
    els.helpClose = document.getElementById('dws-help-close');
    els.helpBtn = document.getElementById('dws-btn-help');
    els.tabbar = document.getElementById('dws-tabbar');
    els.canvas = document.getElementById('dws-canvas');
    els.empty = document.getElementById('dws-empty');
    els.emptyAdd = document.getElementById('dws-empty-add');
    els.wrap = document.getElementById('dws-stage-wrap');
    els.stage = document.getElementById('dws-stage');
    els.form = document.getElementById('dws-form');
    els.anno = document.getElementById('dws-anno');
    els.logoCell = document.getElementById('dws-logo-cell');
    els.logoImg = document.getElementById('dws-logo-img');
    els.logoPopup = document.getElementById('dws-logo-popup');
    els.saveBtn = document.getElementById('dws-btn-save');
    els.saveAllBtn = document.getElementById('dws-btn-save-all');
    els.roomPushBtn = document.getElementById('dws-btn-room-push');
    els.zoomRange = document.getElementById('dws-zoom-range');
    els.zoomLabel = document.getElementById('dws-zoom-label');
    els.fileInput = document.getElementById('dws-file-input');
    els.mtTrim = document.getElementById('dws-mt-trim');
    els.mtFlipX = document.getElementById('dws-mt-flip-x');
    els.mtFlipY = document.getElementById('dws-mt-flip-y');
    els.mtLockBtns = ['text', 'image', 'shape'].map(function (k) { return document.getElementById('dws-mt-lock-' + k); }).filter(Boolean);
    els.mtEyedropBtns = ['text', 'shape'].map(function (k) { return document.getElementById('dws-mt-eyedrop-' + k); }).filter(Boolean);
    els.presetMenu = document.getElementById('dws-preset-menu');
    els.shapeMenu = document.getElementById('dws-shape-menu');
    els.exportMenu = document.getElementById('dws-export-menu');
    els.toolsMenu = document.getElementById('dws-tools-menu');   // 앱바 '도구 ▾'(좁은 폭 묶음, wizard-chrome.js)
    els.mt = document.getElementById('dws-minitoolbar');
    els.mtText = document.getElementById('dws-mt-text');
    els.mtPresetBtn = document.getElementById('dws-mt-preset-btn');
    els.mtPresetMenu = document.getElementById('dws-mt-preset-menu');
    els.mtImage = document.getElementById('dws-mt-image');
    els.mtPart = document.getElementById('dws-mt-part');
    els.mtShape = document.getElementById('dws-mt-shape');
    els.mtSize = document.getElementById('dws-mt-size');
    els.mtBold = document.getElementById('dws-mt-bold');
    els.mtAlign = document.getElementById('dws-mt-align');
    els.mtRatio = document.getElementById('dws-mt-ratio');
    els.mtStroke = document.getElementById('dws-mt-stroke');
    els.versionDialog = document.getElementById('dws-version-dialog');
    els.versionList = document.getElementById('dws-version-list');
    els.toastHost = document.getElementById('dws-toast-host');
    els.mobileNotice = document.getElementById('dws-mobile-notice');
    els.modeHint = document.getElementById('dws-mode-hint');
    els.penPalette = document.getElementById('dws-pen-palette');
    els.fontDecBtn = document.getElementById('dws-btn-font-dec');
    els.fontIncBtn = document.getElementById('dws-btn-font-inc');
    els.tableResetBtn = document.getElementById('dws-btn-table-reset');
    els.dividers = document.getElementById('dws-dividers');
    els.alignToolbar = document.getElementById('dws-aligntoolbar');
  }

  function formCells() { return Array.prototype.slice.call(els.form.querySelectorAll('[data-dws-form-key]')); }
  function checkEls() { return Array.prototype.slice.call(els.form.querySelectorAll('[data-dws-check]')); }

  /* 이미 저장된 도면의 '010-1111-2222 /010-3333-4444' 도 서버 포맷(format_phone_no_prefix)처럼 줄마다 하나로 */
  function splitPhones(v) {
    var parts = v.split(/[\/,;\n]+/).map(function (p) { return p.trim(); }).filter(Boolean);
    if (parts.length < 2) { return v; }
    return parts.map(function (p) {
      var d = p.replace(/[^0-9]/g, '');
      return (d.length === 11 && d.indexOf('010') === 0) ? d.slice(3, 7) + '-' + d.slice(7) : p;
    }).join('\n');
  }

  /* 칸 크기는 종이 양식에 고정 — 글이 넘치면 글씨만 줄여 칸 안에 맞춘다(최소 7px).
     시작 크기는 표 글자 설정값(data-dws-base-font, applyFormLayout 가 기록). */
  function fitCellText(el) {
    var base = parseFloat(el.getAttribute('data-dws-base-font'));
    el.style.fontSize = base ? base + 'px' : '';
    if (!el.clientHeight) { return; }   // 숨은 상태면 잴 수 없다
    var size = parseFloat(getComputedStyle(el).fontSize) || 16;
    while (size > 7 && (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)) {
      size -= 0.5;
      el.style.fontSize = size + 'px';
    }
  }

  /* V2 아래 띠 '장 N / 시트 수' — 도면 번호가 '-'(제품 1개 주문 규칙)나 빈칸이면 몇 번째 시트인지 보인다('장 - / 1' → '1 / 1').
     화면 · PNG 글만 바꾸고 저장 값('-' · 파일 이름 규칙)은 그대로. 번호가 매겨진 시트가 있으면(여러 제품) 손대지 않는다. */
  function v2PageText(text) {
    var t = text.trim();
    if (t !== '' && t !== '-') { return text; }
    var numbered = state.sheets.some(function (s) { return /^\d+$/.test(String((s.form || {}).page_no == null ? '' : s.form.page_no).trim()); });
    return numbered ? text : String(current + 1);
  }

  function renderForm() {
    var cs = currentSheet();
    if (!cs) { return; }   // 시트 0개(빈 상태): 빈 안내 오버레이는 renderTabs 가 표시
    var form = cs.form || {};
    formCells().forEach(function (el) {
      var k = el.getAttribute('data-dws-form-key');
      el.textContent = (form[k] != null) ? String(form[k]) : '';
      if (k === 'phone') { el.textContent = splitPhones(el.textContent); }
      if (k === 'page_no' && UI === 'v2') { el.textContent = v2PageText(el.textContent); }
    });
    renderChecks();
    renderOrderList(form);
    renderLogo(form.logo);
    applyFormLayout(cs);
  }

  function renderChecks() {
    var cs = currentSheet();
    if (!cs) { return; }
    var checks = (cs.form || {}).checks || {};
    checkEls().forEach(function (el) {
      var k = el.getAttribute('data-dws-check');
      var on = !!checks[k];
      el.textContent = on ? '✓' : '';
      el.classList.toggle('dws-check-on', on);
    });
  }

  /** 발주 리스트 칸(V1 오른쪽 위) — form.order_list_on='1' 일 때만 보인다. 체크 칸은 편집 권한일 때만. */
  function renderOrderList(form) {
    if (!els.orderToggle || !document.getElementById('dws-orderbox')) { return; }
    var on = form.order_list_on === '1';
    els.form.classList.toggle('dws-order-on', on);
    els.orderOn.checked = on;
    els.orderToggle.hidden = !canSave;
  }

  function toggleOrderList() {
    var cs = currentSheet();
    if (!canSave || !cs) { renderForm(); return; }
    recordUndo();
    cs.form.order_list_on = els.orderOn.checked ? '1' : '';
    renderForm();
    markDirty();
    emitCore('orderbox', { on: cs.form.order_list_on === '1' });   // V2 칸 배치가 칸을 비켜 다시 놓는다(v2-shell · v2-plan ORDER_BOX)
    if (UI !== 'v2' && cs.form.order_list_on === '1' && orderBoxCovered(cs) > 0) {   // V1 은 스스로 옮기지 않는다 — 그림이 칸 위로 그려지니 알린다
      toast('그림 ' + orderBoxCovered(cs) + '장이 발주 리스트 칸에 걸려요 — [자동 배치]를 누르면 비켜 놓아요');
    }
  }

  /** 발주 리스트 칸(PART_FRAME.orderBox)에 걸친 그림 수. */
  function orderBoxCovered(s) {
    var b = PART_FRAME.orderBox;
    return (s.objects || []).filter(function (o) {
      var r = o.type === 'image' ? partObjRect(o) : null;
      return r && r.x < b.x + b.w && b.x < r.x + r.w && r.y < b.y + b.h && b.y < r.y + r.h;
    }).length;
  }

  /** PARTNER-03: 외부 협력사 주문인가 — 서버 기본값이 'partner'(협력사 로고)·'none'(빈칸)일 때. */
  function isPartnerLogoOrder() {
    var d = (defaults && defaults.logo) || '';
    return d === 'partner' || d === 'none';
  }

  function renderLogo(logo) {
    // 협력사 주문: 협력사 로고(같은 출처 — PNG 내보내기 캔버스에 들어가야 한다) 또는 빈칸.
    if (isPartnerLogoOrder()) {
      var partner = (defaults.logo === 'partner');
      els.logoImg.hidden = !partner;
      if (partner) {
        els.logoImg.onerror = function () { els.logoImg.hidden = true; };
        els.logoImg.src = '/api/partner/orders/' + ORDER_ID + '/logo';
      }
      return;
    }
    if (isOrdererLogo(logo)) { renderOrdererLogo(logo); return; }
    // 라홈·옛 값 'benissimo'(이미 저장된 시트)만 그 로고, 그 외('haud'/'none'/빈값/기타)는 하우드 로고
    // (하위호환: 기존 저장 'none'도 하우드로 렌더).
    var src = '/static/images/haud-logo.png';
    if (logo === 'lahom') { src = '/static/images/lahom-logo.png'; }
    else if (logo === 'benissimo') { src = '/static/images/benissimo-logo.png'; }
    els.logoImg.onerror = null;
    els.logoImg.src = src;
    els.logoImg.hidden = false;
  }

  function isOrdererLogo(v) { return typeof v === 'string' && v.indexOf('orderer:') === 0; }

  /** 등록 발주사 로고 — 앱을 거친 같은 출처 그림(PNG 내보내기에 들어간다). 못 읽으면(지운 로고 등) 숨긴다. */
  function renderOrdererLogo(key) {
    var opt = logoOptions.filter(function (o) { return o.key === key; })[0];
    els.logoImg.onerror = function () { els.logoImg.hidden = true; };
    els.logoImg.src = opt ? opt.src : '/api/erp/orderer-logos/' + encodeURIComponent(key.slice(8)) + '/image';
    els.logoImg.hidden = false;
  }

  /** 로고 팝업의 등록 발주사 버튼들(하우드 · 라홈 뒤). */
  function renderLogoPopupOrderers() {
    var box = document.getElementById('dws-logo-popup-orderers');
    if (!box) { return; }
    box.textContent = '';
    logoOptions.forEach(function (o) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'dws-popup-item';
      b.setAttribute('data-logo', o.key);
      b.textContent = o.name;
      box.appendChild(b);
    });
  }

  function syncEditable(el) {
    var k = el.getAttribute('data-dws-form-key');
    if (!k) { return; }
    fitCellText(el);
    var cs = currentSheet();
    if (!cs) { return; }
    cs.form[k] = el.textContent;
    markDirty();
  }

  function toggleCheck(key) {
    if (!canSave || !currentSheet()) { return; }
    recordUndo();
    var checks = currentSheet().form.checks || (currentSheet().form.checks = {});
    checks[key] = !checks[key];
    renderChecks();
    markDirty();
  }

  /** 편집 리스너 배선(저장 권한 있을 때만). 캔버스가 위에 있어 폼 클릭은 passthrough로 전달됨. */
  function wireFormEditing() {
    if (!canSave) { return; }
    if (els.form.getAttribute('data-dws-wired') === '1') { return; }
    els.form.setAttribute('data-dws-wired', '1');
    formCells().forEach(function (el) {
      el.setAttribute('contenteditable', 'plaintext-only');
      el.addEventListener('focus', function () { el._dwsPushed = false; });
      el.addEventListener('input', function () {
        if (!el._dwsPushed) { recordUndo(); el._dwsPushed = true; }
        syncEditable(el);
      });
    });
    checkEls().forEach(function (el) {
      el.addEventListener('click', function () { toggleCheck(el.getAttribute('data-dws-check')); });
    });
    els.logoCell.addEventListener('click', function (e) { e.stopPropagation(); openLogoPopup(); });
    if (els.orderOn) { els.orderOn.addEventListener('change', toggleOrderList); }
  }

  /* ---- 표 레이아웃 렌더 엔진 (CSS 고정 → JS 주도, 단일 소스=state) -------- */
  /** 표 셀·그리드라인 DOM 참조를 1회 캐시(정적 DOM, 시트 전환 시 재사용). */
  function cacheLayoutEls() {
    var f = els.form;
    function g(cls) { return f.querySelector('.' + cls); }
    els.lay = {
      aL1: g('dws-c-a-l1'), aL2: g('dws-c-a-l2'), aL3: g('dws-c-a-l3'), aL4: g('dws-c-a-l4'),
      aProduct: g('dws-c-a-product'), aL5: g('dws-c-a-l5'), aSite: g('dws-c-a-sitespec'),
      aL6: g('dws-c-a-l6'), aSales: g('dws-c-a-sales'),
      bCdate: g('dws-c-b-cdate'), bCname: g('dws-c-b-cname'), bPhone: g('dws-c-b-phone'),
      bL1: g('dws-c-b-l1'), bColor: g('dws-c-b-color'), bL2: g('dws-c-b-l2'),
      bW300: g('dws-c-b-w300'), bL3: g('dws-c-b-l3'), bMphone: g('dws-c-b-mphone'),
      addrLabel: g('dws-c-cd-addrlabel'), addr: g('dws-c-cd-addr'),
      handleLabel: g('dws-c-c-handlelabel'), handle: g('dws-c-c-handle'),
      drawerLabel: g('dws-c-d-drawerlabel'), drawer: g('dws-c-d-drawer'),
      etcLabel: g('dws-c-cd-etclabel'), misc: g('dws-c-cd-misc'), logo: g('dws-c-cd-logo'),
      topFrame: g('dws-table-frame'),
      hAb: g('dws-hline-ab'), hBc: g('dws-hline-bc'), hCd: g('dws-hline-cd'),
      vC1: g('dws-v-123'), vC2: g('dws-v-211'), vC3: g('dws-v-310'), vC4: g('dws-v-399'),
      vC5: g('dws-v-728'), vC6: g('dws-v-820'), vC7: g('dws-v-1227'), vC8: g('dws-v-1330'),
      vAddr: g('dws-v-89'),
      cells: f.querySelectorAll('.dws-cell')
    };
  }

  function setBox(el, left, top, width, height) {
    if (!el) { return; }
    el.style.left = left + 'px'; el.style.top = top + 'px';
    el.style.width = width + 'px'; el.style.height = height + 'px';
  }
  function setHLine(el, left, top, width) {
    if (!el) { return; }
    el.style.left = left + 'px'; el.style.top = top + 'px';
    el.style.width = width + 'px'; el.style.height = '1px';
  }
  function setVLine(el, left, top, height) {
    if (!el) { return; }
    el.style.left = left + 'px'; el.style.top = top + 'px';
    el.style.width = '1px'; el.style.height = height + 'px';
  }

  /** 시트 layout+cell_font → 셀/그리드라인/폰트 style 직접 세팅 + 히트존 재배치. */
  function applyFormLayout(sheet) {
    if (!els.lay) { return; }
    var s = sheet || currentSheet();
    if (!s) { return; }
    var form = s.form || {};
    var L = sanitizeLayout(form.layout);
    var font = sanitizeCellFont(form.cell_font);
    var c = L.cols, addr = L.addr, r = L.rows, top = L.top;
    var X0 = TBL_X0, X1 = TBL_X1, Y1 = TBL_Y1;
    var aTop = top, aH = r[0] - top;
    var bTop = r[0], bH = r[1] - r[0];
    var cdTop = r[1], cdH = Y1 - r[1];
    var cTop = r[1], cH = r[2] - r[1];
    var dTop = r[2], dH = Y1 - r[2];
    var q = els.lay;
    // A행 (라벨/값 9칸)
    setBox(q.aL1, X0, aTop, c[0] - X0, aH); setBox(q.aL2, c[0], aTop, c[1] - c[0], aH);
    setBox(q.aL3, c[1], aTop, c[2] - c[1], aH); setBox(q.aL4, c[2], aTop, c[3] - c[2], aH);
    setBox(q.aProduct, c[3], aTop, c[4] - c[3], aH); setBox(q.aL5, c[4], aTop, c[5] - c[4], aH);
    setBox(q.aSite, c[5], aTop, c[6] - c[5], aH); setBox(q.aL6, c[6], aTop, c[7] - c[6], aH);
    setBox(q.aSales, c[7], aTop, X1 - c[7], aH);
    // B행
    setBox(q.bCdate, X0, bTop, c[0] - X0, bH); setBox(q.bCname, c[0], bTop, c[1] - c[0], bH);
    setBox(q.bPhone, c[1], bTop, c[2] - c[1], bH); setBox(q.bL1, c[2], bTop, c[3] - c[2], bH);
    setBox(q.bColor, c[3], bTop, c[4] - c[3], bH); setBox(q.bL2, c[4], bTop, c[5] - c[4], bH);
    setBox(q.bW300, c[5], bTop, c[6] - c[5], bH); setBox(q.bL3, c[6], bTop, c[7] - c[6], bH);
    setBox(q.bMphone, c[7], bTop, X1 - c[7], bH);
    // C/D행 (주소/기타/로고는 C+D 병합, 손잡이·서랍은 각 행)
    setBox(q.addrLabel, X0, cdTop, addr - X0, cdH); setBox(q.addr, addr, cdTop, c[2] - addr, cdH);
    setBox(q.handleLabel, c[2], cTop, c[3] - c[2], cH); setBox(q.handle, c[3], cTop, c[4] - c[3], cH);
    setBox(q.drawerLabel, c[2], dTop, c[3] - c[2], dH); setBox(q.drawer, c[3], dTop, c[4] - c[3], dH);
    setBox(q.etcLabel, c[4], cdTop, c[5] - c[4], cdH); setBox(q.misc, c[5], cdTop, c[6] - c[5], cdH);
    setBox(q.logo, c[6], cdTop, X1 - c[6], cdH);
    // 표 상단 프레임(top 이동 반영 — 좌/우/폭은 CSS 유지, y만 갱신)
    if (q.topFrame) { q.topFrame.style.top = top + 'px'; }
    // 그리드 라인
    setHLine(q.hAb, X0, r[0], X1 - X0); setHLine(q.hBc, X0, r[1], X1 - X0);
    setHLine(q.hCd, c[2], r[2], c[4] - c[2]);
    setVLine(q.vC1, c[0], top, r[1] - top); setVLine(q.vC2, c[1], top, r[1] - top);
    setVLine(q.vC3, c[2], top, Y1 - top); setVLine(q.vC4, c[3], top, Y1 - top);
    setVLine(q.vC5, c[4], top, Y1 - top); setVLine(q.vC6, c[5], top, Y1 - top);
    setVLine(q.vC7, c[6], top, Y1 - top); setVLine(q.vC8, c[7], top, r[1] - top);
    setVLine(q.vAddr, addr, r[1], Y1 - r[1]);
    // 폰트(표 셀 전체 동일)
    if (q.cells) { Array.prototype.forEach.call(q.cells, function (el) { el.setAttribute('data-dws-base-font', font); }); }
    if (els.fontDecBtn) { els.fontDecBtn.title = '표 글자 작게 (현재 ' + font + 'px)'; }
    if (els.fontIncBtn) { els.fontIncBtn.title = '표 글자 크게 (현재 ' + font + 'px)'; }
    positionDividers(L);
    if (q.cells) { Array.prototype.forEach.call(q.cells, fitCellText); }
  }

  /* ---- 경계선 드래그(열/행 폭 조절) --------------------------------------- */
  function positionDividers(L) {
    if (!els.divEls) { return; }
    var cs = currentSheet();
    if (!cs) { return; }
    L = L || sanitizeLayout(cs.form.layout);
    var c = L.cols, addr = L.addr, r = L.rows, r2 = r[1], topY = L.top;
    els.divEls.forEach(function (item) {
      var d = item.meta, el = item.el;
      if (d.kind === 'col') {
        el.style.left = (c[d.idx] - 3.5) + 'px'; el.style.top = topY + 'px';
        el.style.width = '7px'; el.style.height = ((d.span === 'ab') ? (r2 - topY) : (TBL_Y1 - topY)) + 'px';
      } else if (d.kind === 'addr') {
        el.style.left = (addr - 3.5) + 'px'; el.style.top = r2 + 'px';
        el.style.width = '7px'; el.style.height = (TBL_Y1 - r2) + 'px';
      } else if (d.kind === 'top') {
        el.style.left = TBL_X0 + 'px'; el.style.top = (topY - 3.5) + 'px';
        el.style.width = (TBL_X1 - TBL_X0) + 'px'; el.style.height = '7px';
      } else {
        var partial = (d.span === 'partial');
        el.style.left = (partial ? c[2] : TBL_X0) + 'px'; el.style.top = (r[d.idx] - 3.5) + 'px';
        el.style.width = (partial ? (c[4] - c[2]) : (TBL_X1 - TBL_X0)) + 'px'; el.style.height = '7px';
      }
    });
  }

  function dividerLogical(evt) {
    var rect = els.dividers.getBoundingClientRect();
    return { x: (evt.clientX - rect.left) / zoom, y: (evt.clientY - rect.top) / zoom };
  }

  /** 경계 이동을 제약(이웃·외곽 최소간격) 안에서 layout에 반영. logical={x}|{y}. */
  function commitDividerMove(d, logical) {
    var lay = currentSheet().form.layout;
    if (!lay || !lay.cols) { lay = currentSheet().form.layout = sanitizeLayout(lay); }
    if (!isFiniteNum(lay.top)) { lay.top = LAYOUT_DEFAULT.top; }   // 구 저장분(top 없음) 방어
    var G = COL_MIN_GAP, GR = ROW_MIN_GAP;
    if (d.kind === 'col') {
      var i = d.idx;
      var lo = (i === 0 ? TBL_X0 : lay.cols[i - 1]) + G;
      var hi = (i === 7 ? TBL_X1 : lay.cols[i + 1]) - G;
      if (i === 2) { lo = Math.max(lo, lay.addr + G); }   // c3 은 addr 오른쪽 유지
      lay.cols[i] = Math.round(clamp(logical.x, lo, hi));
    } else if (d.kind === 'addr') {
      lay.addr = Math.round(clamp(logical.x, TBL_X0 + G, lay.cols[2] - G));
    } else if (d.kind === 'top') {
      lay.top = Math.round(clamp(logical.y, TOP_MIN, lay.rows[0] - GR));   // 위=120, 아래=r1-18
    } else {
      var j = d.idx;
      var loR = (j === 0 ? lay.top : lay.rows[j - 1]) + GR;   // r1 상한은 top 아래로만
      var hiR = (j === 2 ? TBL_Y1 : lay.rows[j + 1]) - GR;
      lay.rows[j] = Math.round(clamp(logical.y, loR, hiR));
    }
  }

  function resetDivider(d) {
    recordUndo();
    if (d.kind === 'col') { commitDividerMove(d, { x: LAYOUT_DEFAULT.cols[d.idx] }); }
    else if (d.kind === 'addr') { commitDividerMove(d, { x: LAYOUT_DEFAULT.addr }); }
    else if (d.kind === 'top') { commitDividerMove(d, { y: LAYOUT_DEFAULT.top }); }
    else { commitDividerMove(d, { y: LAYOUT_DEFAULT.rows[d.idx] }); }
    markDirty();
    applyFormLayout(currentSheet());
  }

  function wireDivider(el, meta) {
    var drag = null, rafPending = false, pendingLogical = null;
    el.addEventListener('pointerdown', function (e) {
      if (!canSave || annoMode !== 'select' || !currentSheet()) { return; }
      var now = Date.now();
      if (now - (el.__dwsTapTs || 0) < 320) {   // 두 번째 탭 = 초기화(dblclick 합성 억제와 무관)
        el.__dwsTapTs = 0; e.preventDefault(); e.stopPropagation();
        resetDivider(meta); return;
      }
      el.__dwsTapTs = now;
      e.preventDefault(); e.stopPropagation();
      try { el.setPointerCapture(e.pointerId); } catch (_) { /* noop */ }
      drag = { snap: cloneSheet(currentSheet()), moved: false, pid: e.pointerId };
      dragActive = true;
    });
    el.addEventListener('pointermove', function (e) {
      if (!drag || e.pointerId !== drag.pid) { return; }
      e.preventDefault();
      pendingLogical = dividerLogical(e);
      drag.moved = true;
      if (!rafPending) {
        rafPending = true;
        requestAnimationFrame(function () {
          rafPending = false;
          if (!drag || !pendingLogical) { return; }
          commitDividerMove(meta, pendingLogical);
          applyFormLayout(currentSheet());
        });
      }
    });
    function finish() {
      if (!drag) { return; }
      try { el.releasePointerCapture(drag.pid); } catch (_) { /* noop */ }
      var moved = drag.moved, snap = drag.snap, last = pendingLogical;
      drag = null; pendingLogical = null; dragActive = false;
      if (moved) {
        if (last) { commitDividerMove(meta, last); }   // 마지막 프레임(rAF 미발화분) 확정
        el.__dwsTapTs = 0; pushUndoSnapshot(snap); markDirty(); applyFormLayout(currentSheet());
      }
    }
    el.addEventListener('pointerup', finish);
    el.addEventListener('pointercancel', function () {
      if (!drag) { return; }
      try { el.releasePointerCapture(drag.pid); } catch (_) { /* noop */ }
      var moved = drag.moved, snap = drag.snap;
      drag = null; pendingLogical = null; dragActive = false;
      if (moved) { state.sheets[current] = snap; applyFormLayout(currentSheet()); }   // 취소 = 드래그 시작 상태 복원
    });
  }

  function buildDividers() {
    if (!els.dividers) { return; }
    els.divEls = [];
    DIVIDERS.forEach(function (meta) {
      var el = document.createElement('div');
      var horizontal = (meta.kind === 'row' || meta.kind === 'top');   // 가로선=행/상단선(row-resize 커서)
      el.className = 'dws-divider dws-divider-' + (horizontal ? 'row' : 'col');
      if (meta.kind === 'top') { el.title = '드래그: 표 상단선 이동 · 더블클릭: 초기화'; }
      else if (meta.kind === 'row') { el.title = '드래그: 행 높이 조절 · 더블클릭: 초기화'; }
      else { el.title = '드래그: 열 너비 조절 · 더블클릭: 초기화'; }
      wireDivider(el, meta);
      els.dividers.appendChild(el);
      els.divEls.push({ el: el, meta: meta });
    });
  }

  /** 편집 불가·비select 모드에서 히트존 비활성(도형 드로잉·셀 편집 방해 금지). */
  function updateDividerState() {
    if (root) { root.classList.toggle('dws-dividers-off', (!canSave || annoMode !== 'select')); }
  }

  function bumpCellFont(delta) {
    if (!canSave || !currentSheet()) { return; }
    var form = currentSheet().form;
    var cur = sanitizeCellFont(form.cell_font);
    var next = clamp(cur + delta, CELL_FONT_MIN, CELL_FONT_MAX);
    if (next === cur) { return; }
    recordUndo();
    form.cell_font = next;
    markDirty();
    applyFormLayout(currentSheet());
  }

  /** 현재 시트의 표 칸 폭·행 높이·상단선·글자 크기를 기본값으로 되돌린다(원상 복구). */
  function resetTableLayout() {
    if (!canSave || !currentSheet()) { return; }
    recordUndo();
    var form = currentSheet().form;
    form.layout = {
      cols: LAYOUT_DEFAULT.cols.slice(), addr: LAYOUT_DEFAULT.addr,
      rows: LAYOUT_DEFAULT.rows.slice(), top: LAYOUT_DEFAULT.top
    };
    form.cell_font = CELL_FONT_DEFAULT;
    markDirty();
    applyFormLayout(currentSheet());   // positionDividers 포함(내부 마지막 호출)
    toast('표 칸 크기를 기본값으로 되돌렸습니다.');
  }

  /* ========================================================================
   * [4] anno layer (Konva Stage) — 렌더 / 상호작용 / 그리기 / 편집
   * ====================================================================== */

  /** Konva Stage/Layer/Transformer 생성 + 스테이지 레벨 이벤트 배선. */
  function createKonva() {
    konvaStage = new Konva.Stage({ container: els.anno, width: STAGE_W, height: STAGE_H });
    konvaLayer = new Konva.Layer();
    konvaStage.add(konvaLayer);
    if (window.FomsZoomSharp) { zoomSharp = window.FomsZoomSharp.attach(konvaStage); zoomSharp.zoom(zoom); }

    transformer = new Konva.Transformer({
      rotateEnabled: true,
      keepRatio: false,
      enabledAnchors: ['top-left', 'top-right', 'bottom-left', 'bottom-right'],
      anchorSize: 10,
      anchorStroke: '#1c62d6',
      anchorFill: '#ffffff',
      borderStroke: '#1c62d6',
      borderStrokeWidth: 1.5,
      rotateAnchorOffset: 24,
      rotationSnaps: [0, 45, 90, 135, 180, 225, 270, 315],
      rotationSnapTolerance: 6,
      // Shift+코너 리사이즈 = 비율 유지(포토샵). Konva 'default' = keepRatio() || shiftKey
      // → 이미지 비율 잠금(keepRatio true)은 그대로, 그 외엔 Shift 누르는 동안만 비율 고정.
      shiftBehavior: 'default',
      ignoreStroke: true
    });
    konvaLayer.add(transformer);

    konvaStage.on('mousedown', onStageMouseDown);
    konvaStage.on('pointerdown', onStagePointerDown);   // 펜슬/마우스 프리핸드 + 입력종류 추적(팜 리젝션)
    konvaStage.on('dblclick', onStageDblClick);
    konvaStage.on('mousemove', onStageAltHover);
    wireTransformerGroup();
  }

  /* Alt 를 누른 채 객체(또는 다중 선택 박스) 위에 있으면 복사 커서 — Alt+드래그 복제 신호.
     리사이즈/회전 앵커는 제외(Alt 로 복제되지 않는다). Alt 누름/뗌은 keydown/keyup 이 다시 맞춘다. */
  var altHoverAnno = false;
  function onStageAltHover(e) {
    var t = e.target;
    var p = t && t.getParent ? t.getParent() : null;
    altHoverAnno = !!(t && t !== konvaStage && (t.hasName('anno') || (p && p.hasName('anno')) ||
      (p === transformer && t.hasName('back'))));
    syncAltCopyCursor(!!(e.evt && e.evt.altKey));
  }
  function syncAltCopyCursor(altDown) {
    if (!els.anno) { return; }
    els.anno.classList.toggle('dws-alt-copy', !!(canSave && altDown && altHoverAnno && annoMode === 'select'));
  }

  /** 다중 선택(그룹) 이동/변형 배선 — 단일 선택은 노드별 핸들러(wireNode) 소관.
     shouldOverdrawWholeArea(true) 로 그룹 bbox 영역 드래그=전체 함께 이동, 코너 앵커=그룹 리사이즈/회전.
     각 핸들러는 isMultiSelect() 게이트로 단일 선택 경로(노드 핸들러)와 이중 처리를 회피한다. */
  function wireTransformerGroup() {
    // 다중 선택 박스(빈 곳) 드래그는 Konva 가 'back' 사각형을 끌고 노드들을 따라 붙인다 — 그 첫 이동도 축 고정.
    var back = transformer.findOne('.back');
    if (back) { wireAxisLock(back); }
    transformer.on('dragstart', function (e) {
      if (!isMultiSelect()) { return; }
      if (lastPointerType === 'touch') { transformer.stopDrag(); return; }   // 손가락 그룹 드래그 금지(팜 리젝션)
      dragActive = true;
      if (e && e.evt && e.evt.altKey) { startAltDuplicate(selectedIds.slice()); }   // Alt+드래그 = 제자리 복제
      else { recordUndo(); }
    });
    transformer.on('dragmove', function () { if (!isMultiSelect()) { return; } positionAlignToolbar(); });
    transformer.on('dragend', function () {
      altDupArmed = false;
      if (!isMultiSelect()) { return; }
      dragActive = false;
      selectedNodes().forEach(commitNode);   // commitNode 내부 markDirty
      transformer.forceUpdate();             // arrow/line commit 이 노드 내부(points/position) 재설정 → 박스 재계산
      positionAlignToolbar();
      emitMoved(selectedNodes());
    });
    transformer.on('transformstart', function () { if (!isMultiSelect()) { return; } dragActive = true; recordUndo(); });
    transformer.on('transform', function () { if (!isMultiSelect()) { return; } positionAlignToolbar(); });
    transformer.on('transformend', function () {
      if (!isMultiSelect()) { return; }
      dragActive = false;
      var nodes = selectedNodes();
      nodes.forEach(commitNode);   // commitNode 가 residual scale 를 치수로 baking
      rebuildAnno();   // state 기준 재구성(런텍스트 스냅 정리) + 다중 선택 복원
      emitMoved(nodes);
    });
  }

  /** 네이티브 이벤트 → 스테이지 논리 좌표(줌 역보정). */
  function pointerLogical(evt) {
    var rect = els.anno.getBoundingClientRect();
    return { x: (evt.clientX - rect.left) / zoom, y: (evt.clientY - rect.top) / zoom };
  }

  /* ---- 텍스트 스타일 런(글자 단위 색상/굵기) 공용 헬퍼 --------------------
     스키마: text 객체의 optional runs = [{t, c '#rrggbb', b bool}]. 개행은 t 안의
     '\n'. text(플레인 합본)=join(runs.t), color/bold=첫 런 값으로 항상 동기(SSOT).
     runs 없는 객체 = 기존 단색 Konva.Text 경로(무변경). ------------------------ */
  var MAX_TEXT_RUNS = 60;
  var _measureCanvas = null;

  /** raw runs → 검증·병합된 [{t,c,b}] 또는 null(런 없음/단일 스타일=단색 경로). */
  function sanitizeRuns(rawRuns) {
    if (!Array.isArray(rawRuns) || !rawRuns.length || rawRuns.length > MAX_TEXT_RUNS) { return null; }
    var out = [];
    for (var i = 0; i < rawRuns.length; i++) {
      var r = rawRuns[i];
      if (!r || typeof r.t !== 'string' || r.t === '') { continue; }
      var c = colorOrDefault(r.c), b = !!r.b;
      var last = out[out.length - 1];
      if (last && last.c === c && last.b === b) { last.t += r.t; }
      else { out.push({ t: r.t, c: c, b: b }); }
    }
    if (out.length <= 1) { return null; }   // 0/1 런 = 단색 경로(상태 비대 방지)
    var first = out[0];
    var allSame = out.every(function (x) { return x.c === first.c && x.b === first.b; });
    return allSame ? null : out;
  }

  /** runs 불변식 강제: text=join(t), color/bold=첫 런. 무효 런은 제거(단색 폴백). */
  function syncTextFromRuns(o) {
    var runs = sanitizeRuns(o.runs);
    if (!runs) { delete o.runs; return; }
    o.runs = runs;
    o.text = runs.map(function (r) { return r.t; }).join('');
    o.color = runs[0].c;
    o.bold = !!runs[0].b;
  }

  /** canvas 2d measureText 로 런 폭 계산(Konva 내부와 동일 엔진 → 렌더 정합). */
  function measureRunWidth(text, size, bold) {
    if (!_measureCanvas) { _measureCanvas = document.createElement('canvas'); }
    var ctx = _measureCanvas.getContext('2d');
    ctx.font = (bold ? 'bold ' : '') + size + 'px ' + ANNO_FONT;
    return ctx.measureText(String(text)).width;
  }

  /** runs → 줄 시퀀스[[{t,c,b}...], ...] ('\n' 기준 분할, 개행 문자는 제거). */
  function runsToLines(runs) {
    var lines = [[]];
    runs.forEach(function (r) {
      var parts = String(r.t).split('\n');
      for (var i = 0; i < parts.length; i++) {
        if (i > 0) { lines.push([]); }
        if (parts[i] !== '') { lines[lines.length - 1].push({ t: parts[i], c: r.c, b: r.b }); }
      }
    });
    return lines;
  }

  /* ---- 노드 빌더 ---------------------------------------------------------- */
  function buildNode(o) {
    switch (o.type) {
      case 'text': return buildText(o);
      case 'image': return buildImage(o);
      case 'rect': return buildRect(o);
      case 'ellipse': return buildEllipse(o);
      case 'arrow': return buildArrow(o);
      case 'line': return buildLine(o);
      case 'pen': return buildPen(o);
      default: return null;
    }
  }

  function tagNode(node, o) {
    node.setAttr('annoType', o.type);
    node.setAttr('objId', o.id);
    node.setAttr('annoLocked', !!o.locked);   // 잠금 객체: 이동·변형·삭제·러버밴드 선택 제외
    wireNode(node);
    return node;
  }

  // 텍스트 폭 모드: auto(기본, autoWidth 미지정 또는 true) = 내용에 맞춰 hug(자연폭, 자동
  // 줄바꿈 없음·명시 '\n'만 개행). fixed(autoWidth===false) = 지정 폭 word-wrap(높이 자동).
  function buildText(o) {
    if (o.runs && o.runs.length) { return buildRichText(o); }
    var fixed = (o.autoWidth === false);
    var cfg = {
      x: num(o.x), y: num(o.y), text: String(o.text || ''),
      fontSize: sizeOrDefault(o.size), fill: colorOrDefault(o.color), fontFamily: ANNO_FONT,
      fontStyle: o.bold ? 'bold' : 'normal', align: (o.align === 'center') ? 'center' : 'left',
      lineHeight: 1.25, rotation: num(o.rotation), name: 'anno', draggable: canSave
    };
    if (fixed) {
      cfg.width = num(o.w, 220); cfg.wrap = 'word';   // 지정 폭에서 word-wrap
    } else {
      cfg.wrap = 'none';                              // auto: width 미지정=자연폭 hug
    }
    var node = new Konva.Text(cfg);
    tagNode(node, o);
    if (!fixed) {
      // auto: 렌더 자연폭을 o.w 에 동기(bbox/직렬화용). 값이 같으면 재대입 skip → 불필요한
      // dirty·재렌더 루프 방지(rebuild 마다 measureText 는 결정적이라 값 안정적).
      var natural = Math.max(1, Math.round(node.width()));
      if (o.w !== natural) { o.w = natural; }
    }
    node.on('dblclick', function (e) { e.cancelBubble = true; if (canSave && !isLockedNode(node)) { startEditText(node, false); } });
    return node;
  }

  /** 런 텍스트 = Konva.Group + 줄/런별 Text 조각(글자 단위 색상/굵기). wrap 미지원(명시 개행만). */
  function buildRichText(o) {
    var size = sizeOrDefault(o.size);
    var lineHeight = size * 1.25;
    var align = (o.align === 'center') ? 'center' : 'left';
    var lines = runsToLines(o.runs);
    var lineWidths = lines.map(function (segs) {
      var w = 0;
      segs.forEach(function (s) { w += measureRunWidth(s.t, size, s.b); });
      return w;
    });
    var groupWidth = Math.max.apply(null, lineWidths.concat([1]));
    var group = new Konva.Group({
      x: num(o.x), y: num(o.y), rotation: num(o.rotation), name: 'anno', draggable: canSave
    });
    lines.forEach(function (segs, li) {
      var xOff = (align === 'center') ? (groupWidth - lineWidths[li]) / 2 : 0;
      var cursorX = xOff;
      segs.forEach(function (s) {
        group.add(new Konva.Text({
          x: cursorX, y: li * lineHeight, text: s.t, fontSize: size,
          fill: colorOrDefault(s.c), fontFamily: ANNO_FONT,
          fontStyle: s.b ? 'bold' : 'normal', lineHeight: 1.25
        }));
        cursorX += measureRunWidth(s.t, size, s.b);
      });
    });
    group.setAttr('richWidth', Math.round(groupWidth));
    if (o.w !== Math.round(groupWidth)) { o.w = Math.round(groupWidth); }   // 글자 상자 폭도 그린 폭으로(V2 자재표 간격 — 예전엔 끌어야 맞춰졌다)
    tagNode(group, o);
    group.on('dblclick', function (e) { e.cancelBubble = true; if (canSave && !isLockedNode(group)) { startEditText(group, false); } });
    return group;
  }

  // 디코드된 이미지 캐시(key→HTMLImageElement). rebuildAnno 는 펜/도형 커밋마다 전 노드를
  // 재생성하는데, 캐시 없이 매번 new Image()+async 로드하면 로드 전까지 노드가 빈 프레임이라
  // 획마다 이미지가 깜빡인다. 로드 완료분은 캐시에서 동기 재사용해 깜빡임을 제거한다.
  var _annoImgCache = {};
  // 그림이 뜨면 V2 를 한 번 다시 그린다 — 치수 글자 높이 · 예전 양식 기준은 그림이 떠야 잰다(첫 계산은 그림 전이라 미리보기 · % 가 열 때마다 달랐다)
  var imgLoadTimer = 0;
  function imagesLoaded() {
    if (imgLoadTimer) { clearTimeout(imgLoadTimer); }
    imgLoadTimer = setTimeout(function () { imgLoadTimer = 0; emitCore('render'); }, 150);
  }
  function buildImage(o) {
    var node = new Konva.Image({
      x: num(o.x), y: num(o.y), width: num(o.w, 200), height: num(o.h, 150),
      rotation: num(o.rotation), image: undefined, name: 'anno', draggable: canSave
    });
    if (window.FomsImageSmooth) { node.sceneFunc(window.FomsImageSmooth.sceneFunc); }   // 줄여 그린 그림 고운 필터(image-smooth.js)
    tagNode(node, o);
    if (o.key) {
      var cached = _annoImgCache[o.key];
      if (cached && cached.complete && cached.naturalWidth) {
        node.image(flippedImageSource(cached, o));   // 재빌드 시 동기 반영 → 깜빡임 없음
      } else {
        var img = cached || new Image();
        _annoImgCache[o.key] = img;
        // 같은 그림 둘(Ctrl+J 사본)이 함께 기다릴 수 있다 — onload 를 덮으면 앞 칸이 다음 편집 전까지 빈 틀로 남았다(스테이징 실화면 2026-10-29)
        img.addEventListener('load', function () { node.image(flippedImageSource(img, o)); konvaLayer.batchDraw(); imagesLoaded(); }, { once: true });
        img.onerror = function () { /* 로드 실패 시 빈 프레임 유지 */ };
        if (!img.src) { img.src = viewUrl(o.key); }
      }
    }
    return node;
  }

  /* 이미지 뒤집기(flipX/flipY) — 원본 이미지를 뒤집어 그린 캔버스를 Konva.Image 소스로 쓴다.
     노드는 scale 1·offset 0 그대로라 위치/bbox 가 변하지 않고, applyLiveTransform/commitNode 의
     scale→치수 정규화가 뒤집기를 지우지 않는다(뒤집기는 state 의 flipX/flipY 가 정본). */
  function flippedImageSource(img, o) {
    var fx = !!(o && o.flipX), fy = !!(o && o.flipY);
    if ((!fx && !fy) || !img || !img.naturalWidth) { return img; }
    var cacheKey = (fx ? 'x' : '') + (fy ? 'y' : '');
    img._dwsFlip = img._dwsFlip || {};
    if (img._dwsFlip[cacheKey]) { return img._dwsFlip[cacheKey]; }
    var cv = document.createElement('canvas');
    cv.width = img.naturalWidth; cv.height = img.naturalHeight;
    var ctx = cv.getContext('2d');
    ctx.translate(fx ? cv.width : 0, fy ? cv.height : 0);
    ctx.scale(fx ? -1 : 1, fy ? -1 : 1);
    ctx.drawImage(img, 0, 0);
    img._dwsFlip[cacheKey] = cv;
    return cv;
  }

  function buildRect(o) {
    var node = new Konva.Rect({
      x: num(o.x), y: num(o.y), width: num(o.w, 80), height: num(o.h, 60),
      stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth),
      rotation: num(o.rotation), fill: 'rgba(0,0,0,0.001)', hitStrokeWidth: 12,
      name: 'anno', draggable: canSave
    });
    return tagNode(node, o);
  }

  function buildEllipse(o) {
    var rx = num(o.w, 80) / 2, ry = num(o.h, 60) / 2;
    var node = new Konva.Ellipse({
      x: num(o.x) + rx, y: num(o.y) + ry, radiusX: Math.max(1, rx), radiusY: Math.max(1, ry),
      stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth),
      rotation: num(o.rotation), fill: 'rgba(0,0,0,0.001)', hitStrokeWidth: 12,
      name: 'anno', draggable: canSave
    });
    return tagNode(node, o);
  }

  function buildArrow(o) {
    var pts = normalizePoints(o.points);
    var node = new Konva.Arrow({
      points: pts, stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth),
      fill: colorOrDefault(o.stroke), pointerLength: 12, pointerWidth: 12,
      rotation: num(o.rotation), hitStrokeWidth: 12, name: 'anno', draggable: canSave
    });
    return tagNode(node, o);
  }

  function buildLine(o) {
    var pts = normalizePoints(o.points);
    var node = new Konva.Line({
      points: pts, stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth),
      lineCap: 'round', lineJoin: 'round', rotation: num(o.rotation), hitStrokeWidth: 12,
      name: 'anno', draggable: canSave
    });
    return tagNode(node, o);
  }

  /** 프리핸드 펜 획 — 가변 points Konva.Line(tension 곡선). arrow/line 과 동일한 이동/변형 경로.
      optional opacity(형광펜=0.35)면 반투명 + multiply 합성으로 겹침을 자연스럽게 한다. */
  function buildPen(o) {
    var pts = normalizePenPoints(o.points);
    var sw = penWidthOrDefault(o.strokeWidth);
    var node = new Konva.Line({
      points: pts, stroke: colorOrDefault(o.stroke), strokeWidth: sw,
      tension: PEN_TENSION, lineCap: 'round', lineJoin: 'round', rotation: num(o.rotation),
      hitStrokeWidth: Math.max(12, sw), name: 'anno', draggable: canSave
    });
    var op = penOpacityOrNull(o.opacity);
    if (op != null) { node.opacity(op); node.globalCompositeOperation('multiply'); }
    return tagNode(node, o);
  }

  /** 선택/드래그/변형 이벤트 공통 배선. */
  /* Shift+드래그 = 수평/수직 고정 이동(포토샵). 시작점에서 더 많이 움직인 축만 남긴다.
     dragBoundFunc 에는 이벤트가 없어 Shift 상태를 전역 키/포인터 이벤트로 추적한다. */
  var shiftHeld = false;
  ['keydown', 'keyup', 'pointermove', 'pointerdown'].forEach(function (t) {
    window.addEventListener(t, function (e) { shiftHeld = !!e.shiftKey; syncShiftRotationSnaps(); }, true);
  });
  window.addEventListener('blur', function () { shiftHeld = false; syncShiftRotationSnaps(); });

  /* Shift+회전 = 15° 단위 스냅(포토샵). 평소엔 45° 배수(허용 6°), Shift 누르는 동안만 15° 배수(허용 7.5° = 항상 스냅). */
  var ROTATION_SNAPS_DEFAULT = [0, 45, 90, 135, 180, 225, 270, 315];
  var ROTATION_SNAPS_SHIFT = [];
  for (var rs = 0; rs < 360; rs += 15) { ROTATION_SNAPS_SHIFT.push(rs); }
  var shiftSnapActive = false;
  function syncShiftRotationSnaps() {
    if (!transformer || shiftSnapActive === shiftHeld) { return; }
    shiftSnapActive = shiftHeld;
    transformer.rotationSnaps(shiftHeld ? ROTATION_SNAPS_SHIFT : ROTATION_SNAPS_DEFAULT);
    transformer.rotationSnapTolerance(shiftHeld ? 7.5 : 6);
  }
  function wireAxisLock(node) {
    // 축은 한 번 정하면(6px 이상 움직인 뒤) 드래그 끝까지 유지 — 대각선 근처에서 축이 뒤바뀌며 튀는 것 방지.
    // Shift 를 떼면 축 선택을 풀어 다시 누를 때 새로 정한다.
    node.on('dragstart.axislock', function () { node.setAttr('dragStartAbs', node.absolutePosition()); node.setAttr('dragAxis', null); });
    node.on('dragend.axislock', function () { node.setAttr('dragStartAbs', null); node.setAttr('dragAxis', null); });
    node.dragBoundFunc(function (pos) {
      var s = node.getAttr('dragStartAbs');
      if (!shiftHeld || !s) { node.setAttr('dragAxis', null); return pos; }
      var axis = node.getAttr('dragAxis');
      if (!axis) {
        var dx = Math.abs(pos.x - s.x), dy = Math.abs(pos.y - s.y);
        if (Math.max(dx, dy) < 6) { return { x: s.x, y: s.y }; }
        axis = dx >= dy ? 'x' : 'y';
        node.setAttr('dragAxis', axis);
      }
      return axis === 'x' ? { x: pos.x, y: s.y } : { x: s.x, y: pos.y };
    });
  }

  function wireNode(node) {
    if (!canSave) { return; }
    wireAxisLock(node);
    node.on('mousedown', function (e) {
      if (annoMode !== 'select') { return; }   // 그리기 모드면 스테이지 핸들러가 처리
      e.cancelBubble = true;
      var id = node.getAttr('objId');
      if (eyedropArmed) { pickEyedropColor(id); return; }   // 스포이트: 선택 변경 없이 색만 가져온다
      var devt = e.evt || {};
      // Shift/Ctrl/Cmd+클릭 = 선택 토글(추가/제거), 일반 클릭 = 단일 선택.
      if (devt.shiftKey || devt.ctrlKey || devt.metaKey) { toggleInSelection(id); }
      else { selectSingle(id); }
    });
    // 프리셋 자리표는 클릭(끌지 않은 클릭) 한 번으로 라벨 아랫줄 입력을 시작한다.
    node.on('click tap', function (e) {
      if (annoMode !== 'select' || eyedropArmed || isMultiSelect() || isLockedNode(node)) { return; }
      var devt = e.evt || {};
      if (devt.shiftKey || devt.ctrlKey || devt.metaKey || devt.altKey) { return; }
      if (!isPresetPlaceholder(findObj(node.getAttr('objId')))) { return; }
      e.cancelBubble = true;
      startEditText(node, false, true);
    });
    // 아래 드래그/변형 핸들러는 단일 선택 전용 — 다중(그룹)은 transformer 레벨 핸들러가 처리.
    node.on('dragstart', function (e) {
      if (annoMode !== 'select') { node.stopDrag(); return; }
      if (isLockedNode(node)) { node.stopDrag(); return; }   // 잠금 객체는 이동 불가
      if (lastPointerType === 'touch') { node.stopDrag(); return; }   // 손가락 드래그 금지(팜 리젝션 — 손가락=이동/핀치 전용)
      var alt = !!(e && e.evt && e.evt.altKey);
      if (isMultiSelect()) { if (alt) { startAltDuplicate(selectedIds.slice()); } return; }
      dragActive = true;
      if (alt) { startAltDuplicate([node.getAttr('objId')]); }   // Alt+드래그 = 제자리 복제(포토샵)
      else { recordUndo(); }
    });
    node.on('dragmove', function () { if (isMultiSelect()) { return; } positionMiniToolbar(); });
    node.on('dragend', function () { altDupArmed = false; if (isMultiSelect()) { return; } dragActive = false; commitNode(node); emitMoved([node]); });
    node.on('transformstart', function () { if (isMultiSelect()) { return; } dragActive = true; recordUndo(); });
    node.on('transform', function () { if (isMultiSelect()) { return; } applyLiveTransform(node); positionMiniToolbar(); });
    node.on('transformend', function () { if (isMultiSelect()) { return; } dragActive = false; commitNode(node); emitMoved([node]); });
  }

  /** 사람이 그림 · 글자를 끌거나 크기를 바꾸거나 돌리기를 마쳤다 — V2 자동 배치 모드는 고정이 된 그 그림을 비켜 나머지를 다시 놓고
      (v2-shell.js), 칸 머리 위 글자(자재표 · 특이 · 강조)는 고정한다(v2-text.js — 2026-10-28). 되돌리기는 끌기 시작이 남긴 한 번.
      도형 · 펜만 옮긴 것은 알리지 않는다. */
  function emitMoved(nodes) {
    var ids = (nodes || []).map(function (n) { return n.getAttr('objId'); }).filter(function (id) {
      var o = findObj(id);
      return !!o && (o.type === 'image' || o.type === 'text');
    });
    if (ids.length) { emitCore('moved', { ids: ids }); }
  }

  // 텍스트가 리사이즈 핸들로 폭 조정되었는지 표시(scaleX≠1 감지). commitNode 텍스트 브랜치가
  // 소비해 auto→fixed 전환 여부를 결정한다(이동/회전만이면 auto 유지). 회전은 scaleX=1 유지.
  var _textResizedByHandle = false;

  /** 변형 중 scale → 실제 치수로 정규화(폰트/선굵기 왜곡 방지). */
  function applyLiveTransform(node) {
    var t = node.getAttr('annoType');
    if (t === 'text') {
      if (node.getClassName() === 'Group') { return; }   // 런 텍스트: 회전만(리사이즈 앵커 비활성)
      if (Math.abs(node.scaleX() - 1) > 1e-3) { _textResizedByHandle = true; }   // 폭 조정 감지
      node.width(Math.max(30, node.width() * node.scaleX()));
      node.scaleX(1); node.scaleY(1);
    } else if (t === 'ellipse') {
      node.radiusX(Math.max(4, node.radiusX() * node.scaleX()));
      node.radiusY(Math.max(4, node.radiusY() * node.scaleY()));
      node.scaleX(1); node.scaleY(1);
    } else if (t === 'rect' || t === 'image') {
      node.width(Math.max(8, node.width() * node.scaleX()));
      node.height(Math.max(8, node.height() * node.scaleY()));
      node.scaleX(1); node.scaleY(1);
    }
    /* arrow/line: scale/회전은 commit 시 절대 points로 baking */
  }

  /** 노드 → state 객체 역직렬화(드래그/변형 확정 시). */
  function commitNode(node) {
    var o = findObj(node.getAttr('objId'));
    if (!o) { return; }
    // 그룹 변형은 노드에 residual scale 를 남긴다(단일 경로는 transform 중 이미 folding됨=no-op).
    // 치수 읽기 전에 scale 을 실제 width/height/radius 로 baking 한다.
    applyLiveTransform(node);
    var t = node.getAttr('annoType');
    if (t === 'text') {
      o.x = Math.round(node.x()); o.y = Math.round(node.y());
      o.rotation = normalizeRotation(node.rotation());
      var resizedByHandle = _textResizedByHandle;
      _textResizedByHandle = false;   // 소비(이동/회전/드래그 재사용 방지)
      if (node.getClassName() === 'Group') {
        // 런 텍스트: 렌더 결과 폭(richWidth) 저장(항상 hug, autoWidth 무관).
        o.w = Math.round(node.getAttr('richWidth') || o.w || 220);
      } else if (resizedByHandle) {
        // 리사이즈 핸들로 폭 지정 = fixed 전환(지정 폭 word-wrap, 높이 자동).
        o.autoWidth = false;
        o.w = Math.round(node.width());
        o.h = Math.round(node.height());
      } else {
        // 이동/회전만 = auto 유지(자연폭 동기).
        o.w = Math.round(node.width());
      }
    } else if (t === 'image' || t === 'rect') {
      o.x = Math.round(node.x()); o.y = Math.round(node.y());
      o.w = Math.round(node.width()); o.h = Math.round(node.height());
      o.rotation = normalizeRotation(node.rotation());
    } else if (t === 'ellipse') {
      var rx = node.radiusX(), ry = node.radiusY();
      o.x = Math.round(node.x() - rx); o.y = Math.round(node.y() - ry);
      o.w = Math.round(rx * 2); o.h = Math.round(ry * 2);
      o.rotation = normalizeRotation(node.rotation());
    } else if (t === 'arrow' || t === 'line') {
      var tr = node.getAbsoluteTransform();
      var p = node.points();
      var a = tr.point({ x: p[0], y: p[1] });
      var b = tr.point({ x: p[2], y: p[3] });
      node.points([a.x, a.y, b.x, b.y]);
      node.position({ x: 0, y: 0 }); node.rotation(0); node.scale({ x: 1, y: 1 });
      o.points = [Math.round(a.x), Math.round(a.y), Math.round(b.x), Math.round(b.y)];
      o.rotation = 0;
    } else if (t === 'pen') {
      // 가변 points 전체를 절대 변환으로 baking(드래그/리사이즈/회전 확정) → position/scale/rotation 리셋.
      var trp = node.getAbsoluteTransform();
      var pp = node.points();
      var baked = [];
      for (var i = 0; i + 1 < pp.length; i += 2) {
        var qq = trp.point({ x: pp[i], y: pp[i + 1] });
        baked.push(qq.x, qq.y);
      }
      node.points(baked.slice());
      node.position({ x: 0, y: 0 }); node.rotation(0); node.scale({ x: 1, y: 1 });
      o.points = baked.map(function (v) { return Math.round(v); });
      o.rotation = 0;
    }
    markDirty();
    konvaLayer.batchDraw();
    positionMiniToolbar();
  }

  /** state.objects → Konva 노드 전체 재구성. */
  function rebuildAnno() {
    if (!konvaLayer) { return; }
    if (window.FomsBomPanel) { window.FomsBomPanel.sync(); }   // 자재표 계산 칸: 시트가 바뀌면 다시 맞춰 보기
    if (window.FomsPartBadges) { window.FomsPartBadges.refresh(); }   // 그림 이름 딱지: 다음 그림 틀에 새 노드로 다시 맞춘다
    transformer.nodes([]);
    konvaLayer.find('.anno').forEach(function (n) { n.destroy(); });
    nodeById = {};
    var cs = currentSheet();
    if (!cs) { konvaLayer.batchDraw(); return; }   // 빈 상태: 주석 없음
    (cs.objects || []).forEach(function (o) {
      var node = buildNode(o);
      if (node) { konvaLayer.add(node); nodeById[o.id] = node; }
    });
    konvaLayer.find('.anno').forEach(function (n) { n.draggable(canSave && annoMode === 'select' && !isLockedNode(n)); });
    transformer.moveToTop();
    konvaLayer.batchDraw();
    // 다중 선택 복원: 아직 존재하는 노드만 유지, 하나라도 남으면 applySelection, 전부 사라졌으면 해제.
    var restored = selectedIds.filter(function (id) { return !!nodeById[id]; });
    if (restored.length) { selectedIds = restored; applySelection(); }
    else if (selectedIds.length) { deselect(); }
    emitCore('render');
  }

  /* ---- 선택 / 미니툴바 ----------------------------------------------------
     selectedIds(배열)가 SSOT. selected(단일 id)는 primary=마지막 선택으로 파생(단일 경로 호환).
     applySelection() 이 transformer 노드/앵커/그룹드래그 + 미니툴바/정렬툴바 노출을 일괄 동기. */
  function isMultiSelect() { return selectedIds.length > 1; }

  function selectedNodes() {
    var out = [];
    for (var i = 0; i < selectedIds.length; i++) {
      var n = nodeById[selectedIds[i]];
      if (n) { out.push(n); }
    }
    return out;
  }

  function selectSingle(id) {
    if (!nodeById[id]) { deselect(); return; }
    selectedIds = [id];
    applySelection();
  }

  function toggleInSelection(id) {
    if (!nodeById[id]) { return; }
    var i = selectedIds.indexOf(id);
    if (i === -1) { selectedIds = selectedIds.concat([id]); }
    else { selectedIds = selectedIds.slice(0, i).concat(selectedIds.slice(i + 1)); }
    applySelection();
  }

  /* 단일 선택 공개 진입점(기존 호출부 호환): 항상 단일 선택으로 설정. */
  function selectById(id) { selectSingle(id); }

  /** selectedIds → transformer/툴바 동기(단일=미니툴바, 다중=정렬툴바+그룹드래그). */
  function applySelection() {
    var nodes = selectedNodes();
    if (nodes.length !== selectedIds.length) {
      // 사라진 노드 정리(rebuild 등)
      selectedIds = nodes.map(function (n) { return n.getAttr('objId'); });
    }
    selected = selectedIds.length ? selectedIds[selectedIds.length - 1] : null;
    refreshPartBadges();   // 하나만 고른 그림의 딱지는 숨긴다(미니 막대가 같은 글 — part-badges.js soloId)
    if (!transformer) { return; }
    if (!nodes.length) {
      transformer.shouldOverdrawWholeArea(false);
      transformer.nodes([]);
      hideMiniToolbar();
      hideAlignToolbar();
      hideLogoPopup();
      if (konvaLayer) { konvaLayer.batchDraw(); }
      return;
    }
    if (nodes.length === 1) {
      var node = nodes[0];
      var t = node.getAttr('annoType');
      var o = findObj(node.getAttr('objId'));
      var isRich = (t === 'text' && o && o.runs && o.runs.length);
      transformer.shouldOverdrawWholeArea(false);
      transformer.keepRatio(t === 'image' ? imageRatioLock : false);
      // 런 텍스트는 이동·회전만(리사이즈 앵커 비활성) — 단색 텍스트/도형은 코너 앵커 유지.
      var lockedOne = isLockedNode(node);
      transformer.enabledAnchors((isRich || lockedOne) ? [] : ['top-left', 'top-right', 'bottom-left', 'bottom-right']);
      transformer.rotateEnabled(!lockedOne);   // 잠금 = 변형 불가(선택은 잠금 해제용으로 허용)
      transformer.nodes([node]);
      transformer.moveToTop();
      hideAlignToolbar();
      showMiniToolbar(node);
    } else {
      // 다중: 그룹 bbox 영역 드래그=함께 이동, 코너 앵커=그룹 리사이즈/회전.
      // (런 텍스트 포함 시 리사이즈는 richWidth 로 되돌아감 — 이동/정렬은 정상. 문서화된 한계.)
      var anyLocked = nodes.some(isLockedNode);   // 잠금 포함 다중 선택 = 그룹 이동·변형 금지
      transformer.shouldOverdrawWholeArea(!anyLocked);
      transformer.keepRatio(false);
      transformer.enabledAnchors(anyLocked ? [] : ['top-left', 'top-right', 'bottom-left', 'bottom-right']);
      transformer.rotateEnabled(!anyLocked);
      transformer.nodes(nodes);
      transformer.moveToTop();
      hideMiniToolbar();
      showAlignToolbar();
    }
    konvaLayer.batchDraw();
  }

  function deselect() {
    selectedIds = [];
    selected = null;
    refreshPartBadges();   // 숨겼던 딱지를 다시 보인다(part-badges.js soloId)
    if (transformer) { transformer.shouldOverdrawWholeArea(false); transformer.nodes([]); }
    hideMiniToolbar();
    hideAlignToolbar();
    hideLogoPopup();
    if (konvaLayer) { konvaLayer.batchDraw(); }
  }

  /* ---- 정렬 툴바(다중 선택 ≥2 시 노출) ------------------------------------
     선택 객체들의 axis-aligned bbox 기준으로 각 객체 x/y(또는 arrow/line points)를 이동.
     회전 객체는 노드 getClientRect bbox 근사로 정렬(브리프 허용). state 갱신 후 rebuild 로 동기. */
  function showAlignToolbar() { if (!canSave || !els.alignToolbar) { return; } els.alignToolbar.hidden = false; positionAlignToolbar(); }
  function hideAlignToolbar() { if (els.alignToolbar) { els.alignToolbar.hidden = true; } }

  function positionAlignToolbar() {
    if (!els.alignToolbar || els.alignToolbar.hidden || selectedIds.length < 2) { return; }
    var nodes = selectedNodes();
    if (!nodes.length) { return; }
    var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    nodes.forEach(function (n) {
      var b = n.getClientRect();
      if (b.x < minX) { minX = b.x; }
      if (b.y < minY) { minY = b.y; }
      if (b.x + b.width > maxX) { maxX = b.x + b.width; }
      if (b.y + b.height > maxY) { maxY = b.y + b.height; }
    });
    var annoRect = els.anno.getBoundingClientRect();
    var screenTop = annoRect.top + minY * zoom;
    var screenBottom = annoRect.top + maxY * zoom;
    var screenLeft = annoRect.left + minX * zoom;
    var ROTATER_CLEARANCE = 34;   // 회전 핸들 위로 띄워 앵커를 가리지 않게
    placeFloatingBar(els.alignToolbar, { left: screenLeft, top: screenTop, bottom: screenBottom }, ROTATER_CLEARANCE);
  }

  /** 떠 있는 막대(미니·정렬·글 편집)를 화면 끝이 아니라 '보이는 캔버스'(열린 계산 칸·제품 드로어가 덮은 몫을 뺀 칸)
      안에 놓는다 — 오른쪽 끝 그림의 막대가 계산 칸을 덮던 것(2026-10-25 평가 큼-4). wizard-chrome.js 가 없으면 예전처럼 창 안에만. */
  function placeFloatingBar(el, anchor, lift) {
    var C = window.FomsWizardChrome;
    if (C) { C.placeFloating(el, anchor, lift, els.canvas, [document.getElementById('dws-calc'), els.products]); return; }
    var top = anchor.top - el.offsetHeight - 8 - lift;
    if (top < 8) { top = anchor.bottom + 8; }
    el.style.left = clamp(anchor.left, 8, window.innerWidth - el.offsetWidth - 8) + 'px';
    el.style.top = top + 'px';
  }

  /** 객체 좌표를 dx/dy 만큼 평행이동(state SSOT). arrow/line 은 points, 그 외는 x/y. */
  function shiftObjectState(o, dx, dy) {
    if (dx === 0 && dy === 0) { return; }
    if (o.type === 'arrow' || o.type === 'line' || o.type === 'pen') {
      o.points = shiftPoints(o.points, dx, dy);
    } else {
      o.x = num(o.x) + dx; o.y = num(o.y) + dy;
    }
  }

  function alignSelected(kind) {
    if (kind === 'hdistribute') { distributeSelected('h'); return; }
    if (kind === 'vdistribute') { distributeSelected('v'); return; }
    if (!canSave || selectedIds.length < 2) { return; }
    var items = [];
    var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    selectedIds.forEach(function (id) {
      var n = nodeById[id], o = findObj(id);
      if (!n || !o) { return; }
      var r = n.getClientRect();   // 논리 좌표 bbox(회전 포함 근사)
      items.push({ o: o, r: r });
      if (r.x < minX) { minX = r.x; }
      if (r.y < minY) { minY = r.y; }
      if (r.x + r.width > maxX) { maxX = r.x + r.width; }
      if (r.y + r.height > maxY) { maxY = r.y + r.height; }
    });
    if (items.length < 2) { return; }
    var cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;
    recordUndo();
    items.forEach(function (it) {
      var r = it.r, dx = 0, dy = 0;
      switch (kind) {
        case 'left': dx = minX - r.x; break;
        case 'hcenter': dx = (cx - r.width / 2) - r.x; break;
        case 'right': dx = (maxX - r.width) - r.x; break;
        case 'top': dy = minY - r.y; break;
        case 'vcenter': dy = (cy - r.height / 2) - r.y; break;
        case 'bottom': dy = (maxY - r.height) - r.y; break;
        default: return;
      }
      shiftObjectState(it.o, Math.round(dx), Math.round(dy));
    });
    markDirty();
    rebuildAnno();   // state 기준 재구성 + 다중 선택 복원(applySelection)
  }

  /** 선택 객체의 인접 간격을 균등 분배(양끝 고정). axis='h'(가로)|'v'(세로). 3개 이상 필요. */
  function distributeSelected(axis) {
    if (!canSave) { return; }
    if (selectedIds.length < 3) {
      if (selectedIds.length === 2) { toast('간격을 맞추려면 3개 이상 선택하세요'); }
      return;
    }
    var horiz = (axis === 'h');
    var items = [];
    selectedIds.forEach(function (id) {
      var n = nodeById[id], o = findObj(id);
      if (!n || !o) { return; }
      items.push({ o: o, r: n.getClientRect() });   // 정렬과 동일 기준(회전 근사 bbox)
    });
    if (items.length < 3) { return; }
    // 위치(가로=x, 세로=y) 오름차순 정렬 → 양끝 고정
    items.sort(function (a, b) { return horiz ? (a.r.x - b.r.x) : (a.r.y - b.r.y); });
    var first = items[0].r, last = items[items.length - 1].r;
    var sumSize = 0;
    items.forEach(function (it) { sumSize += horiz ? it.r.width : it.r.height; });
    var span = horiz ? ((last.x + last.width) - first.x) : ((last.y + last.height) - first.y);
    var gap = (span - sumSize) / (items.length - 1);   // 인접 가장자리-가장자리 균등 간격(음수=겹침 허용)
    var cursor = horiz ? first.x : first.y;
    recordUndo();
    items.forEach(function (it) {
      var r = it.r, size = horiz ? r.width : r.height;
      if (horiz) { shiftObjectState(it.o, Math.round(cursor - r.x), 0); }
      else { shiftObjectState(it.o, 0, Math.round(cursor - r.y)); }
      cursor += size + gap;
    });
    markDirty();
    rebuildAnno();   // state 기준 재구성 + 다중 선택 복원(applySelection)
  }

  function showMiniToolbar(node) {
    if (!canSave || !node) { hideMiniToolbar(); return; }
    var t = node.getAttr('annoType');
    var o = findObj(node.getAttr('objId'));
    if (!o) { hideMiniToolbar(); return; }
    els.mtText.hidden = (t !== 'text');
    els.mtImage.hidden = (t !== 'image');
    els.mtShape.hidden = !isStrokeType(t);   // pen 도 line 처럼 색/굵기/삭제 툴 노출
    els.mt.hidden = false;
    if (t === 'text') { syncTextToolbar(o); }
    else if (t === 'image') { syncImageToolbar(o); }
    else { syncShapeToolbar(o); }
    syncLockEyedropButtons(o);
    positionMiniToolbar();
  }

  function hideMiniToolbar() { els.mt.hidden = true; }

  function positionMiniToolbar() {
    if (editCtx) { positionEditToolbar(); return; }   // 편집 중이면 오버레이 위 고정 담당
    if (els.mt.hidden || !selected) { return; }
    var node = nodeById[selected];
    if (!node) { return; }
    var box = node.getClientRect();
    var annoRect = els.anno.getBoundingClientRect();
    var screenTop = annoRect.top + box.y * zoom;
    var screenBottom = screenTop + box.height * zoom;
    var screenLeft = annoRect.left + box.x * zoom;
    // 미니바를 회전 핸들(박스 상단 위 ~24px + 핸들 반경) 위로 띄워 회전 앵커를 가리지 않게 한다.
    var ROTATER_CLEARANCE = 34;
    // 보이는 캔버스 안에만(계산 칸 왼쪽 8px 안 · 열린 드로어 오른쪽) — 모자라면 막대가 두 줄로 접힌다.
    placeFloatingBar(els.mt, { left: screenLeft, top: screenTop, bottom: screenBottom }, ROTATER_CLEARANCE);
  }

  function syncTextToolbar(o) {
    els.mtSize.value = String(o.size);
    Array.prototype.forEach.call(els.mtText.querySelectorAll('.dws-swatch'), function (sw) {
      sw.classList.toggle('dws-active', sw.getAttribute('data-color').toLowerCase() === String(o.color).toLowerCase());
    });
    els.mtBold.classList.toggle('dws-active', !!o.bold);
    els.mtAlign.textContent = (o.align === 'center') ? '중' : '좌';
    els.mtAlign.classList.toggle('dws-active', o.align === 'center');
  }

  function syncImageToolbar(o) {
    els.mtRatio.textContent = '비율고정: ' + (imageRatioLock ? '켬' : '끔');
    if (!o) { o = findObj(selected); }
    if (els.mtFlipX) { els.mtFlipX.classList.toggle('dws-active', !!(o && o.flipX)); }
    if (els.mtFlipY) { els.mtFlipY.classList.toggle('dws-active', !!(o && o.flipY)); }
    if (els.mtPart) {
      var part = o && o.part;
      var hint = partHint(part);
      els.mtPart.value = part ? part.label : '';
      els.mtPart.setAttribute('data-src', part ? part.src : '');
      els.mtPart.title = hint.title;
      // 종류 칸 옆 짧은 글(풍선 말에만 있던 확신도를 글자로 — 펜슬 기기에서도 보이게)과 [맞음](= Enter)
      if (els.mtPartNote) {
        els.mtPartNote.textContent = hint.note;
        els.mtPartNote.title = hint.title;
        els.mtPartNote.setAttribute('data-kind', hint.kind);
        els.mtPartNote.hidden = !hint.note;
      }
      if (els.mtPartOk) { els.mtPartOk.hidden = !hint.ok; }
      if (!els.mt.hidden) { positionMiniToolbar(); }   // 글·단추가 늘거나 줄어 막대 폭이 바뀌었다(오른쪽 끝 넘침 방지)
    }
  }

  /** 종류 칸 옆 짧은 글·풍선 말(part-badges.js partHint). 스크립트가 없으면 풍선 말만. */
  function partHint(part) {
    var B = window.FomsPartBadges;
    if (B && B.partHint) { return B.partHint(part, partThreshold()); }
    var ai = !!(part && part.src === 'ai');
    return {
      kind: '', note: '', ok: ai && part.label !== PART_LABELS[PART_LABELS.length - 1],
      title: ai ? 'AI 짐작(확신 ' + Math.round((part.conf || 0) * 100) + '%) — 틀리면 숫자키 1~9, 맞으면 Enter'
        : '그림 종류 — 숫자키 1~9로 고르고 0은 미분류'
    };
  }

  /** 그림 종류 기억(part-memory.js, 설계서 docs/plans/2026-10-26-drawing-part-memory-spec.md) — 저장 권한이 있을 때만 남긴다. */
  function initPartMemory() {
    if (!window.FomsPartMemory || !canSave) { return; }
    window.FomsPartMemory.init({
      base: API_BASE, orderId: ORDER_ID, fetch: jsonFetch, policy: CONFIG.part_memory || {},
      sheets: function () { return state.sheets || []; },
      imageFor: function (key) { var img = _annoImgCache[key]; return (img && img.complete && img.naturalWidth) ? img : null; }
    });
  }

  /** 그림 이름 딱지·앱바 미분류 칩(part-badges.js) 연결 — 딱지 층은 줌이 걸린 스테이지 안에 둔다. */
  function initPartBadges() {
    partCheckModel();   // 모델이 이 브라우저에 있는지 미리 물어 둔다(첫 올림 때 진행 칩 글이 바뀌며 깜빡이지 않게 — V1)
    if (!window.FomsPartBadges || !els.stage) { return; }
    window.FomsPartBadges.init({
      host: els.stage,
      scroller: els.canvas,
      anchor: els.saveStatus,
      getSheet: currentSheet,
      nodeFor: function (id) { return nodeById[id] || null; },
      threshold: partThreshold,
      canSave: function () { return canSave; },
      select: function (id) { selectById(id); },
      selectedId: function () { return selected; },
      zoom: function () { return zoom; },
      soloId: function () { return selectedIds.length === 1 ? selected : null; },   // 미니 막대가 뜬 그림 — 딱지를 숨긴다
      zones: partBadgeZones
    });
  }

  /** 딱지가 덮지 않을 양식 칸(스테이지 좌표) — 쪽번호 칸 · 켜진 발주 리스트 칸 · 아래 표(11-03 체크리스트 머리칸은 지웠다). */
  function partBadgeZones() {
    var s = currentSheet();
    return partFormBoxes(s).map(function (b) { return { x: b.x, y: b.y, w: b.w, h: b.h }; }).concat([{ x: 0, y: partTableTop(s), w: STAGE_W, h: STAGE_H }]);
  }

  function initPartSelect() {
    initPartBadges();
    initPartMemory();
    if (!els.mtPart || els.mtPart.options.length) { return; }
    // 숫자키를 글자 치기·전체 선택과 가르는 기록(partDigitBlocked) — 어디든 누르면(그림 고르기·끌어 고르기) 지운다
    document.addEventListener('keydown', notePartTyping, true);
    document.addEventListener('pointerdown', function () { partTypedAt = 0; partAllSig = ''; }, true);
    var none = document.createElement('option');
    none.value = '';
    none.textContent = '종류 —';
    none.disabled = true;
    els.mtPart.appendChild(none);
    PART_LABELS.forEach(function (label, i) {
      var opt = document.createElement('option');
      opt.value = label;
      opt.textContent = (i < 9 ? (i + 1) + ' ' : (i === PART_LABELS.length - 1 ? '0 ' : '')) + label;
      els.mtPart.appendChild(opt);
    });
    els.mtPart.addEventListener('change', function () {
      if (selected) { setPartLabel(selected, els.mtPart.value); }
      els.mtPart.blur();   // 포커스를 캔버스로 돌려 숫자키·Delete 단축키가 다시 먹게
    });
    // 종류 칸 옆: 짧은 글('AI 72%' · '확인') + [맞음](= Enter — 숫자판 없는 펜슬 기기용). syncImageToolbar 가 채운다.
    els.mtPartNote = document.createElement('span');
    els.mtPartNote.className = 'dws-pbadge-hint';
    els.mtPartNote.hidden = true;
    els.mtPartOk = document.createElement('button');
    els.mtPartOk.type = 'button';
    els.mtPartOk.className = 'dws-mt-btn dws-pbadge-ok';
    els.mtPartOk.textContent = '맞음';
    els.mtPartOk.title = 'AI 짐작이 맞아요 (Enter) — 확인한 종류는 다음 AI 학습에 씁니다';
    els.mtPartOk.hidden = true;
    els.mtPartOk.addEventListener('click', function () {
      if (selected) { confirmPartLabel(selected); }
      els.mtPartOk.blur();   // Enter 가 이 단추를 다시 누르지 않게
    });
    els.mtPart.parentNode.insertBefore(els.mtPartOk, els.mtPart.nextSibling);
    els.mtPart.parentNode.insertBefore(els.mtPartNote, els.mtPart.nextSibling);
  }

  /** 자재표 계산 칸(bom-panel.js, 설계서 §3.6) 연결 — 스크립트가 없으면 앱바 단추를 숨긴다. */
  function initBomPanel() {
    var btn = document.getElementById('dws-btn-calc');
    var host = document.getElementById('dws-calc');
    var ok = !!(window.FomsBomPanel && host && window.FomsBomPanel.init({
      host: host,
      button: btn,
      getSheet: currentSheet,
      getProduct: function (s) { return (s && isFiniteNum(s.product_index)) ? (products[s.product_index] || null) : null; },
      canSave: function () { return canSave; },
      onChange: markDirty,
      toast: toast,
      onOpenChange: onBomPanelOpenChange
    }));
    if (!ok && btn) { btn.hidden = true; }
  }

  /* 계산 칸 열기·닫기 갈고리(보고서 2026-10-25 큼-2 · 실화면 QA): 칸을 연 뒤 시트 오른쪽이 칸에 가리면
     화면 폭과 상관없이 폭을 맞추고, 맞춤만으로 80% 아래로 줄면 왼쪽 제품 목록도 접는다(판단은
     FomsBomPanel.roomPlan — 1920 은 목록을 두고 89%, 1366 은 접고 64%). 닫으면 접기 전 열림 상태와 배율로
     되돌리되, 그사이 사람이 목록을 펴거나 배율을 바꿨으면 그대로 둔다. ≤900px 은 칸이 그림 위에 겹쳐 열리므로
     손대지 않는다. 캔버스 폭은 칸이 보인 뒤(bom-panel.js setOpen 이 hidden 을 푼 다음 부른다) 잰다. */
  var bomView = null;
  function onBomPanelOpenChange(open) {
    var collapsed = !!(els.products && els.products.classList.contains('dws-products-collapsed'));
    if (open) {
      if (bomView || window.innerWidth <= 900 || !window.FomsBomPanel.roomPlan) { return; }
      var plan = window.FomsBomPanel.roomPlan({ zoom: zoom, avail: els.canvas.clientWidth - 48, stageW: STAGE_W, productsOpen: !collapsed });
      if (!plan) { return; }
      var view = bomView = { zoom: zoom, folded: plan.fold, fitted: null };
      if (!plan.fold) { fitZoom(); view.fitted = zoom; return; }
      toggleProducts();
      setTimeout(function () {   // 제품 목록 접힘 전환(140ms)이 끝난 뒤 캔버스 폭을 잰다
        if (bomView !== view) { return; }
        fitZoom();
        view.fitted = zoom;
      }, 180);
      return;
    }
    var prev = bomView;
    bomView = null;
    if (!prev) { return; }
    if (prev.folded && collapsed) { toggleProducts(); }
    if (prev.fitted === null || zoom === prev.fitted) { setZoom(prev.zoom); }
  }

  /* 모달 창(<dialog> showModal — 계산 규칙 창·버전 기록·변경 메모·자동 채움·자동 배치 확인)이 열려 있나.
     열려 있으면 문서 단축키를 받지 않는다(실화면 QA 2026-10-25 V1: 초점이 창 밖 body 로 빠지면 창의 키 막기가 듣지 않아
     Ctrl+Z·T·P·E 가 흐린 바탕 뒤 그림에 먹었다). :modal 을 모르는 옛 브라우저는 열린 창을 모두 모달로 본다. */
  function modalDialogOpen() {
    var list = document.querySelectorAll('dialog[open]');
    for (var i = 0; i < list.length; i++) {
      try { if (list[i].matches(':modal')) { return true; } } catch (_) { return true; }
    }
    return false;
  }

  function syncLockEyedropButtons(o) {
    var locked = !!(o && o.locked);
    els.mtLockBtns.forEach(function (b) {
      b.textContent = locked ? '잠금 해제' : '잠금';
      b.classList.toggle('dws-active', locked);
    });
    els.mtEyedropBtns.forEach(function (b) { b.classList.toggle('dws-active', eyedropArmed); });
  }

  function syncShapeToolbar(o) {
    Array.prototype.forEach.call(els.mtShape.querySelectorAll('.dws-swatch'), function (sw) {
      sw.classList.toggle('dws-active', sw.getAttribute('data-shape-color').toLowerCase() === String(o.stroke).toLowerCase());
    });
    els.mtStroke.value = String(strokeOrDefault(o.strokeWidth));
  }

  function updateSelectedText(patch) {
    var o = findObj(selected);
    if (!o || o.type !== 'text') { return; }
    recordUndo();
    Object.keys(patch).forEach(function (k) { o[k] = patch[k]; });
    // 선택-모드에서 단색 색/굵기 적용 = 박스 전체 통일 → 런 평탄화(부분 색은 편집모드에서).
    if (('color' in patch) || ('bold' in patch)) { delete o.runs; }
    markDirty();
    rebuildAnno();
    selectById(o.id);
  }

  function updateSelectedShape(patch) {
    var o = findObj(selected);
    if (!o || !isStrokeType(o.type)) { return; }
    recordUndo();
    Object.keys(patch).forEach(function (k) { o[k] = patch[k]; });
    // 도형 기본값은 도형에서만 계승(pen 편집이 다음 도형 색/굵기로 새지 않게).
    if (isShapeType(o.type)) {
      if ('stroke' in patch) { lastStrokeColor = patch.stroke; }
      if ('strokeWidth' in patch) { lastStrokeWidth = patch.strokeWidth; }
    }
    markDirty();
    rebuildAnno();
    selectById(o.id);
  }

  /* ---- 잠금 / 뒤집기 / 스포이트 ------------------------------------------- */
  function isLockedNode(n) { return !!(n && n.getAttr('annoLocked')); }

  function reselect(ids) {
    rebuildAnno();
    selectedIds = ids.filter(function (id) { return !!nodeById[id]; });
    applySelection();
  }

  /** 선택 잠금 토글: 전부 잠겨 있으면 해제, 하나라도 풀려 있으면 전부 잠금. */
  function toggleLockSelected() {
    if (!canSave) { return; }
    var objs = selectedIds.map(findObj).filter(Boolean);
    if (!objs.length) { toast('잠글 객체를 먼저 선택하세요.'); return; }
    var unlock = objs.every(function (o) { return o.locked; });
    recordUndo();
    objs.forEach(function (o) { if (unlock) { delete o.locked; } else { o.locked = true; } });
    markDirty();
    reselect(selectedIds.slice());
    toast(unlock ? '잠금을 해제했습니다.' : '잠갔습니다. 이동·변형·삭제가 막힙니다 (Ctrl+L 로 해제).');
  }

  /** 현재 시트의 잠긴 객체 전부 잠금 해제(Ctrl+Shift+L / Ctrl+Alt+L). */
  function unlockAllOnSheet() {
    if (!canSave || !currentSheet()) { return; }
    var locked = (currentSheet().objects || []).filter(function (o) { return o.locked; });
    if (!locked.length) { toast('잠긴 객체가 없습니다.'); return; }
    recordUndo();
    locked.forEach(function (o) { delete o.locked; });
    markDirty();
    reselect(selectedIds.slice());
    toast('잠긴 객체 ' + locked.length + '개를 모두 풀었습니다.');
  }

  /** 이미지 좌우(flipX)/상하(flipY) 뒤집기 — 위치·크기는 그대로, 실행 취소 가능. */
  function flipSelectedImage(axis) {
    var o = findObj(selected);
    if (!canSave || !o || o.type !== 'image') { return; }
    if (o.locked) { toast('잠긴 객체는 뒤집을 수 없습니다.'); return; }
    recordUndo();
    if (o[axis]) { delete o[axis]; } else { o[axis] = true; }
    markDirty();
    reselect([o.id]);
  }

  /* 스포이트: 텍스트/도형 선택 후 버튼 → 다음에 클릭한 객체의 색(글자색/선색)을 선택 객체에 적용. */
  var eyedropArmed = false;
  function setEyedropUi(on) {
    eyedropArmed = on;
    if (els.anno) { els.anno.classList.toggle('dws-eyedrop-armed', on); }
    els.mtEyedropBtns.forEach(function (b) { b.classList.toggle('dws-active', on); });
  }
  function armEyedrop() {
    var o = findObj(selected);
    if (!canSave || !o || !(o.type === 'text' || isStrokeType(o.type))) { return; }
    setEyedropUi(true);
    toast('색을 가져올 객체를 클릭하세요 (Esc 취소).');
  }
  function cancelEyedrop() { if (eyedropArmed) { setEyedropUi(false); toast('스포이트를 취소했습니다.'); } }
  function objColorOf(o) {
    if (!o) { return null; }
    if (o.type === 'text') { return (o.runs && o.runs.length) ? o.runs[0].c : o.color; }
    if (isStrokeType(o.type)) { return o.stroke; }
    return null;
  }
  function pickEyedropColor(sourceId) {
    var target = findObj(selected);
    var color = objColorOf(findObj(sourceId));
    setEyedropUi(false);
    if (!target) { return; }
    if (!color) { toast('이 객체에는 가져올 색이 없습니다.'); return; }
    if (target.locked) { toast('잠긴 객체에는 색을 적용할 수 없습니다.'); return; }
    // 견본(data-color / data-shape-color) 클릭과 같은 적용 경로를 쓴다.
    if (target.type === 'text') { updateSelectedText({ color: color }); }
    else if (isStrokeType(target.type)) { updateSelectedShape({ stroke: color }); }
    toast('색을 가져왔습니다: ' + color);
  }

  /* ---- 삭제 / 이동 -------------------------------------------------------- */
  function spliceObject(id) {
    var objs = currentSheet().objects, i = -1;
    objs.some(function (o, idx) { if (o.id === id) { i = idx; return true; } return false; });
    if (i >= 0) { objs.splice(i, 1); }
  }

  function removeObject(id) { spliceObject(id); rebuildAnno(); }

  /** 선택 전체 삭제(단일·다중 공용) — recordUndo 1회로 묶고 rebuild 1회.
      V2: removed 사건 → 자동 배치 모드면 남은 그림을 다시 놓는다(v2-shell.js — 되돌리기는 여기서 남긴 한 번에 함께). */
  function deleteSelected() {
    if (!canSave || !selectedIds.length) { return; }
    var ids = selectedIds.filter(function (id) { var o = findObj(id); return !(o && o.locked); });
    if (!ids.length) { toast('잠긴 객체는 삭제할 수 없습니다. Ctrl+L 로 잠금을 해제하세요.'); return; }
    var images = ids.filter(function (id) { var o = findObj(id); return !!(o && o.type === 'image'); }).length;
    recordUndo();
    deselect();
    ids.forEach(spliceObject);
    rebuildAnno();
    markDirty();
    emitCore('removed', { ids: ids, images: images });
  }

  /* ---- 객체 복사 / 붙여넣기 ------------------------------------------------
     Ctrl+C/X 는 선택 객체를 깊은 복제해 내부 클립보드(dwsClip)에 담고, 시스템 클립보드에는
     전용 MIME 표식(+텍스트 객체면 글자)을 쓴다. Ctrl+V 때 표식이 같으면 내부 객체를 새 id 로
     붙여넣고(시트가 달라도 가능), 아니면 외부 이미지 업로드 / 외부 글자 → 새 텍스트 객체. */
  var DWS_CLIP_MIME = 'application/x-foms-dws';
  var dwsClip = null;   // { tag, objs:[...], pastes:n }

  function objPlainText(o) {
    if (!o || o.type !== 'text') { return ''; }
    if (o.runs && o.runs.length) { return o.runs.map(function (r) { return r.t || ''; }).join(''); }
    return String(o.text || '');
  }

  function copySelectedToClip(cd) {
    var objs = selectedIds.map(findObj).filter(Boolean);
    if (!objs.length) { return false; }
    var tag = rid('clip-');
    dwsClip = { tag: tag, objs: JSON.parse(JSON.stringify(objs)), pastes: 0 };
    try {
      cd.setData(DWS_CLIP_MIME, tag);
      var txt = objs.map(objPlainText).filter(function (s) { return s; }).join('\n');
      cd.setData('text/plain', txt || tag);
    } catch (err) { console.warn('[dws] clipboard write', err); }
    return true;
  }

  function isOwnClip(cd) {
    if (!dwsClip) { return false; }
    var tag = '';
    try { tag = cd.getData(DWS_CLIP_MIME) || ''; } catch (err) { tag = ''; }
    if (tag) { return tag === dwsClip.tag; }
    /* 커스텀 MIME 을 못 읽는 브라우저 폴백: 텍스트가 복사 당시와 같으면 내부 붙여넣기. */
    var txt = cd.getData('text/plain') || '';
    var mine = dwsClip.objs.map(objPlainText).filter(function (s) { return s; }).join('\n') || dwsClip.tag;
    return txt === mine;
  }

  /** 그림 사본은 새로 올린 그림처럼 — 자동 배치 자리(part.arr)를 지운다. 남기면 어긋나게 놓은 사본이 처음부터 '손으로 옮긴
      고정' 그림이 되어 V2 다시 배치가 그 자리에 남겼다(스테이징 주문 4385, 2026-10-27). */
  function freshCopy(o) {
    if (o.type === 'image' && o.part && o.part.arr) { delete o.part.arr; }
    return o;
  }

  /** 붙여넣기 · 복제로 생긴 그림 사본 — V2 자동 배치 모드면 칸에 놓는다(v2-shell added 사건). */
  function emitCopiesAdded(ids) {
    ids.forEach(function (id) { var o = findObj(id); if (o && o.type === 'image') { emitCore('added', { id: id }); } });
  }

  function pasteClipObjects() {
    if (!canSave || !dwsClip || !currentSheet()) { return; }
    recordUndo();
    dwsClip.pastes += 1;
    var off = 20 * dwsClip.pastes;
    var ids = [];
    dwsClip.objs.forEach(function (src) {
      var o = freshCopy(JSON.parse(JSON.stringify(src)));
      o.id = rid('o-');
      delete o.locked;   // 붙여넣은 사본은 잠금 없이 시작
      moveObjectBy(o, off, off);
      currentSheet().objects.push(o);
      ids.push(o.id);
    });
    markDirty();
    rebuildAnno();
    selectedIds = ids;
    applySelection();
    emitCopiesAdded(ids);
  }

  /* ---- Alt+드래그 복제(포토샵 방식) -----------------------------------------
     Alt(맥 Option)를 누른 채 객체(텍스트·이미지·도형 전부)를 끌기 시작하면 제자리에 복제본을
     남기고, 끄는 쪽은 그대로 이동한다. 끄는 노드는 원본 id 를 유지하고 복제본은 한 층 아래에
     놓이므로 화면·저장 결과는 포토샵 Alt+드래그와 같다. recordUndo 를 복제 전에 한 번만
     찍어 Ctrl+Z 한 번에 복제+이동이 함께 되돌려진다. 다중 선택은 노드·transformer dragstart 가
     같은 제스처에서 둘 다 올 수 있어 altDupArmed 로 한 번만 처리하고 dragend 에서 푼다. */
  var altDupArmed = false;

  function startAltDuplicate(ids) {
    if (altDupArmed) { return; }
    altDupArmed = true;
    recordUndo();
    var cs = currentSheet();
    if (!cs) { return; }
    var objs = cs.objects || (cs.objects = []);
    if (objs.length + ids.length > 200) { toast('한 시트의 객체가 200개를 넘어 복제할 수 없습니다.'); return; }
    ids.forEach(function (id) {
      var node = nodeById[id];
      var idx = -1;
      for (var i = 0; i < objs.length; i++) { if (objs[i].id === id) { idx = i; break; } }
      if (idx === -1 || !node) { return; }
      var o = JSON.parse(JSON.stringify(objs[idx]));   // state 는 드래그 전 위치 그대로
      o.id = rid('o-');
      objs.splice(idx, 0, o);   // 원본 바로 아래 층
      var n = buildNode(o);
      if (!n) { return; }
      konvaLayer.add(n);
      n.zIndex(node.zIndex());   // 끄는 원본이 위로 한 칸 밀려 복제본 위에 보인다
      n.draggable(canSave);
      nodeById[o.id] = n;
    });
    transformer.moveToTop();
    konvaLayer.batchDraw();
    markDirty();
  }

  /* ---- 포토샵식 단축키 A 보조 함수 ---------------------------------------- */
  /** Ctrl+A: 현재 시트의 주석 객체 전부를 다중 선택. */
  function selectAllOnSheet() {
    var cs = currentSheet();
    if (!cs) { return; }
    var ids = (cs.objects || []).map(function (o) { return o.id; }).filter(function (id) { return !!nodeById[id]; });
    if (!ids.length) { deselect(); return; }
    selectedIds = ids;
    applySelection();
    markPartSelectAll();   // 이 전체 선택 그대로면 숫자키로 종류를 한꺼번에 바꾸지 않는다(partDigitBlocked)
  }

  /** Ctrl+J: 선택 객체를 제자리(10px 어긋나게) 복제하고 복제본을 선택. 200개 상한 지킴. */
  function duplicateSelectedInPlace() {
    var cs = currentSheet();
    if (!cs || !selectedIds.length) { return; }
    var objs = cs.objects || (cs.objects = []);
    var src = selectedIds.map(findObj).filter(Boolean);
    if (!src.length) { return; }
    if (objs.length + src.length > 200) { toast('한 시트의 객체가 200개를 넘어 복제할 수 없습니다.'); return; }
    recordUndo();
    var ids = [];
    src.forEach(function (s) {
      var o = freshCopy(JSON.parse(JSON.stringify(s)));
      o.id = rid('o-');
      delete o.locked;   // 복제본은 잠금 없이 시작
      moveObjectBy(o, 10, 10);
      objs.push(o);
      ids.push(o.id);
    });
    markDirty();
    rebuildAnno();
    selectedIds = ids;
    applySelection();
    emitCopiesAdded(ids);
  }

  /** Ctrl+]/[ 계열: 시트 objects 배열 순서(=그리는 순서)를 바꿔 층을 옮기고 선택 유지.
      dir: 'up' 한 층 앞 · 'down' 한 층 뒤 · 'front' 맨 앞 · 'back' 맨 뒤. */
  function reorderSelected(dir) {
    var cs = currentSheet();
    if (!cs || !selectedIds.length) { return; }
    var objs = cs.objects || [];
    var sel = {};
    selectedIds.forEach(function (id) { sel[id] = true; });
    var next = objs.slice();
    var i, t;
    if (dir === 'front' || dir === 'back') {
      var picked = next.filter(function (o) { return sel[o.id]; });
      var rest = next.filter(function (o) { return !sel[o.id]; });
      next = dir === 'front' ? rest.concat(picked) : picked.concat(rest);
    } else if (dir === 'up') {
      for (i = next.length - 2; i >= 0; i--) {
        if (sel[next[i].id] && !sel[next[i + 1].id]) { t = next[i]; next[i] = next[i + 1]; next[i + 1] = t; }
      }
    } else {
      for (i = 1; i < next.length; i++) {
        if (sel[next[i].id] && !sel[next[i - 1].id]) { t = next[i]; next[i] = next[i - 1]; next[i - 1] = t; }
      }
    }
    var changed = false;
    for (i = 0; i < next.length; i++) { if (next[i] !== objs[i]) { changed = true; break; } }
    if (!changed) { return; }
    recordUndo();
    cs.objects = next;
    markDirty();
    rebuildAnno();   // rebuildAnno 가 selectedIds 를 복원한다
  }

  function pastePlainTextAsObject(text) {
    text = String(text || '').replace(/\r\n?/g, '\n').replace(/\s+$/, '');
    if (!canSave || !text) { return; }
    if (!currentSheet()) { toast('제품을 선택해 도면을 먼저 시작하세요.'); return; }
    recordUndo();
    var n = currentSheet().objects.length;
    var o = {
      id: rid('o-'), type: 'text', x: 340 + (n % 3) * 30, y: 95 + (n % 6) * 46, w: 1,
      text: text, size: loadPreferredTextSize(), color: '#000000', bold: false, align: 'left', rotation: 0, autoWidth: true
    };
    currentSheet().objects.push(o);
    markDirty();
    rebuildAnno();
    selectById(o.id);
  }

  function moveObjectBy(o, dx, dy) {
    var isPoints = (o.type === 'arrow' || o.type === 'line' || o.type === 'pen');
    if (isPoints) {
      o.points = shiftPoints(o.points, dx, dy);
    } else {
      o.x += dx; o.y += dy;
    }
    var node = nodeById[o.id];
    if (!node) { return; }
    if (isPoints) { node.points(o.points.slice()); }
    else if (o.type === 'ellipse') { node.x(node.x() + dx); node.y(node.y() + dy); }
    else { node.x(o.x); node.y(o.y); }
    konvaLayer.batchDraw();
  }

  /* ---- 그리기 모드 -------------------------------------------------------- */
  /** 세그먼트 컨트롤 active 동기화: annoMode → 세그 버튼(.dws-seg-active). 이미지 버튼은 모드 아님. */
  function syncSegActive() {
    var activeId = null;
    if (annoMode === 'select') { activeId = 'dws-btn-select'; }
    else if (annoMode === 'text') { activeId = 'dws-btn-add-text'; }
    else if (annoMode === 'pen') { activeId = 'dws-btn-pen'; }
    else if (annoMode === 'eraser') { activeId = 'dws-btn-eraser'; }
    else if (isShapeType(annoMode)) { activeId = 'dws-btn-shape'; }
    ['dws-btn-select', 'dws-btn-add-text', 'dws-btn-pen', 'dws-btn-eraser', 'dws-btn-shape'].forEach(function (id) {
      var b = document.getElementById(id);
      if (b) { b.classList.toggle('dws-seg-active', id === activeId); }
    });
  }

  function setAnnoMode(mode) {
    annoMode = mode;
    if (mode !== 'select') { deselect(); }
    if (els.anno) {
      els.anno.classList.toggle('dws-drawing', mode !== 'select');
      els.anno.classList.toggle('dws-erasing', mode === 'eraser');
    }
    if (konvaLayer) {
      konvaLayer.find('.anno').forEach(function (n) { n.draggable(canSave && mode === 'select' && !isLockedNode(n)); });
    }
    if (els.penPalette) {
      els.penPalette.hidden = (mode !== 'pen');
      if (mode === 'pen') { syncPenPalette(); }
    }
    updateModeHint(mode);
    syncSegActive();
    updateDividerState();
  }

  /* ---- 펜 팔레트(색·굵기·형광펜 토글) — 펜 모드일 때만 노출 ---------------- */
  function setPenMode(mode) { penMode = (mode === 'hi') ? 'hi' : 'pen'; syncPenPalette(); updateModeHint(annoMode); }
  function setPenColor(c) { penColor = colorOrDefault(c); syncPenPalette(); }
  function setPenWidth(w) { penWidth = penWidthOrDefault(w); syncPenPalette(); }
  function setHiColor(c) { hiColor = colorOrDefault(c); syncPenPalette(); }
  function setHiWidth(w) { hiWidth = penWidthOrDefault(w); syncPenPalette(); }

  /** 팔레트 버튼 active 표시를 현재 penMode/penColor·penWidth/hiColor·hiWidth 로 동기.
      penMode 에 따라 일반 펜(.dws-pen-only) ↔ 형광펜(.dws-hi-only) 컨트롤을 CSS 로 전환한다. */
  function syncPenPalette() {
    if (!els.penPalette) { return; }
    var hi = (penMode === 'hi');
    els.penPalette.classList.toggle('dws-pen-hi', hi);
    Array.prototype.forEach.call(els.penPalette.querySelectorAll('[data-pen-mode]'), function (b) {
      b.classList.toggle('dws-active', b.getAttribute('data-pen-mode') === penMode);
    });
    Array.prototype.forEach.call(els.penPalette.querySelectorAll('[data-pen-color]'), function (b) {
      b.classList.toggle('dws-active', b.getAttribute('data-pen-color').toLowerCase() === String(penColor).toLowerCase());
    });
    Array.prototype.forEach.call(els.penPalette.querySelectorAll('[data-pen-width]'), function (b) {
      b.classList.toggle('dws-active', (parseInt(b.getAttribute('data-pen-width'), 10) || 0) === penWidth);
    });
    Array.prototype.forEach.call(els.penPalette.querySelectorAll('[data-hi-color]'), function (b) {
      b.classList.toggle('dws-active', b.getAttribute('data-hi-color').toLowerCase() === String(hiColor).toLowerCase());
    });
    Array.prototype.forEach.call(els.penPalette.querySelectorAll('[data-hi-width]'), function (b) {
      b.classList.toggle('dws-active', (parseInt(b.getAttribute('data-hi-width'), 10) || 0) === hiWidth);
    });
  }

  /** 모드 무장 시 캔버스 상단 중앙 힌트 pill 표시/문구 갱신(select면 숨김). */
  function updateModeHint(mode) {
    if (!els.modeHint) { return; }
    var msg = '';
    if (mode === 'text') { msg = '텍스트: 넣을 위치를 클릭 · Esc 취소'; }
    else if (mode === 'pen') {
      msg = (penMode === 'hi')
        ? '형광펜: 펜슬·마우스로 반투명 강조 · 손가락으로 이동/확대 · Esc 종료'
        : '펜: 펜슬·마우스로 필기 · 손가락으로 이동/확대 · Esc 종료';
    }
    else if (mode === 'eraser') { msg = '지우개: 펜슬·마우스로 획 위를 문질러 삭제 · 손가락으로 이동/확대 · Esc 종료'; }
    else if (isShapeType(mode)) { msg = '도형: 드래그해서 그리기 · Esc 취소'; }
    if (msg) {
      els.modeHint.textContent = msg;
      els.modeHint.classList.add('dws-mode-hint-show');
    } else {
      els.modeHint.classList.remove('dws-mode-hint-show');
    }
  }

  function onStageMouseDown(e) {
    if (!canSave || !currentSheet()) { return; }
    if (eyedropArmed && e.target === konvaStage) { cancelEyedrop(); return; }   // 빈 곳 클릭 = 스포이트 취소
    // 펜/지우개는 pointer 핸들러(onStagePointerDown) 전담 — mousedown 은 no-op(러버밴드·선택 이중발동 차단).
    if (annoMode === 'pen' || annoMode === 'eraser') { return; }
    /* 같은 물리 클릭의 stage 'mousedown' 이중발화 dedupe(플랫폼별 pointer/mouse
       이중 매핑 방어): 50ms·2px 내 중복 down은 같은 제스처로 보고 무시한다. */
    var devt = e.evt || {};
    var downTs = num(devt.timeStamp);
    var downX = num(devt.clientX);
    var downY = num(devt.clientY);
    if (Math.abs(downTs - lastDownTs) < 50 && Math.abs(downX - lastDownX) < 2 && Math.abs(downY - lastDownY) < 2) { return; }
    lastDownTs = downTs; lastDownX = downX; lastDownY = downY;
    if (editingTextarea) {
      if (Date.now() < textJustOpenedUntil) { return; }   // 방금 연 오버레이 보호(커밋 없이 무시, 2중 방어)
      if (commitActiveEdit) { commitActiveEdit(); }        // 편집 중 바깥 클릭 = 동기 커밋(editingTextarea=null)
      if (annoMode === 'select') { return; }  // select 모드면 커밋만(같은 클릭으로 다음 액션 없음)
      // 텍스트/도형 모드면 아래로 계속 진행 — 같은 클릭이 다음 액션을 시작(좌표는 blur 후에도 유효)
    }
    if (annoMode === 'text') {
      /* [근본 수정] mousedown 브라우저 기본동작(비포커스 대상 클릭 → 기존 포커스 해제)이
         핸들러에서 연 textarea를 즉시 blur→빈 텍스트 삭제한다(실마우스에서만 재현,
         합성 이벤트는 기본동작 미실행). preventDefault로 포커스 이동을 차단한다. */
      if (devt.preventDefault) { devt.preventDefault(); }
      var pt = pointerLogical(devt);
      setAnnoMode('select');
      createTextAt(pt.x, pt.y);
      return;
    }
    if (isShapeType(annoMode)) {
      if (devt.preventDefault) { devt.preventDefault(); }  // 드로잉 제스처 중 네이티브 선택/드래그 기본동작 차단
      startDrawShape(e);
      return;
    }
    /* select 모드 빈 영역 */
    if (e.target !== konvaStage) { return; }   // 다중 선택 bbox(transformer overdraw)는 여기 도달 X
    if (devt.ctrlKey || devt.metaKey) {
      if (devt.preventDefault) { devt.preventDefault(); }  // Ctrl+클릭 텍스트 생성도 동일 보호
      var cp = pointerLogical(devt);
      createTextAt(cp.x, cp.y);
      return;
    }
    // 빈 영역: 드래그=러버밴드 다중 선택 / 순수 클릭=선택 해제 + 폼 투과(이동 임계 4px로 판별).
    startMarqueeSelect(e);
  }

  /** 빈 캔버스 드래그=러버밴드 박스로 교차 객체 다중 선택. 순수 클릭(이동<4px)=기존 해제+폼 투과.
     Shift/Ctrl/Cmd 드래그는 기존 선택에 합집합으로 추가. */
  function startMarqueeSelect(e) {
    var devt = e.evt;
    var startLogical = pointerLogical(devt);
    var startX = num(devt.clientX), startY = num(devt.clientY);
    var additive = !!(devt.shiftKey || devt.ctrlKey || devt.metaKey);
    var moved = false;
    var rect = null;
    function ensureRect() {
      if (rect) { return; }
      rect = new Konva.Rect({
        x: startLogical.x, y: startLogical.y, width: 0, height: 0,
        fill: 'rgba(28,98,214,0.08)', stroke: '#1c62d6', strokeWidth: 1,
        dash: [4, 3], name: 'anno-marquee', listening: false
      });
      konvaLayer.add(rect);
      transformer.moveToTop();
    }
    function move(nativeEvt) {
      if (!moved) {
        if (Math.abs(num(nativeEvt.clientX) - startX) < 4 && Math.abs(num(nativeEvt.clientY) - startY) < 4) { return; }
        moved = true;
        if (devt.preventDefault) { devt.preventDefault(); }   // 네이티브 텍스트 선택 억제
        ensureRect();
      }
      if (nativeEvt.preventDefault) { nativeEvt.preventDefault(); }
      var p = pointerLogical(nativeEvt);
      var x = Math.min(startLogical.x, p.x), y = Math.min(startLogical.y, p.y);
      var w = Math.abs(p.x - startLogical.x), h = Math.abs(p.y - startLogical.y);
      rect.setAttrs({ x: x, y: y, width: w, height: h });
      konvaLayer.batchDraw();
    }
    function up(nativeEvt) {
      window.removeEventListener('mousemove', move, true);
      window.removeEventListener('mouseup', up, true);
      if (!moved) {
        // 순수 클릭: 기존 동작(선택 해제 + 폼 투과)
        deselect();
        passthroughToForm(nativeEvt);
        return;
      }
      var box = { x: rect.x(), y: rect.y(), w: rect.width(), h: rect.height() };
      rect.destroy();
      rect = null;
      konvaLayer.batchDraw();
      var hits = marqueeHits(box);
      if (additive) {
        var merged = selectedIds.slice();
        hits.forEach(function (id) { if (merged.indexOf(id) === -1) { merged.push(id); } });
        selectedIds = merged;
      } else {
        selectedIds = hits;
      }
      applySelection();
    }
    window.addEventListener('mousemove', move, true);
    window.addEventListener('mouseup', up, true);
  }

  /** 러버밴드 박스(논리 좌표)와 AABB 교차하는 객체 id 목록. */
  function marqueeHits(box) {
    var out = [];
    var objs = (currentSheet() && currentSheet().objects) || [];
    objs.forEach(function (o) {
      var n = nodeById[o.id];
      if (!n || o.locked) { return; }   // 잠금 객체는 러버밴드로 선택되지 않는다
      var r = n.getClientRect();
      if (r.x < box.x + box.w && r.x + r.width > box.x && r.y < box.y + box.h && r.y + r.height > box.y) {
        out.push(o.id);
      }
    });
    return out;
  }

  function onStageDblClick(e) {
    if (!canSave || annoMode !== 'select' || !currentSheet()) { return; }
    if (e.target !== konvaStage) { return; }
    var evt = e.evt;
    els.anno.style.pointerEvents = 'none';
    var under = document.elementFromPoint(evt.clientX, evt.clientY);
    els.anno.style.pointerEvents = '';
    if (under && els.form.contains(under)) {
      var cell = under.closest('[data-dws-form-key]');
      if (cell) { cell.focus(); }
    }
    /* 빈 영역 더블클릭은 무동작 — 텍스트 생성 경로는 [텍스트] 버튼 + Ctrl+클릭으로 통일 */
  }

  /** 캔버스 빈 영역 클릭을 아래 폼 요소로 투과(폼 셀 편집·체크박스·로고 공존). */
  function passthroughToForm(evt) {
    els.anno.style.pointerEvents = 'none';
    var under = document.elementFromPoint(evt.clientX, evt.clientY);
    var range = document.caretRangeFromPoint ? document.caretRangeFromPoint(evt.clientX, evt.clientY) : null;
    els.anno.style.pointerEvents = '';
    if (!under || !els.form.contains(under)) { return; }
    var cell = under.closest('[data-dws-form-key]');
    if (cell) {
      cell.focus();
      if (range && cell.contains(range.startContainer)) {
        try { var sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(range); } catch (_) { /* noop */ }
      }
      return;
    }
    var interactive = under.closest('[data-dws-check]') || under.closest('#dws-logo-cell');
    if (interactive) {
      // 로고 셀 열림 제스처: 같은 제스처의 native click(target=캔버스)이 도큐먼트
      // 핸들러의 로고 hide 분기를 타서 팝업이 즉시 닫히는 것을 막는다(450ms 창).
      if (interactive.id === 'dws-logo-cell') { suppressLogoHideUntil = Date.now() + 450; }
      interactive.dispatchEvent(new MouseEvent('click', {
        bubbles: true, cancelable: true, view: window, clientX: evt.clientX, clientY: evt.clientY
      }));
    }
  }

  function startDrawShape(e) {
    var start = pointerLogical(e.evt);
    var mode = annoMode;
    var draft;
    var attrs = { stroke: lastStrokeColor, strokeWidth: lastStrokeWidth, name: 'anno-draft', listening: false };
    if (mode === 'rect') {
      draft = new Konva.Rect({ x: start.x, y: start.y, width: 1, height: 1, fill: 'rgba(0,0,0,0.001)', stroke: attrs.stroke, strokeWidth: attrs.strokeWidth, name: 'anno-draft', listening: false });
    } else if (mode === 'ellipse') {
      draft = new Konva.Ellipse({ x: start.x, y: start.y, radiusX: 1, radiusY: 1, fill: 'rgba(0,0,0,0.001)', stroke: attrs.stroke, strokeWidth: attrs.strokeWidth, name: 'anno-draft', listening: false });
    } else if (mode === 'arrow') {
      draft = new Konva.Arrow({ points: [start.x, start.y, start.x, start.y], stroke: attrs.stroke, strokeWidth: attrs.strokeWidth, fill: attrs.stroke, pointerLength: 12, pointerWidth: 12, name: 'anno-draft', listening: false });
    } else {
      draft = new Konva.Line({ points: [start.x, start.y, start.x, start.y], stroke: attrs.stroke, strokeWidth: attrs.strokeWidth, lineCap: 'round', name: 'anno-draft', listening: false });
    }
    konvaLayer.add(draft);
    transformer.moveToTop();
    shapeDrawActive = true;   // 도형 초안 진행 중 — 자동 저장 보류

    // window 레벨 네이티브 리스너: 포인터가 캔버스를 벗어났다 놓아도 그리기가 확정된다.
    function move(nativeEvt) {
      var p = constrainShapeEnd(mode, start, pointerLogical(nativeEvt), !!nativeEvt.shiftKey);
      if (mode === 'rect' || mode === 'ellipse') {
        var x = Math.min(start.x, p.x), y = Math.min(start.y, p.y);
        var w = Math.abs(p.x - start.x), h = Math.abs(p.y - start.y);
        if (mode === 'rect') { draft.setAttrs({ x: x, y: y, width: Math.max(1, w), height: Math.max(1, h) }); }
        else { draft.setAttrs({ x: x + w / 2, y: y + h / 2, radiusX: Math.max(1, w / 2), radiusY: Math.max(1, h / 2) }); }
      } else {
        draft.points([start.x, start.y, p.x, p.y]);
      }
      konvaLayer.batchDraw();
    }
    function up(nativeEvt) {
      window.removeEventListener('mousemove', move, true);
      window.removeEventListener('mouseup', up, true);
      shapeDrawActive = false;
      finishDrawShape(draft, mode, start, constrainShapeEnd(mode, start, pointerLogical(nativeEvt), !!nativeEvt.shiftKey));
    }
    window.addEventListener('mousemove', move, true);
    window.addEventListener('mouseup', up, true);
  }

  /* Shift+그리기 제약(포토샵): 사각형=정사각형, 타원=정원, 선/화살표=45° 단위 각도.
     draft(mousemove)와 확정(mouseup)이 같은 함수를 거쳐 미리보기=결과가 일치한다. */
  function constrainShapeEnd(mode, start, p, shift) {
    if (!shift) { return p; }
    var dx = p.x - start.x, dy = p.y - start.y;
    if (mode === 'rect' || mode === 'ellipse') {
      var side = Math.max(Math.abs(dx), Math.abs(dy));
      return { x: start.x + (dx < 0 ? -side : side), y: start.y + (dy < 0 ? -side : side) };
    }
    var len = Math.sqrt(dx * dx + dy * dy);
    var ang = Math.round(Math.atan2(dy, dx) / (Math.PI / 4)) * (Math.PI / 4);
    return { x: start.x + Math.cos(ang) * len, y: start.y + Math.sin(ang) * len };
  }

  function finishDrawShape(draft, mode, start, end) {
    draft.destroy();
    setAnnoMode('select');
    if (!currentSheet()) { konvaLayer.batchDraw(); return; }
    var w = Math.abs(end.x - start.x), h = Math.abs(end.y - start.y);
    var dist = Math.sqrt(Math.pow(end.x - start.x, 2) + Math.pow(end.y - start.y, 2));
    var tooSmall = (mode === 'rect' || mode === 'ellipse') ? (w < 8 && h < 8) : (dist < 8);
    if (tooSmall) { konvaLayer.batchDraw(); return; }
    recordUndo();
    var o;
    if (mode === 'rect' || mode === 'ellipse') {
      o = {
        id: rid('o-'), type: mode, x: Math.round(Math.min(start.x, end.x)), y: Math.round(Math.min(start.y, end.y)),
        w: Math.round(w), h: Math.round(h), stroke: lastStrokeColor, strokeWidth: lastStrokeWidth, rotation: 0
      };
    } else {
      o = {
        id: rid('o-'), type: mode,
        points: [Math.round(start.x), Math.round(start.y), Math.round(end.x), Math.round(end.y)],
        stroke: lastStrokeColor, strokeWidth: lastStrokeWidth, rotation: 0
      };
    }
    currentSheet().objects.push(o);
    markDirty();
    rebuildAnno();
    selectById(o.id);
  }

  /* ---- 프리핸드 펜(포인터 이벤트 + 팜 리젝션) -----------------------------
     펜 모드 + pointerType 'pen'|'mouse' → 스트로크. 'touch'(손가락) → 미그리기(팜 리젝션).
     입력 종류는 모든 모드에서 추적(lastPointerType) — 손가락 드래그(객체 이동) 차단에 사용. */
  function onStagePointerDown(e) {
    var devt = e.evt || {};
    lastPointerType = devt.pointerType || 'mouse';
    var pt = devt.pointerType;
    if (annoMode === 'eraser') {                    // 지우개: 펜슬·마우스로 획 위를 지나며 통째 삭제
      if (!canSave || !currentSheet()) { return; }
      if (pt && pt !== 'pen' && pt !== 'mouse') { return; }   // 손가락(touch) → 안 지움(네비/팜 리젝션)
      if (isDrawingPen) { return; }                 // 이미 포인터 스트로크 진행 중(멀티포인터 방어)
      startEraseStroke(devt);
      return;
    }
    if (annoMode !== 'pen') { return; }            // 펜 모드에서만 pointer 그리기 활성(select/도형은 mouse 경로)
    if (!canSave || !currentSheet()) { return; }
    if (pt && pt !== 'pen' && pt !== 'mouse') { return; }   // 손가락(touch) → 안 그림
    if (isDrawingPen) { return; }                  // 이미 스트로크 진행 중(멀티포인터 방어)
    startPenStroke(devt);
  }

  /** 시트에 pen 객체 1건 push(가변 points). 200개 캡 도달 시 skip(저장 400 예방).
      penMode='hi'(형광펜)면 형광 색·굵기 + 반투명(opacity) 필드를 부여한다. */
  function commitPenObject(points) {
    var cs = currentSheet();
    if (!cs) { return null; }
    var pts = normalizePenPoints(points);
    if (pts.length < 4) { return null; }
    if ((cs.objects || []).length >= 200) { toast('한 시트의 객체가 200개를 넘어 더 그릴 수 없습니다.'); return null; }
    var hi = (penMode === 'hi');
    var o = {
      id: rid('o-'), type: 'pen', points: pts,
      stroke: hi ? hiColor : penColor, strokeWidth: hi ? hiWidth : penWidth, rotation: 0
    };
    if (hi) { o.opacity = HI_OPACITY; }
    cs.objects.push(o);
    return o;
  }

  /** 프리핸드 스트로크 시작 — 라이브 프리뷰 draft + window pointer 리스너로 점 누적/커밋. */
  function startPenStroke(devt) {
    if (devt.preventDefault) { devt.preventDefault(); }   // 브라우저 기본(스크롤·선택) 억제
    var p = pointerLogical(devt);
    var pts = [p.x, p.y];
    var lastPt = p;
    var pointerId = devt.pointerId;
    var recorded = false;   // undo 는 실제 점 추가 시 1회만(단순 탭은 스택 오염 방지)
    var committed = false;
    var hi = (penMode === 'hi');   // 형광펜: 반투명 굵은 획(라이브 프리뷰도 동일하게 반영)
    var draft = new Konva.Line({
      points: pts.slice(), stroke: hi ? hiColor : penColor, strokeWidth: hi ? hiWidth : penWidth,
      tension: PEN_TENSION, lineCap: 'round', lineJoin: 'round', name: 'anno-draft', listening: false
    });
    if (hi) { draft.opacity(HI_OPACITY); draft.globalCompositeOperation('multiply'); }
    konvaLayer.add(draft);
    transformer.moveToTop();
    isDrawingPen = true;

    function samePointer(nativeEvt) {
      return pointerId == null || nativeEvt.pointerId == null || nativeEvt.pointerId === pointerId;
    }
    function move(nativeEvt) {
      if (!samePointer(nativeEvt)) { return; }   // 다른 포인터(팜 등) 무시
      if (nativeEvt.preventDefault) { nativeEvt.preventDefault(); }
      var q = pointerLogical(nativeEvt);
      var dx = q.x - lastPt.x, dy = q.y - lastPt.y;
      if (dx * dx + dy * dy < PEN_MIN_STEP_SQ) { return; }   // 점 단순화(2px 미만 skip)
      if (!recorded) { recordUndo(); recorded = true; }
      pts.push(q.x, q.y);
      lastPt = q;
      draft.points(pts.slice());
      konvaLayer.batchDraw();
      if (pts.length >= PEN_MAX_COORDS) {
        // 상한 도달 → 현재까지 커밋하고 같은 지점부터 새 스트로크로 이어간다(64KB·200객체 보호).
        var mid = commitPenObject(pts);
        if (mid) {
          committed = true;
          var mn = buildNode(mid);
          if (mn) { mn.draggable(false); konvaLayer.add(mn); nodeById[mid.id] = mn; }
          transformer.moveToTop();
        }
        pts = [q.x, q.y];
        draft.points(pts.slice());
      }
    }
    function up(nativeEvt) {
      if (nativeEvt.type !== 'pointercancel' && !samePointer(nativeEvt)) { return; }
      window.removeEventListener('pointermove', move, true);
      window.removeEventListener('pointerup', up, true);
      window.removeEventListener('pointercancel', up, true);
      isDrawingPen = false;
      draft.destroy();
      if (pts.length >= 4 && commitPenObject(pts)) { committed = true; }
      if (committed) { markDirty(); rebuildAnno(); }   // 펜 모드 유지(선택 안 함=연속 필기), draggable=false 재적용
      else { konvaLayer.batchDraw(); }
    }
    window.addEventListener('pointermove', move, true);
    window.addEventListener('pointerup', up, true);
    window.addEventListener('pointercancel', up, true);
  }

  /* ---- 지우개(획 삭제, GoodNotes식 스트로크 지우개) -----------------------
     지우개 모드 + pointerType 'pen'|'mouse' 로 pointerdown~move 하며 포인터 아래에 걸리는
     주석 객체(.anno 노드)를 통째로 삭제한다. 손가락(touch)은 지우지 않고 팬/핀치 네비 유지.
     한 제스처(down~up) 당 recordUndo 1회로 묶고, 실제 삭제가 있으면 markDirty+rebuildAnno. */

  /** getIntersection 결과(리치 텍스트는 Group 내부 조각) → objId 를 가진 .anno 조상 노드. */
  function annoNodeFromHit(hit) {
    var n = hit;
    while (n && n !== konvaLayer) {
      if (typeof n.name === 'function' && n.name() === 'anno' && n.getAttr('objId')) { return n; }
      n = n.getParent();
    }
    return null;
  }

  /** 지우개 스트로크 — 포인터 아래 주석 노드를 즉시 제거(진행형)하고, 제스처 종료 시 state 정리. */
  function startEraseStroke(devt) {
    if (devt.preventDefault) { devt.preventDefault(); }
    var pointerId = devt.pointerId;
    var recorded = false;   // 첫 삭제 시 1회만 undo 스냅샷(빈 제스처는 스택 오염 방지)
    var erased = false;
    isDrawingPen = true;    // 팜 리젝션 재사용: 제스처 중 손가락 네비/핀치 억제

    function eraseAt(nativeEvt) {
      var hit = konvaStage.getIntersection(pointerLogical(nativeEvt));
      if (!hit) { return; }
      var node = annoNodeFromHit(hit);
      if (!node) { return; }
      var id = node.getAttr('objId');
      if (!id || isLockedNode(node)) { return; }   // 잠긴 객체는 지우개로도 지우지 않는다
      if (!recorded) { recordUndo(); recorded = true; }   // 첫 삭제 직전 스냅샷(제스처당 1회 undo)
      spliceObject(id);
      node.destroy();
      delete nodeById[id];
      erased = true;
      konvaLayer.batchDraw();   // 아래 겹친 획이 다음 판정에서 드러나도록 즉시 반영
    }
    function samePointer(nativeEvt) {
      return pointerId == null || nativeEvt.pointerId == null || nativeEvt.pointerId === pointerId;
    }
    function move(nativeEvt) {
      if (!samePointer(nativeEvt)) { return; }
      if (nativeEvt.preventDefault) { nativeEvt.preventDefault(); }
      eraseAt(nativeEvt);
    }
    function up(nativeEvt) {
      if (nativeEvt.type !== 'pointercancel' && !samePointer(nativeEvt)) { return; }
      window.removeEventListener('pointermove', move, true);
      window.removeEventListener('pointerup', up, true);
      window.removeEventListener('pointercancel', up, true);
      isDrawingPen = false;
      if (erased) { markDirty(); rebuildAnno(); }   // 지우개 모드 유지(연속 삭제), 선택 복원 없음
      else { konvaLayer.batchDraw(); }
    }
    eraseAt(devt);   // pointerdown 지점 즉시 판정(탭으로도 삭제)
    window.addEventListener('pointermove', move, true);
    window.addEventListener('pointerup', up, true);
    window.addEventListener('pointercancel', up, true);
  }

  /* ---- 텍스트 생성 / 인라인 편집 ------------------------------------------ */
  function createTextAt(x, y) {
    if (!canSave || !currentSheet()) { return; }
    recordUndo();
    var o = {
      id: rid('o-'), type: 'text', x: Math.round(x), y: Math.round(y), w: 1,
      text: '', size: loadPreferredTextSize(), color: '#000000', bold: false, align: 'left', rotation: 0, autoWidth: true
    };
    currentSheet().objects.push(o);
    markDirty();
    rebuildAnno();
    selectById(o.id);
    startEditText(nodeById[o.id], true);
  }

  /** 프리셋 텍스트를 새 텍스트 객체로 캔버스에 삽입하고 편집 모드 진입(플레인 문자열). 돌려주는 값 = 넣은 객체(못 넣으면 null).
      quiet = V2 [자재표 칸 넣기](v2AddPresets): 되돌리기 사본은 부른 쪽이 한 번 남기고, 고르지도 글 편집기를 열지도 않는다. */
  function insertPresetText(text, bold, quiet) {
    if (!canSave || !currentSheet()) { if (!quiet) { toast('제품을 선택해 도면을 먼저 시작하세요.'); } return null; }
    if (!quiet) { recordUndo(); }
    var n = currentSheet().objects.length;
    var o = {
      id: rid('o-'), type: 'text', x: 0, y: 95 + (n % 6) * 46, w: 1,
      text: String(text || ''), size: loadPreferredTextSize(), color: '#000000', bold: !!bold, align: 'left', rotation: 0, autoWidth: true
    };
    currentSheet().objects.push(o);
    rebuildAnno();
    // 왼쪽 빈칸은 현장 사진 자리 — 프리셋은 도면 오른쪽 끝에 붙여 넣는다(rebuild 가 o.w 를 자연폭으로 동기).
    o.x = Math.max(0, PRESET_RIGHT_EDGE - (o.w || 1));
    markDirty();
    rebuildAnno();
    if (quiet) { return o; }
    selectById(o.id);
    startEditText(nodeById[o.id], true);
    return o;
  }

  function addPreset(kind) {
    var label = PRESETS[kind];
    if (!label) { return; }
    insertPresetText(label + '\n', false);   // 프리셋 라벨은 일반체(2026-10-12 사용자 결정)
  }

  /* ---- 리치 편집: DOM ↔ 런 변환 헬퍼 ------------------------------------- */
  /** computed color 문자열('rgb(r,g,b)') → '#rrggbb'. 파싱 실패 시 검정. */
  function rgbToHex(rgb) {
    var m = /rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/i.exec(String(rgb || ''));
    if (!m) { return '#000000'; }
    function h(n) { var s = clamp(parseInt(n, 10) || 0, 0, 255).toString(16); return s.length === 1 ? '0' + s : s; }
    return '#' + h(m[1]) + h(m[2]) + h(m[3]);
  }
  /** computed fontWeight('700'/'bold'/…) → bold 여부(≥600). */
  function isBoldWeight(w) {
    if (w === 'bold' || w === 'bolder') { return true; }
    var n = parseInt(w, 10);
    return isFinite(n) && n >= 600;
  }

  /** contenteditable DOM → raw 런 배열([{t,c,b}]). <br>/블록(div/p) 경계는 '\n'. */
  function extractRuns(rootEl) {
    var raw = [];
    function lastChar() {
      for (var i = raw.length - 1; i >= 0; i--) { if (raw[i].t.length) { return raw[i].t.charAt(raw[i].t.length - 1); } }
      return '';
    }
    function nl() {
      var last = raw[raw.length - 1];   // 개행 스타일 = 직전 런(스타일 감지에 중립)
      raw.push({ t: '\n', c: last ? last.c : '#000000', b: last ? last.b : false });
    }
    function emit(text, styleEl) {
      if (!text) { return; }
      var cs = window.getComputedStyle(styleEl);
      raw.push({ t: text, c: rgbToHex(cs.color), b: isBoldWeight(cs.fontWeight) });
    }
    function walk(node, styleEl) {
      for (var child = node.firstChild; child; child = child.nextSibling) {
        if (child.nodeType === 3) {
          emit(child.nodeValue, styleEl);
        } else if (child.nodeType === 1) {
          var tag = child.tagName;
          if (tag === 'BR') {
            if (child.nextSibling) { nl(); }   // 블록 끝의 filler <br> 은 무시(중복 개행 방지)
          } else if (tag === 'DIV' || tag === 'P') {
            if (raw.length && lastChar() !== '\n') { nl(); }
            walk(child, child);
          } else {
            walk(child, child);   // span/b/font 등 인라인: 스타일은 자기 요소에서
          }
        }
      }
    }
    walk(rootEl, rootEl);
    return raw;
  }

  /** raw 런에서 첫 유효(개행 제외) 런 — 단색 폴백 시 색/굵기 근거. */
  function firstStyleRun(raw) {
    for (var i = 0; i < raw.length; i++) {
      if (String(raw[i].t).replace(/\n/g, '') !== '') { return raw[i]; }
    }
    return null;
  }

  /** 오버레이 초기 콘텐츠 주입: runs → span 시퀀스, 없으면 플레인. textContent 만(XSS 안전). */
  function fillOverlay(area, o) {
    area.textContent = '';
    if (o.runs && o.runs.length) {
      o.runs.forEach(function (r) {
        var parts = String(r.t).split('\n');
        for (var i = 0; i < parts.length; i++) {
          if (i > 0) { area.appendChild(document.createElement('br')); }
          if (parts[i] !== '') {
            var span = document.createElement('span');
            span.style.color = colorOrDefault(r.c);
            span.style.fontWeight = r.b ? '700' : '400';
            span.textContent = parts[i];   // 사용자 문자열은 textContent 로만 삽입
            area.appendChild(span);
          }
        }
      });
    } else {
      var lines = String(o.text || '').split('\n');
      for (var j = 0; j < lines.length; j++) {
        if (j > 0) { area.appendChild(document.createElement('br')); }
        if (lines[j] !== '') { area.appendChild(document.createTextNode(lines[j])); }
      }
    }
  }

  /* ---- 리치 편집: 선택/스타일 적용 --------------------------------------- */
  /** 커서를 라벨 아랫줄(새 빈 줄)에 둔다. 끝의 filler <br> 앞에 커서를 두면 라벨과 같은 줄이 되므로
      <br> 를 하나 더 붙이고 그 사이에 둔다(extractRuns 는 마지막 filler <br> 를 무시 → 원문 불변). */
  function caretToEnd(area) {
    var range = document.createRange();
    var last = area.lastChild;
    if (last && last.nodeName === 'BR') {
      var br = document.createElement('br');
      area.appendChild(br);
      range.setStartBefore(br);
      range.collapse(true);
    } else {
      range.selectNodeContents(area);
      range.collapse(false);
    }
    var sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
  }
  function selectAllIn(area) {
    var range = document.createRange();
    range.selectNodeContents(area);
    var sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
  }
  /** 오버레이 내부에 비collapsed 선택이 있으면 true(부분 적용 대상). */
  function selectionInside(area) {
    var sel = window.getSelection();
    if (!sel || sel.rangeCount === 0 || sel.isCollapsed) { return false; }
    return area.contains(sel.anchorNode) && area.contains(sel.focusNode);
  }
  function applyEditStyle(cmd, value) {
    if (!editCtx) { return; }
    var area = editCtx.area;
    area.focus();
    try { document.execCommand('styleWithCSS', false, true); } catch (_) { /* noop */ }
    if (!selectionInside(area)) { selectAllIn(area); }   // collapsed/외부 = 전체 적용
    try { document.execCommand(cmd, false, value); } catch (_) { /* noop */ }
  }
  function applyEditColor(color) { applyEditStyle('foreColor', color); syncEditToolbar(); }
  function applyEditBold() { applyEditStyle('bold', null); syncEditToolbar(); }
  function setEditFontSize(size) {
    if (!editCtx) { return; }
    editCtx.size = sizeOrDefault(size);
    editCtx.area.style.fontSize = (editCtx.size * zoom) + 'px';
    editCtx.area.focus();
    positionEditToolbar();
  }
  function setEditAlign(align) {
    if (!editCtx) { return; }
    editCtx.align = (align === 'center') ? 'center' : 'left';
    editCtx.area.style.textAlign = editCtx.align;
    editCtx.area.focus();
    syncEditToolbar();
  }

  /* ---- 리치 편집: 편집 중 미니바(오버레이 위 고정, 삭제 버튼 숨김) -------- */
  function showEditToolbar() {
    els.mtText.hidden = false;
    els.mtImage.hidden = true;
    els.mtShape.hidden = true;
    els.mt.hidden = false;
    els.mt.classList.add('dws-mt-editing');   // CSS: 편집 중 삭제 버튼 숨김
    els.mt.classList.toggle('dws-mt-placeholder', !!(editCtx && editCtx.placeholder));   // 자리표 편집 중엔 삭제 버튼 노출
    syncEditToolbar();
    positionEditToolbar();
  }
  function hideEditToolbar() {
    els.mt.classList.remove('dws-mt-editing');
    els.mt.classList.remove('dws-mt-placeholder');
    els.mt.hidden = true;
    if (els.mtPresetMenu) { els.mtPresetMenu.hidden = true; }
  }
  function positionEditToolbar() {
    if (!editCtx) { return; }
    var r = editCtx.area.getBoundingClientRect();
    placeFloatingBar(els.mt, { left: r.left, top: r.top, bottom: r.bottom }, 0);   // 보이는 캔버스 안에만
  }
  function syncEditToolbar() {
    if (!editCtx) { return; }
    els.mtSize.value = String(editCtx.size);
    els.mtAlign.textContent = (editCtx.align === 'center') ? '중' : '좌';
    els.mtAlign.classList.toggle('dws-active', editCtx.align === 'center');
    // 편집 중 스와치/굵기 활성표시는 caret 스타일로 정확 판별이 어려워 중립(비활성)로 둔다.
    Array.prototype.forEach.call(els.mtText.querySelectorAll('.dws-swatch'), function (sw) { sw.classList.remove('dws-active'); });
    els.mtBold.classList.remove('dws-active');
  }

  /** contenteditable 오버레이 인라인 편집 → blur/Esc 커밋. 커밋 시 DOM→런 추출. */
  function startEditText(node, isNew, caretEnd) {
    if (!canSave || !node) { return; }
    if (commitActiveEdit) { commitActiveEdit(); }
    var o = findObj(node.getAttr('objId'));
    if (!o) { return; }
    if (!isNew) { recordUndo(); }

    transformer.nodes([]);
    hideMiniToolbar();
    node.hide();
    konvaLayer.batchDraw();

    var annoRect = els.anno.getBoundingClientRect();
    var pos = node.absolutePosition();
    var size = sizeOrDefault(o.size);
    var align = (o.align === 'center') ? 'center' : 'left';
    var area = document.createElement('div');
    area.className = 'dws-text-overlay';
    area.setAttribute('contenteditable', 'true');
    area.setAttribute('spellcheck', 'false');
    area.style.left = (annoRect.left + pos.x * zoom) + 'px';
    area.style.top = (annoRect.top + pos.y * zoom) + 'px';
    if (o.autoWidth === false) {
      // fixed: 지정 폭에서 줄바꿈(렌더 word-wrap 과 정합).
      area.style.width = Math.max(40, num(o.w, 40) * zoom) + 'px';
      area.style.whiteSpace = 'pre-wrap';
    } else {
      // auto: 내용에 맞춰 hug(자동 줄바꿈 없음, 명시 개행만). CSS 기본 white-space:pre.
      area.style.minWidth = Math.max(40, num(o.w, 40) * zoom) + 'px';
      area.style.whiteSpace = 'pre';
    }
    area.style.fontSize = (size * zoom) + 'px';
    area.style.fontFamily = ANNO_FONT;
    area.style.fontWeight = o.bold ? '700' : '400';
    area.style.color = colorOrDefault(o.color);
    area.style.textAlign = align;
    fillOverlay(area, o);
    document.body.appendChild(area);
    editingTextarea = area;
    var placeholder = !isNew && isPresetPlaceholder(o);
    editCtx = { id: o.id, area: area, isNew: !!isNew, size: size, align: align, placeholder: placeholder };
    textJustOpenedUntil = Date.now() + 450;   // 보호창: 직후 stage down의 handler-blur 방지(2중 방어)

    try { document.execCommand('styleWithCSS', false, true); } catch (_) { /* noop */ }
    showEditToolbar();
    area.focus();
    if (caretEnd) { caretToEnd(area); } else { selectAllIn(area); }
    var originalText = extractRuns(area).map(function (r) { return r.t; }).join('');

    var done = false;
    function commit() {
      if (done) { return; }
      done = true;
      var ctxSize = editCtx ? editCtx.size : size;
      var ctxAlign = editCtx ? editCtx.align : align;
      editingTextarea = null;
      editCtx = null;
      commitActiveEdit = null;
      hideEditToolbar();
      var raw = extractRuns(area);
      if (area.parentNode) { area.parentNode.removeChild(area); }
      var cur = findObj(o.id);
      if (!cur) { node.destroy(); konvaLayer.batchDraw(); return; }
      var text = raw.map(function (r) { return r.t; }).join('');
      if (text.trim() === '') {
        var wasSelected = (selected === o.id);
        removeObject(o.id);
        if (wasSelected) { deselect(); }
        markDirty();
        return;
      }
      cur.size = ctxSize;
      cur.align = ctxAlign;
      var runs = sanitizeRuns(raw);
      if (runs) {
        cur.runs = runs;
        cur.text = runs.map(function (r) { return r.t; }).join('');
        cur.color = runs[0].c; cur.bold = !!runs[0].b;
      } else {
        delete cur.runs;
        cur.text = text;
        var fv = firstStyleRun(raw);
        if (fv) { cur.color = fv.c; cur.bold = fv.b; }
      }
      markDirty();
      rebuildAnno();
      if (selected === o.id) { selectById(o.id); }
      else { konvaLayer.batchDraw(); }
    }
    commitActiveEdit = commit;

    area.addEventListener('blur', function (e) {
      // 미니바(크기 select 등)로 포커스 이동 = 편집 유지(커밋 아님). 그 외 바깥 = 커밋.
      if (e.relatedTarget && els.mt && els.mt.contains(e.relatedTarget)) { return; }
      commit();
    });
    area.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { e.preventDefault(); commit(); return; }
      // 손대지 않은 프리셋 자리표에서 Delete = 그 프리셋 통째 삭제(빈 텍스트 커밋 = 객체 제거).
      if (e.key === 'Delete' && placeholder && extractRuns(area).map(function (r) { return r.t; }).join('') === originalText) {
        e.preventDefault(); area.textContent = ''; commit(); return;
      }
      /* Enter = 편집 끝(포토샵 — 빈 곳 클릭과 같음), Shift+Enter = 줄바꿈.
         한글 조합 중 Enter(isComposing/229)는 조합 확정이라 건드리지 않는다. */
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.keyCode !== 229) {
        e.preventDefault(); area.blur();
      }
    });
    area.addEventListener('input', function () { positionEditToolbar(); });
  }

  /* ---- 이미지 업로드 / 생성 ----------------------------------------------- */
  function uploadAsset(file, opts) {
    var fd = new FormData();
    fd.append('file', file, file.name || ('paste-' + Date.now() + '.png'));
    if (opts && opts.noTrim) { fd.append('trim', '0'); }   // 자르기(image-crop.js): 사람이 고른 자리 그대로 — 서버 여백 자르기를 건너뛴다
    return jsonFetch(API_BASE + '/drawing-wizard/asset', { method: 'POST', body: fd });
  }

  /** 업로드된 에셋 key 를 이미지 객체로 배치한다(원본 natural 비율·undo·dirty).
      pos(논리 좌표 {x,y}) 가 주어지면 이미지 중심이 그 지점에 오도록, 없으면 캔버스 중앙에 배치.
      이미지 업로드(파일/붙여넣기/드롭)와 실측 사진 삽입(import-attachment)의 공용 삽입 파이프라인.
      cascade(0부터의 순번)가 있으면 그만큼 24px 씩 어긋나게 놓아 여러 장이 완전히 겹치지 않는다. */
  function placeImageFromKey(key, pos, cascade, maxLong, batch) {
    if (!canSave || !key || !currentSheet()) { finishPartBatch(batch, null); return; }
    var img = new Image();
    img.onload = function () {
      if (!currentSheet()) { finishPartBatch(batch, null); return; }   // 비동기 로드 사이 빈 상태 방어
      var nw = img.naturalWidth || 900, nh = img.naturalHeight || 600;
      var w, h;
      if (maxLong) {
        // 실측 사진: 긴 변을 maxLong(기본 480) 이하로 줄여 캔버스를 덮지 않게 한다.
        var sc = Math.min(1, maxLong / Math.max(nw, nh));
        w = Math.max(1, Math.round(nw * sc));
        h = Math.max(1, Math.round(nh * sc));
      } else {
        w = Math.min(900, nw);
        h = Math.round(w * nh / nw) || Math.round(w * 0.66);
      }
      recordBatchUndo(batch);   // 같이 올린 여러 장은 되돌리기 한 번에 함께(마지막 한 장만 사라지지 않게)
      var x, y;
      var off = Math.max(0, num(cascade, 0)) * 24;
      if (pos && isFinite(pos.x) && isFinite(pos.y)) {
        // 드롭 지점에 이미지 중심을 두고 스테이지 범위로 클램프(y 하한 70 = 헤더 영역 보호).
        x = Math.round(pos.x - w / 2) + off;
        y = Math.round(pos.y - h / 2) + off;
      } else {
        x = Math.round((STAGE_W - w) / 2) + off;
        y = Math.round(70 + (730 - h) / 2) + off;
      }
      x = clamp(x, 0, Math.max(0, STAGE_W - w));
      y = clamp(y, 70, Math.max(70, STAGE_H - h));
      var o = {
        id: rid('o-'), type: 'image',
        x: x, y: y,
        w: w, h: h, key: key, natural_w: nw, natural_h: nh, rotation: 0
      };
      currentSheet().objects.push(o);
      if (batch) { partUploadSeq[o.id] = [batch.no, Math.max(0, num(cascade, 0))]; }   // 사람이 고른 파일 순서(저장 안 함)
      partTextOf(o, img);   // 치수 글자 높이를 한 번 재 둔다 — 자동 배치가 글자를 읽을 수 있는 크기로 놓는다
      markDirty();
      rebuildAnno();
      selectById(o.id);
      emitCore('added', { id: o.id, batch: !!batch });
      classifyPlacedImage(o.id, img, batch);
    };
    img.onerror = function () { toast('이미지를 불러오지 못했습니다.'); finishPartBatch(batch, null); };
    img.src = viewUrl(key);
  }

  function addImageFromFile(file, pos, cascade, batch) {
    if (!canSave || !file) { finishPartBatch(batch, null); return; }
    if (!currentSheet()) { toast('제품을 선택해 도면을 먼저 시작하세요.'); finishPartBatch(batch, null); return; }
    // 서버 캡(10MB)을 넘는 파일은 업로드 전에 막는다 — 초과분은 본문 제한 가드가
    // 응답 본문 없이 연결을 끊어(413 + ERR_HTTP2_PROTOCOL_ERROR) 이유를 못 보여준다.
    if (file.size && file.size > MAX_ASSET_BYTES) {
      toast('이미지 용량이 너무 큽니다(최대 10MB): ' + (file.name || '이미지'));
      finishPartBatch(batch, null);
      return;
    }
    uploadAsset(file).then(function (r) {
      if (r.status !== 200 || !r.data || !r.data.success || !r.data.data) {
        toast(failureText('이미지 업로드 실패', r), { error: true, retry: function () { addImageFromFile(file, pos, cascade); } });
        finishPartBatch(batch, null);
        return;
      }
      placeImageFromKey(r.data.data.key, pos, cascade, undefined, batch);
    }).catch(function (err) {
      console.warn('[dws] asset upload', err);
      toast(failureText('이미지 업로드 실패', null), { error: true, retry: function () { addImageFromFile(file, pos, cascade); } });
      finishPartBatch(batch, null);
    });
  }

  /** 이미지 파일 여러 장을 한 번에 추가한다(파일 선택·붙여넣기·드롭 공용).
      base(논리 좌표)가 있으면 그 지점 기준, 없으면 캔버스 중앙 기준으로 24px 씩 cascade.
      이미지가 아닌 파일은 건너뛰고, 한 장도 못 넣었으면 안내 토스트. 반환=배치 시도한 장수.
      두 장 이상이면 종류 분류가 다 끝난 뒤, 빈 시트에서는 종류에 맞춰 자동 배치한다(§3.2). */
  function addImagesFromFiles(files, base) {
    var list = files || [];
    var images = [], skipped = 0;
    for (var i = 0; i < list.length; i++) {
      var f = list[i];
      if (!f || !f.type || f.type.indexOf('image/') !== 0) { skipped++; continue; }
      images.push(f);
    }
    var batch = images.length >= 2 ? newPartBatch(images.length) : null;
    if (batch) { partProgress(images.length, 0, true); }   // 진행 칩 분모를 처음부터 묶음 장수로(I3 — V3 0/1→3/19 로 뛰었다)
    images.forEach(function (file, idx) { addImageFromFile(file, base || null, idx, batch); });
    if (images.length === 0 && skipped > 0) { toast('이미지 파일만 캔버스에 추가할 수 있습니다.'); }
    return images.length;
  }

  /* ---- 그림 종류 이름표(part) · 자동 배치 — 설계: docs/plans/2026-10-23-drawing-part-label-feedback-spec.md ----
     분류는 part-ai.js(브라우저 안 AI), 배치 계산은 part-layout.js. 사람이 고른 이름표(src:user)는 AI 가 덮지 않는다. */
  var PART_AI_TIMEOUT_MS = 30000;
  var partHatch = {};   // 그림 key → 빗금 세기(주방 짝 규칙용, 저장하지 않음)
  var partTextH = {};   // 그림 key → 치수 글자 높이(원본 픽셀, 0 = 모름) — 자동 배치용, 저장하지 않음
  var partUploadSeq = {};   // 그림 id → [올린 묶음 번호, 고른 파일 순서] — 자동 배치 순서용, 저장하지 않음
  var partBatchNo = 0;
  var partBusy = { done: 0, total: 0, held: 0 };   // 분류 진행(앱바 '그림 종류 알아보는 중 3/8') · held = 미리 센 묶음 장수
  var partModelReady = false, partWarmAsked = false;

  function newPartBatch(n) {
    var s = currentSheet();
    var had = !!(s && (s.objects || []).some(function (o) { return o.type === 'image'; }));
    partBatchNo += 1;
    // late = 30초 안에 이름이 안 와서 이름 없이 넘긴 그림 수, arranged = 자동 배치 직후 그림 자리 지문,
    // waiting = 글자가 작아 배치를 미룬 때의 그림 자리 지문, snap = 이 묶음을 놓기 전 되돌리기 사본(한 번에 지우려고)
    return { no: partBatchNo, left: n, ids: [], hadImages: had, sheetId: s ? s.id : null, late: 0, lateNamed: false,
      arranged: null, waiting: null, snap: null, snapSheet: null };
  }

  /** 같이 올린 여러 장은 되돌리기 한 번에 함께 지운다 — 그 사이 다른 일을 했으면(이력 맨 위가 바뀜) 새로 남긴다.
      맨 위가 그 사본이면 다시 하기 칸은 이미 비어 있다(되돌리기를 하면 그 사본이 맨 위에서 빠진다). */
  function recordBatchUndo(batch) {
    var s = currentSheet();
    if (batch && batch.snap && batch.snapSheet === s.id && undoStack[undoStack.length - 1] === batch.snap) { return; }
    recordUndo();
    if (batch) { batch.snap = undoStack[undoStack.length - 1]; batch.snapSheet = s.id; }
  }

  function finishPartBatch(batch, id) {
    if (!batch) { return; }
    if (!id) { partProgress(-1, 0, true); }   // 못 올린 그림은 진행 칩에 미리 센 장수에서 뺀다(I3)
    if (id) { batch.ids.push(id); }
    batch.left -= 1;
    if (UI === 'v2') {   // V2 는 묶음이 끝나면 칸 배치를 스스로 정한다(v2-shell.js)
      if (batch.left <= 0) { emitCore('batch', { ids: batch.ids.slice(), sheetId: batch.sheetId }); }
      return;
    }
    if (batch.left > 0 || batch.ids.length < 2) { return; }
    var s = currentSheet();
    if (!s || s.id !== batch.sheetId) { return; }
    if (batch.hadImages) { toast('여러 장을 올렸습니다 — 위의 [자동 배치]로 종류에 맞춰 정리할 수 있습니다.'); return; }
    autoArrangeImages(true, batch);
  }

  /** 분류 진행 칩(part-badges.js) — 모델을 내려받는 동안만 '모델 받는 중 0/8'. 이미 이 브라우저에 받아 둔 모델이면
      새로고침 뒤 준비하는 동안에도 '그림 종류 알아보는 중 0/8'(사용성 재평가 QA1·QA3). 없으면 조용히 넘어간다.
      마지막 실화면 확인: 모델이 있는지 답이 오기 전에는 글 없이 장수만(loading: null — V1 첫 올림에서 '알아보는 중 0/2' 가
      0.1초 뒤 '모델 받는 중 0/5' 로 바뀌었다), 같이 올린 묶음은 장수를 처음에 한 번에 센다(hold — V3 20장이 0/1→3/19). */
  var partModelCached = null;   // 모델이 이 브라우저에 있나(null = 아직 모름 → 칩은 장수만)
  var partModelAsked = false;

  /** 모델이 이 브라우저에 있는지 한 번 물어 둔다 — 페이지를 열 때(initPartBadges) 불러 첫 올림 전에 답을 받아 둔다. */
  function partCheckModel() {
    var ai = window.FomsPartAI;
    if (partModelAsked || !ai) { return; }
    partModelAsked = true;
    if (typeof ai.cached !== 'function') { partModelCached = true; return; }   // 물을 수 없으면 예전처럼 '알아보는 중'
    ai.cached().then(function (hit) { partModelCached = !!hit; partProgress(0, 0); }, function () { partModelCached = false; });
  }

  /** addTotal·addDone = 분류를 시작한·끝낸 장수. hold = 같이 올린 묶음 장수를 미리 센다(못 올린 그림은 -1 로 뺀다) —
      미리 센 장수가 남아 있으면 분류 시작은 거기서 꺼내 쓴다(분모가 처음부터 묶음 장수). */
  function partProgress(addTotal, addDone, hold) {
    var ai = window.FomsPartAI, B = window.FomsPartBadges;
    if (hold && (!ai || (addTotal < 0 && partBusy.held <= 0))) { return; }   // 분류를 안 하면 미리 세지도 않는다
    if (addTotal > 0 && !partModelReady && !partWarmAsked && ai && typeof ai.warm === 'function') {
      partWarmAsked = true;   // 모델 준비를 한 번만 지켜본다(실패하면 다음 그림 때 다시)
      ai.warm().then(function () { partModelReady = true; partProgress(0, 0); }, function () { partWarmAsked = false; });
    }
    partCheckModel();
    if (hold) { partBusy.held += addTotal; }
    else if (addTotal > 0 && partBusy.held > 0) { var take = Math.min(addTotal, partBusy.held); partBusy.held -= take; addTotal -= take; }
    partBusy.total += addTotal;
    partBusy.done += addDone;
    if (B && typeof B.progress === 'function') {
      B.progress(partBusy.done, partBusy.total, { loading: !partModelReady && (partModelCached === null ? null : !partModelCached) });
    }
    if (partBusy.done >= partBusy.total) { partBusy.done = 0; partBusy.total = 0; partBusy.held = 0; }
  }

  /** 그림 종류 기억: 사람이 고른 비슷한 그림이 있으면 그 종류를 따른다(판 표시 '.m', 1.5초 안에 답이 없으면 AI 짐작 그대로). */
  function memoryFollow(id, res) {
    var mem = window.FomsPartMemory, o = findObj(id);
    if (!mem || !res || !o) { return res; }
    try {   // 기억이 어떻게 실패해도 AI 짐작으로 이어 간다(분류 · 배치를 막지 않는다)
      return mem.follow(o, res).then(function (v) {
        if (!v) { return res; }
        mem.noteSim(id, v.sim);
        return partWith(res, { label: v.label, head: mem.memHead(res.head) });
      }, function () { return res; });
    } catch (e) { return res; }
  }

  function isMemPart(part) { return !!(window.FomsPartMemory && window.FomsPartMemory.isMem(part)); }

  function memoryLabelsChanged() { if (window.FomsPartMemory) { window.FomsPartMemory.labelsChanged(); } }

  /** 사람이 한 장을 고르면: 이름표를 기억에 보내고, 같은 시트의 닮은 AI 이름표 그림을 같이 바꾼다(되돌리기 한 번에 이것만). */
  function memoryAfterUserLabel(o, label) {
    var mem = window.FomsPartMemory, s0 = currentSheet();
    if (!mem || !s0) { return; }
    memoryLabelsChanged();
    if (label === '미분류') { return; }
    mem.spread(s0, o, label).then(function (hits) {
      var s = currentSheet(), simById = {}, changed = [];
      if (!hits.length || s !== s0) { return; }   // 그 사이 시트를 옮겼으면 건드리지 않는다
      hits.forEach(function (h) {
        var x = findObj(h.id);
        simById[h.id] = h.sim;
        if (x && x.type === 'image' && x.part && x.part.src !== 'user' && x.part.label !== label) { changed.push(x); }
      });
      if (!changed.length) { return; }
      recordUndo();
      changed.forEach(function (x) {
        x.part = sanitizePart(partWith(x.part, { label: label, src: 'ai', head: mem.memHead(x.part.head) }));
        mem.noteSim(x.id, simById[x.id]);
      });
      markDirty();
      refreshPartBadges();
      if (selected) { var so = findObj(selected); if (so && so.type === 'image') { syncImageToolbar(so); } }
      toast('비슷한 그림 ' + changed.length + '장도 같이 바꿨어요 — ' + label + ' · 되돌리기 Ctrl+Z');
      // V2: 칸이 바뀌니 사람이 고른 것처럼 고정을 풀고 다시 배치한다(v2-shell labels 사건)
      emitCore('labels', { ids: changed.map(function (x) { return x.id; }), by: 'user' });
      memoryLabelsChanged();
    });
  }

  function classifyPlacedImage(id, img, batch) {
    var ai = window.FomsPartAI;
    if (!ai) { finishPartBatch(batch, id); return; }
    var settled = false, late = false;
    partProgress(1, 0);
    var timer = setTimeout(function () {
      if (settled) { return; }
      settled = true; late = true;
      if (batch) { batch.late += 1; }
      finishPartBatch(batch, id);   // 30초가 지나면 이름 없이 먼저 놓는다 — 늦게 온 이름은 latePartName 이 받는다
    }, PART_AI_TIMEOUT_MS);
    ai.classify(img).then(function (res) { return memoryFollow(id, res); }).then(function (res) {
      partProgress(0, 1);
      var o = findObj(id);   // 그 사이 지워졌거나 다른 시트로 갔으면 건너뜀
      if (res && o && o.type === 'image' && !(o.part && o.part.src === 'user')) {
        o.part = sanitizePart(partWith(o.part, { label: res.label, src: 'ai', ai: res.ai, conf: res.conf, head: res.head }));
        markDirty();
        applyKitchenPairs(o, img);
        if (window.FomsPartMemory) { window.FomsPartMemory.remember(o, res); }   // 짝 규칙까지 거친 최종 이름표
        if (selected === id) { syncImageToolbar(o); }
        if (late && batch) { batch.lateNamed = true; }
        emitCore('labels', { id: id, by: 'ai', batch: !!batch, fam: res.fam || '', famConf: res.famConf || 0 });   // 칸 짐작은 V2 가 쓴다
      }
      if (!settled) { settled = true; clearTimeout(timer); finishPartBatch(batch, id); }
      else if (late && batch) { latePartName(batch); }
    });
  }

  /** 늦게 온 이름(설계서 §3.2): 이름 없이 놓은 뒤 사람이 그림을 안 건드렸으면 다시 배치, 건드렸으면 알리기만.
      30초 때 글자가 작아 배치를 미뤘으면(waiting) 이름이 다 오는 대로 배치한다(작으면 그때 묻는다). */
  function latePartName(batch) {
    batch.late -= 1;
    if (batch.late > 0) { return; }
    var named = batch.lateNamed, waited = !batch.arranged && !!batch.waiting;
    batch.lateNamed = false;
    var s = currentSheet(), ref = batch.arranged || batch.waiting;
    if ((!named && !waited) || !ref || !s || s.id !== batch.sheetId || !window.FomsPartArrange) { return; }
    if (window.FomsPartArrange.signature(s.objects) === ref) {
      autoArrangeImages(true, batch, batch.arranged ? '종류가 늦게 와서 다시 배치했어요 · 되돌리기 Ctrl+Z' : '');
    } else {
      toast('종류가 늦게 왔어요 — 위의 [자동 배치]로 다시 정리할 수 있어요');
    }
  }

  /** 그림 한 장의 치수 글자 높이(원본 픽셀) — 처음 한 번만 재고 key 로 기억한다. 못 재면 0. */
  function partTextOf(o, img) {
    if (typeof partTextH[o.key] !== 'number' && window.FomsPartTextSize) {
      var node = nodeById[o.id];
      var src = img || (node && node.image ? node.image() : null);
      if (src && (src.naturalWidth || src.width)) { partTextH[o.key] = window.FomsPartTextSize.fromImage(src); }
    }
    return partTextH[o.key] || 0;
  }

  function sheetProductText(s) {
    var p = (s && isFiniteNum(s.product_index)) ? (products[s.product_index] || {}) : {};
    return (p.name || '') + ' ' + ((s && s.name) || '');
  }

  function hatchOf(o, img) {
    if (typeof partHatch[o.key] !== 'number') {
      var node = nodeById[o.id];
      var src = img || (node && node.image ? node.image() : null);
      var h = src ? window.FomsPartPair.hatchFromImage(src) : null;
      if (typeof h === 'number') { partHatch[o.key] = h; }
    }
    return partHatch[o.key];
  }

  /** 주방 시트면 AI 이름표에 짝 규칙을 다시 적용한다(part-pair.js, 설계서 §3.1).
      사람이 고른 이름표는 넣지도 바꾸지도 않는다. 방금 분류한 그림(fresh)은 받은 그림으로 빗금을 센다.
      짝이 깨져 규칙이 붙였던 이름이 되돌아가면 알린다(사용성 평가 보통-2). AI 분류가 끝날 때마다 불리므로
      주방이 아닌 시트도 여기서 이름 딱지를 다시 그린다. */
  function applyKitchenPairs(fresh, img) {
    var pair = window.FomsPartPair, s = currentSheet();
    if (!pair || !s || !pair.isKitchen(sheetProductText(s))) { refreshPartBadges(); return; }
    // 기억을 따른 이름표('.m')는 사람이 고른 근거라 빗금 어림으로 바꾸지 않는다(설계서 2026-10-26-drawing-part-memory-spec §3.4)
    var pool = (s.objects || []).filter(function (o) { return o.type === 'image' && o.part && o.part.src === 'ai' && !isMemPart(o.part); });
    var items = pool.map(function (o) {
      return { id: o.id, ai: o.part.ai, conf: o.part.conf, label: o.part.label, hatch: hatchOf(o, o === fresh ? img : null) };
    });
    var th = partThreshold();
    var next = pair.pairLabels(items, th);
    var note = pair.releaseNote ? pair.releaseNote(items, next, th) : '';
    next.forEach(function (n) {
      var o = findObj(n.id);
      if (o && o.part && o.part.label !== n.label) {
        o.part = sanitizePart(partWith(o.part, { label: n.label, src: 'ai' }));
        markDirty();
        if (selected === o.id) { syncImageToolbar(o); }
      }
    });
    if (note) { toast(note); }
    refreshPartBadges();
  }

  function partThreshold() {
    return (window.FomsPartAI && window.FomsPartAI.threshold) ? window.FomsPartAI.threshold() : 0.5;
  }

  /** 이름 딱지·미분류 칩을 다음 그림 틀에 다시 그린다(part-badges.js) — 그림 이름이 바뀐 뒤마다 부른다. */
  function refreshPartBadges() { if (window.FomsPartBadges) { window.FomsPartBadges.refresh(); } }

  /** 이름표 고치기 — 바꾸는 칸 말고 나머지 기록(AI 짐작 ai·conf·head 등)은 그대로 옮긴다. */
  function partWith(prev, patch) {
    var out = {};
    Object.keys(prev || {}).forEach(function (k) { out[k] = prev[k]; });
    Object.keys(patch).forEach(function (k) { out[k] = patch[k]; });
    return out;
  }

  /* 첫 수정 때 한 번만 '고친 종류는 학습에 쓰인다' 안내(이 브라우저에 기억, 저장 못 하면 이 창에서 한 번). */
  var PART_TIP_KEY = 'foms.drawingWizard.partLearnTip';
  var partTipShown = false;
  function showPartLearnTip() {
    if (partTipShown) { return; }
    partTipShown = true;
    try {
      if (window.localStorage.getItem(PART_TIP_KEY) === '1') { return; }
      window.localStorage.setItem(PART_TIP_KEY, '1');
    } catch (e) { /* 사생활 보호 모드 등 — 이 창에서만 한 번 */ }
    toast('고친 종류는 다음 AI 학습에 쓰여요');
  }

  /** 사람이 종류를 고르거나 고친다 — AI 짐작(ai·conf·head)은 다시 가르칠 때 쓰려고 남긴다. */
  function setPartLabel(id, label) {
    var o = findObj(id);
    if (!canSave || !o || o.type !== 'image' || PART_LABELS.indexOf(label) < 0) { return; }
    if (o.part && o.part.src === 'user' && o.part.label === label) { return; }
    recordUndo();
    o.part = sanitizePart(partWith(o.part, { label: label, src: 'user' }));
    markDirty();
    syncImageToolbar(o);
    refreshPartBadges();
    showPartLearnTip();
    emitCore('labels', { id: id, by: 'user' });
    memoryAfterUserLabel(o, label);
  }

  /** 여러 장을 고른 채 숫자키 — 고른 그림 전부에 같은 종류(되돌리기 한 번). 돌려주는 값 = 고른 그림 수(0 = 그림 없음). */
  function setPartLabelMany(ids, label) {
    var B = window.FomsPartBadges;
    if (!canSave || !B || PART_LABELS.indexOf(label) < 0) { return 0; }
    var plan = B.multiLabelPlan(ids.map(findObj), label);
    if (!plan.count) { return 0; }
    if (plan.change.length) {
      recordUndo();
      plan.change.forEach(function (id) {
        var o = findObj(id);
        o.part = sanitizePart(partWith(o.part, { label: label, src: 'user' }));
      });
      markDirty();
      refreshPartBadges();
      emitCore('labels', { ids: plan.change.slice(), by: 'user' });
      memoryLabelsChanged();
    }
    toast(plan.text + (plan.change.length ? ' (되돌리기 Ctrl+Z)' : ''));
    showPartLearnTip();
    return plan.count;
  }

  /* 숫자키를 글자 치기·전체 선택과 가른다(사용성 재평가 QA3): 시트 이름 칸이 안 열린 채 Ctrl+A 뒤 이름('QA3 실험2 14장')을
     치자 그림 14장이 입체·내부 → 정면·도어 → … 로 잇달아 바뀌고 '사람 확인'(다음 학습 자료)으로 굳었다. */
  var PART_TYPING_MS = 800;
  var partTypedAt = 0;     // 마지막으로 글자(숫자 말고)·띄어쓰기를 친 때 — 그림·화면을 누르면 0
  var partAllSig = '';     // Ctrl+A 로 고른 전체 선택(정렬한 id) — 그림·화면을 누르면 ''
  var partAllWarned = '';

  function partSelectionSig() { return selectedIds.slice().sort().join('|'); }

  /** 글자 치기 기록(문서 전체에서 먼저 듣는다) — 수정자 없는 글자·띄어쓰기·한글 자판 입력. 숫자는 세지 않는다. */
  function notePartTyping(e) {
    if (e.ctrlKey || e.metaKey || e.altKey) { return; }
    var k = e.key || '';
    if ((k.length === 1 && !/^(Digit|Numpad)[0-9]$/.test(e.code || '')) || k === 'Process' || e.keyCode === 229) {
      partTypedAt = Date.now();
    }
  }

  /** Ctrl+A 바로 뒤 — 그 전체 선택 그대로면 숫자키로 한꺼번에 바꾸지 않는다. */
  function markPartSelectAll() { partAllSig = partSelectionSig(); partAllWarned = ''; }

  /** 글자를 치는 중인가 — 0.8초 안에 글자를 쳤고 그 뒤 누른 곳이 없다. 숫자키·Enter(맞음)를 종류로 받지 않는다. */
  function partTyping() { return !!partTypedAt && Date.now() - partTypedAt < PART_TYPING_MS; }

  /** 숫자키를 종류로 받지 않으면 true — 글자를 치는 중(섞인 숫자도 이어 친 글자로 본다)이거나
      Ctrl+A 전체 선택 그대로인 여러 장(바꿀 그림을 직접 고르라고 한 번만 알린다). */
  function partDigitBlocked(e) {
    if (partTyping()) { partTypedAt = Date.now(); return true; }
    if (selectedIds.length < 2 || !partAllSig || partAllSig !== partSelectionSig()) { return false; }
    e.preventDefault();
    if (partAllWarned !== partAllSig) {
      partAllWarned = partAllSig;
      toast('전체 선택(Ctrl+A)으로는 종류를 한꺼번에 바꾸지 않아요 — 바꿀 그림만 골라 주세요 (Shift+클릭·끌어서 고르기)');
    }
    return true;
  }

  /** Enter·[맞음] — AI 짐작이 맞다고 사람이 굳힌다(src:'user', 이름 그대로). 확인한 이름표는 다음 AI 학습 자료가 된다. */
  function confirmPartLabel(id) {
    var o = findObj(id);
    if (!canSave || !o || o.type !== 'image') { return; }
    var p = o.part;
    if (!p || p.label === PART_LABELS[PART_LABELS.length - 1]) { toast('종류를 숫자키 1~9로 골라 주세요'); return; }
    if (p.src === 'user') { toast('이미 확인한 종류예요 — 바꾸려면 숫자키 1~9'); return; }
    recordUndo();
    o.part = sanitizePart(partWith(p, { src: 'user' }));
    markDirty();
    syncImageToolbar(o);
    refreshPartBadges();
    toast('확인했어요 — 다음 학습에 씁니다');
  }

  function partTableTop(s) {
    var top = s && s.form && s.form.layout && s.form.layout.top;
    return (typeof top === 'number' && isFinite(top)) ? top : LAYOUT_DEFAULT.top;
  }

  /* 그림 놓는 칸(설계서 §3.2) — 시트 테두리(wizard.css .dws-outer-border: 40~1440, 굵기 3)의 안쪽 8px,
     위 테두리 아래 8px(11-03 체크리스트 머리칸을 지웠다 — headBottom 40), 아래 표 윗선(form.layout.top) 위 12px.
     쪽번호 칸(.dws-pagebox: 1374,40 66×49)과 켜진 발주 리스트 칸(.dws-orderbox: 1074,40 366×190)은 장애물로 피한다. */
  var PART_FRAME = { x0: 43, x1: 1437, headBottom: 40, pageBox: { x: 1374, y: 40, w: 66, h: 49 }, orderBox: { x: 1074, y: 40, w: 366, h: 190 } };
  var PART_BORDER = { x0: 40, y0: 40, x1: 1440, y1: 1000 };   // .dws-outer-border 바깥선 — 그대로 둔 그림이 밖에 있는지 본다

  function partObjRect(o) {
    var n = nodeById[o.id];
    if (!n) { return null; }
    var r = n.getClientRect();
    return { x: r.x, y: r.y, w: r.width, h: r.height };
  }

  /** 그림 놓는 칸 — 지금 시트와 나누기로 만들 새 시트(같은 머리칸·아래 표) 공용. */
  function partArea(s) {
    var head = els.form ? els.form.querySelector('.dws-header') : null;
    var headBottom = (head && head.offsetHeight) ? head.offsetTop + head.offsetHeight : PART_FRAME.headBottom;
    return { x0: PART_FRAME.x0 + 8, y0: headBottom + 8, x1: PART_FRAME.x1 - 8, y1: partTableTop(s) - 12 };
  }

  /** 그림이 피할 양식 칸 — 쪽번호 칸, 시트 s 의 발주 리스트가 켜져 있으면 그 칸도. */
  function partFormBoxes(s) {
    var on = !!(s && s.form && s.form.order_list_on === '1');
    return on ? [PART_FRAME.pageBox, PART_FRAME.orderBox] : [PART_FRAME.pageBox];
  }

  function partPad(r) { return { x: r.x - 8, y: r.y - 8, w: r.w + 16, h: r.h + 16 }; }

  /** 그림 한 장 → 자동 배치 입력(order = FomsPartArrange.order 결과). */
  function partItem(o, order) {
    return { id: o.id, nw: o.natural_w || o.w, nh: o.natural_h || o.h, order: order[o.id], tx: partTextOf(o),
      label: (o.part && o.part.label) || PART_LABELS[PART_LABELS.length - 1] };
  }

  /** 자동 배치 입력 — 놓을 그림(잠기지 않고 돌리지 않은 그림)·놓는 칸·장애물(글자·도형·잠긴 그림·쪽번호 칸)·자재표 자리.
      skipped = 잠그거나 돌려서 그대로 둔 그림 수, outside = 그중 테두리 밖에 있는 그림 id(배치 뒤 골라 보여 준다). */
  function partArrangePlan(s) {
    var A = window.FomsPartArrange, B = PART_BORDER, area = partArea(s), imgs = [], boms = [], skipped = 0, outside = [];
    var obstacles = partFormBoxes(s).map(partPad);
    (s.objects || []).forEach(function (o) {
      if (o.type === 'image' && !o.locked && !normalizeRotation(o.rotation)) { imgs.push(o); return; }
      var r = partObjRect(o);
      if (o.type === 'image') { skipped += 1; }
      if (!r) { return; }
      if (o.type === 'image' && (r.x < B.x0 || r.y < B.y0 || r.x + r.w > B.x1 || r.y + r.h > B.y1)) { outside.push(o.id); }
      obstacles.push(partPad(r));
      if (o.type === 'text' && A.isBomText(o.text)) { boms.push({ x: r.x, y: r.y, w: r.w, h: r.h, line: sizeOrDefault(o.size) * 1.25 }); }
    });
    var order = A.order(imgs, partUploadSeq);
    return { items: imgs.map(function (o) { return partItem(o, order); }), area: area, obstacles: obstacles,
      reserve: A.bomZone(boms, area), skipped: skipped, outside: outside };
  }

  /** 새 시트(자리표만 있는 빈 시트) 칸 — 나누기 계획용. 자리표는 seedPresetObjects 자리·두 줄 높이로 어림한다. */
  function partFreshPlan(s) {
    var A = window.FomsPartArrange, area = partArea(s), seeds = A.seedRects(seedPresetObjects(), loadPreferredTextSize());
    return { area: area, obstacles: partFormBoxes(s).map(partPad).concat(seeds.map(partPad)), reserve: A.bomZone(seeds, area) };
  }

  /** V2 % 기준(v1Baseline)의 빈 시트 — 11-03 전 V1 양식(체크리스트 머리 아래 · 자리표 y=120 오른쪽 끝 · 쪽번호 칸만)으로 잰다.
      체크리스트를 지우고 발주 리스트 칸을 넣어도 V2 의 % · 틀 고르기 · 나누기 권함이 흔들리지 않게. */
  function partBasePlan(s) {
    var A = window.FomsPartArrange, kinds = Object.keys(PRESETS);
    var area = { x0: PART_FRAME.x0 + 8, y0: 95 + 8, x1: PART_FRAME.x1 - 8, y1: partTableTop(s) - 12 };
    var seeds = A.seedRects(seedPresetObjects().map(function (o, i) {
      o.x = PRESET_RIGHT_EDGE - PRESET_SEED_LAST_W - (kinds.length - 1 - i) * PRESET_SEED_GAP;
      o.y = PRESET_SEED_Y;
      return o;
    }), loadPreferredTextSize());
    return { area: area, obstacles: [partPad(PART_FRAME.pageBox)].concat(seeds.map(partPad)), reserve: A.bomZone(seeds, area) };
  }

  /** 배치 알림 — 30초가 지나 이름 없이 놓은 그림이 있으면 '크기대로 놓았다'고 따로 알린다(종류가 오면 다시 놓는다). */
  function partArrangedText(batch) {
    var late = batch ? batch.late : 0;
    if (!(late > 0)) { return '종류에 맞춰 배치했습니다 (되돌리기 Ctrl+Z)'; }
    return (late >= batch.ids.length ? '' : '그림 ' + late + '장은 ') + '종류를 아직 몰라 크기대로 놓았어요 — 종류가 오면 다시 놓을게요';
  }

  /** 잠기지 않은 그림을 종류에 맞춰 놓는다(part-layout.js). 글자·도형·잠긴 그림은 비켜 가고 자재표 자리는 비워 둔다.
      치수 글자가 8px 밑으로 작아지면 그대로 넣지 않고 묻는다. 실행 취소 한 번이면 배치 전으로. */
  function autoArrangeImages(fromUpload, batch, lateMsg) {
    if (UI === 'v2') { emitCore('arrange', { fromUpload: !!fromUpload }); return; }   // V2 는 칸 배치(v2-shell.js)
    var s = currentSheet();
    if (!canSave || !s || !window.FomsPartLayout || !window.FomsPartArrange) { return; }
    var plan = partArrangePlan(s);
    if (!plan.items.length) { if (!fromUpload) { toast('배치할 그림이 없습니다.'); } return; }
    var res = window.FomsPartLayout.arrange(plan.items, plan.area, plan.obstacles, { reserve: plan.reserve });
    if (!res.placed.length) { toast('그림을 놓을 빈자리가 없습니다 — 글자나 도형을 옮겨 자리를 만들어 주세요.'); return; }
    if (!res.crowded) { applyPartArrangement(s, res, batch, lateMsg || partArrangedText(batch), plan); return; }
    if (batch && batch.late > 0) {   // 30초가 지나 이름 없이 놓으려는데 글자가 작다 — 아직 묻지 않고 늦은 이름을 기다린다
      batch.waiting = window.FomsPartArrange.signature(s.objects);
      toast('그림 종류를 아직 알아보는 중이에요 — 다 알아보면 배치할게요');
      return;
    }
    askCrowdedArrange(s, res, batch, plan);
  }

  /** 글자(또는 현장 사진 높이)를 지킬 수 없을 때 — '나중에(겹친 채 두기)' / '그래도 이 시트에' / '시트 N장으로 나누기'(part-split.js).
      나누기는 마법사가 새 시트를 만들어 그림을 옮기고 시트마다 다시 배치한다 — 되돌리기는 이 시트에서 한 번(partSplitUndone).
      창 글에는 돌리거나 잠가 그대로 둘 그림 수도 적는다(실화면 V3). */
  function askCrowdedArrange(s, res, batch, plan) {
    var A = window.FomsPartArrange, room = 10 - state.sheets.length, split = partSplitPlan(s, plan, room);
    var n = split ? split.sheets.length : 0, photo = res.why === 'photo';   // 글자는 되고 현장 사진만 작아질 때(part-layout.js)
    var buttons = [{ id: null, label: '나중에 (겹친 채 두기)' }, { id: 'keep', label: '그래도 이 시트에', primary: n < 2 }];
    if (n >= 2) { buttons.push({ id: 'split', label: '시트 ' + n + '장으로 나누기', primary: true }); }
    var lines = A.crowdedLines(res.minText, split, { room: room, skipped: plan.skipped, photo: photo ? res.photo : null,
      photoMin: window.FomsPartLayout.PHOTO_MIN });
    deselect();
    A.ask({ title: photo ? '그림이 많아 사진이 작아져요' : '그림이 많아 글자가 작아져요', lines: lines, buttons: buttons }).then(function (choice) {
      if (currentSheet() !== s) { return; }
      if (choice === 'split') { splitPartSheets(s, batch); return; }
      if (choice !== 'keep') { toast('겹친 채 두었어요 — 위의 [자동 배치]로 언제든 다시 정리할 수 있어요'); return; }
      var again = partArrangePlan(s);   // 묻는 사이 늦게 온 이름까지 넣어 다시 계산한다
      var r2 = window.FomsPartLayout.arrange(again.items, again.area, again.obstacles, { reserve: again.reserve });
      if (r2.placed.length) { applyPartArrangement(s, r2, batch, A.keptText(r2), again); }
    });
  }

  /** 시트 나누기 계획 — 첫 시트는 지금 시트 칸, 다음 시트부터는 새 시트 칸(최대 room 장 더). */
  function partSplitPlan(s, plan, room) {
    if (!window.FomsPartSplit || !(room > 0)) { return null; }
    return window.FomsPartSplit.plan(plan.items, { area: plan.area, obstacles: plan.obstacles, reserve: plan.reserve },
      partFreshPlan(s), { maxSheets: room + 1 });
  }

  var partSplitLinks = [];   // 시트 나누기 되돌리기 묶음 — [{ snap: 원래 시트 되돌리기 사본, ids: 옮긴 그림, made: [{ id, sig }] }]
  var partSplitGone = null;  // 나누기를 막 되돌린 시트 { id, top: 그때 이력 맨 위 } — 그대로 Ctrl+Y 를 누르면 다시 나누는 길을 알린다

  /** 시트 나누기 — 계획대로 새 시트를 지금 시트 바로 뒤에 만들어 그림을 옮기고 시트마다 다시 배치한다.
      새 시트는 머리칸 글(손님·제품 등)을 이어받고 확인 표시·쪽번호는 새로 시작한다. 되돌리기는 지금 시트 이력에 한 번만
      남기고 새 시트와 묶어 둔다 — 그 사본으로 돌아가면(partSplitUndone) 새 시트의 그림도 거둬 두 시트에 겹치지 않는다.
      알림은 어느 시트에서 되돌리는지(시트 이름)와 그대로 둔 그림·짝 자리 짐작까지 applyPartArrangement 처럼 알린다. */
  function splitPartSheets(s, batch) {
    var A = window.FomsPartArrange, L = window.FomsPartLayout, plan = partArrangePlan(s);
    var split = partSplitPlan(s, plan, 10 - state.sheets.length);
    if (!split || split.sheets.length < 2) { toast('지금은 나눌 수 없어요 — [자동 배치]로 다시 해 보세요'); return; }
    var fresh = partFreshPlan(s), byId = {}, order = {}, moved = [], made = [], guess = {};
    var form = cloneForm(s.form), base = cloneForm(defaults);
    form.checks = base.checks;
    form.page_no = base.page_no;
    form.order_list_on = '';   // 발주 리스트는 나눈 새 시트로 옮기지 않는다(같은 발주를 두 번 적지 않게)
    form.order_list = '';
    plan.items.forEach(function (it) { order[it.id] = it.order; });
    (s.objects || []).forEach(function (o) { byId[o.id] = o; });
    function place(sh, res) { partPlace(sh, res); Object.keys(res.guess || {}).forEach(function (id) { guess[id] = res.guess[id]; }); }
    recordUndo();
    var snap = undoStack[undoStack.length - 1];
    split.sheets.slice(1).forEach(function (ids, k) {
      var sheet = newSheet(uniqueSheetName(s.name), form), objs = ids.map(function (id) { return byId[id]; });
      sheet.objects = sheet.objects.concat(objs);
      place(sheet, L.arrange(objs.map(function (o) { return partItem(o, order); }), fresh.area, fresh.obstacles, { reserve: fresh.reserve }));
      state.sheets.splice(current + 1 + k, 0, sheet);
      made.push(sheet);
      moved = moved.concat(ids);
    });
    s.objects = s.objects.filter(function (o) { return moved.indexOf(o.id) < 0; });
    var keep = partArrangePlan(s);
    place(s, L.arrange(keep.items, keep.area, keep.obstacles, { reserve: keep.reserve }));
    if (batch) { batch.arranged = A.signature(s.objects); }
    partSplitLinks.push({ snap: snap, ids: moved, made: made.map(function (sh) { return { id: sh.id, sig: partSheetSig(sh) }; }) });
    markDirty();
    deselect();
    renderTabs();
    rebuildAnno();
    refreshPartBadges();
    var out = plan.outside.filter(function (id) { return !!nodeById[id]; });   // 그대로 둔 그림이 테두리 밖이면 골라 보여 준다
    if (out.length) { selectedIds = out; applySelection(); }
    var guessed = Object.keys(guess).filter(function (id) { var o = byId[id]; return !!(o && o.part && o.part.src !== 'user'); });
    toast('그림 ' + moved.length + '장을 새 시트 ' + made.length + '장(' + made.map(function (sh) { return sh.name; }).join(' · ') +
      ')으로 옮겨 배치했어요 · 되돌리기: "' + s.name + '" 시트에서 Ctrl+Z' + A.skippedNote(plan.skipped, out.length) +
      A.guessNote(guessed.map(function (id) { return guess[id]; })));
  }

  /** 나누기로 생긴 시트 id → 나누기를 되돌릴 원래 시트(그 시트 이력에 나누기 전 사본이 아직 있을 때만, 없으면 null). */
  function partSplitSource(id) {
    for (var i = partSplitLinks.length - 1; i >= 0; i--) {
      var l = partSplitLinks[i];
      if (!l.made.some(function (m) { return m.id === id; })) { continue; }
      var src = state.sheets.filter(function (sh) { return sh.id === l.snap.id; })[0], h = src && sheetHistories[src.id];
      return h && h.undo.indexOf(l.snap) >= 0 ? src : null;
    }
    return null;
  }

  /** 이력이 빈 채 Ctrl+Z(redo=false)·Ctrl+Y(redo=true)를 눌렀을 때 — 나누기와 얽힌 시트면 까닭을 알린다(실화면 V3: 새 시트의
      Ctrl+Z, 나누기를 되돌린 뒤의 Ctrl+Y·재실행 단추가 알림 없이 아무 일도 안 했다). 다른 때는 예전처럼 조용히 넘어간다. */
  function partSplitHint(redo) {
    var cs = currentSheet(), src = cs && !redo ? partSplitSource(cs.id) : null;
    if (src) { toast('나누기로 생긴 시트예요 — 나누기를 되돌리려면 "' + src.name + '" 시트에서 Ctrl+Z'); return; }
    var g = partSplitGone;
    if (redo && cs && g && g.id === cs.id && g.top === undoStack[undoStack.length - 1]) {
      toast('나누기는 다시 하기(Ctrl+Y)로 되살리지 않아요 — 다시 나누려면 위의 [자동 배치]를 눌러 주세요');
    }
  }

  /** 새 시트를 손댔는지 가리는 지문 — 그림 자리·글자(내용·자리)·머리칸 글·전달 대기함 첨부. */
  function partSheetSig(sh) {
    var marks = (sh.objects || []).filter(function (o) { return o.type !== 'image'; })
      .map(function (o) { return [o.id, o.type, o.x, o.y, o.text || ''].join(','); }).join(';');
    return window.FomsPartArrange.signature(sh.objects) + '|' + marks + '|' + JSON.stringify(sh.form || {}) + '|' + (sh.attachment_id || '');
  }

  /** 지금 시트가 나누기 전 되돌리기 사본으로 돌아왔으면(undo 가 부른다) 새 시트로 옮긴 그림을 거둔다 —
      손대지 않은 새 시트는 지우고, 손댄 시트는 옮긴 그림만 빼고 그 시트 이력을 비운다(그 시트 되돌리기로 그림이 다시 생기지 않게).
      다시 하기(Ctrl+Y)는 비운다 — 이 시트만 다시 나눈 상태로 돌아가면 옮긴 그림이 어디에도 없게 된다. */
  function partSplitUndone() {
    var s = currentSheet(), hit = null, kept = [];
    partSplitLinks = partSplitLinks.filter(function (l) { if (l.snap === s) { hit = l; } return l.snap !== s; });
    if (!hit) { return; }
    redoStack.length = 0;
    hit.made.forEach(function (m) {
      for (var i = state.sheets.length - 1; i >= 0; i--) {
        var sh = state.sheets[i];
        if (sh.id !== m.id) { continue; }
        if (partSheetSig(sh) === m.sig) {
          state.sheets.splice(i, 1);
          delete sheetHistories[sh.id];
          if (i < current) { current -= 1; }
        } else {
          sh.objects = (sh.objects || []).filter(function (o) { return hit.ids.indexOf(o.id) < 0; });
          sheetHistories[sh.id] = { undo: [], redo: [] };
          kept.push(sh.name);
        }
      }
    });
    renderTabs();
    partSplitGone = { id: s.id, top: undoStack[undoStack.length - 1] };   // 이대로 Ctrl+Y 를 누르면 partSplitHint 가 알린다
    toast('나누기를 되돌렸어요 — 옮긴 그림 ' + hit.ids.length + '장이 이 시트로 돌아왔어요' +
      (kept.length ? ' · 손댄 새 시트(' + kept.join(' · ') + ')는 남기고 옮긴 그림만 뺐어요' : '') + ' · 다시 나누려면 위의 [자동 배치]');
  }

  /** 계산한 자리를 시트에 넣는다(되돌리기 한 번). 돌리거나 잠가서 그대로 둔 그림은 알리고, 테두리 밖에 있으면 골라 보여 준다.
      부품·서랍으로 짐작했지만 크기가 같아 짝 자리에 놓은 AI 이름표 그림(res.guess)은 숫자키로 굳히라고 알린다. */
  function applyPartArrangement(s, res, batch, msg, plan) {
    var A = window.FomsPartArrange, guess = res.guess || {};
    recordUndo();
    partPlace(s, res);
    if (batch) { batch.arranged = A.signature(s.objects); }
    markDirty();
    deselect();   // 마지막 그림이 선택된 채 남아 도구 막대가 자리표를 가리지 않게
    rebuildAnno();
    if (window.FomsPartBadges) { window.FomsPartBadges.refresh(); }
    var out = plan ? plan.outside.filter(function (id) { return !!nodeById[id]; }) : [];
    if (out.length) { selectedIds = out; applySelection(); }
    var guessed = Object.keys(guess).filter(function (id) { var o = findObj(id); return !!(o && o.part && o.part.src !== 'user'); });
    toast(msg + (plan ? A.skippedNote(plan.skipped, out.length) : '') + A.guessNote(guessed.map(function (id) { return guess[id]; })));
  }

  /** 계산한 자리를 시트 객체에 넣는다(지금 시트·새 시트 공용). 놓은 자리는 part.arr 로 남겨 사람이 옮긴 거리를 나중에 잰다(§3.2).
      그림은 놓은 순서로(다시 [자동 배치] 해도 같은 순서), 그림 아래 깔린 글자(자재표)는 그림 위로 — 저장 순서도 같다. */
  function partPlace(s, res) {
    var byId = {};
    if (s.form && s.form.v2_layout) { delete s.form.v2_layout; }   // V1 배치가 그림을 다시 놓았다 — V2 칸 머리는 '정리하기' 전까지 숨는다
    (s.objects || []).forEach(function (o) { byId[o.id] = o; });
    res.placed.forEach(function (p) {
      var o = byId[p.id];
      if (!o) { return; }
      o.x = p.x; o.y = p.y; o.w = p.w; o.h = p.h;
      if (o.part) { o.part = sanitizePart(partWith(o.part, { arr: [p.x, p.y, p.w, p.h] })) || o.part; }
    });
    s.objects = window.FomsPartArrange.reorder(s.objects, res.placed.map(function (p) { return p.id; }));
  }

  /* 자동 배치 자리(part.arr)에 그대로 있던 그림은 잘라도 '손으로 옮긴 고정'이 되지 않게 새 크기를 자리로 남긴다(V2 v2-slots moved 와 같은 허용 폭) */
  function laidAtSlot(o) {
    var arr = o.part && o.part.arr, tol = window.FomsV2Slots ? window.FomsV2Slots.MOVE_TOL : 1;
    return !!(arr && arr.length === 4) && [o.x, o.y, o.w, o.h].every(function (v, i) { return Math.abs(arr[i] - v) <= tol; });
  }

  /** 자르기(image-crop.js) 적용 — 잘라 올린 새 에셋(data: key·width·height)으로 바꾸고, 남긴 부분이 화면에서 제자리에 있게 놓는다.
      box = 그림 안쪽 좌표 {x, y, w, h}(돌리기 전 틀 기준). 뒤집기는 잘라 낸 그림에 이미 들어 있어 지운다. 되돌리기 한 번. */
  function applyImageCrop(id, data, box) {
    var cur = findObj(id);
    if (!canSave || !cur || cur.type !== 'image' || cur.locked || !data || !data.key || !box) { return false; }
    recordUndo();
    var laid = laidAtSlot(cur);
    var rad = num(cur.rotation) * Math.PI / 180, c = Math.cos(rad), sn = Math.sin(rad);
    cur.x = Math.round(num(cur.x) + box.x * c - box.y * sn);
    cur.y = Math.round(num(cur.y) + box.x * sn + box.y * c);
    cur.w = clampDim(box.w);
    cur.h = clampDim(box.h);
    cur.key = data.key;
    cur.natural_w = data.width || cur.natural_w;
    cur.natural_h = data.height || cur.natural_h;
    delete cur.flipX; delete cur.flipY;
    if (laid) { cur.part.arr = [cur.x, cur.y, cur.w, cur.h]; }
    markDirty();
    rebuildAnno();
    selectById(cur.id);
    emitCore('trimmed', { id: cur.id });   // V2 자동 배치 모드면 새 비율로 다시 놓는다(v2-shell.js)
    return true;
  }

  /** 선택한 이미지의 여백을 잘라 새 에셋으로 교체한다.

      서버는 업로드 시점에 여백을 잘라 저장하므로, 기존에 올려둔(여백 포함) 에셋도
      원본 바이트를 그대로 다시 올리면 같은 트림을 거친다 — 신규 라우트 없이 업로드
      파이프라인 하나만 쓴다. 놓인 자리(x,y)와 가로 폭은 유지하고 세로만 새 비율로 맞춘다. */
  function trimSelectedImage() {
    var o = findObj(selected);
    if (!canSave || !o || o.type !== 'image' || !o.key) { return; }
    if (els.mtTrim) { els.mtTrim.disabled = true; }
    function done() { if (els.mtTrim) { els.mtTrim.disabled = false; } }
    fetch(viewUrl(o.key), { credentials: 'same-origin' }).then(function (resp) {
      if (!resp.ok) { throw new Error('asset fetch ' + resp.status); }
      return resp.blob();
    }).then(function (blob) {
      var name = String(o.key).split('/').pop() || ('trim-' + Date.now() + '.png');
      return uploadAsset(new File([blob], name, { type: blob.type || 'image/png' }));
    }).then(function (r) {
      done();
      var data = (r && r.data && r.data.data) || null;
      if (r.status !== 200 || !r.data || !r.data.success || !data) {
        toast((r.data && r.data.message) || '여백 자르기에 실패했습니다.');
        return;
      }
      if (!data.trimmed) { toast('잘라낼 여백이 없습니다.'); return; }
      var cur = findObj(o.id);
      if (!cur || cur.type !== 'image') { return; }
      recordUndo();
      var laid = laidAtSlot(cur);
      cur.key = data.key;
      cur.natural_w = data.width || cur.natural_w;
      cur.natural_h = data.height || cur.natural_h;
      if (cur.natural_w > 0 && cur.natural_h > 0) {
        cur.h = clampDim(Math.round(cur.w * cur.natural_h / cur.natural_w));
      }
      if (laid) { cur.part.arr = [cur.x, cur.y, cur.w, cur.h]; }
      markDirty();
      rebuildAnno();
      selectById(cur.id);
      toast('여백을 잘랐습니다.');
      emitCore('trimmed', { id: cur.id });   // V2 자동 배치 모드면 새 비율로 다시 놓는다(v2-shell.js)
    }).catch(function (err) {
      done();
      console.warn('[dws] trim image', err);
      toast('여백 자르기 오류');
    });
  }

  /** 드롭 화면좌표(clientX/Y)를 스테이지 논리좌표로 역산한다.
      anno 컨테이너 rect + `zoom` 스케일 기준(positionMiniToolbar 의 정매핑
      screen = annoRect + logical*zoom 의 역). 매핑 불가(사이즈 0 등) 시 null → 중앙 폴백. */
  function dropLogicalPos(e) {
    if (!els.anno) { return null; }
    var r = els.anno.getBoundingClientRect();
    if (!r.width || !r.height || !zoom) { return null; }
    var x = (e.clientX - r.left) / zoom;
    var y = (e.clientY - r.top) / zoom;
    if (!isFinite(x) || !isFinite(y)) { return null; }
    return { x: clamp(x, 0, STAGE_W), y: clamp(y, 0, STAGE_H) };
  }

  /** 캔버스 뷰포트에 이미지 파일 드래그앤드롭 배선(HTML5 DnD, 툴바 [이미지]·Ctrl+V 와 동일 파이프라인).
      드롭 지점 논리좌표로 배치하며, 여러 파일은 소폭 cascade 로 겹침을 피한다.
      dragover 는 반드시 preventDefault 해야 drop 이 발화한다. */
  function bindCanvasDnd() {
    var zone = els.canvas;
    if (!zone) { return; }
    var depth = 0;   // dragenter/leave 균형 카운터(자식 경계 진입에도 하이라이트 유지)
    function isPhotoDrag(e) {
      var t = e.dataTransfer && e.dataTransfer.types;
      if (!t) { return false; }
      for (var i = 0; i < t.length; i++) { if (t[i] === PHOTO_DRAG_TYPE) { return true; } }
      return false;
    }
    function isFileDrag(e) {
      var t = e.dataTransfer && e.dataTransfer.types;
      if (!t) { return false; }
      for (var i = 0; i < t.length; i++) { if (t[i] === 'Files') { return true; } }
      return false;
    }
    // 실측 사진 썸네일 끌어놓기(내부 드래그) — 파일 드롭 경로와 구분해 따로 받는다.
    function isAcceptDrag(e) { return isFileDrag(e) || isPhotoDrag(e); }
    function show(on) { zone.classList.toggle('dws-dropzone-active', !!on); }
    zone.addEventListener('dragenter', function (e) {
      if (!isAcceptDrag(e)) { return; }
      e.preventDefault();
      depth++;
      show(true);
    });
    zone.addEventListener('dragover', function (e) {
      if (!isAcceptDrag(e)) { return; }
      e.preventDefault();   // 없으면 drop 이 발화하지 않음
      if (e.dataTransfer) { e.dataTransfer.dropEffect = 'copy'; }
      show(true);
    });
    zone.addEventListener('dragleave', function () {
      if (depth === 0) { return; }   // depth>0 = 파일 드래그 진행 중(dragenter 에서만 증가)
      depth--;
      if (depth === 0) { show(false); }
    });
    zone.addEventListener('drop', function (e) {
      if (isPhotoDrag(e)) {
        e.preventDefault();
        depth = 0;
        show(false);
        var pkey = '';
        try { pkey = e.dataTransfer.getData(PHOTO_DRAG_TYPE) || ''; } catch (_) { pkey = ''; }
        var entry = photoDragMap[pkey];
        if (entry) { onPhotoClick(entry.photo, entry.cell, dropLogicalPos(e)); }
        return;
      }
      if (!isFileDrag(e)) { return; }
      e.preventDefault();   // 브라우저의 파일 네비게이션 차단
      depth = 0;
      show(false);
      var files = (e.dataTransfer && e.dataTransfer.files) ? e.dataTransfer.files : [];
      addImagesFromFiles(files, dropLogicalPos(e));   // base null 이면 중앙 폴백
    });
  }

  /* ========================================================================
   * [5] toolbar (제품 리스트 · 앱바 · 미니툴바 · 탭 · 줌 · 로고팝업 · 메뉴)
   * ====================================================================== */

  /** 주문 제품 리스트를 좌측 패널에 렌더한다(번호·이름·규격·금액). textContent 만(XSS 안전). */
  function renderProducts() {
    if (!els.productList) { return; }
    els.productList.textContent = '';
    if (!products.length) {
      var empty = document.createElement('div');
      empty.className = 'dws-product-empty';
      empty.textContent = '제품 없음';
      els.productList.appendChild(empty);
      return;
    }
    products.forEach(function (p) {
      var row = document.createElement('button');
      row.type = 'button';
      row.className = 'dws-product';
      row.setAttribute('data-product-index', String(p.index));
      if (p.no_drawing) { row.classList.add('dws-product-nodraw'); }   // "도면 없음" 품목 — 흐리게(시트는 일부러 만들지 않는다)
      var num = document.createElement('span');
      num.className = 'dws-product-num';
      num.textContent = String(p.index + 1);
      row.appendChild(num);
      var body = document.createElement('span');
      body.className = 'dws-product-body';
      var name = document.createElement('span');
      name.className = 'dws-product-name';
      name.textContent = p.name || ('제품 ' + (p.index + 1));
      body.appendChild(name);
      if (p.no_drawing) {
        var tag = document.createElement('span');
        tag.className = 'dws-product-nodraw-tag';
        tag.textContent = '도면 없음';
        body.appendChild(tag);
      }
      if (p.spec) {
        var spec = document.createElement('span');
        spec.className = 'dws-product-spec';
        spec.textContent = p.spec;
        body.appendChild(spec);
      }
      if (isFiniteNum(p.price)) {
        var price = document.createElement('span');
        price.className = 'dws-product-price';
        price.textContent = p.price.toLocaleString('ko-KR') + '원';
        body.appendChild(price);
      }
      row.appendChild(body);
      row.addEventListener('click', function () { onProductClick(p.index); });
      els.productList.appendChild(row);
    });
    syncProductActive();
  }

  /** 현재 시트의 product_index 에 해당하는 제품 행만 활성 하이라이트한다.
      활성 제품이 바뀌면 실측 사진 정렬(현재 제품 우선)도 함께 갱신한다. */
  function syncProductActive() {
    if (els.productList) {
      var cs = currentSheet();
      var activeIdx = (cs && isFiniteNum(cs.product_index)) ? cs.product_index : -1;
      Array.prototype.forEach.call(els.productList.querySelectorAll('.dws-product'), function (el) {
        var i = parseInt(el.getAttribute('data-product-index'), 10);
        el.classList.toggle('dws-product-active', i === activeIdx);
      });
    }
    renderPhotos();
  }

  /** 제품 클릭 → 그 제품 전용 도면 시트로 전환(없으면 defaults 로드 후 생성). */
  function onProductClick(idx) {
    closeDrawer();                              // 좁은 화면: 제품 선택 시 드로어 닫힘(데스크톱 무영향)
    if (!canSave) { toast('열람 전용 — 도면 담당자·도면팀 또는 관리자만 편집할 수 있습니다.'); return; }
    var cs = currentSheet();
    if (cs && cs.product_index === idx) { return; }   // 이미 그 제품 시트면 no-op
    for (var i = 0; i < state.sheets.length; i++) {
      if (state.sheets[i].product_index === idx) { switchSheet(i); return; }
    }
    if (state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.'); return; }
    var prod = products[idx] || {};
    var name = String(prod.name || ('제품 ' + (idx + 1))).slice(0, 50);
    jsonFetch(API_BASE + '/drawing-wizard?item=' + idx, { headers: { 'Accept': 'application/json' } }).then(function (r) {
      var d = (r.status === 200 && r.data && r.data.success && r.data.data && r.data.data.defaults)
        ? r.data.data.defaults : defaults;
      var sheet = newSheet(uniqueSheetName(name), d);   // 이름이 같은 제품·시트가 이미 있으면 '… 2'(받는 동안 생긴 시트도 본다)
      sheet.product_index = idx;
      state.sheets.push(sheet);
      current = state.sheets.length - 1;
      bindSheetHistory();
      deselect();
      setAnnoMode('select');
      markDirty();
      renderTabs();
      renderForm();
      rebuildAnno();
      syncProductActive();
    }, function (err) { console.warn('[dws] product defaults', err); toast('제품 기본값을 불러오지 못했습니다.'); });
  }

  /** 좌측 제품 패널 접기/펼치기 토글. */
  function toggleProducts() {
    if (!els.products) { return; }
    var collapsed = els.products.classList.toggle('dws-products-collapsed');
    if (els.productToggle) {
      els.productToggle.textContent = collapsed ? '▸' : '◂';
      els.productToggle.title = collapsed ? '제품 목록 펼치기' : '제품 목록 접기';
      els.productToggle.setAttribute('aria-label', els.productToggle.title);
    }
  }

  /* 좁은 화면(≤900px) 오프캔버스 드로어. 데스크톱은 관련 CSS 가 미디어쿼리 내부에만
     있어 dws-drawer-open 클래스가 inert(레이아웃 무영향)하다. 상태는 #dws-root 클래스로 단일화. */
  function openDrawer() {
    if (!root) { return; }
    // 드로어로 열 땐 데스크톱 접힘 상태를 해제(폭은 CSS 로 강제되지만 내부 목록 표시 보장).
    if (els.products) { els.products.classList.remove('dws-products-collapsed'); }
    root.classList.add('dws-drawer-open');
    if (els.panelBtn) { els.panelBtn.setAttribute('aria-expanded', 'true'); }
  }
  function closeDrawer() {
    if (!root) { return; }
    root.classList.remove('dws-drawer-open');
    if (els.panelBtn) { els.panelBtn.setAttribute('aria-expanded', 'false'); }
  }
  function toggleDrawer() {
    if (root.classList.contains('dws-drawer-open')) { closeDrawer(); } else { openDrawer(); }
  }

  /** 실측 사진이 현재 제품 시트(activeIdx)에 표시 대상인지 판정.
      제품 시트면 그 제품(item_index===activeIdx) + 공통(null/음수)만 true. */
  function photoVisibleFor(photo, activeIdx) {
    if (activeIdx < 0) { return true; }   // 제품 시트 아님 → 전체 표시
    var ii = photo.item_index;
    return ii === activeIdx || ii == null || (isFiniteNum(ii) && ii < 0);
  }

  /** 실측 사진 썸네일 그리드를 렌더한다. 현재 시트가 제품 시트면 그 제품에 연결된 사진 +
      공통 사진만 표시하고(다른 제품 사진 숨김), 매칭 사진을 상단 우선 정렬한다. 제품 시트가
      아니면 전체 표시. 제목 카운트는 필터 후 개수. 라벨/alt/title 은 textContent·alt 로만(XSS 안전). */
  function renderPhotos() {
    if (!els.photos || !els.photoGrid) { return; }
    var cs = currentSheet();
    var activeIdx = (cs && isFiniteNum(cs.product_index)) ? cs.product_index : -1;
    var visible = measurePhotos.filter(function (p) { return photoVisibleFor(p, activeIdx); });
    els.photos.hidden = !visible.length;
    if (els.photosTitle) { els.photosTitle.textContent = '실측 사진 ' + visible.length; }
    els.photoGrid.textContent = '';
    if (!visible.length) { return; }
    var ordered = visible.slice();
    if (activeIdx >= 0) {
      // 안정 정렬(Array.sort ES2019+): 현재 제품 사진을 앞으로, 그 외는 원래 순서 보존.
      ordered.sort(function (a, b) {
        return ((a.item_index === activeIdx) ? 0 : 1) - ((b.item_index === activeIdx) ? 0 : 1);
      });
    }
    ordered.forEach(function (photo) {
      var cell = document.createElement('button');
      cell.type = 'button';
      cell.className = 'dws-photo';
      cell.title = photo.filename || '실측 사진';
      if (activeIdx >= 0 && photo.item_index === activeIdx) { cell.classList.add('dws-photo-match'); }
      var img = document.createElement('img');
      img.className = 'dws-photo-img';
      img.loading = 'lazy';
      img.alt = photo.filename || '실측 사진';
      img.src = photo.thumb_url || '';
      cell.appendChild(img);
      cell.addEventListener('click', function () { onPhotoClick(photo, cell); });
      // 데스크톱: 썸네일을 캔버스로 끌어놓으면 놓은 지점에 삽입(터치 기기는 클릭만).
      if (photo.key && !isTouchOnly()) {
        cell.draggable = true;
        photoDragMap[photo.key] = { photo: photo, cell: cell };
        cell.addEventListener('dragstart', function (e) {
          if (!e.dataTransfer) { return; }
          try {
            e.dataTransfer.setData(PHOTO_DRAG_TYPE, photo.key);
            e.dataTransfer.effectAllowed = 'copy';
          } catch (_) { /* 드래그 데이터 설정 실패 = 클릭 삽입만 */ }
        });
      }
      els.photoGrid.appendChild(cell);
    });
  }

  /** 터치 전용 기기 판정(끌어놓기 비활성 — 클릭 삽입만). */
  function isTouchOnly() {
    try { return window.matchMedia('(hover: none) and (pointer: coarse)').matches; }
    catch (_) { return false; }
  }

  /** 실측 사진 썸네일 클릭(또는 캔버스로 끌어놓기, pos=놓은 지점) → import-attachment 로 에셋 복사 후 캔버스에 삽입(로딩 표시). */
  function onPhotoClick(photo, cell, pos) {
    if (!canSave) { toast('열람 전용 — 도면 담당자·도면팀 또는 관리자만 편집할 수 있습니다.'); return; }
    if (!currentSheet()) { toast('제품을 선택해 도면을 먼저 시작하세요.'); return; }
    if (!photo || !photo.key || cell.classList.contains('dws-photo-loading')) { return; }
    cell.classList.add('dws-photo-loading');
    importMeasurePhoto(photo, pos, function () { onPhotoClick(photo, cell); }).then(function () {
      cell.classList.remove('dws-photo-loading');
    });
  }

  /** 실측 사진 한 장을 마법사 에셋으로 복사해 지금 시트에 넣는다(import-attachment) — 넣으면 true.
      retry = 실패 알림의 [다시 시도]. V2 실측 사진 자동(v2-shell.js)도 이 길을 쓴다. */
  function importMeasurePhoto(photo, pos, retry) {
    return jsonFetch(API_BASE + '/drawing-wizard/import-attachment', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify({ key: photo.key })
    }).then(function (r) {
      if (r.status !== 200 || !r.data || !r.data.success || !r.data.data || !r.data.data.key) {
        toast(failureText('실측 사진 삽입 실패', r), { error: true, retry: retry });
        return false;
      }
      placeImageFromKey(r.data.data.key, pos || null, 0, PHOTO_MAX_LONG);
      return true;
    }, function (err) {
      console.warn('[dws] import-attachment', err);
      toast(failureText('실측 사진 삽입 실패', null), { error: true, retry: retry });
      return false;
    });
  }

  /** 실측 사진 섹션 접기/펼치기 토글. */
  function togglePhotos() {
    if (!els.photos) { return; }
    var collapsed = els.photos.classList.toggle('dws-photos-collapsed');
    if (els.photosToggle) {
      els.photosToggle.textContent = collapsed ? '▸' : '▾';
      els.photosToggle.title = collapsed ? '실측 사진 펼치기' : '실측 사진 접기';
      els.photosToggle.setAttribute('aria-label', els.photosToggle.title);
    }
  }

  /* 현재 전달 대기함에 저장된 시트 id 집합(renderPending 이 재구성) — 캔버스 삭제버튼 가시성 판정용. */
  var pendingSheetIds = new Set();
  var pendingAtBySheet = {};          // 시트 id → 전달본을 넣은 시각('YYYY-MM-DD HH:MM', 서버 한국 시각) — 저장 상태 칩
  var queuedSigBySheet = {};          // 시트 id → 전달본 기준 그림 지문(이 창에서 넣을 때 · 다시 연 창은 불러온 그대로) — 넣은 뒤 고쳤는지 판정
  var loadedSigBySheet = null;        // 불러온 직후 시트별 그림 지문 — 첫 전달 대기함 목록에서 이 창이 넣지 않은 전달본의 기준이 된다
  var pendingKnown = false;           // 전달 대기함 목록을 서버에서 받았나 — 못 받았으면 칩이 '전달본 없음'이라 말하지 않는다
  var pendingNames = [];              // 전달 대기함 그림들의 시트 이름(지운 시트 것도 남는다) — 새 시트가 같은 이름을 갖지 않게(uniqueSheetName)

  /* ---- 저장된 도면(전달 대기) 사이드 미리보기 -------------------------------
   * pending 목록(GET /drawing-wizard/pending)을 읽어 aside 에 썸네일 그리드로 렌더한다.
   * 항목 클릭 → 원본(asset-raw) 라이트박스 확대. 표시 전용(structured_data 쓰기 없음).
   * 로드 시 1회 + 매 save()/saveAll() 성공 직후 refreshPending() 으로 갱신한다.
   * ------------------------------------------------------------------------ */

  /** 전달 대기 도면 목록을 서버에서 다시 읽어 패널을 렌더한다(try/catch + success 검증).
      못 읽으면(서버 오류·끊김) 알던 목록을 비우지 않는다 — 방금 넣은 전달본까지 칩·×에서 '없음'으로 보이면 안 된다. */
  function refreshPending() {
    if (!els.pending || !els.pendingGrid) { return; }
    jsonFetch(API_BASE + '/drawing-wizard/pending', { headers: { 'Accept': 'application/json' } }).then(function (r) {
      if (!(r.status === 200 && r.data && r.data.success && r.data.data && Array.isArray(r.data.data.pending))) {
        console.warn('[dws] pending', r.status);   // 알던 목록·칩은 그대로(다음 저장 때 다시 읽는다)
        return;
      }
      pendingKnown = true;   // 이제 칩이 '전달본 없음'을 말해도 된다
      renderPending(r.data.data.pending);
      emitCore('pending');
    }, function (err) {
      console.warn('[dws] pending', err);   // 알던 목록·칩은 그대로
    });
  }

  /** 저장된 도면 썸네일 그리드를 렌더한다(항목 없으면 패널 숨김). 각 항목 = asset-raw 썸네일(lazy)
      + 시트명 + 저장시각. 라벨/alt 는 textContent·alt 로만 삽입한다(XSS 안전, innerHTML 금지). */
  function renderPending(list) {
    if (!els.pending || !els.pendingGrid) { return; }
    var items = Array.isArray(list) ? list : [];
    els.pending.hidden = !items.length;
    if (els.pendingTitle) { els.pendingTitle.textContent = '저장된 도면 ' + items.length; }
    els.pendingGrid.textContent = '';
    pendingSheetIds = new Set();
    pendingAtBySheet = {};
    pendingNames = [];
    items.forEach(function (it) {
      if (!it || !it.key) { return; }
      if (it.sheet_id) { pendingSheetIds.add(it.sheet_id); pendingAtBySheet[it.sheet_id] = String(it.at || ''); }
      var name = String(it.sheet_name || it.filename || '도면');
      pendingNames.push(name.trim());
      var cell = document.createElement('button');
      cell.type = 'button';
      cell.className = 'dws-pending-item';
      cell.title = name + (it.at ? (' · ' + it.at) : '');
      var img = document.createElement('img');
      img.className = 'dws-pending-thumb';
      img.loading = 'lazy';
      img.alt = name;
      img.src = viewUrl(it.key);
      var nameEl = document.createElement('span');
      nameEl.className = 'dws-pending-name';
      nameEl.textContent = name;
      var atEl = document.createElement('span');
      atEl.className = 'dws-pending-at';
      atEl.textContent = it.at || '';
      // 저장분 삭제 미니 × (셀은 <button>이므로 버튼 중첩 금지 → span + stopPropagation)
      var del = document.createElement('span');
      del.className = 'dws-pending-del';
      del.textContent = '×';
      del.title = '삭제';
      del.addEventListener('click', function (e) {
        e.stopPropagation();
        if (!confirmDeleteSavedDrawing(name)) { return; }
        deletePending(it.sheet_id, { withSheet: true });
      });
      cell.appendChild(img);
      cell.appendChild(nameEl);
      cell.appendChild(atEl);
      cell.appendChild(del);
      cell.addEventListener('click', function () { openLightbox(it.key, name); });
      els.pendingGrid.appendChild(cell);
    });
    // 목록에 [저장] 때 지문이 있으면 그것이 기준이다(다시 연 창도 정확히 — 설계서 2026-10-26 §2.2).
    if (window.FomsSaveStatus) { window.FomsSaveStatus.applyServerSigs(queuedSigBySheet, list); }
    if (loadedSigBySheet && window.FomsSaveStatus) {
      // 다시 연 창의 첫 목록: 이 창에서 넣지 않은 전달본은 불러온 그대로를 기준으로 삼는다(다시 열어 고치면 '전달본 예전 것').
      window.FomsSaveStatus.seedQueuedSigs(queuedSigBySheet, loadedSigBySheet, pendingSheetIds);
      loadedSigBySheet = null;   // 첫 목록에만 — 그 뒤 다른 창이 넣은 전달본은 기준을 모른다(새것으로 본다)
    }
    syncSheetSaveUi();   // 캔버스 × · 저장 상태 칩(지금 시트 전달본 있음/없음)
  }

  /** 전달 대기 도면 1건을 서버에서 삭제한다(DELETE). 성공 시 목록 재조회로 UI 동기화.
      opts.withSheet(왼쪽 '저장된 도면' 목록의 ×) 이면 그 시트도 같이 지운다 — 전달본만 지우면 시트가 남아
      다음 전달 때 옛 도면이 빠지지 않았다(2026-11-29 주문 6030). 시트가 하나뿐이면 시트는 남긴다. */
  function deletePending(sheetId, opts) {
    if (!sheetId) { return; }
    jsonFetch(API_BASE + '/drawing-wizard/pending/' + encodeURIComponent(sheetId), { method: 'DELETE' }).then(function (r) {
      if (r.status === 200 && r.data && r.data.success) {
        delete queuedSigBySheet[sheetId];
        pendingSheetIds.delete(sheetId);   // 목록을 다시 읽기 전에도(못 읽어도) ×·칩이 바로 '없음'을 따르게
        delete pendingAtBySheet[sheetId];
        syncSheetSaveUi();
        var at = (opts && opts.withSheet) ? sheetIndexById(sheetId) : -1;
        if (at >= 0 && state.sheets.length > 1) { removeSheetAt(at); }   // 되돌리기 바가 '시트를 삭제했습니다'를 말한다
        else if (at >= 0) { toast('전달본을 지웠어요. 시트가 하나뿐이라 시트는 남겼어요.'); }
        else if (opts && opts.withSheet) { toast('도면을 지웠어요.'); }
        else { toast('전달본을 지웠어요. 시트 그림은 그대로예요.'); }
        refreshPending();          // renderPending 재실행 → pendingSheetIds/버튼 가시성 갱신
      } else {
        toast(serverErrorText(r, '삭제하지 못했습니다.'));
      }
    }, function () { toast('삭제 중 오류가 발생했습니다.'); });
  }

  /** 캔버스 우측상단 '이 시트의 전달본 지우기' 버튼 가시성 — 현재 시트에 전달본 있고 저장 권한일 때만 노출.
      시트 추가·전환·복제·삭제·되살리기는 모두 renderTabs → syncSheetSaveUi 로 여기를 다시 부른다. */
  function updateDeleteSavedBtn() {
    if (!els.delSavedBtn) { return; }
    var cs = currentSheet();
    var show = !!(canSave && cs && cs.id && pendingSheetIds && pendingSheetIds.has(cs.id));
    els.delSavedBtn.hidden = !show;
  }

  /** 지금 시트의 전달본 상태(저장 상태 칩 입력). fresh = 기준 지문(이 창에서 넣을 때 · 다시 연 창은 불러온 그대로)과
      지금 그림이 같다. 기준을 모르면(다른 창이 이 창을 연 뒤에 넣음) true. */
  function queuedStateOf(cs) {
    if (!cs || !cs.id || !pendingSheetIds.has(cs.id)) { return { queued: false, at: '', fresh: true }; }
    var sig = queuedSigBySheet[cs.id];
    var fresh = (sig == null || !window.FomsSaveStatus) ? true : (window.FomsSaveStatus.sheetSig(cs) === sig);
    return { queued: true, at: pendingAtBySheet[cs.id] || '', fresh: fresh };
  }

  /** 이 창에서 전달본을 넣었다 — 서버 목록을 다시 읽기 전에도 칩·×가 바로 맞게 적어 둔다(refreshPending 이 덮어쓴다). */
  function noteQueued(sheet, sig) {
    if (!sheet || !sheet.id) { return; }
    var d = new Date();
    pendingSheetIds.add(sheet.id);
    pendingAtBySheet[sheet.id] = d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2) + ' ' + hhmm(d);
    if (sig) { queuedSigBySheet[sheet.id] = sig; }
  }

  /** load() 가 서버 내용을 받은 직후(drew·쪽 번호 자동 채움 전) 시트마다 그림 지문을 잰다. 첫 전달 대기함 목록에서
      이 창이 넣지 않은 전달본의 기준이 된다(renderPending) — 다시 열어 고치면 칩이 '전달본 예전 것'으로 바뀐다.
      다시 불러오기(충돌 뒤)도 서버 내용으로 새로 시작하므로 이 창의 기준·목록 확인을 비운다. */
  function rememberLoadedSheets() {
    queuedSigBySheet = {};
    pendingKnown = false;
    loadedSigBySheet = window.FomsSaveStatus ? window.FomsSaveStatus.sheetSigs(state.sheets) : null;
  }

  /** 시트가 바뀌거나 전달 대기함이 바뀌면 캔버스 ×와 저장 상태 칩을 지금 시트 기준으로 다시 맞춘다. */
  function syncSheetSaveUi() {
    updateDeleteSavedBtn();
    renderSaveStatus();
  }

  /** 전달본 지우기 확인 — 시트 그림은 남고 전달 대기함의 그림만 빠진다는 것을 말한다. */
  function confirmDeleteQueued(name) {
    return confirm("'" + String(name || '도면') + "' 전달본을 전달 대기함에서 지울까요?\n시트 그림은 그대로 남아요. 지운 전달본은 되돌릴 수 없어요.");
  }

  /** 왼쪽 '저장된 도면' 목록의 × 확인 — 전달본과 시트가 함께 지워진다는 것을 말한다. */
  function confirmDeleteSavedDrawing(name) {
    return confirm("'" + String(name || '도면') + "' 도면을 지울까요?\n전달본과 시트가 함께 지워져요.");
  }

  /** 시트 id → 지금 시트 목록의 자리(없으면 -1). */
  function sheetIndexById(sheetId) {
    for (var i = 0; i < state.sheets.length; i += 1) { if (state.sheets[i] && state.sheets[i].id === sheetId) { return i; } }
    return -1;
  }

  /** 저장된 도면 섹션 접기/펼치기 토글. */
  function togglePending() {
    if (!els.pending) { return; }
    var collapsed = els.pending.classList.toggle('dws-pending-collapsed');
    if (els.pendingToggle) {
      els.pendingToggle.textContent = collapsed ? '▸' : '▾';
      els.pendingToggle.title = collapsed ? '저장된 도면 펼치기' : '저장된 도면 접기';
      els.pendingToggle.setAttribute('aria-label', els.pendingToggle.title);
    }
  }

  /** 저장된 도면 원본(asset-raw)을 라이트박스로 확대한다. */
  function openLightbox(key, alt) {
    if (!els.lightbox || !els.lightboxImg || !key) { return; }
    els.lightboxImg.src = viewUrl(key);
    els.lightboxImg.alt = String(alt || '저장된 도면 미리보기');
    els.lightbox.hidden = false;
  }

  /** 라이트박스를 닫고 src 를 비운다(대용량 원본 즉시 해제). */
  function closeLightbox() {
    if (!els.lightbox) { return; }
    els.lightbox.hidden = true;
    if (els.lightboxImg) { els.lightboxImg.removeAttribute('src'); }
  }

  /** 시트 0개면 빈 안내 오버레이 표시(제품 클릭·+시트로 첫 시트 생성 유도), ≥1이면 숨김.
      모든 상태 변경 렌더 경로(load·제품클릭·addSheet·switchSheet·복제·삭제·복원)가 renderTabs 를
      거치므로 여기서 단일 갱신한다. */
  function updateEmptyOverlay() {
    if (!els.empty) { return; }
    els.empty.hidden = (state.sheets.length > 0);
    // 안내 글은 제품 수·권한으로 고른다 — 제품 없는 주문에 '좌측에서 제품을 선택'은 할 수 없는 일이다.
    var copy = window.FomsSaveStatus ? window.FomsSaveStatus.emptyCopy(products.length, canSave) : null;
    var titleEl = els.empty.querySelector('.dws-empty-title');
    var subEl = els.empty.querySelector('.dws-empty-sub');
    if (copy && titleEl) { titleEl.textContent = copy.title; }
    if (copy && subEl) { subEl.textContent = copy.sub; }
  }

  /** 탭 풍선 말 — 이름이 잘려 보여도 전체 이름이 보이고, 편집 권한이면 이름 바꾸는 법을 알려 준다. */
  function tabTitle(name) {
    return canSave ? (String(name) + ' · 두 번 눌러 이름 바꾸기') : String(name);
  }

  function renderTabs() {
    updateEmptyOverlay();
    syncSheetSaveUi();   // 시트 추가·전환·복제·삭제·되살리기 모두 여기를 지난다 → 캔버스 ×·저장 칩을 지금 시트로
    els.tabbar.innerHTML = '';
    state.sheets.forEach(function (s, i) {
      var tab = document.createElement('button');
      tab.type = 'button';
      tab.className = 'dws-tab' + (i === current ? ' dws-tab-active' : '');
      var label = document.createElement('span');
      label.textContent = s.name;
      tab.appendChild(label);
      tab.title = tabTitle(s.name);
      tab.addEventListener('click', function () { switchSheet(i); });
      if (canSave) {
        tab.addEventListener('dblclick', function (e) { e.preventDefault(); renameSheet(i, tab); });
        var dup = document.createElement('span');
        dup.className = 'dws-tab-dup';
        dup.textContent = '⧉';
        dup.title = '시트 복제';
        dup.addEventListener('click', function (e) { e.stopPropagation(); duplicateSheet(i); });
        tab.appendChild(dup);
        var x = document.createElement('span');
        x.className = 'dws-tab-x';
        x.textContent = '×';
        x.title = '삭제';
        x.addEventListener('click', function (e) { e.stopPropagation(); deleteSheet(i); });
        tab.appendChild(x);
      }
      els.tabbar.appendChild(tab);
    });
    if (canSave && state.sheets.length < 10) {
      var add = document.createElement('button');
      add.type = 'button';
      add.className = 'dws-tab-add';
      add.textContent = '+ 시트';
      add.addEventListener('click', addSheet);
      els.tabbar.appendChild(add);
    }
    emitCore('sheet');
  }

  /** V1 에서 V2(칸 자동 배치 화면)로 정리한 시트를 열었다 — V2 종이에는 위쪽 쪽 번호 칸이 없어(11-03 체크리스트는 둘 다 지웠다) 그 자리에 그림이 있을 수 있다.
      시트마다 한 번 알린다(설계서 2026-10-26 V2 §2 — V1 [자동 배치]가 다시 놓으면 V2 표시는 지워진다). */
  var v2LaidWarned = {};
  function warnV2Laid() {
    var cs = currentSheet();
    if (UI !== 'v1' || !cs || !cs.form || !cs.form.v2_layout || v2LaidWarned[cs.id]) { return; }
    v2LaidWarned[cs.id] = true;
    toast('새 화면(V2)에서 칸으로 정리한 시트예요 — 오른쪽 위 쪽 번호 칸과 겹치면 [자동 배치]를 누르거나 새 화면에서 열어 주세요');
  }

  function switchSheet(i) {
    if (i === current || i < 0 || i >= state.sheets.length) { return; }
    if (document.activeElement && document.activeElement.blur) { document.activeElement.blur(); }
    setAnnoMode('select');
    current = i;
    deselect();
    bindSheetHistory();   // 시트별 이력으로 교체(지우지 않는다)
    renderTabs();
    renderForm();
    rebuildAnno();
    syncProductActive();
    updateDeleteSavedBtn();
    warnV2Laid();
  }

  /** 새 시트 이름 — 이미 쓰는 이름이면 다음 번호로 넘긴다. 탭·전달 대기함·[저장] 알림이 시트 이름으로 말해서
      같은 이름이 둘이면 어느 시트인지 모른다(예전엔 시트를 지운 뒤 [+ 시트]를 누르면 '도면 10' 이 셋까지 생겼다).
      - want 가 비면 '도면 N' — N 은 시트 수 + 1 부터 비어 있는 번호까지 올린다.
      - want 가 있으면 그대로 쓰고, 겹치면 끝에 ' 2' · ' 3' …을 붙인다(제품 이름 끝 숫자는 치수일 수 있어 올리지 않는다).
      피하는 이름: 지금 시트들 · 전달 대기함 그림들(지운 시트 것도 남는다) · 되돌리기를 기다리는 지운 시트. 최대 50자. */
  function uniqueSheetName(want) {
    var taken = state.sheets.map(function (s) { return String(s.name == null ? '' : s.name).trim(); })
      .concat(pendingNames, sheetUndoName ? [sheetUndoName] : []);
    var used = function (nm) { return taken.indexOf(nm) >= 0; };
    var base = String(want == null ? '' : want).trim().slice(0, 50);
    var n, name = base;
    if (!base) {
      for (n = state.sheets.length + 1; used('도면 ' + n); n++) { /* 다음 번호 */ }
      return '도면 ' + n;
    }
    for (n = 2; used(name); n++) {
      name = base.slice(0, 50 - String(n).length - 1).trim() + ' ' + n;
    }
    return name;
  }

  function addSheet() {
    if (!canSave) { return; }
    if (state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.'); return; }
    state.sheets.push(newSheet(uniqueSheetName(), defaults));
    current = state.sheets.length - 1;
    bindSheetHistory();
    deselect();
    markDirty();
    renderTabs();
    renderForm();
    rebuildAnno();
    syncProductActive();
  }

  /**
   * 시트 i 를 깊은 복제해 바로 뒤에 삽입·전환한다.
   * - attachment_id 삭제: 복제본 저장이 원본 도면 탭 첨부를 교체하는 사고를 차단(핵심).
   * - product_index 삭제: 제품 매핑 혼동 방지.
   * - 객체 id 재발급: state 내 id 중복 방지.
   * @param {number} i 복제할 시트 인덱스
   */
  function duplicateSheet(i) {
    if (!canSave) { return; }
    if (state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.'); return; }
    var src = state.sheets[i];
    if (!src) { return; }
    var copy = JSON.parse(JSON.stringify(src));
    copy.id = rid('s-');
    copy.name = uniqueSheetName(String(src.name || '도면').slice(0, 47) + ' 복사');   // ' 복사'(3자) 포함 최대 50자 · 두 번째부터 ' 복사 2'
    delete copy.attachment_id;
    delete copy.product_index;
    (copy.objects || []).forEach(function (o) { o.id = rid('o-'); });
    state.sheets.splice(i + 1, 0, copy);
    current = i + 1;
    bindSheetHistory();
    deselect();
    markDirty();
    renderTabs();
    renderForm();
    rebuildAnno();
    syncProductActive();
    toast('시트를 복제했습니다.');
  }

  /** 시트 이름 바꾸기 — 탭 자리에서 바로 고친다(Enter 저장 · Esc 취소 · 다른 곳을 누르면 저장).
      탭(<button>) 안에 입력 칸을 넣으면 브라우저마다 Space·클릭이 단추로 새서, 탭을 잠깐 숨기고 그 앞에 칸을 띄운다.
      끝나면 탭을 다시 그리지 않고 글자만 바꾼다 — 다른 탭을 눌러 끝낸 경우 그 클릭이 사라지지 않게. */
  function renameSheet(i, tabEl) {
    var sheet = state.sheets[i];
    if (!canSave || !sheet || !tabEl || !tabEl.parentNode) { return; }
    var input = document.createElement('input');
    input.type = 'text';
    input.className = 'dws-sheet-rename';
    input.value = sheet.name;
    input.maxLength = 50;
    input.size = Math.max(8, Math.min(24, String(sheet.name).length + 2));
    input.setAttribute('aria-label', '시트 이름');
    input.title = 'Enter 저장 · Esc 취소';
    var done = false;
    function finish(keep) {
      if (done) { return; }
      done = true;
      var name = String(input.value || '').trim().slice(0, 50);
      if (input.parentNode) { input.parentNode.removeChild(input); }
      tabEl.hidden = false;
      tabEl.classList.remove('dws-sheet-renaming');
      if (!keep || !name || name === sheet.name) { return; }
      sheet.name = name;
      if (tabEl.firstChild) { tabEl.firstChild.textContent = name; }
      tabEl.title = tabTitle(name);
      markDirty();
    }
    input.addEventListener('keydown', function (e) {
      var composing = e.isComposing || e.keyCode === 229;   // 한글 조합 중(마지막 글자가 아직 안 붙었다)
      if (e.key === 'Enter' && !composing) { e.preventDefault(); finish(true); }
      else if (e.key === 'Escape' && !composing) { e.preventDefault(); finish(false); }
      if (!e.ctrlKey && !e.metaKey) { e.stopPropagation(); }   // 도구 단축키로 새지 않게(Ctrl+S 저장은 지나간다)
    });
    // 한글 조합 중 Enter 는 keydown 이 'Process'(229)로 와서 위에서 못 잡는다 → 손을 뗄 때 마무리(이미 끝났으면 무시).
    input.addEventListener('keyup', function (e) { if (e.key === 'Enter') { finish(true); } });
    input.addEventListener('blur', function () { finish(true); });
    tabEl.parentNode.insertBefore(input, tabEl);
    tabEl.hidden = true;
    tabEl.classList.add('dws-sheet-renaming');   // 탭에 display 규칙이 생겨도 숨김이 지켜지게(wizard.css)
    input.focus();
    input.select();
  }

  function deleteSheet(i) {
    if (!canSave) { return; }
    if (state.sheets.length <= 1) { toast('최소 1개의 시트가 필요합니다.'); return; }
    if (!confirm('시트 "' + state.sheets[i].name + '"를 삭제할까요?')) { return; }
    removeSheetAt(i);
  }

  /** 시트 한 장을 묻지 않고 지운다(되돌리기 바 10초) — 시트 탭 ×(deleteSheet)와 왼쪽 목록 ×(deletePending)가 같이 쓴다. */
  function removeSheetAt(i) {
    if (!canSave || state.sheets.length <= 1 || !state.sheets[i]) { return; }
    var removed = state.sheets[i];
    var removedHist = sheetHistories[removed.id] || { undo: [], redo: [] };
    var wasCurrent = (i === current);
    state.sheets.splice(i, 1);
    delete sheetHistories[removed.id];   // 삭제된 시트의 이력은 버린다(되돌리기용 사본만 따로 보관)
    if (current >= state.sheets.length) { current = state.sheets.length - 1; }
    else if (i < current) { current -= 1; }
    bindSheetHistory();
    deselect();
    markDirty();
    renderTabs();
    renderForm();
    rebuildAnno();
    syncProductActive();
    showSheetUndoBar({
      sheet: cloneSheet(removed),
      index: i,
      wasCurrent: wasCurrent,
      hist: { undo: removedHist.undo.slice(), redo: removedHist.redo.slice() }
    });
  }

  /* ---- 시트 삭제 되돌리기 바(10초) ---- */
  var SHEET_UNDO_MS = 10000;
  var sheetUndoBar = null;            // 현재 떠 있는 되돌리기 바(단일)
  var sheetUndoTimer = null;
  var sheetUndoName = '';             // 되돌리기를 기다리는 지운 시트 이름 — 그동안 새 시트가 가져가면 되살릴 때 겹친다(uniqueSheetName)

  function hideSheetUndoBar() {
    if (sheetUndoTimer) { clearTimeout(sheetUndoTimer); sheetUndoTimer = null; }
    sheetUndoName = '';
    var bar = sheetUndoBar;
    sheetUndoBar = null;
    if (!bar) { return; }
    bar.classList.remove('dws-toast-show');
    setTimeout(function () { if (bar.parentNode) { bar.parentNode.removeChild(bar); } }, 240);
  }

  /** 삭제 직후 '되돌리기' 버튼이 달린 토스트 바를 10초 동안 띄운다. */
  function showSheetUndoBar(entry) {
    hideSheetUndoBar();   // 이전 삭제의 되돌리기 기회는 새 삭제로 끝난다
    sheetUndoName = String(entry.sheet.name || '').trim();
    var bar = document.createElement('div');
    bar.className = 'dws-toast dws-toast-action';
    var msg = document.createElement('span');
    msg.className = 'dws-toast-msg';
    msg.textContent = '시트 "' + String(entry.sheet.name || '도면') + '"를 삭제했습니다.';
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'dws-toast-undo-btn';
    btn.textContent = '되돌리기';
    btn.addEventListener('click', function () { restoreDeletedSheet(entry); hideSheetUndoBar(); });
    bar.appendChild(msg);
    bar.appendChild(btn);
    els.toastHost.appendChild(bar);
    sheetUndoBar = bar;
    requestAnimationFrame(function () { bar.classList.add('dws-toast-show'); });
    sheetUndoTimer = setTimeout(hideSheetUndoBar, SHEET_UNDO_MS);
  }

  /** 삭제한 시트를 원래 자리에 깊은 복사로 되살리고 그 시트의 실행 취소 이력도 돌려놓는다.
      다른 시트에 이미 있는 그림(같은 id)은 빼고 되살린다 — 나누기로 생긴 시트를 지우고 원래 시트에서 나누기를 되돌린 뒤
      되살리면 옮겼던 그림이 두 시트에 겹쳤다(실화면 V3). 뺐으면 그 시트 이력도 비운다(되돌리기로 다시 생기지 않게). */
  function restoreDeletedSheet(entry) {
    if (!canSave || !entry) { return; }
    if (state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.'); return; }
    var sheet = cloneSheet(entry.sheet), taken = {}, all = (sheet.objects || []).length;
    state.sheets.forEach(function (sh) { (sh.objects || []).forEach(function (o) { if (o.type === 'image') { taken[o.id] = true; } }); });
    sheet.objects = (sheet.objects || []).filter(function (o) { return !(o.type === 'image' && taken[o.id]); });
    var dup = all - sheet.objects.length;
    var idx = Math.max(0, Math.min(entry.index, state.sheets.length));
    state.sheets.splice(idx, 0, sheet);
    sheetHistories[sheet.id] = dup ? { undo: [], redo: [] } : { undo: entry.hist.undo.slice(), redo: entry.hist.redo.slice() };
    if (entry.wasCurrent) { current = idx; }
    else if (idx <= current) { current += 1; }
    bindSheetHistory();
    deselect();
    markDirty();
    renderTabs();
    renderForm();
    rebuildAnno();
    syncProductActive();
    toast(dup ? '시트를 되돌렸어요 — 다른 시트에 이미 있는 그림 ' + dup + '장은 빼고 되살렸어요' : '시트를 되돌렸습니다.');
  }

  function fitZoom() {
    var avail = els.canvas.clientWidth - 48;
    var z = Math.min(1, avail / STAGE_W);
    if (!isFinite(z) || z <= 0) { z = 1; }
    setZoom(z);
  }

  /* 줌 범위 50%~400% — 슬라이더(#dws-zoom-range max=400)·휠·핀치·단축키 공용. */
  var ZOOM_MIN = 0.5, ZOOM_MAX = 4;

  /* 단축키 줌(Ctrl+=/-): 화면 가운데를 고정한 채 step 만큼 확대/축소. */
  function zoomByStep(delta) {
    var nz = clamp(Math.round((zoom + delta) * 100) / 100, ZOOM_MIN, ZOOM_MAX);
    if (nz === zoom) { return; }
    var cw = els.canvas.clientWidth, ch = els.canvas.clientHeight;
    var fx = (els.canvas.scrollLeft + cw / 2) / zoom, fy = (els.canvas.scrollTop + ch / 2) / zoom;
    setZoom(nz);
    els.canvas.scrollLeft = fx * nz - cw / 2;
    els.canvas.scrollTop = fy * nz - ch / 2;
  }

  /* 단축키 도움말 모달(#dws-help) — '?' 키 또는 앱바 '?' 버튼, Esc·바깥 클릭·✕ 로 닫는다. */
  var helpReturnFocus = null;
  function isHelpOpen() { return !!(els.help && !els.help.hidden); }
  function openHelp() {
    if (!els.help) { return; }
    helpReturnFocus = document.activeElement;
    els.help.hidden = false;
    if (els.helpClose) { els.helpClose.focus(); }
  }
  function closeHelp() {
    if (!els.help) { return; }
    els.help.hidden = true;
    if (helpReturnFocus && typeof helpReturnFocus.focus === 'function') { helpReturnFocus.focus(); }
    helpReturnFocus = null;
  }

  function setZoom(z) {
    zoom = z;
    els.stage.style.setProperty('--dws-zoom', String(z));
    els.wrap.style.width = (STAGE_W * z) + 'px';
    els.wrap.style.height = (STAGE_H * z) + 'px';
    var pct = Math.round(z * 100);
    els.zoomRange.value = String(clamp(pct, 50, 400));
    els.zoomLabel.textContent = pct + '%';
    positionMiniToolbar();
    if (zoomSharp) { zoomSharp.zoom(z); }
  }

  function openLogoPopup() {
    if (!canSave || isPartnerLogoOrder()) { return; }  // 협력사 주문은 라홈·하우드를 고를 수 없다
    var rect = els.logoCell.getBoundingClientRect();
    els.logoPopup.hidden = false;
    els.logoPopup.style.left = clamp(rect.left, 8, window.innerWidth - 140) + 'px';
    els.logoPopup.style.top = clamp(rect.top, 8, window.innerHeight - 140) + 'px';
  }

  function hideLogoPopup() { if (els.logoPopup) { els.logoPopup.hidden = true; } }

  function setLogo(v) {
    if (!canSave || !currentSheet()) { return; }
    recordUndo();
    currentSheet().form.logo = v;
    renderLogo(v);
    markDirty();
  }

  function toggleMenu(menu) {
    var willShow = menu.hidden;
    closeMenus();
    menu.hidden = !willShow;
  }

  function closeMenus() {
    if (els.presetMenu) { els.presetMenu.hidden = true; }
    if (els.shapeMenu) { els.shapeMenu.hidden = true; }
    if (els.exportMenu) { els.exportMenu.hidden = true; }
    if (els.toolsMenu) { els.toolsMenu.hidden = true; }
    if (els.mtPresetMenu) { els.mtPresetMenu.hidden = true; }
  }

  /**
   * 토스트. 최소 4초, 긴 글은 글자 수만큼 더 오래 떠 있다(최대 12초, wizard-chrome.js toastMs).
   * 예전 2.6초는 읽기 전에 사라졌다(2026-10-25 평가 보통-6).
   * opts.error=true 면 오류 토스트: 닫기(×)를 누를 때까지 남고, opts.retry(함수)가 있으면 '다시 시도' 버튼을 단다.
   * 쌓기(wizard-toast.js, 2026-10-25 실화면 QA): 같은 글이 떠 있으면 새로 쌓지 않고 '(n)'으로 합치고, opts.key 가 같은
   * 알림(일괄 저장 'n/N 처리 중')은 그 하나를 고쳐 쓰며, 한 번에 3개까지만 보인다. 모달 창이 열려 있으면 그 창 위에 띄운다.
   */
  function toast(msg, opts) {
    opts = opts || {};
    var ms = window.FomsWizardChrome ? window.FomsWizardChrome.toastMs(msg) : 4000;
    var T = window.FomsWizardToast;
    if (T && T.reuse(msg, opts, ms)) { return; }
    if (opts.error) { return errorToast(msg, opts.retry); }
    var t = document.createElement('div');
    t.className = 'dws-toast';
    t.textContent = String(msg || '');
    if (T) { T.add(els.toastHost, t, msg, opts, ms); return; }
    els.toastHost.appendChild(t);   // (wizard-toast.js 를 못 받았을 때만 — 예전처럼 쌓인다)
    requestAnimationFrame(function () { t.classList.add('dws-toast-show'); });
    setTimeout(function () {
      t.classList.remove('dws-toast-show');
      setTimeout(function () { if (t.parentNode) { t.parentNode.removeChild(t); } }, 240);
    }, ms);
  }

  function errorToast(msg, retry) {
    var T = window.FomsWizardToast;
    var t = document.createElement('div');
    t.className = 'dws-toast dws-toast-error';
    t.setAttribute('role', 'alert');
    var text = document.createElement('span');
    text.className = 'dws-toast-text';
    text.textContent = String(msg || '');
    t.appendChild(text);
    function close() {
      if (T && T.remove(t)) { return; }   // 쌓기 목록에서도 뺀다(같은 글 오류가 사라진 알림에 합쳐지지 않게)
      t.classList.remove('dws-toast-show');
      setTimeout(function () { if (t.parentNode) { t.parentNode.removeChild(t); } }, 240);
    }
    if (typeof retry === 'function') {
      var rb = document.createElement('button');
      rb.type = 'button';
      rb.className = 'dws-toast-retry';
      rb.textContent = '다시 시도';
      rb.addEventListener('click', function () { close(); retry(); });
      t.appendChild(rb);
    }
    var xb = document.createElement('button');
    xb.type = 'button';
    xb.className = 'dws-toast-close';
    xb.setAttribute('aria-label', '닫기');
    xb.textContent = '×';
    xb.addEventListener('click', close);
    t.appendChild(xb);
    if (T) { return T.add(els.toastHost, t, msg, { error: true, retry: retry }, 0); }
    els.toastHost.appendChild(t);
    requestAnimationFrame(function () { t.classList.add('dws-toast-show'); });
    return t;
  }

  /** 실패 원인 + 다음 행동 문구. 네트워크 끊김(응답 없음)과 서버 오류(상태 코드)를 가른다. */
  function failureText(what, r) {
    if (!r) { return what + ' — 인터넷 연결이 끊겼거나 불안정합니다. 연결을 확인한 뒤 다시 시도하세요.'; }
    var st = r.status || 0;
    var detail = serverErrorText(r, '');
    if (st === 401 || st === 403) { return what + ' — 권한이 없거나 로그인이 만료되었습니다(' + st + '). ' + (detail ? detail + ' ' : '') + '새로고침 후 다시 로그인하세요.'; }
    if (st === 413) { return what + ' — 파일이 너무 큽니다(413). 더 작은 파일로 다시 시도하세요.'; }
    if (st >= 500) { return what + ' — 서버 오류입니다(' + st + '). 잠시 후 다시 시도하세요.' + (detail ? ' (' + detail + ')' : ''); }
    return what + (detail ? ' — ' + detail : ' (' + st + ')') + ' — 내용을 확인한 뒤 다시 시도하세요.';
  }

  /* ---- 프리셋 메뉴: 기본 4개(코드 상수) + 사용자 프리셋(전역) 동적 렌더 ---- */
  var PRESETS_ENDPOINT = '/api/orders/drawing-wizard/presets';

  /** 프리셋 메뉴를 재구성한다. 기본 프리셋은 삭제 불가, 사용자 프리셋만 ×·저장 노출.
      모든 라벨/본문은 textContent 로만 삽입한다(XSS 안전, innerHTML 금지). */
  function renderPresetMenu() {
    var menu = els.presetMenu;
    if (!menu) { return; }
    menu.textContent = '';

    Object.keys(PRESETS).forEach(function (kind) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'dws-menu-item';
      b.setAttribute('data-preset', kind);
      b.textContent = PRESETS[kind];
      b.addEventListener('click', function () { closeMenus(); addPreset(kind); });
      menu.appendChild(b);
    });

    userPresets.forEach(function (p, idx) {
      var row = document.createElement('div');
      row.className = 'dws-preset-row';
      var ins = document.createElement('button');
      ins.type = 'button';
      ins.className = 'dws-menu-item dws-preset-ins';
      ins.textContent = p.label || p.text;
      ins.title = p.text;
      ins.addEventListener('click', function () { closeMenus(); insertPresetText(p.text, false); });
      row.appendChild(ins);
      if (canSave) {
        var del = document.createElement('button');
        del.type = 'button';
        del.className = 'dws-preset-del';
        del.title = '삭제';
        del.setAttribute('aria-label', '프리셋 삭제');
        del.textContent = '×';
        del.addEventListener('click', function (e) { e.stopPropagation(); deleteUserPreset(idx); });
        row.appendChild(del);
      }
      menu.appendChild(row);
    });

    if (canSave) {
      var sep = document.createElement('div');
      sep.className = 'dws-preset-sep';
      menu.appendChild(sep);
      var addBtn = document.createElement('button');
      addBtn.type = 'button';
      addBtn.className = 'dws-menu-item dws-preset-add';
      addBtn.textContent = '+ 현재 텍스트를 프리셋으로 저장';
      addBtn.addEventListener('click', function () { closeMenus(); saveCurrentAsPreset(); });
      menu.appendChild(addBtn);
    }
  }

  /** 전역 프리셋 목록을 로드해 메뉴를 갱신한다(실패 시 기본 프리셋만). version 도 갱신. */
  function loadUserPresets() {
    jsonFetch(PRESETS_ENDPOINT, { headers: { 'Accept': 'application/json' } }).then(function (r) {
      if (r.status === 200 && r.data && r.data.success && r.data.data) {
        userPresets = r.data.data.presets || [];
        presetsVersion = (r.data.data.version != null) ? r.data.data.version : 0;
      } else {
        userPresets = [];
      }
      renderPresetMenu();
    });
  }

  /** 프리셋 목록을 서버에 저장(POST)하고 성공 시 메뉴 갱신 + 토스트.
      version(If-Match)을 함께 보내 silent overwrite 를 차단한다. 다른 사용자가 먼저
      저장한 경우(409 REVISION_CONFLICT) 목록을 새로고침해 사용자가 재시도하게 한다. */
  function persistUserPresets(list, okMsg) {
    jsonFetch(PRESETS_ENDPOINT, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify({ presets: list, settings_version: presetsVersion })
    }).then(function (r) {
      if (r.status !== 200 || !r.data || !r.data.success) {
        if (r.data && r.data.code === 'REVISION_CONFLICT') {
          loadUserPresets();
          toast('다른 사용자가 먼저 프리셋을 수정했습니다. 목록을 새로고침했으니 다시 시도해주세요.');
          return;
        }
        toast(serverErrorText(r, '프리셋 저장에 실패했습니다.'));
        return;
      }
      userPresets = (r.data.data && r.data.data.presets) || [];
      if (r.data.data && r.data.data.version != null) { presetsVersion = r.data.data.version; }
      renderPresetMenu();
      toast(okMsg);
    });
  }

  /** 선택된 텍스트(없으면 prompt)를 라벨과 함께 새 프리셋으로 저장. */
  function saveCurrentAsPreset() {
    if (!canSave) { return; }
    var text = '';
    var o = findObj(selected);
    if (o && o.type === 'text' && String(o.text || '').trim()) {
      text = String(o.text).trim();
    } else {
      text = String(window.prompt('프리셋으로 저장할 텍스트를 입력하세요.') || '').trim();
    }
    if (!text) { return; }
    var defaultLabel = text.split('\n')[0].slice(0, 20);
    var label = String(window.prompt('프리셋 이름(라벨)을 입력하세요.', defaultLabel) || '').trim();
    if (!label) { label = defaultLabel; }
    persistUserPresets(userPresets.concat([{ label: label, text: text }]), '프리셋을 저장했습니다.');
  }

  /** 인덱스의 사용자 프리셋을 제외하고 저장(삭제). */
  function deleteUserPreset(idx) {
    if (!canSave) { return; }
    persistUserPresets(userPresets.filter(function (_, i) { return i !== idx; }), '프리셋을 삭제했습니다.');
  }

  /* ---- 텍스트 편집 미니바 프리셋 드롭다운(편집 중 커서 위치에 즉시 삽입) --------
     앱바 프리셋(새 텍스트 객체 생성)과 별개로, 편집 중 오버레이 커서에 텍스트만 삽입한다.
     선택 유지: 미니바 mousedown 이 preventDefault 되어(els.mt 핸들러) 오버레이 포커스가
     유지되므로 execCommand('insertText') 가 캐럿 위치에 정확히 삽입된다. */

  /** 편집 오버레이 커서 위치에 프리셋 텍스트 삽입(편집 유지 — blur/커밋 없음). */
  function insertPresetIntoEdit(text) {
    if (!editCtx || !editCtx.area) { return; }
    editCtx.area.focus();
    insertPlainText(String(text || ''));   // textContent 경로만(XSS 안전), execCommand insertText
    positionEditToolbar();
  }

  /** 편집 미니바 프리셋 메뉴 재구성: 기본 4개(코드 상수) + 사용자 프리셋(전역). 삽입 전용.
      라벨/본문은 textContent 로만 삽입(XSS 안전, innerHTML 금지). */
  function renderEditPresetMenu() {
    var menu = els.mtPresetMenu;
    if (!menu) { return; }
    menu.textContent = '';
    Object.keys(PRESETS).forEach(function (kind) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'dws-menu-item';
      b.textContent = PRESETS[kind];
      b.addEventListener('click', function (e) { e.stopPropagation(); insertPresetIntoEdit(PRESETS[kind]); closeMenus(); });
      menu.appendChild(b);
    });
    userPresets.forEach(function (p) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'dws-menu-item dws-preset-ins';
      b.textContent = p.label || p.text;
      b.title = p.text;
      b.addEventListener('click', function (e) { e.stopPropagation(); insertPresetIntoEdit(p.text); closeMenus(); });
      menu.appendChild(b);
    });
  }

  function updateSaveState() {
    if (els.autosaveBanner) {
      // 토스트가 아니라 상시 배너로 알린다 — 5초 뒤 사라지면 사용자가 못 본 채 계속 그린다.
      els.autosaveBanner.hidden = !autosaveStopped;
      if (els.autosaveBannerReason) { els.autosaveBannerReason.textContent = autosaveStopReason || ''; }
    }
    renderSaveStatus();
    if (!els.saveBtn) { return; }
    els.saveBtn.classList.toggle('dws-dirty', !!dirty);
    els.saveBtn.textContent = dirty ? '저장 *' : '저장';
  }

  /** 앱바 저장 상태 칩 — 지금 시트 기준. 글은 save-status.js chip 이 정한다:
      저장 중… / 저장 실패 / 저장 안 됨(· 자동 저장 멈춤) / 전달 대기함 HH:MM / 전달본 예전 것 / 자동 저장 HH:MM / 전달본 없음.
      자동 저장과 [저장](전달 대기함에 넣기)이 같은 '저장됨' 으로 보이던 것을 가른다. 시트를 바꾸면 syncSheetSaveUi 가 다시 부른다. */
  function renderSaveStatus() {
    var el = els.saveStatus;
    if (!el) { return; }
    if (!canSave || !window.FomsSaveStatus) { el.hidden = true; return; }
    // 저장 중·실패·고침 상태면 칩이 그것부터 말하므로 전달본 지문(시트 JSON)은 재지 않는다(편집마다 불린다).
    var busy = saveInFlight || saveFailed || dirty;
    var q = busy ? { queued: false, at: '', fresh: true } : queuedStateOf(currentSheet());
    var c = window.FomsSaveStatus.chip({
      canSave: canSave, saving: saveInFlight, failed: saveFailed, dirty: dirty,
      paused: autosaveStopped || autosaveSuspended, savedAt: lastSavedAt, savedAuto: lastSaveAuto,
      queued: q.queued, queuedAt: q.at, queuedFresh: q.fresh, now: new Date(),
      // 막 연 창: 목록을 받은 뒤에는 저장 시각이 없어도 '전달본 없음'(불러온 시트는 이미 서버에 있다 — 고치면 dirty 가 먼저 말한다)
      boxKnown: pendingKnown, onServer: hydrated && !!currentSheet()
    });
    el.hidden = !c.label;
    el.textContent = c.label;
    el.title = c.title || c.label;   // 좁은 화면에서 칩 글자가 말줄임돼도 마우스를 올리면 전체 뜻
    ['saving', 'failed', 'paused', 'dirty', 'saved', 'queued', 'stale', 'none'].forEach(function (k) {
      el.classList.toggle('dws-save-status-' + k, k === c.kind);
    });
  }

  /** 자동 저장을 멈추고 사유를 상시 배너로 띄운다. 재개는 수동 저장 성공 또는 재로드. */
  function stopAutosave(reason) {
    autosaveStopped = true;
    autosaveStopReason = reason || '';
    updateSaveState();
  }

  /** 자동 저장 재개(수동 저장 성공·재로드처럼 '지금 서버와 맞다'가 확인된 시점에만). */
  function resumeAutosave() {
    if (!autosaveStopped && !autosaveStopReason) { return; }
    autosaveStopped = false;
    autosaveStopReason = '';
    updateSaveState();
  }

  function applyPermissions() {
    Array.prototype.forEach.call(document.querySelectorAll('.dws-edit-ctl'), function (el) {
      if (canSave) { el.classList.remove('dws-disabled'); if ('disabled' in el) { el.disabled = false; } }
      else { el.classList.add('dws-disabled'); if ('disabled' in el) { el.disabled = true; } }
    });
    if (els.fileInput) { els.fileInput.disabled = !canSave; }
    els.readonlyBanner.hidden = canSave;
    updateDividerState();
  }

  /* ========================================================================
   * [6] save / load
   * ====================================================================== */
  function serializeObjCore(o) {
    var rot = normalizeRotation(o.rotation);
    if (o.type === 'image') {
      return {
        id: o.id, type: 'image',
        x: clampCoord(o.x), y: clampCoord(o.y), w: clampDim(o.w), h: clampDim(o.h),
        key: o.key, natural_w: num(o.natural_w, 0), natural_h: num(o.natural_h, 0), rotation: rot
      };
    }
    if (o.type === 'rect' || o.type === 'ellipse') {
      return {
        id: o.id, type: o.type,
        x: clampCoord(o.x), y: clampCoord(o.y), w: clampDim(o.w), h: clampDim(o.h),
        stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth), rotation: rot
      };
    }
    if (o.type === 'arrow' || o.type === 'line') {
      return {
        id: o.id, type: o.type, points: normalizePoints(o.points),
        stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth), rotation: rot
      };
    }
    if (o.type === 'pen') {
      var penPts = normalizePenPoints(o.points);
      if (penPts.length < 4) { return null; }   // 점 부족 획은 저장에서 제외(서버 400 예방)
      var pen = {
        id: o.id, type: 'pen', points: penPts,
        stroke: colorOrDefault(o.stroke), strokeWidth: penWidthOrDefault(o.strokeWidth), rotation: rot
      };
      var penOp = penOpacityOrNull(o.opacity);   // 형광펜 반투명 보존(불투명이면 필드 생략)
      if (penOp != null) { pen.opacity = penOp; }
      return pen;
    }
    if (o.type === 'text') {
      var txt = {
        id: o.id, type: 'text',
        x: clampCoord(o.x), y: clampCoord(o.y), w: clampDim(o.w),
        text: String(o.text || ''), size: sizeOrDefault(o.size),
        color: colorOrDefault(o.color), bold: !!o.bold,
        align: (o.align === 'center') ? 'center' : 'left', rotation: rot
      };
      var runs = sanitizeRuns(o.runs);
      if (runs) {
        txt.runs = runs;
        txt.text = runs.map(function (r) { return r.t; }).join('');   // 서버 계약: join(t)==text
        txt.color = runs[0].c; txt.bold = !!runs[0].b;
      }
      if (o.autoWidth === false) { txt.autoWidth = false; }   // fixed 폭만 명시 저장(auto=기본, 미지정)
      return txt;
    }
    return null;
  }

  /* 그림 종류 이름표(part) — 서버 계약(foms/api/drawing/wizard.py _validate_part)과 같은 닫힌 목록.
     순서 = 숫자키 1~9, 마지막 '미분류' = 0. */
  // 숫자키 1~9 = 앞 아홉, 0 = 미분류(맨 끝). 탑뷰 · 사이드뷰(2026-10-28 사용자 요청)는 숫자키 없이 종류 칸에서 고른다.
  var PART_LABELS = ['정면·내부', '정면·도어', '입체·내부', '입체·도어', '평면·상판', '서랍 단면', '부품 상세', '사진', '그림 아님', '탑뷰', '사이드뷰', '미분류'];
  function sanitizePart(p) {
    if (!p || typeof p !== 'object' || PART_LABELS.indexOf(p.label) < 0 || (p.src !== 'ai' && p.src !== 'user')) { return null; }
    var out = { label: p.label, src: p.src };
    if (PART_LABELS.indexOf(p.ai) >= 0) { out.ai = p.ai; }
    if (typeof p.conf === 'number' && p.conf >= 0 && p.conf <= 1) { out.conf = Math.round(p.conf * 1000) / 1000; }
    if (typeof p.head === 'string' && /^[A-Za-z0-9._-]{1,16}$/.test(p.head)) { out.head = p.head; }
    // arr = 자동 배치가 놓은 자리 [x, y, w, h](정수) — 지금 자리와 견줘 사람이 옮긴 거리를 잰다(서버 _validate_part 와 같은 범위)
    if (Array.isArray(p.arr) && p.arr.length === 4 && p.arr.every(function (v, i) {
      return isFiniteNum(v) && (i < 2 ? v >= -2000 && v <= 5000 : v >= 1 && v <= 5000);
    })) { out.arr = p.arr.map(function (v) { return Math.round(v); }); }
    return out;
  }

  /* 잠금(locked)·이미지 뒤집기(flipX/flipY)·종류 이름표(part) 공통 보존 — 있을 때만 필드 저장. */
  function withLockFlip(src, out) {
    if (!out) { return out; }
    if (src.locked === true) { out.locked = true; }
    if (out.type === 'image') {
      if (src.flipX === true) { out.flipX = true; }
      if (src.flipY === true) { out.flipY = true; }
      var part = sanitizePart(src.part);
      if (part) { out.part = part; }
    }
    return out;
  }
  function serializeObj(o) { return withLockFlip(o, serializeObjCore(o)); }
  function normalizeObj(o) { return withLockFlip(o, normalizeObjCore(o)); }

  function serializeForm(f) {
    f = f || {};
    var o = {};
    Object.keys(f).forEach(function (k) {
      if (k === 'checks' || k === 'layout' || k === 'cell_font') { return; }
      o[k] = (f[k] == null) ? '' : String(f[k]);
    });
    o.checks = {};
    var ck = f.checks || {};
    Object.keys(ck).forEach(function (k) { o.checks[k] = !!ck[k]; });
    o.layout = sanitizeLayout(f.layout);
    o.cell_font = sanitizeCellFont(f.cell_font);
    return o;
  }

  /** 시트 1장 → 직렬화 객체(저장·버전 스냅샷 공용). */
  function serializeSheet(s) {
    var out = {
      id: s.id, name: s.name, form: serializeForm(s.form),
      objects: (s.objects || []).map(serializeObj).filter(function (o) { return !!o; })
    };
    // 제품별 시트 승격 값(서버가 그대로 보존): 인덱스·도면탭 첨부 식별자.
    if (isFiniteNum(s.product_index) && s.product_index >= 0 && s.product_index <= 199) {
      out.product_index = Math.round(s.product_index);
    }
    if (isFiniteNum(s.attachment_id) && s.attachment_id >= 0) {
      out.attachment_id = Math.round(s.attachment_id);
    }
    if (s.presets_seeded === true) { out.presets_seeded = true; }   // 기본 프리셋 1회 배치 표시
    // 자재표 계산 칸 입력·계산 글자(설계서 §3.6). bom-calc.js 를 못 불러왔으면 받은 그대로 되돌려 보낸다.
    if (s.calc && typeof s.calc === 'object') {
      var calc = window.FomsBomCalc ? window.FomsBomCalc.sanitize(s.calc) : s.calc;
      if (calc) { out.calc = calc; }
    }
    // AI 도면팀원 검수 메모 기록(끈 메모 · 보인 메모 key — 설계서 2026-10-27 A1). 그림과 무관해 지문(sheetSig)에서 뺀다.
    if (s.review && typeof s.review === 'object') {
      var review = window.FomsReviewMemo ? window.FomsReviewMemo.sanitize(s.review) : s.review;
      if (review) { out.review = review; }
    }
    if (Array.isArray(s.checklist)) { out.checklist = s.checklist; }   // 시공 체크리스트 — 그림에 안 찍혀 지문에서도 뺀다
    return out;
  }

  /** 시트마다 지금 그림의 지문. 서버가 전달한 도면과 같은 그림인지 가려 체크리스트 위치를 보일지 정한다. */
  function taggedSigs() {
    return window.FomsSaveStatus ? window.FomsSaveStatus.taggedSigs(state.sheets) : {};
  }

  function serializeState() {
    return { v: 1, sheets: state.sheets.map(serializeSheet) };
  }

  function mergeFormDefaults(saved) {
    var base = {};
    var d = defaults || {};
    Object.keys(d).forEach(function (k) { if (k !== 'checks') { base[k] = d[k]; } });
    saved = saved || {};
    Object.keys(saved).forEach(function (k) { if (k !== 'checks' && k !== 'layout' && k !== 'cell_font') { base[k] = saved[k]; } });
    var checks = {}, dk = d.checks || {}, sk = saved.checks || {};
    CHECK_KEYS.forEach(function (k) { checks[k] = (k in sk) ? !!sk[k] : !!dk[k]; });
    base.checks = checks;
    // 협력사 주문: 예전에 저장된 'haud'/'lahom' 이 남아 있어도 서버 기본값(협력사 로고/빈칸)을 쓴다.
    if (isPartnerLogoOrder()) { base.logo = d.logo; }
    // 등록 발주사(출고 설정 '발주사 로고')가 맞으면 서버 기본값이 'orderer:<id>' 이다.
    // 예전 자동값(하우드/없음/빈칸/옛 'benissimo')이 저장돼 있어도 그 로고로 맞춘다. 라홈 · 다른 발주사를 직접 고른 값은 유지한다.
    else if (isOrdererLogo(d.logo) && isAutoLogoValue(base.logo)) { base.logo = d.logo; }
    base.layout = sanitizeLayout(saved.layout);
    base.cell_font = sanitizeCellFont(saved.cell_font);
    return base;
  }

  function isAutoLogoValue(v) { return !v || v === 'haud' || v === 'none' || v === 'benissimo'; }

  /** 저장 상태 → 런타임 객체. v1(text/image, rotation 없음)은 기본값 보충해 무손실 로드. */
  function normalizeObjCore(o) {
    var rot = num(o.rotation);
    if (o.type === 'image') {
      return {
        id: o.id || rid('o-'), type: 'image',
        x: num(o.x), y: num(o.y), w: num(o.w, 200), h: num(o.h, 150),
        key: o.key || '', natural_w: num(o.natural_w, 0), natural_h: num(o.natural_h, 0), rotation: rot
      };
    }
    if (o.type === 'rect' || o.type === 'ellipse') {
      return {
        id: o.id || rid('o-'), type: o.type,
        x: num(o.x), y: num(o.y), w: num(o.w, 80), h: num(o.h, 60),
        stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth), rotation: rot
      };
    }
    if (o.type === 'arrow' || o.type === 'line') {
      return {
        id: o.id || rid('o-'), type: o.type, points: normalizePoints(o.points),
        stroke: colorOrDefault(o.stroke), strokeWidth: strokeOrDefault(o.strokeWidth), rotation: rot
      };
    }
    if (o.type === 'pen') {
      var pen = {
        id: o.id || rid('o-'), type: 'pen', points: normalizePenPoints(o.points),
        stroke: colorOrDefault(o.stroke), strokeWidth: penWidthOrDefault(o.strokeWidth), rotation: rot
      };
      var penOp = penOpacityOrNull(o.opacity);   // 형광펜 반투명 로드 보존(누락=불투명)
      if (penOp != null) { pen.opacity = penOp; }
      return pen;
    }
    var text = {
      id: o.id || rid('o-'), type: 'text',
      x: num(o.x), y: num(o.y), w: num(o.w, 220),
      text: String(o.text || ''), size: sizeOrDefault(o.size), color: colorOrDefault(o.color),
      bold: !!o.bold, align: (o.align === 'center') ? 'center' : 'left', rotation: rot
    };
    if (o.autoWidth === false) { text.autoWidth = false; }   // fixed 폭 로드 보존(미지정=auto 기본)
    if (o.runs) { text.runs = o.runs; syncTextFromRuns(text); }   // 런 있으면 불변식 동기(text/color/bold)
    return text;
  }

  function normalizeState(st) {
    var sheets = ((st && st.sheets) || []).map(function (s) {
      var sheet = {
        id: s.id || rid('s-'),
        name: s.name || '도면',
        form: serializeForm(mergeFormDefaults(s.form)),
        objects: (s.objects || [])
          .filter(function (o) { return o && ['text', 'image', 'rect', 'ellipse', 'arrow', 'line', 'pen'].indexOf(o.type) >= 0; })
          .map(normalizeObj)
      };
      if (isFiniteNum(s.product_index)) { sheet.product_index = Math.round(s.product_index); }
      if (isFiniteNum(s.attachment_id)) { sheet.attachment_id = Math.round(s.attachment_id); }
      if (s.calc && typeof s.calc === 'object') { sheet.calc = s.calc; }
      if (s.review && typeof s.review === 'object') { sheet.review = s.review; }
      if (Array.isArray(s.checklist)) { sheet.checklist = s.checklist; }
      /* 기본 프리셋 이전에 만든 시트: 빈 시트면 한 번만 자리표를 깔고, 깔았든 안 깔았든 표시를 남겨
         지운 프리셋이 다시 열 때 되살아나지 않게 한다. 저장 권한이 없으면 건드리지 않는다. */
      if (s.presets_seeded === true) { sheet.presets_seeded = true; }
      else if (canSave) {
        if (!sheet.objects.length) { sheet.objects = seedPresetObjects(); }
        sheet.presets_seeded = true;
      }
      if (canSave) { moveBomRowTop(sheet); }
      return sheet;
    });
    // 빈 배열은 그대로 반환 — 기본 시트 자동 생성 없음(제품 클릭/+시트로만 생성).
    return { v: 1, sheets: sheets };
  }

  function load() {
    if (window.FomsSaveStatus) { window.FomsSaveStatus.setCanon(serializeSheet); }   // 전달본 지문은 저장되는 모양으로 잰다
    hydrated = false;   // 응답·렌더가 끝나기 전에는 어떤 저장도 나가지 않는다(못 불러온 상태를 서버에 쓰지 않음)
    jsonFetch(API_BASE + '/drawing-wizard', { headers: { 'Accept': 'application/json' } }).then(function (r) {
      if (r.status !== 200 || !r.data || !r.data.success || !r.data.data) {
        // 하이드레이션이 안 끝났다 → 저장은 계속 막힌다. '불러오는 중'과 '실패'를 갈라
        // 안내해야 사용자가 새로고침해야 한다는 걸 안다(예전엔 영원히 '불러오는 중'이었다).
        loadFailed = true;
        toast(serverErrorText(r, '불러오기에 실패했습니다. 새로고침해 주세요.'));
        return;
      }
      var d = r.data.data;
      var splitIds = 0;
      canSave = !!d.can_save;
      defaults = d.defaults || {};
      logoOptions = Array.isArray(d.logo_options) ? d.logo_options : [];
      renderLogoPopupOrderers();
      products = d.products || [];
      measurePhotos = d.measure_photos || [];
      customerName = d.customer_name || customerName;
      els.customer.textContent = '(' + customerName + ')';
      if (d.state && d.state.sheets && d.state.sheets.length) {
        state = normalizeState(d.state);
        baseUpdatedAt = d.state.updated_at || null;
        splitIds = window.FomsSheetIds ? window.FomsSheetIds.splitDupIds(state.sheets, newObjId) : 0;   // 시트 사이 겹친 그림 id 떼기
      } else {
        // 저장된 도면 없음 → 빈 상태(기본 시트 자동 생성 안 함). 제품 클릭/+시트로만 시트 생성.
        // 시트를 다 지우고 저장한 주문은 서버 상태(updated_at)가 남아 있다 — 그 시각을 버리면 다음 저장이
        // '다른 사용자가 먼저 저장' 409 로 막혔다(스테이징 실화면 2026-10-26). 있으면 그대로 기준으로 쓴다.
        state = { v: 1, sheets: [] };
        baseUpdatedAt = (d.state && d.state.updated_at) || null;
      }
      current = sheetFromAddress();
      resetAllHistories();
      hideSheetUndoBar();
      rememberLoadedSheets();   // 저장 상태 칩: 불러온 그대로의 그림 지문(아래 drew·쪽 번호 자동 채움 전) — 다시 열어 고친 전달본 시트를 가린다
      dirty = false;
      userDirty = false; autosaveSuspended = false; loadFailed = false;   // 새 서버 상태 위에서 다시 시작
      resumeAutosave();   // 실패로 멈췄던 자동 저장도 재로드 성공으로 풀린다
      // 저장 시트라도 지정 도면담당자의 영문명이 있으면 DREW를 그 값으로 동기화(담당자 기준 SSOT).
      if (d.drew_assignee_en) {
        var changed = false;
        state.sheets.forEach(function (s) {
          if (s.form && s.form.drew !== d.drew_assignee_en) { s.form.drew = d.drew_assignee_en; changed = true; }
        });
        // 사용자가 하지 않은 변경을 사용자 대신 서버에 써 넣지 않는다(저장 버튼은 켜되 자동저장은 하지 않는다).
        if (changed) { dirty = true; }   // 값이 실제로 바뀌면 저장 유도(dirty 표시)
      }
      // 제품별 시트의 페이지 번호가 비어있으면(과거 저장분) 제품 번호(1-base)로 자동 채움.
      // 제품 1개 주문은 번호 대신 '-'(과거 자동 채움 '1' 도 '-' 로). 사용자가 넣은 다른 값은 유지.
      (function () {
        var numbered = false;
        var single = products.length <= 1;
        state.sheets.forEach(function (s) {
          if (!s.form || !isFiniteNum(s.product_index)) { return; }
          var cur = String(s.form.page_no == null ? '' : s.form.page_no).trim();
          if (single) {
            if (cur === '' || cur === '1') { s.form.page_no = '-'; numbered = true; }
          } else if (cur === '' || cur === '-') { s.form.page_no = String(s.product_index + 1); numbered = true; }
        });
        // 사용자가 하지 않은 변경을 사용자 대신 서버에 써 넣지 않는다(저장 버튼은 켜되 자동저장은 하지 않는다).
        if (numbered) { dirty = true; }
      })();
      if (splitIds) {
        // 같은 그림이 두 시트에 있었다 — 뒤쪽 것을 새 id 로 뗐다. 지울지는 사람이 정한다(자동 저장은 하지 않고 저장만 켠다).
        dirty = true;
        toast('같은 그림이 두 시트에 있어 뒤쪽 시트의 그림 ' + splitIds + '장을 따로 떼었어요 — 필요 없으면 지워 주세요');
      }
      selectedIds = [];
      selected = null;
      setAnnoMode('select');
      applyPermissions();
      wireFormEditing();
      renderProducts();
      renderTabs();
      renderForm();
      rebuildAnno();
      updateSaveState();
      fitZoom();
      refreshPending();   // 저장된 도면(전달 대기) 미리보기 패널 초기 로드
      offerBackupRestore();   // 서버와 다른 로컬 비상 백업이 있으면 복원 배너(열람 전용이면 생략)
      hydrated = true;   // 렌더까지 끝난 뒤에만 저장 허용(성공 핸들러의 맨 마지막 문장)
      emitCore('loaded');
      warnV2Laid();
    }, function (err) { loadFailed = true; console.warn('[dws] load', err); toast('불러오기 오류 — 새로고침해 주세요.'); });
  }

  function handleConflict(cdata) {
    var name = (cdata && cdata.server_updated_by_name) || '다른 사용자';
    // 서버 배선 계약: 409 body 의 conflict_reason 은 'stale' 또는 'vanished'.
    // 'vanished' = 내가 편집하던 서버 상태가 통째로 사라졌다 — 채택할 서버 타임스탬프가 없다.
    var vanished = !!(cdata && cdata.conflict_reason === 'vanished');
    var ok = confirm(
      vanished
        ? ('서버에 저장돼 있던 도면 상태가 사라졌습니다.\n\n' +
           '[확인] 다시 불러옵니다.\n' +
           '[취소] 내 화면을 유지합니다(저장하려면 저장 버튼을 눌러야 합니다).')
        : ('다른 사용자(' + name + ')가 먼저 저장했습니다.\n\n' +
           '[확인] 서버 버전을 다시 불러옵니다.\n' +
           '[취소] 내 버전을 유지합니다(다시 저장하면 서버 내용을 덮어씁니다).')
    );
    if (ok) {
      load();
    } else {
      // 내 버전 유지 → 덮어쓰기는 사람이 저장 버튼을 눌러야만 가능(자동 저장이 조용히 서버를 덮지 못하게).
      autosaveSuspended = true;
      if (vanished) {
        // 서버 상태가 사라졌음을 사용자가 확인창으로 승인했다 → 다음 수동 저장은 '정당한 최초 저장'이다.
        // null 로 내리지 않으면 서버 가드(wizard.py 의 `elif base_updated_at:`)에 매번 걸려 수동
        // 저장까지 영원히 409 가 되고, 확인창의 '저장 버튼을 눌러 주세요' 가 거짓 약속이 된다.
        // 그 사이 다른 사람이 상태를 새로 만들었으면 base=null vs saved dict 로 409 stale 이 다시 잡는다.
        baseUpdatedAt = null;
      } else {
        baseUpdatedAt = (cdata && cdata.server_updated_at) || baseUpdatedAt;
      }
      toast('내 버전을 유지합니다. 저장하려면 저장 버튼을 눌러 주세요.');
    }
  }

  /**
   * 상태를 서버에 저장한다. Promise<boolean> 반환(true = 상태 PUT 성공).
   * @param {Object} [opts]
   * @param {boolean} [opts.auto] 자동 저장(주기 타이머)일 때 true. 이 경우
   *   (a) PNG 도면 탭 갱신 생략(수동 저장 전용), (b) 409 시 confirm 대신 1회성 경고
   *   토스트 + dirty 유지, (c) 성공 토스트 없음(저장 버튼 dirty 해제로 충분).
   * @returns {Promise<boolean>}
   */
  /* AI 도면팀원 검수 메모(설계서 2026-10-27 A1 · review-memo.js 규칙 · review-card.js 카드) — [저장] · [일괄 저장] 때
     시트를 읽어 확실한 것만 메모한다(시트 그림은 안 고친다). 지금 시트는 화면 노드로 테두리를 재고, 다른 시트는
     돌리지 않은 그림만 저장 값으로 잰다. 메모 계산이 터져도 저장은 그대로 간다. */
  function reviewCtx(live) {
    return { unsure: PART_LABELS[PART_LABELS.length - 1], border: PART_BORDER, minText: 8, bom: window.FomsBomCalc || null,
      textOf: function (o) { return partTextOf(o); },
      rectOf: function (o) {
        if (live) { return partObjRect(o); }
        return normalizeRotation(o.rotation) ? null : { x: o.x, y: o.y, w: o.w, h: o.h };
      } };
  }

  /** 시트들의 메모 → 카드 묶음. 보인 메모 key 를 sheet.review 에 적는다(저장 본문을 만들기 전에 부른다). */
  function reviewSheets(sheets) {
    var M = window.FomsReviewMemo, cs = currentSheet(), groups = [];
    if (!M || !canSave) { return groups; }
    (sheets || []).forEach(function (s) {
      if (!s) { return; }
      try {
        var memos = M.check(s, reviewCtx(s === cs)), review = M.note(s, memos);
        if (review) { s.review = review; } else { delete s.review; }
        if (memos.length) { groups.push({ sheetId: s.id, sheetName: s.name, memos: memos }); }
      } catch (e) { console.warn('[dws] review', e); }
    });
    return groups;
  }

  function showReview(groups) {
    var K = window.FomsReviewCard;
    if (!K || !groups) { return; }
    if (groups.length) { K.show(groups, { look: reviewLook, off: reviewOff }); } else { K.hide(); }
  }

  function sheetIndexById(id) {
    for (var i = 0; i < state.sheets.length; i += 1) { if (state.sheets[i].id === id) { return i; } }
    return -1;
  }

  /** [보기] — 그 시트로 가서 머리칸이면 그 칸, 자재표면 계산 칸, 그림이면 그 그림들을 고른다. */
  function reviewLook(sheetId, memo) {
    var i = sheetIndexById(sheetId);
    if (i < 0 || !memo) { return; }
    if (i !== current) { switchSheet(i); }
    if (memo.field && els.form) {
      var cell = els.form.querySelector('[data-dws-form-key="' + memo.field + '"]');
      if (cell && cell.focus) { cell.focus(); }
      return;
    }
    if (memo.rule === 'bom') {
      var calc = document.getElementById('dws-calc');   // 자재표 계산 칸(initBomPanel) — 닫혀 있을 때만 연다
      if (window.FomsBomPanel && calc && calc.hidden) { window.FomsBomPanel.toggle(); }
      return;
    }
    selectedIds = (memo.ids || []).filter(function (id) { return !!nodeById[id]; });
    if (selectedIds.length) { applySelection(); } else { deselect(); }
  }

  /** [끄기] — 그 시트에서 그 메모를 다시 띄우지 않는다(다음 자동 저장 때 같이 나간다). */
  function reviewOff(sheetId, memo) {
    var i = sheetIndexById(sheetId), M = window.FomsReviewMemo;
    if (i < 0 || !M || !canSave) { return; }
    var s = state.sheets[i], review = M.off(s, memo);
    if (review) { s.review = review; }
    markDirty();
  }

  function save(opts) {
    opts = opts || {};
    var auto = opts.auto === true;
    if (!canSave || saveInFlight) { return Promise.resolve(false); }
    if (!hydrated) {   // 못 불러온 상태를 서버에 써 넣지 않는다(로드 성공 여부로만 판정 — 내용 기반 차단 아님)
      if (!auto) {
        toast(loadFailed
          ? '불러오기에 실패했습니다. 새로고침해 다시 불러와 주세요.'
          : '도면을 불러오는 중입니다. 잠시 후 저장해 주세요.');
      }
      return Promise.resolve(false);
    }
    if (!state.sheets.length) {
      if (!auto) { toast('저장할 도면이 없습니다. 제품을 선택해 도면을 먼저 만드세요.'); }
      return Promise.resolve(false);
    }
    if (!auto) {
      // 수동 저장만 활성 편집을 커밋·blur(자동 저장은 폼 셀 포커스/캐럿을 방해하지 않음).
      if (commitActiveEdit) { commitActiveEdit(); }
      if (document.activeElement && document.activeElement.blur) { document.activeElement.blur(); }
    }
    if (window.FomsSheetIds && window.FomsSheetIds.splitDupIds(state.sheets, newObjId)) {
      rebuildAnno();   // 저장 전 한 번 더 — 겹친 그림 id 를 떼고 화면 노드도 새 id 로 다시 만든다(선택은 남은 노드만 되살린다)
    }
    saveInFlight = true;
    renderSaveStatus();   // '저장 중…'
    var sheet = currentSheet();   // 저장 시점 시트 참조(비동기 PNG 단계 동안 고정)
    var memos = auto ? null : reviewSheets([sheet]);   // 본문 전에 — 보인 메모 key 가 이 저장에 같이 실린다
    var body = { state: serializeState(), base_updated_at: baseUpdatedAt, auto: auto, sheet_sigs: taggedSigs() };
    els.saveBtn.disabled = true;
    return jsonFetch(API_BASE + '/drawing-wizard', {
      method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    }).then(function (r) {
      if (r.status === 200 && r.data && r.data.success) {
        baseUpdatedAt = (r.data.data && r.data.data.updated_at) || baseUpdatedAt;
        if (reloadIfSheetsLocked(r.data.data && r.data.data.sheet_lock)) { return false; }
        dirty = false;
        userDirty = false;
        saveFailed = false;
        lastSavedAt = new Date();
        lastSaveAuto = auto;   // 칩: 자동 저장이면 '자동 저장 HH:MM', [저장]이면 이 시트 전달본 기준
        clearBackup();   // 서버에 반영됐다 — 로컬 비상 백업은 더 필요 없다
        memoryLabelsChanged();   // 저장된 이름표를 그림 종류 기억에 맞춘다(바뀐 줄만 보낸다)
        autoConflictWarned = false;   // 저장 성공 → 다음 충돌 시 다시 1회 경고 허용
        if (!auto) {
          // 사람이 눌러 성공했다 = 서버와 맞다. 자동 저장을 다시 켠다(멈춤·억제 모두 해제).
          autosaveSuspended = false;
          resumeAutosave();
        }
        updateSaveState();
        if (auto) {
          els.saveBtn.disabled = false;
          saveInFlight = false;
          renderSaveStatus();
          return true;   // 자동 저장: PNG 도면 탭 갱신 생략, 조용히 성공
        }
        // 수동 저장: 상태 확정 후 PNG 를 도면 탭에 반영(버튼 재활성·토스트는 내부에서).
        return saveSheetPng(sheet).then(function (queued) {
          saveInFlight = false;
          renderSaveStatus();
          refreshPending();   // 전달 대기함에 새 시트 반영 → 미리보기 패널 갱신
          showReview(memos);
          return queued === true;   // 저장 창(save-send.js)이 대기함에 못 넣은 시트를 전달하지 않게
        });
      }
      els.saveBtn.disabled = false;
      saveInFlight = false;
      saveFailed = true;
      renderSaveStatus();
      if (r.status === 409) {
        if (auto) {
          // 자동 저장은 여기서 멈춘다. 예전에는 dirty 를 유지한 채 45초마다 같은 실패를
          // 무한 반복했고 토스트는 첫 1회뿐이라 사용자가 알아채지 못했다.
          stopAutosave('다른 사용자가 먼저 저장했습니다.');
          if (!autoConflictWarned) {
            autoConflictWarned = true;
            toast('자동 저장 충돌 — 다른 사용자가 저장했습니다. 수동 저장으로 확인하세요.');
          }
          // dirty 유지(이미 true) — 수동 저장으로 충돌을 확인하도록 둔다.
        } else {
          handleConflict(r.data);
        }
      } else {
        var failText = serverErrorText(r, ('저장 실패 (' + r.status + ')'));
        if (auto) {
          // 2026-09-08 주문 5193: CSRF 403 으로 자동 저장이 80여 회 연속 실패하는 동안
          // 두 사람이 2시간 그림을 그렸다. 반복 실패는 멈추고 상시 배너로 알린다.
          stopAutosave(failText);
        }
        toast(failureText('저장 실패', r), { error: true, retry: function () { save(); } });
      }
      return false;
    }, function (err) {
      els.saveBtn.disabled = false;
      saveInFlight = false;
      saveFailed = true;
      renderSaveStatus();
      console.warn('[dws] save', err);
      if (!auto) { toast(failureText('저장 실패', null), { error: true, retry: function () { save(); } }); }
      return false;
    });
  }

  /** 자동 저장 틱: 안전 조건을 모두 만족할 때만 조용히 저장(수동 저장 동작 불변). */
  function tickAutosave() {
    if (!hydrated || !userDirty || autosaveSuspended || autosaveStopped) { return; }   // 로드 완료 + 사용자 변경 + 충돌 미억제 + 실패로 멈추지 않았을 때만
    if (!dirty || !canSave || saveInFlight) { return; }
    if (!state.sheets.length) { return; }          // 빈 상태(시트 0개)는 저장 대상 없음
    if (editingTextarea || editCtx) { return; }   // 주석 텍스트 편집 중이면 보류
    if (isDrawingPen || shapeDrawActive) { return; }   // 펜·지우개 스트로크/도형 초안 진행 중이면 보류(도구 모드는 무관 — 펜 모드에서도 자동 저장)
    if (dragActive) { return; }                    // 드래그·변형 진행 중이면 보류
    save({ auto: true });
  }

  /** 합성 canvas → PNG blob(Promise). 실패 시 reject. */
  function canvasToPngBlob(cv) {
    return new Promise(function (resolve, reject) {
      cv.toBlob(function (blob) {
        if (blob) { resolve(blob); } else { reject(new Error('PNG 생성 실패')); }
      }, 'image/png');
    });
  }

  /** PNG blob 을 '전달 대기함'(sheet-png)에 POST. 성공 시 true, 실패 시 throw(집계·재시도 판단은 호출측). */
  function postSheetPngBlob(blob, sheet, sig) {
    var fd = new FormData();
    fd.append('file', blob, sheetPngFilename(sheet));
    fd.append('sheet_id', String((sheet && sheet.id) || ''));
    fd.append('sheet_name', String((sheet && sheet.name) || ''));
    if (sig && window.FomsSaveStatus) { fd.append('sig', window.FomsSaveStatus.tagSig(sig)); }   // 넣을 때 그림 지문(다시 연 창의 기준)
    return jsonFetch(API_BASE + '/drawing-wizard/sheet-png', { method: 'POST', body: fd }).then(function (r) {
      if (r.status === 200 && r.data && r.data.success && r.data.data) { return true; }
      console.warn('[dws] sheet-png', r.status, r.data);
      throw new Error('sheet-png 저장 실패');
    });
  }

  /**
   * 현재 DOM 이 반영하는 시트를 PNG 로 합성해 '전달 대기함'(structured_data.drawing_wizard.pending)에
   * 보관한다(주문 '도면' 탭 저장 아님 — 담당자 전달은 도면 작업실의 일괄 전송이 담당).
   * 같은 시트(sheet_id) 재저장 시 서버가 구 PNG를 교체한다. 추가 PUT은 하지 않는다(단일·일괄 저장 공용).
   * @param {Object} sheet 저장 시점의 시트(비동기 동안 참조 고정)
   * @param {string} [sig] 넣을 때의 그림 지문(전달 대기함 항목에 함께 남긴다)
   * @returns {Promise<true>} 실패 시 reject
   */
  function pushSheetPng(sheet, sig) {
    return withExportMode().then(canvasToPngBlob).then(function (blob) {
      return postSheetPngBlob(blob, sheet, sig);
    });
  }

  /** [저장] 뒤 지금 시트 그림을 전달 대기함에 넣고, 어느 시트를 넣었는지 이름으로 알린다(save-status.js 글).
      저장 요청 사이에 다른 시트로 옮겼으면 화면 그림이 그 시트가 아니라 찍지 않는다 — 다른 시트 그림이
      이 시트 전달본으로 들어가는 것을 막는다. 넣을 때의 그림 지문을 적어 두어 칩이 '넣은 뒤 고침'을 안다. */
  function saveSheetPng(sheet) {
    var SS = window.FomsSaveStatus;
    var name = (sheet && sheet.name) || '도면';
    var cs = currentSheet();
    if (!sheet || !cs || cs.id !== sheet.id) {
      els.saveBtn.disabled = false;
      toast((SS ? SS.queueFailToast(name) : '전달 대기함에 넣지 못했어요') +
        ' — 저장하는 사이 다른 시트로 옮겼어요. 그 시트에서 [저장]을 다시 눌러 주세요.', { error: true });
      return Promise.resolve(false);
    }
    var sig = SS ? SS.sheetSig(cs) : '';   // 화면에 그려진 시트(되돌리기로 객체가 바뀌어도 그림은 cs 다)
    return pushSheetPng(sheet, sig).then(function () {
      els.saveBtn.disabled = false;
      noteQueued(sheet, sig);
      toast(SS ? SS.queuedToast(name) : '전달 대기함에 넣었어요');
      return true;
    }, function (err) {
      els.saveBtn.disabled = false;
      console.warn('[dws] sheet-png export', err);
      toast(SS ? SS.queueFailToast(name) : '전달 대기함에 넣지 못했어요', { error: true, retry: function () { save(); } });
      return false;
    });
  }

  var IMG_SETTLE_MS = 4000;

  /** 현재 시트의 Konva 이미지 노드가 모두 로드될 때까지(또는 timeout) 대기한다.
      시트 전환 직후 이미지가 아직 로드 중이면 합성 PNG 가 빈 프레임이 되므로 배치 렌더 정합용. */
  function waitForSheetImages(timeoutMs) {
    return new Promise(function (resolve) {
      if (!konvaLayer) { resolve(); return; }
      var imgNodes = [];
      konvaLayer.find('.anno').forEach(function (n) {
        if (n.getAttr('annoType') === 'image') { imgNodes.push(n); }
      });
      if (!imgNodes.length) { resolve(); return; }
      var deadline = Date.now() + (timeoutMs || IMG_SETTLE_MS);
      (function poll() {
        var pending = imgNodes.some(function (n) { return !n.image(); });
        if (!pending || Date.now() >= deadline) { resolve(); return; }
        setTimeout(poll, 60);
      })();
    });
  }

  /**
   * 모든 시트를 순차로 PNG blob 으로 렌더하며 handler(blob, sheet, i)를 호출한다.
   * 각 시트: switchSheet → 이미지 로드 대기 → withExportMode → PNG blob → handler(Promise 가능).
   * 개별 시트 실패는 스킵·집계(전체 중단 없음). 원 시트 복귀는 호출측 책임.
   * @param {function} handler (blob, sheet, index) → Promise|void
   * @param {string} label 진행 토스트 접두어("일괄 저장" 등)
   * @returns {Promise<{ok:number, fail:string[], total:number}>}
   */
  function eachSheetToBlob(handler, label, onlyIds) {
    var picked = state.sheets.map(function (s, i) { return i; }).filter(function (i) {
      return !onlyIds || onlyIds.indexOf(state.sheets[i].id) >= 0;   // onlyIds = 저장 창이 고른 시트만(설계서 2026-11-06 §2.2)
    });
    var total = picked.length;
    var okCount = 0;
    var failNames = [];
    var chain = Promise.resolve();
    picked.forEach(function (i, n) {
      chain = chain.then(function () {
        toast(label + ' ' + (n + 1) + '/' + total + ' 처리 중…', { key: 'sheet-batch' });   // 진행 알림은 하나를 고쳐 쓴다(시트마다 쌓이지 않게)
        switchSheet(i);
        return waitForSheetImages(IMG_SETTLE_MS)
          .then(withExportMode)
          .then(canvasToPngBlob)
          .then(function (blob) { return handler(blob, state.sheets[i], i); })
          .then(function () { okCount += 1; }, function (err) {
            console.warn('[dws] eachSheetToBlob', i, err);
            failNames.push((state.sheets[i] && state.sheets[i].name) || ('시트 ' + (i + 1)));
          });
      });
    });
    return chain.then(function () {
      if (window.FomsWizardToast) { window.FomsWizardToast.drop('sheet-batch'); }   // 마무리 알림이 뜨기 전에 진행 알림을 닫는다
      return { ok: okCount, fail: failNames, total: total };
    });
  }

  /**
   * 일괄 저장(X-1): state 전체 PUT 1회 → 모든 시트를 순차로 PNG 합성해 전달 대기함에 보관.
   * PUT 은 1회만(무한루프 금지). 개별 시트 PNG 실패는 스킵·집계. 완료 후 원 시트 복귀.
   */
  function saveAll() {
    if (!canSave || saveInFlight) { return Promise.resolve(null); }
    if (!hydrated) {   // save() 와 같은 계약 — 못 불러온 상태를 서버에 써 넣지 않는다
      toast(loadFailed
        ? '불러오기에 실패했습니다. 새로고침해 다시 불러와 주세요.'
        : '도면을 불러오는 중입니다. 잠시 후 저장해 주세요.');
      return Promise.resolve(null);
    }
    if (!state.sheets.length) {
      toast('저장할 도면이 없습니다. 제품을 선택해 도면을 먼저 만드세요.');
      return Promise.resolve(null);
    }
    if (commitActiveEdit) { commitActiveEdit(); }
    if (document.activeElement && document.activeElement.blur) { document.activeElement.blur(); }
    saveInFlight = true;
    renderSaveStatus();
    var origIdx = current;
    els.saveBtn.disabled = true;
    if (els.saveAllBtn) { els.saveAllBtn.disabled = true; }
    var memos = reviewSheets(state.sheets);
    var body = { state: serializeState(), base_updated_at: baseUpdatedAt, auto: false, sheet_sigs: taggedSigs() };
    return jsonFetch(API_BASE + '/drawing-wizard', {
      method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    }).then(function (r) {
      if (!(r.status === 200 && r.data && r.data.success)) {
        saveFailed = true;
        finishSaveAll();
        if (r.status === 409) { handleConflict(r.data); }
        else { toast(failureText('일괄 저장 실패', r), { error: true, retry: saveAll }); }
        return null;
      }
      baseUpdatedAt = (r.data.data && r.data.data.updated_at) || baseUpdatedAt;
      if (reloadIfSheetsLocked(r.data.data && r.data.data.sheet_lock)) { finishSaveAll(); return null; }
      dirty = false;
      userDirty = false;
      saveFailed = false;
      lastSavedAt = new Date();
      lastSaveAuto = false;
      clearBackup();
      autoConflictWarned = false;
      updateSaveState();
      var SS = window.FomsSaveStatus, BS = window.FomsBlankSheet;
      // 그림이 없는 빈 시트는 PNG 도 전달 대기함도 만들지 않는다(blank-sheet.js, 설계서 2026-12-16-blank-drawing-sheets).
      var keepIds = BS ? BS.keep(state.sheets).map(function (s) { return s.id; }) : null;
      var blankNote = BS ? BS.skipNote(state.sheets) : '';
      // 시트마다 넣을 때의 그림 지문을 적어 둔다(칩이 시트별로 '전달 대기함 HH:MM'·'전달본 예전 것'을 가른다).
      return eachSheetToBlob(function (blob, s) {
        var sig = SS ? SS.sheetSig(s) : '';
        return postSheetPngBlob(blob, s, sig).then(function () { noteQueued(s, sig); });
      }, '일괄 저장', keepIds).then(function (res) {
        switchSheet(origIdx);
        finishSaveAll();
        refreshPending();   // 전달 대기함에 저장된 시트들 반영 → 미리보기 패널 갱신
        var msg = SS ? SS.allQueuedToast(res.ok, res.total, res.fail)
          : ('일괄 저장 · ' + res.ok + '/' + res.total + ' 시트를 전달 대기함에 넣었어요');
        if (res.fail.length) { toast(msg, { error: true, retry: saveAll }); } else if (res.total) { toast(msg); }
        if (blankNote) { toast(blankNote); }
        showReview(memos);
        return res;
      });
    }, function (err) {
      saveFailed = true;
      finishSaveAll();
      console.warn('[dws] save-all', err);
      toast(failureText('일괄 저장 실패', null), { error: true, retry: saveAll });
      return null;
    });
  }

  /** 저장 창(save-send.js) — 전달본과 달라진 다른 시트를 그려 전달 대기함에 넣는다. 상태 PUT 은 부른 쪽(save)이 이미 했다.
      끝나면 원래 시트로 돌아온다. 돌려주는 값 = {ok, fail, total}(설계서 docs/specs/2026-11-06-wizard-send-stale-sheets_SPEC.md). */
  function queueSheets(ids) {
    if (!canSave || saveInFlight || !ids || !ids.length) { return Promise.resolve({ ok: 0, fail: [], total: 0 }); }
    saveInFlight = true;
    els.saveBtn.disabled = true;
    if (els.saveAllBtn) { els.saveAllBtn.disabled = true; }
    var origIdx = current;
    var SS = window.FomsSaveStatus;
    return eachSheetToBlob(function (blob, s) {
      var sig = SS ? SS.sheetSig(s) : '';
      return postSheetPngBlob(blob, s, sig).then(function () { noteQueued(s, sig); });
    }, '바뀐 시트 넣는 중', ids).then(function (res) {
      switchSheet(origIdx);
      finishSaveAll();
      refreshPending();
      return res;
    }, function (err) {
      console.warn('[dws] queue-sheets', err);
      switchSheet(origIdx);
      finishSaveAll();
      return { ok: 0, fail: ids.slice(), total: ids.length };
    });
  }

  function finishSaveAll() {
    saveInFlight = false;
    els.saveBtn.disabled = false;
    if (els.saveAllBtn) { els.saveAllBtn.disabled = false; }
    renderSaveStatus();
  }

  /* ========================================================================
   * [7] export / transfer
   * ====================================================================== */
  function sheetPngFilename(sheet) {
    var safe = function (s) { return String(s || '').replace(/[\\/:*?"<>|\n\r]/g, '_').trim() || '무제'; };
    return '도면_' + safe(customerName) + '_' + ORDER_ID + '_' + safe((sheet || {}).name) + '.png';
  }
  /** 단일 PNG 내보내기 파일명 — 일괄 내보내기와 같은 `고객명+도면 번호.png`. */
  function exportFilename() {
    return exportSheetFilename(currentSheet(), current);
  }

  /**
   * 내보내기 합성(§3.5): 폼(html2canvas scale=2) + Konva(toCanvas pixelRatio=2)를
   * 오프스크린 2956x2080 캔버스에 순서대로 draw → 합성 canvas 반환.
   */
  function withExportMode() {
    if (commitActiveEdit) { commitActiveEdit(); }
    if (document.activeElement && document.activeElement.blur) { document.activeElement.blur(); }
    var prevZoom = zoom;
    deselect(); emitCore('export');   // 조금 뒤로 미룬 그리기를 지금 끝내게 한다
    root.classList.add('dws-exporting');
    setZoom(1);
    els.anno.style.visibility = 'hidden';
    function restore() {
      els.anno.style.visibility = '';
      root.classList.remove('dws-exporting');
      setZoom(prevZoom);
    }
    return ensureHtml2canvas().then(function () {
      return window.html2canvas(els.stage, { scale: 2, backgroundColor: '#ffffff', useCORS: true, logging: false });
    }).then(function (formCanvas) {
      var out = document.createElement('canvas');
      out.width = STAGE_W * 2;
      out.height = STAGE_H * 2;
      var ctx = out.getContext('2d');
      ctx.drawImage(formCanvas, 0, 0, out.width, out.height);
      var annoCanvas = konvaStage.toCanvas({ pixelRatio: 2 });
      ctx.drawImage(annoCanvas, 0, 0, out.width, out.height);
      restore();
      return out;
    }).catch(function (err) {
      restore();
      throw err;
    });
  }

  function exportPng() {
    closeMenus();
    if (!state.sheets.length) { toast('내보낼 도면이 없습니다.'); return; }
    withExportMode().then(function (cv) {
      cv.toBlob(function (blob) {
        if (!blob) { toast('PNG 생성에 실패했습니다.'); return; }
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url;
        a.download = exportFilename();
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
        toast('PNG를 저장했습니다.');
      }, 'image/png');
    }).catch(function (err) {
      console.warn('[dws] export png', err);
      toast('내보내기 실패: ' + ((err && err.message) || '알 수 없는 오류'));
    });
  }

  /** 파일/폴더명 안전화: `/\:*?"<>|` 및 제어문자 제거·trim, 빈 값은 '무제'. */
  function fsSafe(s) {
    return String(s == null ? '' : s).replace(/[\\/:*?"<>|\n\r\t]/g, '').trim() || '무제';
  }

  /** 오늘 날짜 MMDD(예: 7월 8일 → "0708"). 폴더명 접두에 사용. */
  function todayMMDD() {
    var d = new Date();
    return ('0' + (d.getMonth() + 1)).slice(-2) + ('0' + d.getDate()).slice(-2);
  }

  /** 내보내기 파일명: 고객명+도면 번호(예 `이시영1.png`). 도면 번호=page_no 가 숫자일 때 그 값,
      아니면(제품 1개 주문의 '-'·빈 값) 순번+1 — 도면방 PUSH 와 같은 규칙.
      .png 확장자 필수 — 없으면 Windows 가 PNG 로 인식 못 함(탐색기는 알려진 확장자를 기본 숨김). */
  function exportSheetFilename(sheet, i) {
    var form = (sheet && sheet.form) || {};
    var pageNo = String(form.page_no == null ? '' : form.page_no).trim();
    if (!/^\d+$/.test(pageNo)) { pageNo = String(i + 1); }
    return fsSafe(customerName) + fsSafe(pageNo) + '.png';
  }

  /** 일괄 내보내기 폴더명: `MMDD 고객이름`(오늘 날짜 + 1칸 공백 + 고객이름). */
  function exportFolderName() {
    return todayMMDD() + ' ' + fsSafe(customerName);
  }

  /* ---- 저장 폴더 기억(File System Access 핸들 + IndexedDB) --------------
     폴더 선택창은 브라우저가 사용자 제스처 안에서만 열어준다. 핸들 자체는 구조화 복제가
     되므로 IndexedDB 에 담아 두면 다음부터 선택창 없이 같은 폴더에 바로 쓸 수 있다.
     권한은 브라우저를 껐다 켜면 'prompt' 로 돌아가는데, 그때는 클릭 1번(허용)이면 된다. */
  var DIR_DB_NAME = 'foms-dws-export';
  var DIR_STORE = 'handles';
  var DIR_KEY = 'exportDir';
  var savedDirHandle = null;   // init 에서 미리 로드(클릭 시점에 비동기 조회를 하면 제스처가 끊긴다)

  /** 핸들 저장소 열기. IndexedDB 를 못 쓰는 환경이면 reject. */
  function openDirDb() {
    return new Promise(function (resolve, reject) {
      if (!window.indexedDB) { reject(new Error('indexedDB 미지원')); return; }
      var req = window.indexedDB.open(DIR_DB_NAME, 1);
      req.onupgradeneeded = function () {
        var db = req.result;
        if (!db.objectStoreNames.contains(DIR_STORE)) { db.createObjectStore(DIR_STORE); }
      };
      req.onsuccess = function () { resolve(req.result); };
      req.onerror = function () { reject(req.error || new Error('indexedDB 열기 실패')); };
    });
  }

  /** 저장소 트랜잭션 1회 실행(fn 이 store 를 받아 IDBRequest 반환). 실패는 reject. */
  function withDirStore(mode, fn) {
    return openDirDb().then(function (db) {
      return new Promise(function (resolve, reject) {
        var tx = db.transaction(DIR_STORE, mode);
        var req = fn(tx.objectStore(DIR_STORE));
        req.onsuccess = function () { resolve(req.result); };
        req.onerror = function () { reject(req.error || new Error('indexedDB 요청 실패')); };
        tx.oncomplete = function () { db.close(); };
      });
    });
  }

  /** 기억된 폴더 핸들을 읽어 모듈 변수·메뉴 라벨에 반영한다(없거나 실패하면 조용히 무시). */
  function loadSavedDirHandle() {
    if (typeof window.showDirectoryPicker !== 'function') { renderExportDirRow(); return; }
    withDirStore('readonly', function (store) { return store.get(DIR_KEY); })
      .then(function (handle) {
        savedDirHandle = (handle && typeof handle.getFileHandle === 'function') ? handle : null;
        renderExportDirRow();
      }, function (err) {
        console.warn('[dws] export dir load', err);
        renderExportDirRow();
      });
  }

  /** 폴더 핸들을 기억한다(실패해도 이번 내보내기는 계속 — 다음번에 다시 물어볼 뿐). */
  function rememberDirHandle(handle) {
    savedDirHandle = handle;
    renderExportDirRow();
    return withDirStore('readwrite', function (store) { return store.put(handle, DIR_KEY); })
      .catch(function (err) { console.warn('[dws] export dir save', err); });
  }

  /** 기억된 폴더를 잊는다(핸들이 무효해졌을 때). */
  function forgetDirHandle() {
    savedDirHandle = null;
    renderExportDirRow();
    return withDirStore('readwrite', function (store) { return store.delete(DIR_KEY); })
      .catch(function (err) { console.warn('[dws] export dir clear', err); });
  }

  /** 메뉴의 "저장 폴더" 줄 갱신. 폴더 저장 미지원 브라우저면 줄 자체를 숨긴다. */
  function renderExportDirRow() {
    var row = document.getElementById('dws-export-dir');
    var name = document.getElementById('dws-export-dir-name');
    var btn = document.getElementById('dws-btn-export-dir-change');
    if (!row || !name || !btn) { return; }
    if (typeof window.showDirectoryPicker !== 'function') { row.hidden = true; return; }
    row.hidden = false;
    name.textContent = savedDirHandle ? (savedDirHandle.name || '선택한 폴더') : '매번 물어봄';
    name.title = savedDirHandle
      ? ('일괄 내보내기가 이 폴더에 바로 저장합니다: ' + (savedDirHandle.name || ''))
      : '아직 지정하지 않았습니다 — 처음 내보낼 때 한 번만 고르면 기억합니다.';
    btn.textContent = savedDirHandle ? '바꾸기' : '지정';
  }

  /** 기억된 폴더의 쓰기 권한을 확인/요청한다(클릭 제스처 안에서 호출해야 한다). */
  function ensureDirPermission(handle) {
    if (!handle || typeof handle.requestPermission !== 'function') { return Promise.resolve(true); }
    return Promise.resolve(handle.requestPermission({ mode: 'readwrite' }))
      .then(function (state) { return state === 'granted'; })
      .catch(function (err) { console.warn('[dws] export dir permission', err); return false; });
  }

  /**
   * 일괄 내보내기(X-3): 모든 시트 PNG 를 로컬 폴더에 저장.
   * 기억된 폴더가 있으면 권한만 확인하고 바로 저장, 없으면 폴더 선택창을 연다.
   * File System Access API 미지원이면 개별 다운로드로 폴백.
   * 선택창·권한 요청은 사용자 제스처(버튼 클릭) 안에서 동기 진입해야 하므로 여기서 시작한다.
   */
  function exportAll() {
    closeMenus();
    if (!state.sheets.length) { toast('내보낼 도면이 없습니다.'); return; }
    if (typeof window.showDirectoryPicker !== 'function') {
      exportAllFallbackDownloads();
      return;
    }
    if (!savedDirHandle) { pickDirThenExport(); return; }
    ensureDirPermission(savedDirHandle).then(function (ok) {
      if (ok) { exportAllToDirectory(savedDirHandle); return; }
      toast('폴더 권한이 없어 다시 골라야 합니다.');
      pickDirThenExport();
    });
  }

  /** 폴더 선택창 → 기억 → 그 폴더로 내보내기. */
  function pickDirThenExport() {
    openDirectoryPicker().then(function (dirHandle) {
      if (!dirHandle) { return; }
      rememberDirHandle(dirHandle);
      exportAllToDirectory(dirHandle);
    });
  }

  /** 폴더 선택창만 연다(취소·차단은 안내 후 null). id 고정으로 지난 위치를 기억한다. */
  function openDirectoryPicker() {
    return window.showDirectoryPicker({ mode: 'readwrite', id: 'dwsExport', startIn: 'documents' })
      .catch(function (err) {
        if (err && err.name === 'AbortError') {
          // 폴더 선택 취소 또는 브라우저의 특수 폴더 차단(드라이브 루트·Windows·홈 루트·바탕화면·
          // OneDrive·다운로드) → showDirectoryPicker 는 둘 다 AbortError 로 오므로 안내를 통일한다.
          toast('폴더 선택이 취소되었거나 차단되었습니다. 바탕화면·OneDrive·시스템 폴더는 브라우저가 막습니다 — C:\\도면 같은 일반 폴더를 만들어 지정하세요.');
          return null;
        }
        console.warn('[dws] export dir picker', err);
        toast('폴더를 열지 못했습니다: ' + ((err && err.message) || '알 수 없는 오류'));
        return null;
      });
  }

  /** 메뉴의 [지정/바꾸기]: 내보내기 없이 저장 폴더만 새로 고른다. */
  function changeExportDir() {
    if (typeof window.showDirectoryPicker !== 'function') { return; }
    openDirectoryPicker().then(function (dirHandle) {
      if (!dirHandle) { return; }
      rememberDirHandle(dirHandle);
      toast('저장 폴더를 "' + (dirHandle.name || '선택한 폴더') + '"(으)로 기억했습니다.');
    });
  }

  /** 주어진 폴더 안에 `MMDD 고객이름` 서브폴더를 만들고 각 시트 PNG 를 파일로 write. */
  function exportAllToDirectory(dirHandle) {
    var origIdx = current;
    var folderName = exportFolderName();
    Promise.resolve(dirHandle.getDirectoryHandle(folderName, { create: true })).then(function (custDir) {
      return eachSheetToBlob(function (blob, sheet, i) {
        return custDir.getFileHandle(exportSheetFilename(sheet, i), { create: true })
          .then(function (fh) { return fh.createWritable(); })
          .then(function (writable) {
            return Promise.resolve(writable.write(blob)).then(function () { return writable.close(); });
          });
      }, '일괄 내보내기').then(function (res) {
        switchSheet(origIdx);
        var where = (dirHandle.name ? dirHandle.name + '\\' : '') + folderName;
        if (res.fail.length) {
          toast('일괄 내보내기 완료 · ' + res.ok + '/' + res.total + ' 성공, ' + res.fail.length + '건 실패');
        } else {
          toast('일괄 내보내기 완료 · "' + where + '" 폴더에 ' + res.total + '개 저장');
        }
      });
    }).catch(function (err) {
      switchSheet(origIdx);
      console.warn('[dws] export-all', err);
      // 기억한 폴더가 사라졌거나 권한이 끊긴 경우 — 기억을 지우고 다음번에 다시 묻는다.
      if (err && (err.name === 'NotFoundError' || err.name === 'NotAllowedError')) {
        forgetDirHandle();
        toast('기억한 폴더를 쓸 수 없습니다(이동·삭제·권한 해제). 폴더를 다시 지정하세요.');
        return;
      }
      toast('일괄 내보내기 실패: ' + ((err && err.message) || '알 수 없는 오류'));
    });
  }

  /** 미지원 브라우저 폴백: 각 시트 PNG 를 같은 파일명 규칙으로 개별 다운로드(폴더 없음). */
  function exportAllFallbackDownloads() {
    toast('이 브라우저는 폴더 저장을 지원하지 않습니다 — 개별 다운로드로 진행합니다.');
    var origIdx = current;
    eachSheetToBlob(function (blob, sheet, i) {
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = exportSheetFilename(sheet, i);
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
    }, '개별 다운로드').then(function (res) {
      switchSheet(origIdx);
      toast('개별 다운로드 완료 · ' + res.ok + '/' + res.total + '개');
    });
  }

  /* ========================================================================
   * [7b] version history (이전 버전 복원 · 전달 시점 스냅샷은 작업실 일괄 전송이 기록)
   * ====================================================================== */

  function openVersionDialog() {
    closeMenus();
    renderVersionList([{ __loading: true }]);
    if (els.versionDialog.showModal) {
      try { els.versionDialog.showModal(); } catch (_) { els.versionDialog.setAttribute('open', ''); }
    } else {
      els.versionDialog.setAttribute('open', '');
    }
    jsonFetch(API_BASE + '/drawing-wizard/versions', { headers: { 'Accept': 'application/json' } })
      .then(function (r) {
        if (r.status !== 200 || !r.data || !r.data.success || !r.data.data) {
          renderVersionList([]); toast(serverErrorText(r, '버전 목록을 불러오지 못했습니다.')); return;
        }
        renderVersionList(r.data.data.versions || []);
      }, function (err) { console.warn('[dws] versions', err); renderVersionList([]); toast('버전 목록 오류'); });
  }

  function closeVersionDialog() {
    if (els.versionDialog.close) {
      try { els.versionDialog.close(); } catch (_) { els.versionDialog.removeAttribute('open'); }
    } else {
      els.versionDialog.removeAttribute('open');
    }
  }

  /** 버전 목록 렌더(최신 우선). 라벨/시각/작성자는 textContent 로만 삽입(XSS 안전). */
  function renderVersionList(versions) {
    var list = els.versionList;
    if (!list) { return; }
    list.textContent = '';
    if (versions.length === 1 && versions[0] && versions[0].__loading) {
      var loading = document.createElement('p');
      loading.className = 'dws-version-empty';
      loading.textContent = '불러오는 중…';
      list.appendChild(loading);
      return;
    }
    if (!versions.length) {
      var empty = document.createElement('p');
      empty.className = 'dws-version-empty';
      empty.textContent = '아직 저장된 버전이 없습니다. 도면을 전달하면 버전이 기록됩니다.';
      list.appendChild(empty);
      return;
    }
    versions.slice().reverse().forEach(function (p) {
      if (!p || !p.key) { return; }
      var row = document.createElement('div');
      row.className = 'dws-version-row';
      var meta = document.createElement('div');
      meta.className = 'dws-version-meta';
      var title = document.createElement('div');
      title.className = 'dws-version-title';
      title.textContent = 'v' + (p.v || '?') + ' · ' + (p.sheet_name || '도면');
      var sub = document.createElement('div');
      sub.className = 'dws-version-sub';
      sub.textContent = (p.at || '') + (p.by_name ? (' · ' + p.by_name) : '');
      meta.appendChild(title);
      meta.appendChild(sub);
      row.appendChild(meta);
      if (canSave) {
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'dws-btn dws-version-restore';
        btn.textContent = '새 시트로 복원';
        btn.addEventListener('click', function () { restoreVersion(p); });
        row.appendChild(btn);
      }
      list.appendChild(row);
    });
  }

  /** 버전 스냅샷 내용을 새 시트로 복원(id 재발급·attachment_id/product_index 제거·전환·dirty). */
  function restoreVersion(p) {
    if (!canSave) { return; }
    if (state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.'); return; }
    jsonFetch(API_BASE + '/drawing-wizard/version-content?key=' + encodeURIComponent(p.key),
      { headers: { 'Accept': 'application/json' } })
      .then(function (r) {
        if (r.status !== 200 || !r.data || !r.data.success || !r.data.data || !r.data.data.sheet) {
          toast(serverErrorText(r, '버전 내용을 불러오지 못했습니다.')); return;
        }
        if (state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.'); return; }
        var norm = normalizeState({ v: 1, sheets: [r.data.data.sheet] });
        var sheet = norm.sheets[0];
        sheet.id = rid('s-');
        sheet.name = uniqueSheetName((String(p.sheet_name || sheet.name || '도면')).slice(0, 40) + ' (v' + (p.v || '?') + ' 복원)');
        delete sheet.attachment_id;
        delete sheet.product_index;
        (sheet.objects || []).forEach(function (o) { o.id = rid('o-'); });
        state.sheets.push(sheet);
        current = state.sheets.length - 1;
        bindSheetHistory();
        deselect();
        markDirty();
        renderTabs();
        renderForm();
        rebuildAnno();
        syncProductActive();
        closeVersionDialog();
        toast('v' + (p.v || '?') + ' 을(를) 새 시트로 복원했습니다.');
      }, function (err) { console.warn('[dws] version-content', err); toast('버전 복원 오류'); });
  }

  /* ========================================================================
   * [8] init (전역 배선)
   * ====================================================================== */
  function insertPlainText(text) {
    text = String(text || '');
    if (document.queryCommandSupported && document.queryCommandSupported('insertText')) {
      document.execCommand('insertText', false, text);
      return;
    }
    var sel = window.getSelection();
    if (!sel.rangeCount) { return; }
    var range = sel.getRangeAt(0);
    range.deleteContents();
    var node = document.createTextNode(text);
    range.insertNode(node);
    range.setStartAfter(node);
    range.collapse(true);
    sel.removeAllRanges();
    sel.addRange(range);
  }

  /* 글자 편집 중 복사한 조각의 색·굵기 — 브라우저 클립보드엔 글자만 남으므로 따로 기억한다.
     붙여넣을 때 클립보드 글자가 같으면 이 런으로 넣는다(다르면 바깥에서 복사한 글 = 플레인). */
  var styledClip = null;
  function rememberStyledSelection() {
    styledClip = null;
    var sel = window.getSelection();
    if (!sel || !sel.rangeCount) { return; }
    var holder = document.createElement('div');
    holder.style.cssText = editCtx.area.style.cssText;
    // 색 조각 안쪽만 고르면 복사본에 감싼 span 이 안 딸려 온다 → 고른 자리의 실제 색·굵기를 바깥 틀에 입힌다.
    var anc = sel.getRangeAt(0).commonAncestorContainer;
    var cs = window.getComputedStyle(anc.nodeType === 1 ? anc : anc.parentNode);
    holder.style.color = cs.color; holder.style.fontWeight = cs.fontWeight;
    holder.style.position = 'fixed'; holder.style.left = '-9999px'; holder.style.top = '0';
    holder.appendChild(sel.getRangeAt(0).cloneContents());
    document.body.appendChild(holder);
    var runs = extractRuns(holder);
    document.body.removeChild(holder);
    styledClip = { text: String(sel), runs: runs };
  }
  function insertStyledRuns(runs) {
    var esc = function (s) { return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;'); };
    var html = runs.map(function (r) {
      if (r.t === '\n') { return '<br>'; }
      return '<span style="color:' + colorOrDefault(r.c) + ';font-weight:' + (r.b ? '700' : '400') + '">' +
        esc(r.t).replace(/\n/g, '<br>') + '</span>';
    }).join('');
    try { document.execCommand('insertHTML', false, html); } catch (_) { insertPlainText(runs.map(function (r) { return r.t; }).join('')); }
  }

  function wireStatic() {
    // 앱바 나가기(항상 노출 — 편집 권한 무관, 열람 전용도 복귀 가능)
    var exitBtn = document.getElementById('dws-btn-exit');
    if (exitBtn) { exitBtn.addEventListener('click', exitWizard); }
    // 앱바 편집 버튼
    document.getElementById('dws-btn-autofill').addEventListener('click', autofill);
    var arrangeBtn = document.getElementById('dws-btn-arrange');
    if (arrangeBtn) { arrangeBtn.addEventListener('click', function () { autoArrangeImages(false); }); }
    initBomPanel();
    wireAutofillDialog();
    document.getElementById('dws-btn-select').addEventListener('click', function () {
      setAnnoMode('select');
    });
    document.getElementById('dws-btn-add-text').addEventListener('click', function () {
      setAnnoMode(annoMode === 'text' ? 'select' : 'text');
    });
    document.getElementById('dws-btn-undo').addEventListener('click', undo);
    document.getElementById('dws-btn-redo').addEventListener('click', redo);
    els.saveBtn.addEventListener('click', function () { if (!openSaveSend('one')) { save(); } });
    if (els.saveAllBtn) { els.saveAllBtn.addEventListener('click', function () { if (!openSaveSend('all')) { saveAll(); } }); }
    if (els.restoreBtn) { els.restoreBtn.addEventListener('click', restoreBackup); }
    if (els.restoreDiscardBtn) { els.restoreDiscardBtn.addEventListener('click', discardBackup); }
    if (els.roomPushBtn) { els.roomPushBtn.addEventListener('click', pushDrawingRoom); }

    // 빈 상태 오버레이 — "빈 시트 추가"(제품 없는 주문 대비). addSheet 는 defaults 로 시트 생성.
    if (els.emptyAdd) { els.emptyAdd.addEventListener('click', function () { addSheet(); }); }

    // 좌측 제품 리스트 패널 접기/펼치기
    if (els.productToggle) { els.productToggle.addEventListener('click', toggleProducts); }
    // 좁은 화면 드로어(햄버거) 토글 + 백드롭 탭 닫기 (__DWS_BOUND 스코프라 1회만 바인딩)
    if (els.panelBtn) { els.panelBtn.addEventListener('click', toggleDrawer); }
    if (els.productsBackdrop) { els.productsBackdrop.addEventListener('click', closeDrawer); }
    // 실측 사진 섹션 접기/펼치기
    if (els.photosToggle) { els.photosToggle.addEventListener('click', togglePhotos); }
    // 저장된 도면(전달 대기) 섹션 접기/펼치기 + 썸네일 라이트박스 닫기(닫기 버튼·배경 클릭)
    if (els.pendingToggle) { els.pendingToggle.addEventListener('click', togglePending); }
    // 캔버스 우측상단 '저장분 삭제' — 현재 시트의 전달 대기 도면 삭제(가시성은 updateDeleteSavedBtn 관리)
    if (els.delSavedBtn) {
      els.delSavedBtn.addEventListener('click', function () {
        var cs = currentSheet();
        if (!cs) { return; }
        if (!confirmDeleteQueued(cs.name)) { return; }
        deletePending(cs.id);
      });
    }
    if (els.lightboxClose) { els.lightboxClose.addEventListener('click', closeLightbox); }
    if (els.helpBtn) { els.helpBtn.addEventListener('click', openHelp); }
    if (els.helpClose) { els.helpClose.addEventListener('click', closeHelp); }
    if (els.help) {
      els.help.addEventListener('click', function (e) { if (e.target === els.help) { closeHelp(); } });
    }
    if (els.lightbox) {
      els.lightbox.addEventListener('click', function (e) { if (e.target === els.lightbox) { closeLightbox(); } });
    }

    // 프리셋 메뉴 (기본 4개 + 사용자 프리셋 동적 렌더; 항목 배선은 renderPresetMenu 내부)
    var presetBtn = document.getElementById('dws-btn-preset');
    presetBtn.addEventListener('click', function (e) { e.stopPropagation(); toggleMenu(els.presetMenu); });
    renderPresetMenu();

    // 도형 메뉴 → 그리기 모드 진입
    var shapeBtn = document.getElementById('dws-btn-shape');
    shapeBtn.addEventListener('click', function (e) { e.stopPropagation(); toggleMenu(els.shapeMenu); });
    Array.prototype.forEach.call(els.shapeMenu.querySelectorAll('[data-shape]'), function (b) {
      b.addEventListener('click', function () { closeMenus(); setAnnoMode(b.getAttribute('data-shape')); });
    });

    // 펜(프리핸드) 도구 + 팔레트(펜/형광펜 토글·색·굵기) — 토글 진입, 팔레트는 펜 모드일 때만 노출.
    var penBtn = document.getElementById('dws-btn-pen');
    if (penBtn) { penBtn.addEventListener('click', function () { closeMenus(); setAnnoMode(annoMode === 'pen' ? 'select' : 'pen'); }); }
    if (els.penPalette) {
      Array.prototype.forEach.call(els.penPalette.querySelectorAll('[data-pen-mode]'), function (b) {
        b.addEventListener('click', function () { setPenMode(b.getAttribute('data-pen-mode')); });
      });
      Array.prototype.forEach.call(els.penPalette.querySelectorAll('[data-pen-color]'), function (b) {
        b.addEventListener('click', function () { setPenColor(b.getAttribute('data-pen-color')); });
      });
      Array.prototype.forEach.call(els.penPalette.querySelectorAll('[data-pen-width]'), function (b) {
        b.addEventListener('click', function () { setPenWidth(parseInt(b.getAttribute('data-pen-width'), 10)); });
      });
      Array.prototype.forEach.call(els.penPalette.querySelectorAll('[data-hi-color]'), function (b) {
        b.addEventListener('click', function () { setHiColor(b.getAttribute('data-hi-color')); });
      });
      Array.prototype.forEach.call(els.penPalette.querySelectorAll('[data-hi-width]'), function (b) {
        b.addEventListener('click', function () { setHiWidth(parseInt(b.getAttribute('data-hi-width'), 10)); });
      });
    }

    // 지우개 도구 — 토글 진입(획/주석 통째 삭제). 팔레트·미니툴바 없음(세그 active 로 표시).
    var eraserBtn = document.getElementById('dws-btn-eraser');
    if (eraserBtn) { eraserBtn.addEventListener('click', function () { closeMenus(); setAnnoMode(annoMode === 'eraser' ? 'select' : 'eraser'); }); }

    // 이미지 파일 선택
    els.fileInput.addEventListener('change', function () {
      addImagesFromFiles(els.fileInput.files);   // multiple — 고른 장수만큼 cascade 배치
      els.fileInput.value = '';
    });

    // 줌
    document.getElementById('dws-btn-zoom-fit').addEventListener('click', fitZoom);
    els.zoomRange.addEventListener('input', function () { setZoom((parseInt(els.zoomRange.value, 10) || 100) / 100); });

    // 표 글자 크기(A− / A+)
    if (els.fontDecBtn) { els.fontDecBtn.addEventListener('click', function () { bumpCellFont(-1); }); }
    if (els.fontIncBtn) { els.fontIncBtn.addEventListener('click', function () { bumpCellFont(1); }); }
    if (els.tableResetBtn) { els.tableResetBtn.addEventListener('click', resetTableLayout); }

    // 내보내기 메뉴
    var exportBtn = document.getElementById('dws-btn-export');
    exportBtn.addEventListener('click', function (e) { e.stopPropagation(); toggleMenu(els.exportMenu); });
    document.getElementById('dws-btn-export-png').addEventListener('click', exportPng);
    var exportAllBtn = document.getElementById('dws-btn-export-all');
    if (exportAllBtn) { exportAllBtn.addEventListener('click', exportAll); }
    var exportDirBtn = document.getElementById('dws-btn-export-dir-change');
    if (exportDirBtn) { exportDirBtn.addEventListener('click', changeExportDir); }
    document.getElementById('dws-btn-version-history').addEventListener('click', openVersionDialog);

    // 앱바 '도구 ▾' — 좁은 폭에서 자동 채움·자동 배치·자재표 계산(더 좁으면 표 글자·맞춤)을 묶은 메뉴.
    // 항목은 원래 단추를 눌러 주므로 위 배선·잠금(applyPermissions)·계산 칸 aria-expanded 가 그대로 산다.
    if (window.FomsWizardChrome) { window.FomsWizardChrome.initToolsMenu({ toggleMenu: toggleMenu, closeMenus: closeMenus }); }
    // 앱바 메뉴 Esc 닫기·옆으로 미는 줄에서 단추 아래에 열기·도구 이름은 남는 자리만큼(wizard-appbar.js)
    if (window.FomsWizardAppbar) { window.FomsWizardAppbar.init({ closeMenus: closeMenus }); }

    // 미니 툴바 — 텍스트 (편집 중이면 선택범위/전체에 실시간 적용, 아니면 선택 객체 통일)
    // 편집 중 미니바 버튼 클릭이 오버레이 포커스/선택을 뺏지 않도록 mousedown 기본동작 차단
    // (크기 select 는 드롭다운을 열어야 하므로 예외 — blur relatedTarget 로 커밋만 억제).
    els.mt.addEventListener('mousedown', function (e) {
      if (!editCtx) { return; }
      if (e.target === els.mtSize || els.mtSize.contains(e.target)) { return; }
      e.preventDefault();
    });
    els.mtSize.addEventListener('change', function () {
      var size = parseInt(els.mtSize.value, 10);
      savePreferredTextSize(size);
      if (editCtx) { setEditFontSize(size); } else { updateSelectedText({ size: size }); }
    });
    Array.prototype.forEach.call(els.mtText.querySelectorAll('.dws-swatch'), function (sw) {
      sw.addEventListener('click', function () {
        var color = sw.getAttribute('data-color');
        if (editCtx) { applyEditColor(color); } else { updateSelectedText({ color: color }); }
      });
    });
    els.mtBold.addEventListener('click', function () {
      if (editCtx) { applyEditBold(); return; }
      var o = findObj(selected); if (o && o.type === 'text') { updateSelectedText({ bold: !o.bold }); }
    });
    els.mtAlign.addEventListener('click', function () {
      if (editCtx) { setEditAlign(editCtx.align === 'center' ? 'left' : 'center'); return; }
      var o = findObj(selected); if (o && o.type === 'text') { updateSelectedText({ align: o.align === 'center' ? 'left' : 'center' }); }
    });
    document.getElementById('dws-mt-del-text').addEventListener('click', function () {
      // 자리표 편집 중 삭제 = 오버레이를 비우고 커밋(빈 텍스트 커밋이 객체를 지운다).
      if (editCtx && editCtx.placeholder && commitActiveEdit) { editCtx.area.textContent = ''; commitActiveEdit(); return; }
      deleteSelected();
    });

    // 미니 툴바 — 텍스트 편집 중 프리셋 삽입 드롭다운(편집 중에만 노출: CSS .dws-mt-editing)
    // 미니바 mousedown 이 preventDefault(위 els.mt 핸들러) → 버튼/항목 클릭에도 오버레이 포커스 유지.
    if (els.mtPresetBtn && els.mtPresetMenu) {
      els.mtPresetBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        var willShow = els.mtPresetMenu.hidden;
        closeMenus();
        if (willShow) { renderEditPresetMenu(); els.mtPresetMenu.hidden = false; }
      });
    }

    // 미니 툴바 — 이미지
    els.mtRatio.addEventListener('click', function () {
      imageRatioLock = !imageRatioLock;
      if (transformer && selected && nodeById[selected] && nodeById[selected].getAttr('annoType') === 'image') {
        transformer.keepRatio(imageRatioLock);
        konvaLayer.batchDraw();
      }
      syncImageToolbar();
    });
    document.getElementById('dws-mt-del-image').addEventListener('click', deleteSelected);
    initPartSelect();
    if (els.mtTrim) { els.mtTrim.addEventListener('click', trimSelectedImage); }
    if (els.mtFlipX) { els.mtFlipX.addEventListener('click', function () { flipSelectedImage('flipX'); }); }
    if (els.mtFlipY) { els.mtFlipY.addEventListener('click', function () { flipSelectedImage('flipY'); }); }
    // 미니 툴바 — 잠금 / 스포이트(텍스트·이미지·도형 공용)
    els.mtLockBtns.forEach(function (b) { b.addEventListener('click', toggleLockSelected); });
    els.mtEyedropBtns.forEach(function (b) {
      b.addEventListener('click', function () { if (eyedropArmed) { cancelEyedrop(); } else { armEyedrop(); } });
    });

    // 미니 툴바 — 도형
    Array.prototype.forEach.call(els.mtShape.querySelectorAll('.dws-swatch'), function (sw) {
      sw.addEventListener('click', function () { updateSelectedShape({ stroke: sw.getAttribute('data-shape-color') }); });
    });
    els.mtStroke.addEventListener('change', function () { updateSelectedShape({ strokeWidth: parseInt(els.mtStroke.value, 10) }); });
    document.getElementById('dws-mt-del-shape').addEventListener('click', deleteSelected);

    // 정렬 툴바(다중 선택) — 6종 정렬 버튼
    if (els.alignToolbar) {
      Array.prototype.forEach.call(els.alignToolbar.querySelectorAll('[data-align]'), function (b) {
        b.addEventListener('click', function () { alignSelected(b.getAttribute('data-align')); });
      });
    }

    // 로고 팝업
    els.logoPopup.addEventListener('click', function (e) {
      var b = e.target.closest ? e.target.closest('[data-logo]') : null;
      if (!b) { return; }
      e.stopPropagation(); setLogo(b.getAttribute('data-logo')); hideLogoPopup();
    });

    // 버전 이력 다이얼로그
    document.getElementById('dws-version-close').addEventListener('click', closeVersionDialog);

    // 문서 레벨: 메뉴/팝업 바깥 클릭 닫기
    document.addEventListener('click', function (e) {
      if (!e.target.closest('.dws-dropdown')) { closeMenus(); }
      if (Date.now() < suppressLogoHideUntil) {
        /* 로고 셀 열림 제스처의 같은 native click만 무시(이후 바깥 클릭은 정상 닫힘) */
      } else if (!e.target.closest('#dws-logo-popup') && !e.target.closest('#dws-logo-cell')) {
        hideLogoPopup();
      }
    });

    // 문서 레벨 붙여넣기: 폼 셀 편집 중이면 plain text, 텍스트 편집 중이면 기본, 아니면 클립보드 이미지 업로드
    document.addEventListener('paste', function (e) {
      if (!canSave) { return; }
      var ae = document.activeElement;
      if (ae && (ae.tagName === 'TEXTAREA' || ae.tagName === 'INPUT')) { return; }
      var cd = e.clipboardData || window.clipboardData;
      if (!cd) { return; }
      if (ae && ae.isContentEditable) {
        e.preventDefault();
        var ptext = cd.getData('text/plain');
        if (editCtx && ae === editCtx.area && styledClip && styledClip.text === ptext) {
          insertStyledRuns(styledClip.runs);   // 편집 중 복사한 글자 = 고른 색·굵기 그대로
        } else {
          insertPlainText(ptext);
        }
        if (ae.getAttribute && ae.getAttribute('data-dws-form-key')) {
          if (!ae._dwsPushed) { recordUndo(); ae._dwsPushed = true; }
          syncEditable(ae);
        }
        return;
      }
      var items = cd.items || [];
      var blobs = [];
      for (var i = 0; i < items.length; i++) {
        if (items[i].kind === 'file' && items[i].type && items[i].type.indexOf('image') === 0) {
          var blob = items[i].getAsFile();
          if (blob) { blobs.push(blob); }
        }
      }
      /* 일부 브라우저는 items 대신 files 만 채운다(복사 원본에 따라) — 폴백. */
      if (!blobs.length && cd.files && cd.files.length) {
        for (var j = 0; j < cd.files.length; j++) {
          var cf = cd.files[j];
          if (cf && cf.type && cf.type.indexOf('image') === 0) { blobs.push(cf); }
        }
      }
      if (isOwnClip(cd)) { e.preventDefault(); pasteClipObjects(); return; }
      if (blobs.length) { e.preventDefault(); addImagesFromFiles(blobs); return; }
      var ptxt = cd.getData('text/plain');
      if (ptxt && ptxt.trim()) { e.preventDefault(); pastePlainTextAsObject(ptxt); }
    });

    // 캔버스 객체 복사/잘라내기 — 글자 편집 중이거나 화면 글자를 드래그 선택했으면 브라우저 기본.
    function onCopyCut(e, isCut) {
      if (editCtx && selectionInside(editCtx.area)) { rememberStyledSelection(); return; }
      if (!selectedIds.length) { return; }
      var ae = document.activeElement;
      if (ae && (ae.isContentEditable || ae.tagName === 'TEXTAREA' || ae.tagName === 'INPUT')) { return; }
      var sel = window.getSelection && window.getSelection();
      if (sel && !sel.isCollapsed && String(sel).trim()) { return; }
      var cd = e.clipboardData;
      if (!cd) { return; }
      if (!copySelectedToClip(cd)) { return; }
      e.preventDefault();
      if (isCut) { deleteSelected(); }
    }
    document.addEventListener('copy', function (e) { onCopyCut(e, false); });
    document.addEventListener('cut', function (e) { if (canSave) { onCopyCut(e, true); } });

    // 키보드: 저장 / undo·redo / 삭제 / 화살표 이동 / Esc
    document.addEventListener('keydown', function (e) {
      // 라이트박스 열림 시: ESC 로 닫고 다른 단축키는 모달 우선으로 무시.
      if (els.lightbox && !els.lightbox.hidden) {
        if (e.key === 'Escape') { e.preventDefault(); closeLightbox(); }
        return;
      }
      // 단축키 도움말 열림 시: Esc 로 닫고 다른 단축키는 무시.
      if (isHelpOpen()) {
        if (e.key === 'Escape') { e.preventDefault(); closeHelp(); }
        return;
      }
      // 모달 창이 열려 있으면 뒤 캔버스 단축키는 받지 않는다 — Ctrl+S 저장만 통과(규칙 창은 자기가 막고 안내, 실화면 QA V1).
      if (modalDialogOpen() && !((e.ctrlKey || e.metaKey) && (e.key === 's' || e.key === 'S'))) { return; }
      var ae = document.activeElement;
      var editing = !!(ae && (ae.isContentEditable || ae.tagName === 'TEXTAREA' || ae.tagName === 'INPUT' || ae.tagName === 'SELECT'));
      var meta = e.ctrlKey || e.metaKey;
      if (meta && (e.key === 's' || e.key === 'S')) { e.preventDefault(); save(); return; }
      if (editing) { return; }
      // '?'(Shift+/) = 단축키 도움말
      if (!meta && !e.altKey && (e.key === '?' || (e.shiftKey && e.code === 'Slash'))) {
        e.preventDefault(); openHelp(); return;
      }
      /* 줌 단축키: Ctrl+0 화면 폭 맞춤 · Ctrl+1 100% · Ctrl+=/Ctrl+- 확대/축소(브라우저 페이지 줌 대신). */
      if (meta && !e.altKey) {
        if (e.key === '0' || e.code === 'Digit0' || e.code === 'Numpad0') { e.preventDefault(); fitZoom(); return; }
        if (e.key === '1' || e.code === 'Digit1' || e.code === 'Numpad1') { e.preventDefault(); setZoom(1); return; }
        if (e.key === '=' || e.key === '+' || e.code === 'Equal' || e.code === 'NumpadAdd') { e.preventDefault(); zoomByStep(0.1); return; }
        if (e.key === '-' || e.key === '_' || e.code === 'Minus' || e.code === 'NumpadSubtract') { e.preventDefault(); zoomByStep(-0.1); return; }
      }
      if (e.key === 'Escape') {
        if (eyedropArmed) { cancelEyedrop(); return; }   // 스포이트 대기 중이면 취소만
        if (annoMode !== 'select') { setAnnoMode('select'); } else { deselect(); }
        return;
      }
      // Ctrl/Cmd+L = 선택 잠금 토글, Ctrl/Cmd+Shift+L·Ctrl+Alt+L = 이 시트 전체 잠금 해제(한글 자판은 code 기준)
      if (canSave && meta && (e.key === 'l' || e.key === 'L' || e.code === 'KeyL')) {
        e.preventDefault();
        if (e.shiftKey || e.altKey) { unlockAllOnSheet(); } else { toggleLockSelected(); }
        return;
      }
      /* 'T' 단축키(수정자 없음, 한글 자판은 code 기준): 텍스트 모드 무장.
         Ctrl+T는 Chrome 예약 단축키라 웹페이지가 가로챌 수 없어 무수정자 T로 대체. */
      if (canSave && !meta && !e.altKey && (e.key === 't' || e.key === 'T' || e.code === 'KeyT')) {
        e.preventDefault();
        setAnnoMode('text');
        return;
      }
      if (meta && (e.key === 'z' || e.key === 'Z')) { e.preventDefault(); if (e.shiftKey) { redo(); } else { undo(); } return; }
      if (meta && (e.key === 'y' || e.key === 'Y')) { e.preventDefault(); redo(); return; }
      /* 포토샵식 단축키 A: Ctrl+A 전체 선택 · Ctrl+D 선택 해제 · Ctrl+J 제자리 복제 ·
         Ctrl+]/[ 한 층 앞/뒤 · Ctrl+Shift+]/[ 맨 앞/맨 뒤. 한글 자판은 code 기준으로 함께 본다.
         Ctrl+D(북마크)·Ctrl+J(다운로드) 브라우저 기본 동작은 막는다. */
      if (meta && !e.altKey && (e.key === 'a' || e.key === 'A' || e.code === 'KeyA')) {
        e.preventDefault(); selectAllOnSheet(); return;
      }
      if (meta && !e.altKey && (e.key === 'd' || e.key === 'D' || e.code === 'KeyD')) {
        e.preventDefault(); deselect(); return;
      }
      if (meta && !e.altKey && (e.key === 'j' || e.key === 'J' || e.code === 'KeyJ')) {
        e.preventDefault(); if (canSave) { duplicateSelectedInPlace(); } return;
      }
      if (meta && !e.altKey && (e.code === 'BracketRight' || e.code === 'BracketLeft' || e.key === ']' || e.key === '[' || e.key === '}' || e.key === '{')) {
        e.preventDefault();
        if (!canSave) { return; }
        var fwd = (e.code === 'BracketRight' || e.key === ']' || e.key === '}');
        reorderSelected(fwd ? (e.shiftKey ? 'front' : 'up') : (e.shiftKey ? 'back' : 'down'));
        return;
      }
      /* 그림 종류 단축키(수정자 없음): 1~9 = 종류 목록 순서, 0 = 미분류.
         여러 장을 골랐으면 고른 그림 전부에 같은 종류(되돌리기 한 번, 글자·도형은 건너뜀).
         글자를 치다 섞인 숫자와 Ctrl+A 전체 선택 그대로의 숫자는 받지 않는다(partDigitBlocked — 사용성 재평가 QA3). */
      if (canSave && !meta && !e.altKey && selected && /^(Digit|Numpad)[0-9]$/.test(e.code)) {
        var digit = parseInt(e.code.slice(-1), 10);
        var digitLabel = PART_LABELS[digit === 0 ? PART_LABELS.length - 1 : digit - 1];
        var partObj = findObj(selected);
        if (partDigitBlocked(e)) { return; }
        if (selectedIds.length <= 1 && partObj && partObj.type === 'image') {
          e.preventDefault();
          setPartLabel(partObj.id, digitLabel);
          return;
        }
        if (selectedIds.length > 1 && !e.repeat && setPartLabelMany(selectedIds.slice(), digitLabel)) { e.preventDefault(); return; }
      }
      /* Enter(그림 하나를 골랐을 때) = AI 짐작이 맞음 → 사람 확인으로 굳힌다(다음 AI 학습 자료).
         글자 편집 중(위 editing)·단추나 링크에 초점이 있으면 원래 Enter 동작 그대로, 한글 조합 중·꾹 누름 반복은 건드리지 않는다. */
      if (canSave && e.key === 'Enter' && !e.repeat && !meta && !e.altKey && !e.shiftKey && !e.isComposing && e.keyCode !== 229 &&
          selected && selectedIds.length === 1 && !(ae && ae !== document.body && /^(BUTTON|A|SUMMARY)$/.test(ae.tagName)) &&
          !partTyping()) {   // 글자를 치다 누른 Enter 는 '맞음'이 아니다(재평가 QA3)
        var okObj = findObj(selected);
        if (okObj && okObj.type === 'image') { e.preventDefault(); confirmPartLabel(okObj.id); return; }
      }
      /* 도구 단축키(수정자 없음): V 선택 · U 도형 · P 펜 · E 지우개 · I 이미지 추가.
         버튼과 같은 동작이 되도록 버튼 click 을 그대로 부른다. */
      if (canSave && !meta && !e.altKey) {
        var toolBtnId = null;
        if (e.key === 'v' || e.key === 'V' || e.code === 'KeyV') { toolBtnId = 'dws-btn-select'; }
        else if (e.key === 'u' || e.key === 'U' || e.code === 'KeyU') { toolBtnId = 'dws-btn-shape'; }
        else if (e.key === 'p' || e.key === 'P' || e.code === 'KeyP') { toolBtnId = 'dws-btn-pen'; }
        else if (e.key === 'e' || e.key === 'E' || e.code === 'KeyE') { toolBtnId = 'dws-btn-eraser'; }
        else if (e.key === 'i' || e.key === 'I' || e.code === 'KeyI') { toolBtnId = 'dws-file-input'; }
        if (toolBtnId) {
          var toolBtn = document.getElementById(toolBtnId);
          if (toolBtn && !toolBtn.disabled) { e.preventDefault(); toolBtn.click(); }
          return;
        }
      }
      if (!selectedIds.length) { return; }
      if (e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); deleteSelected(); return; }
      var step = e.shiftKey ? 10 : 1, dx = 0, dy = 0;
      if (e.key === 'ArrowLeft') { dx = -step; }
      else if (e.key === 'ArrowRight') { dx = step; }
      else if (e.key === 'ArrowUp') { dy = -step; }
      else if (e.key === 'ArrowDown') { dy = step; }
      else { return; }
      e.preventDefault();
      var now = Date.now();
      if (now - lastArrowUndoTs > 500) { recordUndo(); }
      lastArrowUndoTs = now;
      // 단일·다중 공용: 선택 전체를 같은 델타로 이동.
      selectedIds.forEach(function (id) { var o = findObj(id); if (o && !o.locked) { moveObjectBy(o, dx, dy); } });
      markDirty();
      if (isMultiSelect() && transformer) { transformer.forceUpdate(); }
      positionMiniToolbar();
      positionAlignToolbar();
    });

    // 스크롤/리사이즈 시 미니툴바/정렬툴바 위치 갱신
    els.canvas.addEventListener('scroll', function () { positionMiniToolbar(); positionAlignToolbar(); });
    window.addEventListener('resize', function () { positionMiniToolbar(); positionAlignToolbar(); });
    // 계산 칸을 열고 닫거나 제품 목록을 접어 캔버스 폭이 바뀔 때도(창 크기는 그대로) 막대를 보이는 캔버스 안으로 다시 놓는다.
    if (window.FomsWizardChrome) {
      window.FomsWizardChrome.watchLayout(function () { positionMiniToolbar(); positionAlignToolbar(); },
        els.canvas, [document.getElementById('dws-calc')]);
    }

    /* Space+드래그 캔버스 팬(포토샵 hand tool 감각) — els.canvas 스크롤 뷰포트 조작.
       Space 를 홀드한 동안만 드래그가 팬으로 소비된다. capture 단계 mousedown 으로
       Konva 컨테이너(선택/러버밴드/객체드래그)보다 먼저 가로채고, Space 홀드가 아니면
       아무것도 안 하므로 기존 마퀴/객체드래그/텍스트생성(Ctrl/Cmd+클릭)과 무충돌.
       폼 셀/텍스트 편집 중 Space 는 절대 가로채지 않는다(정상 입력). */
    (function wirePan() {
      var panning = false;
      var spaceHeld = false;
      var startX = 0, startY = 0, startScrollLeft = 0, startScrollTop = 0;
      function isSpaceKey(e) { return e.code === 'Space' || e.key === ' ' || e.key === 'Spacebar'; }
      function onPanMove(e) {
        if (!panning) { return; }
        // 드래그 방향으로 내용이 따라오는 hand tool 감각(범위 밖이면 브라우저가 clamp).
        els.canvas.scrollLeft = startScrollLeft - (e.clientX - startX);
        els.canvas.scrollTop = startScrollTop - (e.clientY - startY);
        e.preventDefault();
      }
      function onPanUp() {
        if (!panning) { return; }
        panning = false;
        window.removeEventListener('mousemove', onPanMove, true);
        window.removeEventListener('mouseup', onPanUp, true);
        els.canvas.classList.remove('dws-panning');
      }
      // capture=true 필수: 버블 단계면 Konva 가 이미 처리해 stopPropagation 이 무효.
      els.canvas.addEventListener('mousedown', function (e) {
        if (!spaceHeld) { return; }           // Space 홀드 없으면 기존 선택/러버밴드/객체드래그 그대로
        e.preventDefault();                   // 텍스트 선택 억제
        e.stopPropagation();                  // Konva 로 전파 차단(선택/러버밴드/객체드래그 미발동)
        panning = true;
        startX = e.clientX; startY = e.clientY;
        startScrollLeft = els.canvas.scrollLeft; startScrollTop = els.canvas.scrollTop;
        els.canvas.classList.add('dws-panning');
        window.addEventListener('mousemove', onPanMove, true);
        window.addEventListener('mouseup', onPanUp, true);
      }, true);

      // Space 홀드 동안 grab 커서(팬 준비). 편집 중이면 폼 입력이 정상 통과하도록 무시.
      window.addEventListener('keydown', function (e) {
        if (!isSpaceKey(e)) { return; }
        var ae = document.activeElement;
        var editing = !!(ae && (ae.isContentEditable || ae.tagName === 'TEXTAREA' || ae.tagName === 'INPUT' || ae.tagName === 'SELECT'));
        if (editing) { return; }              // 폼 셀/텍스트 편집 중 Space 는 정상 입력(가로채지 않음)
        spaceHeld = true;
        e.preventDefault();                   // 페이지 스크롤/포커스 버튼 트리거 방지
        els.canvas.classList.add('dws-pan-ready');
      });
      window.addEventListener('keyup', function (e) {
        if (!isSpaceKey(e)) { return; }
        spaceHeld = false;
        els.canvas.classList.remove('dws-pan-ready');
        onPanUp();                            // 진행 중 팬 종료
      });
      // 창 blur 시 spaceHeld·커서 잔류 방지(Space 뗀 이벤트를 놓친 경우 대비).
      window.addEventListener('blur', function () {
        spaceHeld = false;
        els.canvas.classList.remove('dws-pan-ready');
        onPanUp();
      });
    })();

    /* Alt+휠 = 도면 확대/축소. 일반 휠(Alt 없음)은 기존 스크롤 그대로 관여 안 함.
       커서 아래 논리점을 고정해(포토샵 감각) 줌 전후 scrollLeft/Top 을 보정한다.
       setZoom 이 슬라이더(#dws-zoom-range)·라벨을 자동 갱신하므로 별도 DOM 갱신 불필요.
       __DWS_BOUND 스코프라 1회만 바인딩(idempotent). */
    els.canvas.addEventListener('wheel', function (e) {
      // Alt+휠 · Ctrl/Cmd+휠(트랙패드 핀치 포함) = 도면 줌. 브라우저 페이지 줌은 막는다.
      if (!e.altKey && !e.ctrlKey && !e.metaKey) { return; }   // 일반 휠 = 기존 스크롤(관여 안 함)
      e.preventDefault();
      var rect = els.canvas.getBoundingClientRect();
      var px = e.clientX - rect.left, py = e.clientY - rect.top;   // 뷰포트 내 커서 좌표
      var focalLogicalX = (els.canvas.scrollLeft + px) / zoom;     // 커서 아래 논리점(줌 무관)
      var focalLogicalY = (els.canvas.scrollTop + py) / zoom;
      var step = 0.1;                                              // 휠 1노치 = 10%p
      var nz = clamp(zoom + (e.deltaY < 0 ? step : -step), ZOOM_MIN, ZOOM_MAX);
      if (nz === zoom) { return; }            // clamp 경계 도달 → 변화 없음
      setZoom(nz);
      // 커서 아래 논리점이 화면상 같은 위치에 남도록 스크롤 보정(범위 밖은 브라우저 clamp).
      els.canvas.scrollLeft = focalLogicalX * nz - px;
      els.canvas.scrollTop = focalLogicalY * nz - py;
    }, { passive: false });

    // Chrome/Edge 는 '단독 Alt' 누름/뗌을 앱 메뉴(⋮) 단축키로 처리한다 → Alt+휠 줌·Alt+클릭
    // 시 메뉴가 튀어나온다. 마법사에서 단독 Alt keydown 을 preventDefault 해 메뉴 발동을 막는다.
    // e.key==='Alt' 단독일 때만 — Alt+화살표(뒤로/앞으로) 등 조합키는 e.key 가 달라 영향 없다.
    window.addEventListener('keydown', function (e) {
      if (e.key === 'Alt' && !e.ctrlKey && !e.shiftKey && !e.metaKey) { e.preventDefault(); }
      if (e.key === 'Alt') { syncAltCopyCursor(true); }
    });
    window.addEventListener('keyup', function (e) { if (e.key === 'Alt') { syncAltCopyCursor(false); } });
    window.addEventListener('blur', function () { syncAltCopyCursor(false); });

    /* 손가락 네비게이션(태블릿) — 1지 드래그=팬, 2지=핀치 확대(중점 고정).
       touch-action:none 이라 네이티브 스크롤/줌은 꺼져 있고 여기서 전량 구현한다.
       Apple Pencil(touchType 'stylus')은 그리기(pointer 'pen') 담당이라 제외하고,
       펜슬 필기 중(isDrawingPen)에는 팬/핀치를 억제한다(팜 리젝션). capture+stopPropagation
       으로 Konva 가 손가락 터치를 받지 않게 해 객체 조작·탭을 차단한다. */
    (function wireTouchNav() {
      if (!els.canvas) { return; }
      var mode = 0;               // 0=없음, 1=팬, 2=핀치
      var startX = 0, startY = 0, startScrollLeft = 0, startScrollTop = 0;
      var startDist = 1, startZoom = 1, focalLogicalX = 0, focalLogicalY = 0;

      function fingerList(touchList) {
        var out = [];
        for (var i = 0; i < touchList.length; i++) {
          if (touchList[i].touchType === 'stylus') { continue; }   // 펜슬 → 그리기 담당(제외)
          out.push(touchList[i]);
        }
        return out;
      }
      function dist(a, b) { var dx = a.clientX - b.clientX, dy = a.clientY - b.clientY; return Math.sqrt(dx * dx + dy * dy); }
      function midpoint(a, b) { return { x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 }; }

      function initGesture(fingers) {
        var rect = els.canvas.getBoundingClientRect();
        startScrollLeft = els.canvas.scrollLeft; startScrollTop = els.canvas.scrollTop;
        if (fingers.length >= 2) {
          mode = 2;
          startDist = dist(fingers[0], fingers[1]) || 1;
          startZoom = zoom;
          var m = midpoint(fingers[0], fingers[1]);
          focalLogicalX = (startScrollLeft + (m.x - rect.left)) / zoom;
          focalLogicalY = (startScrollTop + (m.y - rect.top)) / zoom;
        } else {
          mode = 1;
          startX = fingers[0].clientX; startY = fingers[0].clientY;
        }
      }
      function onMove(e) {
        if (mode === 0) { return; }
        var fingers = fingerList(e.touches);
        if (!fingers.length) { return; }
        // 손가락 수 변화(2↔1) → baseline 재설정(급점프 방지).
        if ((mode === 2 && fingers.length < 2) || (mode === 1 && fingers.length >= 2)) { initGesture(fingers); }
        if (e.cancelable) { e.preventDefault(); }
        e.stopPropagation();
        if (mode === 2 && fingers.length >= 2) {
          var rect = els.canvas.getBoundingClientRect();
          var d = dist(fingers[0], fingers[1]) || 1;
          var nz = clamp(startZoom * (d / startDist), ZOOM_MIN, ZOOM_MAX);
          setZoom(nz);
          var m = midpoint(fingers[0], fingers[1]);
          els.canvas.scrollLeft = focalLogicalX * nz - (m.x - rect.left);
          els.canvas.scrollTop = focalLogicalY * nz - (m.y - rect.top);
        } else {
          els.canvas.scrollLeft = startScrollLeft - (fingers[0].clientX - startX);
          els.canvas.scrollTop = startScrollTop - (fingers[0].clientY - startY);
        }
      }
      function onEnd(e) {
        var fingers = fingerList(e.touches);
        if (!fingers.length) {
          mode = 0;
          window.removeEventListener('touchmove', onMove, true);
          window.removeEventListener('touchend', onEnd, true);
          window.removeEventListener('touchcancel', onEnd, true);
        } else {
          initGesture(fingers);   // 남은 손가락으로 재설정(2→1 전환 이어가기)
        }
      }
      els.canvas.addEventListener('touchstart', function (e) {
        if (isDrawingPen) { return; }            // 펜슬 필기 중 → 팜 리젝션(팬/핀치 억제)
        var fingers = fingerList(e.touches);
        if (!fingers.length) { return; }         // 펜슬 단독 터치 → 그리기 담당(관여 안 함)
        e.stopPropagation();                     // Konva 로 손가락 터치 전파 차단(객체 조작·탭 방지)
        if (e.cancelable) { e.preventDefault(); }
        initGesture(fingers);
        window.addEventListener('touchmove', onMove, { capture: true, passive: false });
        window.addEventListener('touchend', onEnd, true);
        window.addEventListener('touchcancel', onEnd, true);
      }, { capture: true, passive: false });
    })();

    // 캔버스 이미지 파일 드래그앤드롭(드롭 지점 배치). 빈 시트 오버레이 위 드롭도 안내 토스트.
    bindCanvasDnd();

    // 미저장 이탈 가드
    window.addEventListener('beforeunload', function (e) {
      if (dirty && !leaving) { e.preventDefault(); e.returnValue = ''; return ''; }
    });
  }

  /* ── 도면방 PUSH ────────────────────────────────────────────────────────
     현재 전달본(structured_data.drawing_current_files) 도면 전부를 채널톡 도면방으로.
     본문·첨부 선택은 서버가 한다. 마법사 전달 대기(pending)는 대상이 아니다. */

  /** 나갈 도면 장수를 서버에 물어본다(미리보기 = 실제 전송과 같은 선택자). */
  function fetchRoomPushPreview() {
    return jsonFetch('/api/channel/push-preview?order_id=' + ORDER_ID + '&push_kind=drawing_room',
      { headers: { 'Accept': 'application/json' } });
  }

  /** 도면방 PUSH 1회 전송. changeNote 가 있으면 재전송으로 보낸다. */
  function sendRoomPush(changeNote, allowWithoutManager) {
    var payload = { order_id: ORDER_ID, push_kind: 'drawing_room' };
    if (changeNote) { payload.change_note = changeNote; }
    if (allowWithoutManager) { payload.allow_without_manager_room = true; }
    return jsonFetch('/api/channel/push-manual', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
  }

  /* ---- 재전송 변경 내용 입력 모달 (window.prompt 대체) ---- */
  var CHANGE_NOTE_MAX = 500;   // 서버 _MAX_CHANGE_NOTE_LEN(channel_integration.py)과 같은 값

  /** 변경 내용 모달을 열고, 보내기 → 입력 문자열 / 취소·Esc → null 로 끝나는 Promise 를 돌려준다. */
  function askChangeNote() {
    return new Promise(function (resolve) {
      var dlg = document.getElementById('dws-note-dialog');
      var area = document.getElementById('dws-note-input');
      var count = document.getElementById('dws-note-count');
      var err = document.getElementById('dws-note-error');
      var okBtn = document.getElementById('dws-note-send');
      var cancelBtn = document.getElementById('dws-note-cancel');
      if (!dlg || !area || !count || !err || !okBtn || !cancelBtn) { resolve(null); return; }
      var done = false;
      area.maxLength = CHANGE_NOTE_MAX;
      area.value = '';
      err.hidden = true;
      function updateCount() { count.textContent = area.value.length + ' / ' + CHANGE_NOTE_MAX; }
      function finish(val) {
        if (done) { return; }
        done = true;
        area.removeEventListener('input', onInput);
        okBtn.removeEventListener('click', onOk);
        cancelBtn.removeEventListener('click', onCancel);
        dlg.removeEventListener('cancel', onCancel);
        if (dlg.close) { try { dlg.close(); } catch (_) { dlg.removeAttribute('open'); } } else { dlg.removeAttribute('open'); }
        resolve(val);
      }
      function onInput() { updateCount(); if (area.value.trim()) { err.hidden = true; } }
      function onOk() {
        var v = area.value.trim();
        if (!v) { err.hidden = false; area.focus(); return; }   // 빈 입력은 조용히 취소하지 않고 안내한다
        finish(v.slice(0, CHANGE_NOTE_MAX));
      }
      function onCancel(e) { if (e && e.preventDefault) { e.preventDefault(); } finish(null); }   // Esc(cancel 이벤트) 포함
      area.addEventListener('input', onInput);
      okBtn.addEventListener('click', onOk);
      cancelBtn.addEventListener('click', onCancel);
      dlg.addEventListener('cancel', onCancel);
      updateCount();
      if (dlg.showModal) { try { dlg.showModal(); } catch (_) { dlg.setAttribute('open', ''); } } else { dlg.setAttribute('open', ''); }
      area.focus();
    });
  }

  /** 앱바 [도면방 PUSH] 클릭 — 사전 점검 → 확인 → 전송(재전송이면 변경 내용 1회 회수).
      opts.skipConfirm = 저장 창(save-send.js)에서 이미 골랐다 — 첫 확인만 건너뛴다. 돌려주는 값 = 보냈는지. */
  function pushDrawingRoom(opts) {
    var btn = els.roomPushBtn;
    if (!btn || btn.disabled) { return Promise.resolve(false); }
    btn.disabled = true;
    return fetchRoomPushPreview().then(function (pre) {
      var count = (pre.data && pre.data.files_count) || 0;
      if (!pre.data || pre.data.success !== true || !count) {
        toast(serverErrorText(pre, '전달된 도면이 없습니다. 도면을 먼저 전달해주세요.'));
        btn.title = '전달된 도면이 없습니다. 도면을 먼저 전달해주세요.';
        return;   // finally 에서 다시 열린다
      }
      if (!(opts && opts.skipConfirm === true) &&
          !confirm('현재 전달본 도면 ' + count + '장을 도면방과 담당자 개인방으로 보냅니다. 진행할까요?')) { return; }
      var allowWithoutManager = false;
      return sendRoomPush(null).then(function (r) {
        // 담당자 개인방을 못 찾으면(담당자 비었음·계정 없는 이름) 서버가 보내기 전에 멈춘다.
        if (r.data && r.data.success !== true && r.data.error === 'manager_room_unresolved') {
          if (!confirm(String(r.data.message || '') + '\n\n담당자를 먼저 넣으려면 [취소], 도면방에만 보내려면 [확인]을 눌러주세요.')) { return null; }
          allowWithoutManager = true;
          return sendRoomPush(null, true);
        }
        return r;
      }).then(function (r) {
        if (!r) { return null; }
        var msg = String((r.data && r.data.message) || '');
        if (r.data && r.data.success !== true && msg.indexOf('재전송 시 변경 내용') >= 0) {
          return askChangeNote().then(function (note) {
            if (!note) { return null; }
            return sendRoomPush(note, allowWithoutManager);
          });
        }
        return r;
      }).then(function (r) {
        if (!r) { return; }
        if (!r.data || r.data.success !== true) { toast(failureText('도면방 PUSH 실패', r), { error: true, retry: pushDrawingRoom }); return; }
        // 담당자 개인방까지 나갔는지는 서버가 말한다. 못 보냈으면 그 사유를 그대로 띄운다.
        var sentCount = r.data.files_count || 0;
        if (r.data.manager_room_sent) {
          toast('도면방과 담당자 개인방으로 도면 ' + sentCount + '장을 보냈습니다.');
        } else if (r.data.message) {
          toast(r.data.message);
        } else {
          toast('도면방으로 도면 ' + sentCount + '장을 보냈습니다.');
        }
        return true;
      });
    }).catch(function (err) {
      console.warn('[dws] drawing room push', err);
      toast(failureText('도면방 PUSH 실패', null), { error: true, retry: pushDrawingRoom });
    }).then(function (sent) { btn.disabled = !canSave; return sent === true; });
  }

  /** 나가기 — 도면 작업실 상세로 복귀. 미저장(dirty)이면 확인 후 이동한다(기존 dirty
   *  가드 재사용). 의도적 이탈이므로 leaving 플래그로 beforeunload 중복 프롬프트를 막는다.
   *  order id 가 없으면 history.back → 작업실 대시보드 순으로 폴백한다. */
  /** [저장]·[일괄 저장] 단추 → 같이 할 일 고르기 창(save-send.js, 설계서 2026-11-05-wizard-save-send-options). 창을 열었으면 true. */
  function openSaveSend(kind) { return !!(window.FomsSaveSend && window.FomsSaveSend.open(kind)); }

  /** 주소가 가리킨 시트(?sheet=시트 id — 작업실 [마법사에서 고치기])의 자리. 처음 열 때 한 번만 보고, 없으면 첫 시트. */
  var wantedSheet = new URLSearchParams(window.location.search).get('sheet') || '';
  function sheetFromAddress() {
    var i = wantedSheet ? state.sheets.findIndex(function (s) { return s.id === wantedSheet; }) : -1;
    wantedSheet = '';
    return Math.max(0, i);
  }

  function exitWizard() {
    if (dirty && !confirm('저장하지 않은 변경사항이 있습니다. 저장하지 않고 나가시겠습니까?')) { return; }
    leaving = true;
    if (ORDER_ID) {
      window.location.href = '/erp/drawing-workbench/' + ORDER_ID;
    } else if (window.history.length > 1) {
      window.history.back();
    } else {
      window.location.href = '/erp/drawing-workbench';
    }
  }

  /* ---- 자동 채움(주문 데이터 → 폼) — 빈 칸만/모두 덮어쓰기 · 이 시트만/모든 시트 ---- */
  var AUTOFILL_SKIP = { checks: 1, layout: 1, cell_font: 1 };

  /** 시트 하나에 대해 바뀔 칸 목록을 센다. mode='empty' 면 빈 칸('', '-')만 대상. */
  function autofillChanges(sheet, d, mode) {
    var out = [];
    if (!sheet || !sheet.form || !d) { return out; }
    Object.keys(d).forEach(function (k) {
      if (AUTOFILL_SKIP[k]) { return; }
      var nv = (d[k] == null) ? '' : String(d[k]);
      var cur = (sheet.form[k] == null) ? '' : String(sheet.form[k]);
      if (nv === cur) { return; }
      if (mode === 'empty' && cur !== '' && cur !== '-') { return; }
      if (mode === 'empty' && nv === '') { return; }
      out.push({ k: k, v: nv });
    });
    return out;
  }

  /** 시트별 주문 데이터: 제품 시트는 그 제품(item=index) 기본값, 그 외는 공통 defaults. 캐시 사용. */
  var autofillDefaultsCache = {};
  function fetchSheetDefaults(sheet) {
    if (!sheet || !isFiniteNum(sheet.product_index)) { return Promise.resolve(defaults || {}); }
    var idx = sheet.product_index;
    if (autofillDefaultsCache[idx]) { return Promise.resolve(autofillDefaultsCache[idx]); }
    return jsonFetch(API_BASE + '/drawing-wizard?item=' + idx, { headers: { 'Accept': 'application/json' } })
      .then(function (r) {
        var d = (r.status === 200 && r.data && r.data.success && r.data.data && r.data.data.defaults)
          ? r.data.data.defaults : (defaults || {});
        autofillDefaultsCache[idx] = d;
        return d;
      }, function () { return defaults || {}; });
  }

  function autofillOpts() {
    var mode = 'empty', scope = 'current';
    var m = document.querySelector('input[name="dws-autofill-mode"]:checked');
    var sc = document.querySelector('input[name="dws-autofill-scope"]:checked');
    if (m && m.value === 'all') { mode = 'all'; }
    if (sc && sc.value === 'all') { scope = 'all'; }
    return { mode: mode, scope: scope };
  }

  var autofillPlan = null;   // [{ index, changes }]
  /** 선택한 방식으로 바뀔 칸 수를 미리 계산해 다이얼로그에 보여준다. */
  function refreshAutofillPreview() {
    var o = autofillOpts();
    var countEl = document.getElementById('dws-autofill-count');
    var okBtn = document.getElementById('dws-autofill-apply');
    var targets = (o.scope === 'all') ? state.sheets.map(function (s, i) { return i; }) : [current];
    if (countEl) { countEl.textContent = '바뀔 칸을 세는 중…'; }
    if (okBtn) { okBtn.disabled = true; }
    var token = {};
    autofillPlan = token;
    Promise.all(targets.map(function (i) { return fetchSheetDefaults(state.sheets[i]); })).then(function (ds) {
      if (autofillPlan !== token) { return; }   // 그 사이 옵션이 바뀜
      var plan = [], total = 0;
      targets.forEach(function (i, n) {
        var ch = autofillChanges(state.sheets[i], ds[n], o.mode);
        if (ch.length) { plan.push({ index: i, changes: ch }); total += ch.length; }
      });
      autofillPlan = plan;
      if (countEl) {
        countEl.textContent = total
          ? ('바뀔 칸 ' + total + '개' + (o.scope === 'all' ? ' (시트 ' + plan.length + '장)' : ''))
          : '바뀔 칸이 없습니다.';
      }
      if (okBtn) { okBtn.disabled = !total; }
    });
  }

  function closeAutofillDialog() {
    var dlg = document.getElementById('dws-autofill-dialog');
    autofillPlan = null;
    if (!dlg) { return; }
    if (dlg.close) { try { dlg.close(); } catch (_) { dlg.removeAttribute('open'); } } else { dlg.removeAttribute('open'); }
  }

  /** 미리 센 계획을 적용한다. 현재 시트는 recordUndo(실행 취소 가능), 다른 시트는 값만 바꾼다
      (실행 취소 스택은 현재 시트 단위 설계 — 시트 전환 시 비워진다). */
  function applyAutofill() {
    var plan = autofillPlan;
    if (!Array.isArray(plan) || !plan.length) { return; }
    var total = 0;
    plan.forEach(function (p) {
      var sheet = state.sheets[p.index];
      if (!sheet) { return; }
      if (p.index === current) { recordUndo(); }
      else if (sheet.id) {   // 다른 시트도 그 시트 이력에 스냅샷을 남겨, 그 시트로 가서 Ctrl+Z 로 되돌릴 수 있게
        var h = sheetHistories[sheet.id] || (sheetHistories[sheet.id] = { undo: [], redo: [] });
        h.undo.push(cloneSheet(sheet));
        if (h.undo.length > 50) { h.undo.shift(); }
        h.redo.length = 0;
      }
      p.changes.forEach(function (c) { sheet.form[c.k] = c.v; total++; });
    });
    closeAutofillDialog();
    renderForm();
    markDirty();
    toast('자동 채움 완료 — ' + total + '칸 변경');
  }

  /** 자동 채움 버튼 → 방식·범위를 고르는 다이얼로그(기본 = 빈 칸만 · 이 시트만). */
  function autofill() {
    if (!canSave || !currentSheet()) { return; }
    var dlg = document.getElementById('dws-autofill-dialog');
    if (!dlg) { return; }
    var m = document.getElementById('dws-autofill-mode-empty');
    var sc = document.getElementById('dws-autofill-scope-current');
    if (m) { m.checked = true; }
    if (sc) { sc.checked = true; }
    if (dlg.showModal) {
      try { dlg.showModal(); } catch (_) { dlg.setAttribute('open', ''); }
    } else {
      dlg.setAttribute('open', '');
    }
    refreshAutofillPreview();
  }

  function wireAutofillDialog() {
    var dlg = document.getElementById('dws-autofill-dialog');
    if (!dlg) { return; }
    dlg.addEventListener('change', function (e) {
      if (e.target && e.target.name && e.target.name.indexOf('dws-autofill-') === 0) { refreshAutofillPreview(); }
    });
    document.getElementById('dws-autofill-apply').addEventListener('click', applyAutofill);
    document.getElementById('dws-autofill-cancel').addEventListener('click', closeAutofillDialog);
  }

  /* ========================================================================
   * [8] V2 화면 연결 — 설계서 docs/plans/2026-10-26-drawing-wizard-v2-spec.md
   * V2 모듈(v2-*.js)은 이 창구(window.FomsWizardCore)로만 마법사 상태를 읽고 바꾼다. V1 화면은 아무도 듣지 않는다.
   * 사건: ready · loaded · sheet(탭을 다시 그림) · render(객체를 다시 그림) · change(markDirty) · added(그림 한 장 놓음 · 붙여넣기 ·
   *       복제 사본) · removed(선택을 지움 — { ids, images }) · trimmed(여백 자르기) · labels(그림 종류가 바뀜)
   *       · batch(같이 올린 묶음이 끝남) · export(시트를 그림으로 찍기 바로 앞) · arrange([자동 배치] — V2 가 받는다) · moved(그림을 끌거나 크기를 바꾸거나 돌리기를 마침 — { ids })
   *       · pending(전달 대기함을 다시 읽음 — 저장하거나 전달한 뒤)
   * ====================================================================== */
  function emitCore(name, data) {
    var list = coreHandlers[name];
    if (!list) { return; }
    list.slice().forEach(function (fn) {
      try { fn(data); } catch (e) { console.warn('[dws] core ' + name, e); }
    });
  }

  /** V2 배율 기준 — 같은 그림을 V1 자동 배치(빈 새 시트 칸)로 놓았을 때 크기 { id: {w, h} }. */
  function v1Baseline(imgs) {
    var L = window.FomsPartLayout, A = window.FomsPartArrange, s = currentSheet(), out = {};
    if (!L || !A || !s || !imgs || !imgs.length) { return out; }
    var order = A.order(imgs, partUploadSeq), fresh = partBasePlan(s);
    var res = L.arrange(imgs.map(function (o) { return partItem(o, order); }), fresh.area, fresh.obstacles, { reserve: fresh.reserve });
    res.placed.forEach(function (p) { out[p.id] = { w: p.w, h: p.h }; });
    return out;
  }

  /** V2 나누기 — groups(그림 id 묶음)마다 지금 시트 뒤에 새 시트를 만들어 옮긴다. place(sheet) = 새 시트를 칸에 놓는 V2 함수.
      되돌리기는 V1 나누기와 같은 길(partSplitLinks): 이 시트에서 Ctrl+Z 한 번이면 새 시트와 옮긴 그림이 돌아온다. */
  function v2SplitSheet(groups, place) {
    var s = currentSheet();
    var list = (groups || []).filter(function (ids) { return ids && ids.length; });
    if (!canSave || !s || !list.length || state.sheets.length + list.length > 10) { return []; }
    var form = cloneForm(s.form), base = cloneForm(defaults), byId = {}, moved = [], made = [];
    form.checks = base.checks;
    form.page_no = base.page_no;
    form.order_list_on = '';   // 발주 리스트는 나눈 새 시트로 옮기지 않는다(같은 발주를 두 번 적지 않게)
    form.order_list = '';
    (s.objects || []).forEach(function (o) { byId[o.id] = o; });
    recordUndo();
    var snap = undoStack[undoStack.length - 1];
    list.forEach(function (ids, k) {
      var sheet = newSheet(uniqueSheetName(s.name), form);
      sheet.objects = sheet.objects.concat(ids.map(function (id) { return byId[id]; }).filter(Boolean));
      if (typeof place === 'function') { place(sheet); }
      state.sheets.splice(current + 1 + k, 0, sheet);
      made.push(sheet);
      moved = moved.concat(ids);
    });
    s.objects = s.objects.filter(function (o) { return moved.indexOf(o.id) < 0; });
    partSplitLinks.push({ snap: snap, ids: moved, made: made.map(function (sh) { return { id: sh.id, sig: partSheetSig(sh) }; }) });
    markDirty();
    deselect();
    renderTabs();
    rebuildAnno();
    return made;
  }

  /** V2 [자재표 칸 넣기] — 자리표(PRESETS: [SR] [EP] [DOOR] [옷봉] [마이다])를 한꺼번에 넣는다(insertPresetText 그대로, quiet).
      되돌리기 한 번 · 글 편집기를 열지 않는다 — 자리는 부른 쪽(V2 배치)이 자재 칸에 잡는다. 돌려주는 값 = 넣은 객체 id 목록. */
  function v2AddPresets(kinds) {
    var list = (kinds && kinds.length ? kinds : Object.keys(PRESETS)).filter(function (k) { return !!PRESETS[k]; });
    if (!canSave || !currentSheet() || !list.length) { return []; }
    recordUndo();
    return list.map(function (k) { var o = insertPresetText(PRESETS[k] + '\n', false, true); return o ? o.id : ''; }).filter(Boolean);
  }

  function exposeCore() {
    window.FomsWizardCore = {
      ui: UI, stageW: STAGE_W, stageH: STAGE_H, orderId: ORDER_ID, partLabels: PART_LABELS.slice(),
      on: function (name, fn) { (coreHandlers[name] = coreHandlers[name] || []).push(fn); },
      state: function () { return state; },
      sheet: currentSheet,
      index: function () { return current; },
      canSave: function () { return !!canSave; },
      hydrated: function () { return !!hydrated; },
      isDirty: function () { return !!dirty; },
      products: function () { return products; },
      photos: function () { return measurePhotos; },
      photoVisible: function (p) {
        var cs = currentSheet();
        return photoVisibleFor(p, (cs && isFiniteNum(cs.product_index)) ? cs.product_index : -1);
      },
      customer: function () { return customerName; },
      productText: function () { return sheetProductText(currentSheet()); },
      recordUndo: recordUndo,
      markDirty: markDirty,
      undo: undo,
      redraw: function () { rebuildAnno(); refreshPartBadges(); },
      renderForm: renderForm,
      fitCell: fitCellText,
      select: function (ids) {
        selectedIds = (ids || []).filter(function (id) { return !!nodeById[id]; });
        if (selectedIds.length) { applySelection(); } else { deselect(); }
      },
      setPartLabel: setPartLabel,
      addFiles: addImagesFromFiles,
      selectedId: function () { return isMultiSelect() ? '' : (selected || ''); },
      find: findObj,
      stage: function () { return konvaStage; },
      layer: function () { return konvaLayer; },
      upload: uploadAsset,
      applyCrop: applyImageCrop,
      pickFiles: function () { if (canSave && els.fileInput) { els.fileInput.click(); } },
      importPhoto: importMeasurePhoto,
      image: function (id) { var n = nodeById[id]; return (n && typeof n.image === 'function') ? n.image() : null; },
      viewUrl: viewUrl,
      hatch: function (o) { return (window.FomsPartPair && o && o.key) ? hatchOf(o) : null; },
      threshold: partThreshold,
      baseline: v1Baseline,
      items: function (imgs) {   // 자동 배치 입력 [{id, nw, nh, tx, label, order}] — 치수 글자 높이 tx 는 한 번 재 둔 값
        var order = window.FomsPartArrange ? window.FomsPartArrange.order(imgs, partUploadSeq) : {};
        return imgs.map(function (o) { return partItem(o, order); });
      },
      split: v2SplitSheet,
      addPresets: v2AddPresets,
      duplicateSheet: duplicateSheet,   // 완료 주문 AS 시트 만들기(wizard-as.js) — 탭 ⧉ 와 같은 복제
      addSheet: addSheet,
      switchSheet: switchSheet,
      renderTabs: renderTabs,
      tabbar: function () { return els.tabbar; },
      rid: rid,
      normalize: normalizeObj,
      textSize: loadPreferredTextSize,
      toast: toast,
      zoom: function () { return zoom; },
      setZoom: setZoom,
      fitZoom: fitZoom,
      save: save,
      saveAll: saveAll,
      queueSheets: queueSheets,
      pushRoom: pushDrawingRoom,
      refreshPending: refreshPending,
      setTool: setAnnoMode,
      editing: function () { return !!(editingTextarea || editCtx); },
      dragging: function () { return !!dragActive; }   // 끌기 · 크기 바꾸기 중 — V2 다시 배치가 끝날 때까지 기다린다
    };
    emitCore('ready', window.FomsWizardCore);
  }


  function init() {
    cacheDom();
    // 모바일/태블릿도 편집 허용(펜슬 프리핸드 + 두 손가락 팬/핀치). 기존 "데스크톱
    // 전용" 전체화면 차단(dws-mobile-notice)은 폐지 — 종이 수기 마크업의 태블릿 DX가
    // 본 기능의 목적이다. 작은 화면 크롬 밀집은 확대/팬으로 흡수(반응형 셸 정돈은 후속).
    if (typeof window.Konva === 'undefined') {
      console.error('[dws] Konva 라이브러리를 불러오지 못했습니다.');
      if (els.toastHost) { toast('주석 엔진(Konva)을 불러오지 못했습니다. 새로고침해 주세요.'); }
      return;
    }
    createKonva();
    if (UI === 'v1') {   // V2 아래 띠는 칸 폭을 끌어 바꾸지 않는다(새 양식 — 표 엔진·경계선 손잡이 없음)
      cacheLayoutEls();
      buildDividers();
    }
    wireStatic();
    exposeCore();
    load();
    loadUserPresets();
    // 자동 저장 타이머(단일). 실제 저장 여부는 tickAutosave 내부 게이트가 판단(canSave 포함).
    if (!autosaveTimer) { autosaveTimer = setInterval(tickAutosave, AUTOSAVE_INTERVAL_MS); }
    loadSavedDirHandle();   // 기억한 저장 폴더를 미리 읽어 둔다(클릭 제스처 보존)
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init, { once: true });
  } else {
    init();
  }
})();
