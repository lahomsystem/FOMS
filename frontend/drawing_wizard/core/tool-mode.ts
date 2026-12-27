// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 고르기 · 글 · 도형 · 펜 가운데 지금 쓰는 도구. */
import { HI_COLOR_DEFAULT, HI_WIDTH_DEFAULT, PEN_WIDTH_DEFAULT } from './config';
import { els } from './els';
import { updateDividerState } from './form-layout';
import { canSave } from './load';
import { isLockedNode } from './object-actions';
import { colorOrDefault, isShapeType, penWidthOrDefault } from './rules';
import { deselect } from './selection';
import { konvaLayer } from './stage';

export let annoMode = 'select'; // 'select'|'text'|'rect'|'ellipse'|'arrow'|'line'|'pen'|'eraser'

export let penColor = '#e11d1d'; // 펜 색(종이 마크업 관례상 빨강 기본)
export let penWidth = PEN_WIDTH_DEFAULT; // 펜 굵기(px)
export let penMode = 'pen'; // 펜 팔레트 서브모드 'pen'|'hi'(형광펜) — 색/굵기/반투명 분기
export let hiColor = HI_COLOR_DEFAULT; // 형광펜 색
export let hiWidth = HI_WIDTH_DEFAULT; // 형광펜 굵기(px)

/* ---- 그리기 모드 -------------------------------------------------------- */
/** 세그먼트 컨트롤 active 동기화: annoMode → 세그 버튼(.dws-seg-active). 이미지 버튼은 모드 아님. */
function syncSegActive() {
  let activeId = null;
  if (annoMode === 'select') { activeId = 'dws-btn-select'; }
  else if (annoMode === 'text') { activeId = 'dws-btn-add-text'; }
  else if (annoMode === 'pen') { activeId = 'dws-btn-pen'; }
  else if (annoMode === 'eraser') { activeId = 'dws-btn-eraser'; }
  else if (isShapeType(annoMode)) { activeId = 'dws-btn-shape'; }
  ['dws-btn-select', 'dws-btn-add-text', 'dws-btn-pen', 'dws-btn-eraser', 'dws-btn-shape'].forEach(function (id) {
    const b = document.getElementById(id);
    if (b) { b.classList.toggle('dws-seg-active', id === activeId); }
  });
}

export function setAnnoMode(mode) {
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
  const hi = (penMode === 'hi');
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
  let msg = '';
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
