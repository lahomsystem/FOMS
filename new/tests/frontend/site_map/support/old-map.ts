/** 옛 지도와 새 지도를 저마다 처음 상태로 불러온다. */

import { readFileSync } from 'node:fs';
import { vi } from 'vitest';

const OLD = readFileSync('static/js/measurement/map-view-kakao.js', 'utf8').replace(/\r\n/g, '\n');

/** 옛 스크립트가 전역으로 내놓던 것. 새 map.ts 가 같은 이름으로 내보낸다. */
export type SiteMap = Pick<typeof import('../../../../frontend/site_map/kakao/map'), 'isUsable' | 'isActive' | 'warm' | 'render' | 'updateMarkers'>;

export function runOldMap(): SiteMap {
  const globals = window as unknown as Record<string, unknown>;
  Reflect.deleteProperty(globals, 'FomsMapViewKakao');
  (0, eval)(OLD);
  return globals['FomsMapViewKakao'] as SiteMap;
}

/** 새 지도. 부를 때마다 앞 시험의 상태가 남지 않은 새것을 준다. */
export async function freshMap() {
  vi.resetModules();
  const map = await import('../../../../frontend/site_map/kakao/map');
  const { state } = await import('../../../../frontend/site_map/kakao/state');
  return { map, state };
}

/** 지도가 들어갈 칸. 열쇠가 빈 글이면 지도를 쓰지 않는 화면이다. */
export function mapBox(key = 'test-key'): HTMLElement {
  document.body.innerHTML = '<div id="map-content"></div>';
  const box = document.getElementById('map-content') as HTMLElement;
  box.setAttribute('data-kakao-js-key', key);
  return box;
}
