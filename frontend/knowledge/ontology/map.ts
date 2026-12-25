/**
 * 온톨로지의 '유형 지도' 화면을 켠다.
 *
 * 지도는 자리(root)와 주소만 있으면 그려진다. 유형을 누르면 그 유형의 지식 표(?tab=table&type=…)로 간다.
 */

import type { Display } from '../lib/types';
import { safeJsonParse } from '../shell/dom';
import { startTypeMap } from './type-map';

export function startOntoMap(page: Element | null): void {
  const root = document.querySelector<HTMLElement>('[data-ds-onto-map]');
  if (!page || !root) return;
  const pageUrl = page.getAttribute('data-page-url') || '/brain';

  function fire(name: string, detail?: object): void {
    root!.dispatchEvent(new CustomEvent(name, { detail: detail || {} }));
  }

  root.addEventListener('brain:open-table', function (event) {
    const detail = (event as CustomEvent<{ type?: string }>).detail;
    const type = (detail && detail.type) || '';
    window.location.href = pageUrl + '?tab=table' + (type ? '&type=' + encodeURIComponent(type) : '');
  });
  document.addEventListener('DOMContentLoaded', function () { fire('brain:tab', { tab: 'map' }); }, { once: true });

  startTypeMap({
    root: root,
    display: safeJsonParse<Display>(page.getAttribute('data-display'), {} as Display),
    urls: { typeMap: root.getAttribute('data-type-map-url') as string,
            cytoscape: root.getAttribute('data-cytoscape-url') as string,
            dagre: root.getAttribute('data-dagre-url') as string },
    fire: fire
  });
}

startOntoMap(document.querySelector('[data-ds-onto]'));
