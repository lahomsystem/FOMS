/** 화면 위에 덮는 휴무 창과 아래쪽 알림 띠. */
import type { Html } from '../../shell/html';
import { html, setHtml } from '../../shell/html';

export type LayerName = 'sheet' | 'mine';

function addLayer(mark: string, value: string, content: Html): HTMLElement {
  const layer = document.createElement('div');
  layer.className = 'fdo-layer';
  layer.setAttribute(mark, value);
  setHtml(layer, content);
  document.body.appendChild(layer);
  return layer;
}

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

/** 알림 띠는 한 번에 하나만 보인다. */
export function showToast(message: string, shownFor = 2200): void {
  document.querySelector('[data-fdo-toast]')?.remove();
  const toast = addLayer('data-fdo-toast', '', html`<div class="fdo-toast" role="status">${message}</div>`);
  setTimeout(() => toast.remove(), shownFor);
}

export function showProblem(place: HTMLElement, problem: string): void {
  setHtml(place, html`<div class="fdo-warn" role="alert">${problem}</div>`);
}
