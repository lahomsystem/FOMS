// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 고른 것에 따라 나오는 작은 도구 줄. */
import { placeFloatingBar } from './align';
import { positionEditToolbar } from './edit-toolbar';
import { els } from './els';
import { findObj } from './history';
import { canSave } from './load';
import { zoom } from './menus';
import { eyedropArmed } from './object-actions';
import { partHint } from './part-label';
import { isStrokeType, strokeOrDefault } from './rules';
import { nodeById } from './selection';
import { konvaLayer, transformer } from './stage';
import { wiz } from './state';
import { editCtx } from './text-edit';

export let imageRatioLock = true;

export function showMiniToolbar(node) {
  if (!canSave || !node) { hideMiniToolbar(); return; }
  const t = node.getAttr('annoType');
  const o = findObj(node.getAttr('objId'));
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

export function hideMiniToolbar() { els.mt.hidden = true; }

export function positionMiniToolbar() {
  if (editCtx) { positionEditToolbar(); return; }   // 편집 중이면 오버레이 위 고정 담당
  if (els.mt.hidden || !wiz.selected) { return; }
  const node = nodeById[wiz.selected];
  if (!node) { return; }
  const box = node.getClientRect();
  const annoRect = els.anno.getBoundingClientRect();
  const screenTop = annoRect.top + box.y * zoom;
  const screenBottom = screenTop + box.height * zoom;
  const screenLeft = annoRect.left + box.x * zoom;
  // 미니바를 회전 핸들(박스 상단 위 ~24px + 핸들 반경) 위로 띄워 회전 앵커를 가리지 않게 한다.
  const ROTATER_CLEARANCE = 34;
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

export function syncImageToolbar(o) {
  els.mtRatio.textContent = '비율고정: ' + (imageRatioLock ? '켬' : '끔');
  if (!o) { o = findObj(wiz.selected); }
  if (els.mtFlipX) { els.mtFlipX.classList.toggle('dws-active', !!(o && o.flipX)); }
  if (els.mtFlipY) { els.mtFlipY.classList.toggle('dws-active', !!(o && o.flipY)); }
  if (els.mtPart) {
    const part = o && o.part;
    const hint = partHint(part);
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

function syncLockEyedropButtons(o) {
  const locked = !!(o && o.locked);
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

// 미니 툴바 — 이미지
function toggleRatioLock() {
  imageRatioLock = !imageRatioLock;
  if (transformer && wiz.selected && nodeById[wiz.selected] && nodeById[wiz.selected].getAttr('annoType') === 'image') {
    transformer.keepRatio(imageRatioLock);
    konvaLayer.batchDraw();
  }
  syncImageToolbar();
}
