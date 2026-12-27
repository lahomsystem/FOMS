// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 메뉴 · 확대 · 도움말 · 크게 보기. */
import { STAGE_H, STAGE_W } from './config';
import { els } from './els';
import { positionMiniToolbar } from './mini-toolbar';
import { clamp } from './rules';
import { viewUrl } from './server';
import { zoomSharp } from './stage';

export let zoom = 1;

/* 모달 창(<dialog> showModal — 계산 규칙 창·버전 기록·변경 메모·자동 채움·자동 배치 확인)이 열려 있나.
   열려 있으면 문서 단축키를 받지 않는다(실화면 QA 2026-10-25 V1: 초점이 창 밖 body 로 빠지면 창의 키 막기가 듣지 않아
   Ctrl+Z·T·P·E 가 흐린 바탕 뒤 그림에 먹었다). :modal 을 모르는 옛 브라우저는 열린 창을 모두 모달로 본다. */
export function modalDialogOpen() {
  const list = document.querySelectorAll('dialog[open]');
  for (let i = 0; i < list.length; i++) {
    try { if (list[i].matches(':modal')) { return true; } } catch (_) { return true; }
  }
  return false;
}

/** 저장된 도면 원본(asset-raw)을 라이트박스로 확대한다. */
export function openLightbox(key, alt) {
  if (!els.lightbox || !els.lightboxImg || !key) { return; }
  els.lightboxImg.src = viewUrl(key);
  els.lightboxImg.alt = String(alt || '저장된 도면 미리보기');
  els.lightbox.hidden = false;
}

/** 라이트박스를 닫고 src 를 비운다(대용량 원본 즉시 해제). */
export function closeLightbox() {
  if (!els.lightbox) { return; }
  els.lightbox.hidden = true;
  if (els.lightboxImg) { els.lightboxImg.removeAttribute('src'); }
}

export function fitZoom() {
  const avail = els.canvas.clientWidth - 48;
  let z = Math.min(1, avail / STAGE_W);
  if (!isFinite(z) || z <= 0) { z = 1; }
  setZoom(z);
}

/* 줌 범위 50%~400% — 슬라이더(#dws-zoom-range max=400)·휠·핀치·단축키 공용. */
export const ZOOM_MIN = 0.5;
export const ZOOM_MAX = 4;

/* 단축키 줌(Ctrl+=/-): 화면 가운데를 고정한 채 step 만큼 확대/축소. */
export function zoomByStep(delta) {
  const nz = clamp(Math.round((zoom + delta) * 100) / 100, ZOOM_MIN, ZOOM_MAX);
  if (nz === zoom) { return; }
  const cw = els.canvas.clientWidth, ch = els.canvas.clientHeight;
  const fx = (els.canvas.scrollLeft + cw / 2) / zoom, fy = (els.canvas.scrollTop + ch / 2) / zoom;
  setZoom(nz);
  els.canvas.scrollLeft = fx * nz - cw / 2;
  els.canvas.scrollTop = fy * nz - ch / 2;
}

/* 단축키 도움말 모달(#dws-help) — '?' 키 또는 앱바 '?' 버튼, Esc·바깥 클릭·✕ 로 닫는다. */
let helpReturnFocus = null;

export function isHelpOpen() { return !!(els.help && !els.help.hidden); }

export function openHelp() {
  if (!els.help) { return; }
  helpReturnFocus = document.activeElement;
  els.help.hidden = false;
  if (els.helpClose) { els.helpClose.focus(); }
}

export function closeHelp() {
  if (!els.help) { return; }
  els.help.hidden = true;
  if (helpReturnFocus && typeof helpReturnFocus.focus === 'function') { helpReturnFocus.focus(); }
  helpReturnFocus = null;
}

export function setZoom(z) {
  zoom = z;
  els.stage.style.setProperty('--dws-zoom', String(z));
  els.wrap.style.width = (STAGE_W * z) + 'px';
  els.wrap.style.height = (STAGE_H * z) + 'px';
  const pct = Math.round(z * 100);
  els.zoomRange.value = String(clamp(pct, 50, 400));
  els.zoomLabel.textContent = pct + '%';
  positionMiniToolbar();
  if (zoomSharp) { zoomSharp.zoom(z); }
}

function toggleMenu(menu) {
  const willShow = menu.hidden;
  closeMenus();
  menu.hidden = !willShow;
}

export function closeMenus() {
  if (els.presetMenu) { els.presetMenu.hidden = true; }
  if (els.shapeMenu) { els.shapeMenu.hidden = true; }
  if (els.exportMenu) { els.exportMenu.hidden = true; }
  if (els.toolsMenu) { els.toolsMenu.hidden = true; }
  if (els.mtPresetMenu) { els.mtPresetMenu.hidden = true; }
}
