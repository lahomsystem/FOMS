/** 글을 고치는 동안 쓰는 도구 줄. */
import { placeFloatingBar } from './align';
import { insertPlainText } from './clipboard';
import { PRESETS } from './config';
import { els } from './els';
import { closeMenus, zoom } from './menus';
import { menuButton, userPresets } from './preset-menu';
import { sizeOrDefault } from './rules';
import { editCtx, selectAllIn, selectionInside } from './text-edit';

/** 고른 글에 색이나 굵기를 입힌다. 고른 데가 없으면 글 전체에 입힌다. */
function applyEditStyle(cmd: string, value?: string): void {
  if (!editCtx) { return; }
  const area = editCtx.area;
  area.focus();
  try { document.execCommand('styleWithCSS', false, 'true'); } catch (_) { /* 모르는 브라우저에서는 그냥 둔다 */ }
  if (!selectionInside(area)) { selectAllIn(area); }
  try { document.execCommand(cmd, false, value); } catch (_) { /* 모르는 브라우저에서는 그냥 둔다 */ }
}

export function applyEditColor(color: string): void { applyEditStyle('foreColor', color); syncEditToolbar(); }

export function applyEditBold(): void { applyEditStyle('bold'); syncEditToolbar(); }

export function setEditFontSize(size: number): void {
  if (!editCtx) { return; }
  editCtx.size = sizeOrDefault(size);
  editCtx.area.style.fontSize = (editCtx.size * zoom) + 'px';
  editCtx.area.focus();
  positionEditToolbar();
}

export function setEditAlign(align: string): void {
  if (!editCtx) { return; }
  editCtx.align = (align === 'center') ? 'center' : 'left';
  editCtx.area.style.textAlign = editCtx.align;
  editCtx.area.focus();
  syncEditToolbar();
}

/** 고치는 칸 위에 도구 줄을 띄운다. 삭제 단추는 자재 자리표를 고칠 때만 보인다(CSS 가 가린다). */
export function showEditToolbar(): void {
  els.mtText.hidden = false;
  els.mtImage.hidden = true;
  els.mtShape.hidden = true;
  els.mt.hidden = false;
  els.mt.classList.add('dws-mt-editing');
  els.mt.classList.toggle('dws-mt-placeholder', !!(editCtx && editCtx.placeholder));
  syncEditToolbar();
  positionEditToolbar();
}

export function hideEditToolbar(): void {
  els.mt.classList.remove('dws-mt-editing');
  els.mt.classList.remove('dws-mt-placeholder');
  els.mt.hidden = true;
  if (els.mtPresetMenu) { els.mtPresetMenu.hidden = true; }
}

export function positionEditToolbar(): void {
  if (!editCtx) { return; }
  const r = editCtx.area.getBoundingClientRect();
  placeFloatingBar(els.mt, { left: r.left, top: r.top, bottom: r.bottom }, 0);
}

/** 도구 줄을 고치는 글에 맞춘다. 커서 자리의 색과 굵기는 정확히 알기 어려워 눌린 표시를 하지 않는다. */
function syncEditToolbar(): void {
  if (!editCtx) { return; }
  els.mtSize.value = String(editCtx.size);
  els.mtAlign.textContent = (editCtx.align === 'center') ? '중' : '좌';
  els.mtAlign.classList.toggle('dws-active', editCtx.align === 'center');
  els.mtText.querySelectorAll('.dws-swatch').forEach(function (sw) { sw.classList.remove('dws-active'); });
  els.mtBold.classList.remove('dws-active');
}

/** 고치던 글의 커서 자리에 문구를 넣는다. 고치기는 끝나지 않는다. */
function insertPresetIntoEdit(text: string): void {
  if (!editCtx) { return; }
  editCtx.area.focus();
  insertPlainText(text);
  positionEditToolbar();
}

/** 문구 메뉴를 다시 채운다. 여기서는 넣기만 하고, 저장하고 지우는 것은 위쪽 막대의 메뉴에서 한다. */
export function renderEditPresetMenu(): void {
  const menu = els.mtPresetMenu;
  if (!menu) { return; }
  menu.textContent = '';
  function add(cls: string, label: string, text: string): HTMLButtonElement {
    const b = menuButton(cls, label);
    b.addEventListener('click', function (e) { e.stopPropagation(); insertPresetIntoEdit(text); closeMenus(); });
    menu.appendChild(b);
    return b;
  }
  Object.values(PRESETS).forEach(function (label) { add('dws-menu-item', label, label); });
  userPresets.forEach(function (p) { add('dws-menu-item dws-preset-ins', p.label || p.text, p.text).title = p.text; });
}
