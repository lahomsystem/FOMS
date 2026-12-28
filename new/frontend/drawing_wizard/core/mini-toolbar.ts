/** 고른 것 옆에 뜨는 미니 막대. */
import { partHint } from '../part/badge-text';
import { placeFloatingBar } from './align';
import { positionEditToolbar } from './edit-toolbar';
import { els } from './els';
import { findObj } from './history';
import { canSave } from './load';
import { zoom } from './menus';
import { eyedropArmed } from './object-actions';
import { partThreshold } from './part-pick';
import { isStrokeType, strokeOrDefault } from './rules';
import { nodeById } from './selection';
import { konvaLayer, transformer } from './stage';
import { wiz } from './state';
import { editCtx } from './text-edit';
import type { AnnoNode, LineObject, Part, PenObject, ShapeObject, SheetObject, TextObject } from './types';

/** 그림의 크기를 바꿀 때 가로세로 비율을 지키는지. */
export let imageRatioLock = true;

/** 고른 것의 종류에 맞는 단추를 보인다. */
export function showMiniToolbar(node: AnnoNode | null | undefined): void {
  if (!canSave || !node) { hideMiniToolbar(); return; }
  const o = findObj(node.getAttr('objId'));
  if (!o) { hideMiniToolbar(); return; }
  els.mtText.hidden = (o.type !== 'text');
  els.mtImage.hidden = (o.type !== 'image');
  els.mtShape.hidden = !isStrokeType(o.type);
  els.mt.hidden = false;
  if (o.type === 'text') { syncTextToolbar(o); }
  else if (o.type === 'image') { syncImageToolbar(o); }
  else { syncShapeToolbar(o); }
  syncLockEyedropButtons(o);
  positionMiniToolbar();
}

export function hideMiniToolbar(): void { els.mt.hidden = true; }

export function positionMiniToolbar(): void {
  if (editCtx) { positionEditToolbar(); return; }   // 글을 고치는 동안에는 고치는 칸 위에 둔다
  if (els.mt.hidden || !wiz.selected) { return; }
  const node = nodeById[wiz.selected];
  if (!node) { return; }
  const box = node.getClientRect();
  const annoRect = els.anno.getBoundingClientRect();
  const screenTop = annoRect.top + box.y * zoom;
  const screenBottom = screenTop + box.height * zoom;
  const screenLeft = annoRect.left + box.x * zoom;
  const ROTATER_CLEARANCE = 34;   // 돌리는 손잡이를 가리지 않게 그만큼 더 띄운다
  placeFloatingBar(els.mt, { left: screenLeft, top: screenTop, bottom: screenBottom }, ROTATER_CLEARANCE);
}

/** 고른 것과 같은 색의 견본에 표시한다. `attr` 은 견본의 색이 적힌 속성이다. */
function markSwatch(box: HTMLElement, attr: string, color: string): void {
  box.querySelectorAll('.dws-swatch').forEach(function (sw) {
    sw.classList.toggle('dws-active', sw.getAttribute(attr)!.toLowerCase() === String(color).toLowerCase());
  });
}

function syncTextToolbar(o: TextObject): void {
  els.mtSize.value = String(o.size);
  markSwatch(els.mtText, 'data-color', o.color);
  els.mtBold.classList.toggle('dws-active', !!o.bold);
  els.mtAlign.textContent = (o.align === 'center') ? '중' : '좌';
  els.mtAlign.classList.toggle('dws-active', o.align === 'center');
}

/** 종류 칸과 그 옆의 짧은 글 · [맞음] 단추를 맞춘다. */
function syncPartBox(part: Part | undefined): void {
  const hint = partHint(part, partThreshold());
  els.mtPart.value = part ? part.label : '';
  els.mtPart.setAttribute('data-src', part ? part.src : '');
  els.mtPart.title = hint.title;
  if (els.mtPartNote) {   // 풍선 말을 볼 수 없는 펜슬 기기에서도 확신을 읽을 수 있게 글로 적는다
    els.mtPartNote.textContent = hint.note;
    els.mtPartNote.title = hint.title;
    els.mtPartNote.setAttribute('data-kind', hint.kind);
    els.mtPartNote.hidden = !hint.note;
  }
  if (els.mtPartOk) { els.mtPartOk.hidden = !hint.ok; }
  if (!els.mt.hidden) { positionMiniToolbar(); }   // 글과 단추에 따라 막대 폭이 달라져 자리를 다시 잡는다
}

/** 그림의 단추를 맞춘다. 주지 않으면 고른 것으로 한다. */
export function syncImageToolbar(o: SheetObject | null = findObj(wiz.selected)): void {
  const image = o?.type === 'image' ? o : null;
  els.mtRatio.textContent = '비율고정: ' + (imageRatioLock ? '켬' : '끔');
  if (els.mtFlipX) { els.mtFlipX.classList.toggle('dws-active', !!image?.flipX); }
  if (els.mtFlipY) { els.mtFlipY.classList.toggle('dws-active', !!image?.flipY); }
  if (els.mtPart) { syncPartBox(image?.part); }
}

function syncLockEyedropButtons(o: SheetObject): void {
  const locked = !!o.locked;
  els.mtLockBtns.forEach(function (b) {
    b.textContent = locked ? '잠금 해제' : '잠금';
    b.classList.toggle('dws-active', locked);
  });
  els.mtEyedropBtns.forEach(function (b) { b.classList.toggle('dws-active', eyedropArmed); });
}

function syncShapeToolbar(o: ShapeObject | LineObject | PenObject): void {
  markSwatch(els.mtShape, 'data-shape-color', o.stroke);
  els.mtStroke.value = String(strokeOrDefault(o.strokeWidth));
}

/** 비율 지키기를 켜고 끈다. */
export function toggleRatioLock(): void {
  imageRatioLock = !imageRatioLock;
  if (transformer && wiz.selected && nodeById[wiz.selected]?.getAttr('annoType') === 'image') {
    transformer.keepRatio(imageRatioLock);
    konvaLayer!.batchDraw();
  }
  syncImageToolbar();
}
