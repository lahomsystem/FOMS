/** 카카오 지도 도구 가운데 이 화면이 쓰는 것의 모양. */

export interface LatLng {
  getLat(): number;
  getLng(): number;
}

export interface LatLngBounds {
  extend(point: LatLng): void;
  isEmpty(): boolean;
  /** 카카오 설명서의 이름은 `contain` 이다. `contains` 로 바뀐 판도 받는다. */
  contain?: (point: LatLng) => boolean;
  contains?: (point: LatLng) => boolean;
}

/** 지도 위에 올리는 요소. 핀과 창에 쓴다. */
export interface MapOverlay {
  setMap(map: KakaoMap | null): void;
  getMap(): KakaoMap | null;
  setZIndex(order: number): void;
  getPosition(): LatLng;
}

export interface MapLine {
  setMap(map: KakaoMap | null): void;
}

export interface KakaoMap {
  getLevel(): number;
  setLevel(level: number, options?: { anchor?: LatLng }): void;
  getCenter(): LatLng;
  getBounds(): LatLngBounds;
  setBounds(bounds: LatLngBounds, top: number, right: number, bottom: number, left: number): void;
  panTo(point: LatLng): void;
  panBy(dx: number, dy: number): void;
  relayout(): void;
  addControl(control: object, place: number): void;
  getProjection(): { containerPointFromCoords?: (point: LatLng) => { x: number; y: number } };
}

interface OverlayOptions {
  map: KakaoMap | null;
  position: LatLng;
  content: HTMLElement;
  xAnchor: number;
  yAnchor: number;
  zIndex: number;
}

interface LineOptions {
  map: KakaoMap | null;
  path: LatLng[];
  strokeWeight: number;
  strokeColor: string;
  strokeOpacity: number;
  strokeStyle: string;
}

export interface KakaoMaps {
  /** 지도 본체를 받아 온다. 이것이 끝나야 아래 도구가 생긴다. */
  load?: (done: () => void) => void;
  Map: new (element: HTMLElement, options: { center: LatLng; level: number }) => KakaoMap;
  LatLng: new (lat: number, lng: number) => LatLng;
  LatLngBounds: new (southWest?: LatLng, northEast?: LatLng) => LatLngBounds;
  CustomOverlay: new (options: OverlayOptions) => MapOverlay;
  Polyline: new (options: LineOptions) => MapLine;
  ZoomControl: new () => object;
  ControlPosition: { RIGHT: number };
  event: { addListener(target: KakaoMap, kind: string, act: () => void): void };
}

declare global {
  interface Window {
    kakao?: { maps?: KakaoMaps };
    /** 화면 머리에서 먼저 받기 시작한 지도 도구. 다 받으면 쓸 수 있는지를 알려 준다. */
    __FOMS_KAKAO_SDK?: Promise<boolean>;
  }
}

/** 다 받은 지도 도구. 지도가 뜬 다음에만 부른다. */
export function kakaoMaps(): KakaoMaps {
  return window.kakao?.maps as KakaoMaps;
}
