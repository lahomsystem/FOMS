/** 시공자의 휴무 창 둘(신청 · 내 휴무)을 열고 닫는다. */
import type { Html } from '../../shell/html';
import { html, setHtml } from '../../shell/html';
import { addLayer, showNotice } from '../layers';

export type LayerName = 'sheet' | 'mine';

/** 열려 있던 휴무 창을 닫고 새 창을 연다. */
export function openLayer(name: LayerName, content: Html): void {
  closeLayers();
  addLayer('data-fdo-layer', name, content);
}

/** 창에서 내용이 들어갈 자리. 창이 닫혔으면 null 이다. */
export function layerBody(name: LayerName): HTMLElement | null {
  return document.querySelector(`[data-fdo-layer="${name}"] [data-fdo-main]`);
}

export function closeLayers(): void {
  document.querySelectorAll('[data-fdo-layer]').forEach((layer) => layer.remove());
}

export function closeOnEscape(event: KeyboardEvent): void {
  if (event.key === 'Escape') closeLayers();
}

export function showToast(message: string, shownFor?: number): void {
  showNotice('data-fdo-toast', message, shownFor);
}

export function showProblem(place: HTMLElement, problem: string): void {
  setHtml(place, html`<div class="fdo-warn" role="alert">${problem}</div>`);
}
