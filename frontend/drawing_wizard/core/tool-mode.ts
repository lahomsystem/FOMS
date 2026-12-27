/** 고르기 · 글 · 도형 · 펜 가운데 지금 쓰는 도구. */
import { HI_COLOR_DEFAULT, HI_WIDTH_DEFAULT, PEN_WIDTH_DEFAULT } from './config';
import { els } from './els';
import { updateDividerState } from './form-layout';
import { canSave } from './load';
import { isLockedNode } from './object-actions';
import { colorOrDefault, isShapeType, penWidthOrDefault } from './rules';
import { deselect } from './selection';
import { konvaLayer } from './stage';
import type { ToolMode } from './types';

export let annoMode: ToolMode = 'select';

export let penColor = '#e11d1d'; // 펜 색. 종이 도면에 빨간 펜으로 적던 대로 빨강에서 시작한다
export let penWidth = PEN_WIDTH_DEFAULT; // 펜 굵기(px)
export let penMode: 'pen' | 'hi' = 'pen'; // 'hi' 는 형광펜. 색과 굵기를 펜과 따로 둔다
export let hiColor = HI_COLOR_DEFAULT; // 형광펜 색
export let hiWidth = HI_WIDTH_DEFAULT; // 형광펜 굵기(px)

/* ---- 도구 바꾸기 ---- */

/** 도구에 해당하는 단추. 도형 넷은 단추 하나를 함께 쓴다. */
function toolButtonId(): string {
  if (isShapeType(annoMode)) { return 'dws-btn-shape'; }
  return annoMode === 'text' ? 'dws-btn-add-text' : 'dws-btn-' + annoMode;
}

/** 지금 쓰는 도구의 단추만 눌린 모습으로 둔다. */
function syncSegActive(): void {
  const activeId = toolButtonId();
  ['dws-btn-select', 'dws-btn-add-text', 'dws-btn-pen', 'dws-btn-eraser', 'dws-btn-shape'].forEach(function (id) {
    const b = document.getElementById(id);
    if (b) { b.classList.toggle('dws-seg-active', id === activeId); }
  });
}

/** 도구를 바꾼다. 고르기가 아니면 고른 것을 풀고, 놓인 것을 끌지 못하게 한다. */
export function setAnnoMode(mode: ToolMode): void {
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

/* ---- 펜 판(색 · 굵기 · 형광펜). 펜을 쓸 때만 보인다. ---- */

export function setPenMode(mode: string | null): void { penMode = (mode === 'hi') ? 'hi' : 'pen'; syncPenPalette(); updateModeHint(annoMode); }

export function setPenColor(c: string | null): void { penColor = colorOrDefault(c); syncPenPalette(); }

export function setPenWidth(w: number): void { penWidth = penWidthOrDefault(w); syncPenPalette(); }

export function setHiColor(c: string | null): void { hiColor = colorOrDefault(c); syncPenPalette(); }

export function setHiWidth(w: number): void { hiWidth = penWidthOrDefault(w); syncPenPalette(); }

/** `name` 속성이 있는 단추 가운데 지금 값과 맞는 것만 눌린 모습으로 둔다. */
function markChosen(name: string, isChosen: (value: string) => boolean): void {
  els.penPalette.querySelectorAll('[' + name + ']').forEach(function (b) {
    b.classList.toggle('dws-active', isChosen(b.getAttribute(name)!));
  });
}

/** 펜 판의 단추를 지금 쓰는 색과 굵기에 맞춘다. 펜과 형광펜 가운데 어느 쪽 단추를 보일지는 CSS 가 정한다. */
function syncPenPalette(): void {
  if (!els.penPalette) { return; }
  els.penPalette.classList.toggle('dws-pen-hi', penMode === 'hi');
  markChosen('data-pen-mode', function (v) { return v === penMode; });
  markChosen('data-pen-color', function (v) { return v.toLowerCase() === penColor.toLowerCase(); });
  markChosen('data-pen-width', function (v) { return (parseInt(v, 10) || 0) === penWidth; });
  markChosen('data-hi-color', function (v) { return v.toLowerCase() === hiColor.toLowerCase(); });
  markChosen('data-hi-width', function (v) { return (parseInt(v, 10) || 0) === hiWidth; });
}

function hintOf(mode: ToolMode): string {
  if (mode === 'text') { return '텍스트: 넣을 위치를 클릭 · Esc 취소'; }
  if (mode === 'pen') {
    return (penMode === 'hi')
      ? '형광펜: 펜슬·마우스로 반투명 강조 · 손가락으로 이동/확대 · Esc 종료'
      : '펜: 펜슬·마우스로 필기 · 손가락으로 이동/확대 · Esc 종료';
  }
  if (mode === 'eraser') { return '지우개: 펜슬·마우스로 획 위를 문질러 삭제 · 손가락으로 이동/확대 · Esc 종료'; }
  return isShapeType(mode) ? '도형: 드래그해서 그리기 · Esc 취소' : '';
}

/** 도면 위 가운데에 도구 쓰는 법을 띄운다. 고르기에서는 감춘다. */
function updateModeHint(mode: ToolMode): void {
  if (!els.modeHint) { return; }
  const msg = hintOf(mode);
  if (msg) { els.modeHint.textContent = msg; }
  els.modeHint.classList.toggle('dws-mode-hint-show', !!msg);
}
