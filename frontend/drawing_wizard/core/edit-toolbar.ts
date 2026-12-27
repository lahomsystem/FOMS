// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 글을 고치는 동안 쓰는 도구 줄. */
import { placeFloatingBar } from './align';
import { insertPlainText } from './clipboard';
import { PRESETS } from './config';
import { els } from './els';
import { closeMenus, zoom } from './menus';
import { userPresets } from './preset-menu';
import { sizeOrDefault } from './rules';
import { editCtx, selectAllIn, selectionInside } from './text-edit';

function applyEditStyle(cmd, value) {
  if (!editCtx) { return; }
  const area = editCtx.area;
  area.focus();
  try { document.execCommand('styleWithCSS', false, true); } catch (_) { /* noop */ }
  if (!selectionInside(area)) { selectAllIn(area); }   // collapsed/외부 = 전체 적용
  try { document.execCommand(cmd, false, value); } catch (_) { /* noop */ }
}

function applyEditColor(color) { applyEditStyle('foreColor', color); syncEditToolbar(); }

export function applyEditBold() { applyEditStyle('bold', null); syncEditToolbar(); }

export function setEditFontSize(size) {
  if (!editCtx) { return; }
  editCtx.size = sizeOrDefault(size);
  editCtx.area.style.fontSize = (editCtx.size * zoom) + 'px';
  editCtx.area.focus();
  positionEditToolbar();
}

export function setEditAlign(align) {
  if (!editCtx) { return; }
  editCtx.align = (align === 'center') ? 'center' : 'left';
  editCtx.area.style.textAlign = editCtx.align;
  editCtx.area.focus();
  syncEditToolbar();
}

/* ---- 리치 편집: 편집 중 미니바(오버레이 위 고정, 삭제 버튼 숨김) -------- */
export function showEditToolbar() {
  els.mtText.hidden = false;
  els.mtImage.hidden = true;
  els.mtShape.hidden = true;
  els.mt.hidden = false;
  els.mt.classList.add('dws-mt-editing');   // CSS: 편집 중 삭제 버튼 숨김
  els.mt.classList.toggle('dws-mt-placeholder', !!(editCtx && editCtx.placeholder));   // 자리표 편집 중엔 삭제 버튼 노출
  syncEditToolbar();
  positionEditToolbar();
}

export function hideEditToolbar() {
  els.mt.classList.remove('dws-mt-editing');
  els.mt.classList.remove('dws-mt-placeholder');
  els.mt.hidden = true;
  if (els.mtPresetMenu) { els.mtPresetMenu.hidden = true; }
}

export function positionEditToolbar() {
  if (!editCtx) { return; }
  const r = editCtx.area.getBoundingClientRect();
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
  const menu = els.mtPresetMenu;
  if (!menu) { return; }
  menu.textContent = '';
  Object.keys(PRESETS).forEach(function (kind) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'dws-menu-item';
    b.textContent = PRESETS[kind];
    b.addEventListener('click', function (e) { e.stopPropagation(); insertPresetIntoEdit(PRESETS[kind]); closeMenus(); });
    menu.appendChild(b);
  });
  userPresets.forEach(function (p) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'dws-menu-item dws-preset-ins';
    b.textContent = p.label || p.text;
    b.title = p.text;
    b.addEventListener('click', function (e) { e.stopPropagation(); insertPresetIntoEdit(p.text); closeMenus(); });
    menu.appendChild(b);
  });
}
