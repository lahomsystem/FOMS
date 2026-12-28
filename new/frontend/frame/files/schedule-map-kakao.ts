/** 카카오 지도 도구를 쓸 때 한 번만 불러온다. */
import { ask, offer } from '../../shell/hub';

const SDK_PROMISE = '__fomsKakaoSdkPromise';

export type LatLng = object;

export interface Bounds {
  extend(point: LatLng): void;
}

export interface KakaoMap {
  setBounds(bounds: Bounds, top: number, right: number, bottom: number, left: number): void;
  relayout(): void;
}

export interface KakaoMaps {
  load?(done: () => void): void;
  Map: new (container: Element, options: { center: LatLng; level: number }) => KakaoMap;
  LatLng: new (lat: number, lng: number) => LatLng;
  LatLngBounds: new () => Bounds;
  CustomOverlay: new (options: { map: KakaoMap; position: LatLng; content: Element; yAnchor: number }) => unknown;
  Polyline: new (options: { map: KakaoMap; path: LatLng[]; strokeWeight: number; strokeColor: string; strokeOpacity: number }) => unknown;
}

type WithKakao = Window & { kakao?: { maps?: KakaoMaps } };

const kakaoMaps = (): KakaoMaps | undefined => (window as WithKakao).kakao?.maps;

/** 지도 도구가 실린 뒤에만 부른다. */
export const loadedMaps = (): KakaoMaps => kakaoMaps() as KakaoMaps;

function inject(jsKey: string, done: (ready: boolean) => void): void {
  const script = document.createElement('script');
  script.id = 'foms-kakao-maps-sdk';
  script.async = true;
  script.src = `https://dapi.kakao.com/v2/maps/sdk.js?appkey=${encodeURIComponent(jsKey)}&autoload=false`;
  script.onload = () => {
    const maps = kakaoMaps();
    if (!maps || !maps.load) {
      done(false);
      return;
    }
    maps.load(() => done(!!kakaoMaps()?.Map));
  };
  // 카카오에 등록하지 않은 주소에서는 불러오기가 막힌다. 지도만 포기하고 경로 정보는 보인다.
  script.onerror = () => done(false);
  document.head.appendChild(script);
}

/** 지도를 쓸 수 있으면 true. 키가 없거나 막히면 false. */
export function loadKakaoSdk(jsKey: string): Promise<boolean> {
  if (kakaoMaps()?.Map) return Promise.resolve(true);
  const waiting = ask<Promise<boolean>>(SDK_PROMISE);
  if (waiting) return waiting;
  if (!jsKey) return Promise.resolve(false);
  const made = new Promise<boolean>((resolve) => inject(jsKey, resolve));
  offer(SDK_PROMISE, made, { forOldScripts: true });
  return made;
}
