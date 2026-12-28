/** 고른 것 옆에 뜨는 막대의 단추를 잇는다. */
import { alignSelected } from './align';
import { applyEditBold, applyEditColor, renderEditPresetMenu, setEditAlign, setEditFontSize } from './edit-toolbar';
import { els } from './els';
import { findObj } from './history';
import { trimSelectedImage } from './image-trim';
import { hideLogoPopup, setLogo } from './logo';
import { closeMenus } from './menus';
import { toggleRatioLock } from './mini-toolbar';
import { armEyedrop, cancelEyedrop, deleteSelected, eyedropArmed, flipSelectedImage, toggleLockSelected } from './object-actions';
import { initPartSelect } from './part-pick';
import { savePreferredTextSize } from './rules';
import { updateSelectedShape } from './shape-draw';
import { wiz } from './state';
import { commitActiveEdit, editCtx, updateSelectedText } from './text-edit';
import type { TextObject } from './types';

/** 단추를 누르면 `fn` 을 부른다. 화면 갈래나 권한에 따라 없는 단추는 건너뛴다. */
export function onClick(el: HTMLElement | null | undefined, fn: (e: MouseEvent) => void): void {
  if (el) { el.addEventListener('click', fn); }
}

/** 글을 고치는 중에 막대를 눌러도 커서와 고른 글자가 그대로 남게 한다. 크기 칸은 막으면 목록이 펼쳐지지 않아 뺀다. */
function keepEditFocus(e: MouseEvent): void {
  if (!editCtx || els.mtSize.contains(e.target as Node)) { return; }
  e.preventDefault();
}

function onTextSize(): void {
  const size = parseInt(els.mtSize.value, 10);
  savePreferredTextSize(size);
  if (editCtx) { setEditFontSize(size); } else { updateSelectedText({ size: size }); }
}

function pickedText(): TextObject | null {
  const o = findObj(wiz.selected);
  return o && o.type === 'text' ? o : null;
}

function onTextColor(color: string): void {
  if (editCtx) { applyEditColor(color); } else { updateSelectedText({ color: color }); }
}

function onBold(): void {
  if (editCtx) { applyEditBold(); return; }
  const o = pickedText();
  if (o) { updateSelectedText({ bold: !o.bold }); }
}

function onAlignText(): void {
  if (editCtx) { setEditAlign(editCtx.align === 'center' ? 'left' : 'center'); return; }
  const o = pickedText();
  if (o) { updateSelectedText({ align: o.align === 'center' ? 'left' : 'center' }); }
}

/** 고치고 있는 자재 자리표는 글을 비우고 마친다. 빈 글로 마치면 그 글이 도면에서 지워진다. */
function onDeleteText(): void {
  if (editCtx && editCtx.placeholder && commitActiveEdit) {
    editCtx.area.textContent = '';
    commitActiveEdit();
    return;
  }
  deleteSelected();
}

/** 글을 고치는 중에만 보이는, 자주 쓰는 글 넣기. */
function onEditPreset(e: MouseEvent): void {
  e.stopPropagation();
  const willShow = els.mtPresetMenu.hidden;
  closeMenus();
  if (willShow) { renderEditPresetMenu(); els.mtPresetMenu.hidden = false; }
}

function wireTextBar(): void {
  els.mt.addEventListener('mousedown', keepEditFocus);
  els.mtSize.addEventListener('change', onTextSize);
  els.mtText.querySelectorAll<HTMLElement>('.dws-swatch').forEach(function (sw) {
    onClick(sw, function () { onTextColor(sw.getAttribute('data-color')!); });
  });
  onClick(els.mtBold, onBold);
  onClick(els.mtAlign, onAlignText);
  onClick(document.getElementById('dws-mt-del-text'), onDeleteText);
  if (els.mtPresetMenu) { onClick(els.mtPresetBtn, onEditPreset); }
}

function wireImageBar(): void {
  onClick(els.mtRatio, toggleRatioLock);
  onClick(document.getElementById('dws-mt-del-image'), deleteSelected);
  initPartSelect();
  onClick(els.mtTrim, trimSelectedImage);
  onClick(els.mtFlipX, function () { flipSelectedImage('flipX'); });
  onClick(els.mtFlipY, function () { flipSelectedImage('flipY'); });
}

function wireSharedBar(): void {
  els.mtLockBtns.forEach(function (b) { onClick(b, toggleLockSelected); });
  els.mtEyedropBtns.forEach(function (b) {
    onClick(b, function () { if (eyedropArmed) { cancelEyedrop(); } else { armEyedrop(); } });
  });
}

function wireShapeBar(): void {
  els.mtShape.querySelectorAll<HTMLElement>('.dws-swatch').forEach(function (sw) {
    onClick(sw, function () { updateSelectedShape({ stroke: sw.getAttribute('data-shape-color')! }); });
  });
  els.mtStroke.addEventListener('change', function () { updateSelectedShape({ strokeWidth: parseInt(els.mtStroke.value, 10) }); });
  onClick(document.getElementById('dws-mt-del-shape'), deleteSelected);
}

/** 여럿을 골랐을 때 줄 맞추기. */
function wireAlignBar(): void {
  if (!els.alignToolbar) { return; }
  els.alignToolbar.querySelectorAll<HTMLElement>('[data-align]').forEach(function (b) {
    onClick(b, function () { alignSelected(b.getAttribute('data-align')); });
  });
}

function onLogoPick(e: MouseEvent): void {
  const b = (e.target as Element).closest('[data-logo]');
  if (!b) { return; }
  e.stopPropagation();
  setLogo(b.getAttribute('data-logo')!);
  hideLogoPopup();
}

export function wireMiniToolbar(): void {
  wireTextBar();
  wireImageBar();
  wireSharedBar();
  wireShapeBar();
  wireAlignBar();
  onClick(els.logoPopup, onLogoPick);
}
