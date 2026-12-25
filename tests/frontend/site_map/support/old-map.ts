/** 옛 지도 스크립트를 처음부터 다시 돌린다. */

import { readFileSync } from 'node:fs';
import type { MapOrder } from '../../../../frontend/site_map/kakao/state';

const OLD = readFileSync('static/js/measurement/map-view-kakao.js', 'utf8');

export interface OldMap {
  render(container: HTMLElement, orders: MapOrder[], options?: { onOpenDetail?: (id: number) => void }): Promise<boolean>;
}

export function runOldMap(): OldMap {
  const globals = window as unknown as Record<string, unknown>;
  Reflect.deleteProperty(globals, 'FomsMapViewKakao');
  (0, eval)(OLD);
  return globals['FomsMapViewKakao'] as OldMap;
}

/** 지도가 들어갈 칸. 열쇠가 빈 글이면 지도를 쓰지 않는 화면이다. */
export function mapBox(key = 'test-key'): HTMLElement {
  document.body.innerHTML = '<div id="map-content"></div>';
  const box = document.getElementById('map-content') as HTMLElement;
  box.setAttribute('data-kakao-js-key', key);
  return box;
}
