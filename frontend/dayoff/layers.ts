/** 화면 위에 덮는 휴무 창과 아래쪽 알림 띠. */
import type { Html } from '../shell/html';
import { html, setHtml } from '../shell/html';

export function addLayer(mark: string, value: string, content: Html): HTMLElement {
  const layer = document.createElement('div');
  layer.className = 'fdo-layer';
  layer.setAttribute(mark, value);
  setHtml(layer, content);
  document.body.appendChild(layer);
  return layer;
}

/** 표시(`mark`)가 같은 알림 띠는 한 번에 하나만 보인다. */
export function showNotice(mark: string, message: string, shownFor = 2200): void {
  document.querySelector(`[${mark}]`)?.remove();
  const notice = addLayer(mark, '', html`<div class="fdo-toast" role="status">${message}</div>`);
  setTimeout(() => notice.remove(), shownFor);
}
