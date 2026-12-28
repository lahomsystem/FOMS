/** 메뉴 · 확대 · 도움말 · 크게 보기. */
import { STAGE_H, STAGE_W } from './config';
import { els } from './els';
import { positionMiniToolbar } from './mini-toolbar';
import { clamp } from './rules';
import { viewUrl } from './server';
import { zoomSharp } from './stage';

export let zoom = 1;

/** 뒤를 막는 창이 열려 있는지. 열려 있으면 단축키가 뒤의 도면을 고치지 않게 막는다.
    `:modal` 을 모르는 브라우저에서는 열린 창을 모두 뒤를 막는 창으로 본다. */
export function modalDialogOpen(): boolean {
  const list = document.querySelectorAll('dialog[open]');
  for (let i = 0; i < list.length; i++) {
    try { if (list[i]!.matches(':modal')) { return true; } } catch (_) { return true; }
  }
  return false;
}

/** 저장된 도면을 크게 본다. */
export function openLightbox(key: string, alt?: string | null): void {
  if (!els.lightbox || !els.lightboxImg || !key) { return; }
  els.lightboxImg.src = viewUrl(key);
  els.lightboxImg.alt = String(alt || '저장된 도면 미리보기');
  els.lightbox.hidden = false;
}

/** 크게 보던 것을 닫는다. 큰 그림이 메모리에 남지 않게 주소도 지운다. */
export function closeLightbox(): void {
  if (!els.lightbox) { return; }
  els.lightbox.hidden = true;
  if (els.lightboxImg) { els.lightboxImg.removeAttribute('src'); }
}

/** 도면이 화면 폭에 들어오게 줄인다. 원래보다 키우지는 않는다. */
export function fitZoom(): void {
  const avail = els.canvas.clientWidth - 48;
  let z = Math.min(1, avail / STAGE_W);
  if (!isFinite(z) || z <= 0) { z = 1; }
  setZoom(z);
}

/* 배율의 한도. 템플릿의 배율 막대에도 같은 값(50~400)이 적혀 있다. */
export const ZOOM_MIN = 0.5;
export const ZOOM_MAX = 4;

/** 보고 있는 데의 가운데를 그대로 두고 배율을 바꾼다(Ctrl+= · Ctrl+-). */
export function zoomByStep(delta: number): void {
  const nz = clamp(Math.round((zoom + delta) * 100) / 100, ZOOM_MIN, ZOOM_MAX);
  if (nz === zoom) { return; }
  const cw = els.canvas.clientWidth, ch = els.canvas.clientHeight;
  const fx = (els.canvas.scrollLeft + cw / 2) / zoom, fy = (els.canvas.scrollTop + ch / 2) / zoom;
  setZoom(nz);
  els.canvas.scrollLeft = fx * nz - cw / 2;
  els.canvas.scrollTop = fy * nz - ch / 2;
}

/** 도움말을 열기 전에 초점이 있던 데. 닫으면 거기로 돌아간다. */
let helpReturnFocus: HTMLElement | null = null;

export function isHelpOpen(): boolean { return !!(els.help && !els.help.hidden); }

export function openHelp(): void {
  if (!els.help) { return; }
  helpReturnFocus = document.activeElement as HTMLElement | null;
  els.help.hidden = false;
  if (els.helpClose) { els.helpClose.focus(); }
}

export function closeHelp(): void {
  if (!els.help) { return; }
  els.help.hidden = true;
  if (helpReturnFocus && typeof helpReturnFocus.focus === 'function') { helpReturnFocus.focus(); }
  helpReturnFocus = null;
}

export function setZoom(z: number): void {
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

/** 메뉴 하나를 여닫는다. 다른 메뉴는 닫힌다. */
export function toggleMenu(menu: HTMLElement): void {
  const willShow = menu.hidden;
  closeMenus();
  menu.hidden = !willShow;
}

export function closeMenus(): void {
  if (els.presetMenu) { els.presetMenu.hidden = true; }
  if (els.shapeMenu) { els.shapeMenu.hidden = true; }
  if (els.exportMenu) { els.exportMenu.hidden = true; }
  if (els.toolsMenu) { els.toolsMenu.hidden = true; }
  if (els.mtPresetMenu) { els.mtPresetMenu.hidden = true; }
}
