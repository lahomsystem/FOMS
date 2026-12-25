/** 가짜 카카오 지도. 화면이 지도에 시킨 일을 차례대로 적고, 지도에 올린 요소는 지도 칸 안에 진짜로 붙인다. */

import type { KakaoMap, KakaoMaps, LatLng, LatLngBounds, MapOverlay } from '../../../../frontend/site_map/kakao/sdk';

export interface FakeKakao {
  maps: KakaoMaps;
  /** 지도에 시킨 일. 먼저 시킨 것이 앞에 있다. */
  calls: unknown[][];
  /** 지금 줌. 작을수록 크게 보인다. */
  level: number;
  /** 지금 화면에 보이는 범위의 남서쪽과 북동쪽. 처음에는 온 세상이다. */
  view: [number, number, number, number];
  /** 지도에 단 이벤트를 일으킨다. */
  fire(kind: string): void;
}

class Point implements LatLng {
  constructor(private readonly lat: number, private readonly lng: number) {}
  getLat(): number { return this.lat; }
  getLng(): number { return this.lng; }
}

const pointText = (point: LatLng): string => `${point.getLat()},${point.getLng()}`;

class Bounds implements LatLngBounds {
  readonly points: LatLng[];
  constructor(southWest?: LatLng, northEast?: LatLng) {
    this.points = [southWest, northEast].filter((point) => point !== undefined);
  }
  extend(point: LatLng): void { this.points.push(point); }
  isEmpty(): boolean { return this.points.length === 0; }
  contain(point: LatLng): boolean {
    const inside = (value: number, all: number[]): boolean => value >= Math.min(...all) && value <= Math.max(...all);
    return inside(point.getLat(), this.points.map((p) => p.getLat())) && inside(point.getLng(), this.points.map((p) => p.getLng()));
  }
}

const boundsText = (bounds: LatLngBounds): string => (bounds as Bounds).points.map(pointText).join(' ~ ');

/** 가짜 도구들이 함께 보는 것. */
interface Screen {
  level: number;
  view: FakeKakao['view'];
  /** 지도마다 그 지도가 그려진 칸. */
  elements: Map<KakaoMap, HTMLElement>;
  note(...what: unknown[]): void;
}

/** 위도 1도를 1000px 로 친다. 좌표가 0.04도 안으로 가까우면 멀리 볼 때 핀이 겹친다. */
function mapOn(screen: Screen): KakaoMaps['Map'] {
  return class implements KakaoMap {
    private center: LatLng;
    constructor(element: HTMLElement, options: { center: LatLng; level: number }) {
      screen.elements.set(this, element);
      this.center = options.center;
    }
    getLevel(): number { return screen.level; }
    setLevel(next: number, options?: { anchor?: LatLng }): void {
      screen.level = next;
      screen.note('setLevel', next, options?.anchor ? pointText(options.anchor) : null);
    }
    getCenter(): LatLng { return this.center; }
    getBounds(): LatLngBounds {
      const [south, west, north, east] = screen.view;
      return new Bounds(new Point(south, west), new Point(north, east));
    }
    setBounds(bounds: LatLngBounds, ...padding: number[]): void { screen.note('setBounds', boundsText(bounds), ...padding); }
    panTo(point: LatLng): void { this.center = point; screen.note('panTo', pointText(point)); }
    panBy(dx: number, dy: number): void { screen.note('panBy', dx, dy); }
    relayout(): void { screen.note('relayout'); }
    addControl(): void { screen.note('addControl'); }
    getProjection(): ReturnType<KakaoMap['getProjection']> {
      return { containerPointFromCoords: (point) => ({ x: point.getLng() * 1000, y: point.getLat() * 1000 }) };
    }
  };
}

function overlayOn(screen: Screen): KakaoMaps['CustomOverlay'] {
  return class implements MapOverlay {
    private map: KakaoMap | null = null;
    constructor(private readonly options: ConstructorParameters<KakaoMaps['CustomOverlay']>[0]) {
      const { content, position, xAnchor, yAnchor, zIndex } = options;
      screen.note('CustomOverlay', content.className, pointText(position), xAnchor, yAnchor, zIndex);
      this.put(options.map);
    }
    setMap(map: KakaoMap | null): void {
      screen.note('overlay.setMap', this.options.content.className, map !== null);
      this.put(map);
    }
    private put(map: KakaoMap | null): void {
      this.map = map;
      if (map) screen.elements.get(map)?.append(this.options.content);
      else this.options.content.remove();
    }
    getMap(): KakaoMap | null { return this.map; }
    setZIndex(order: number): void { screen.note('overlay.setZIndex', this.options.content.className, order); }
    getPosition(): LatLng { return this.options.position; }
  };
}

function lineOn(screen: Screen): KakaoMaps['Polyline'] {
  return class {
    constructor({ map, path, ...look }: ConstructorParameters<KakaoMaps['Polyline']>[0]) {
      screen.note('Polyline', map !== null, path.map(pointText), look);
    }
    setMap(map: KakaoMap | null): void { screen.note('line.setMap', map !== null); }
  };
}

export function fakeKakao(level = 8): FakeKakao {
  const calls: unknown[][] = [];
  const listeners = new Map<string, (() => void)[]>();
  const screen: Screen = { level, view: [-90, -180, 90, 180], elements: new Map(), note: (...what) => { calls.push(what); } };
  return {
    calls,
    get level() { return screen.level; },
    set level(next) { screen.level = next; },
    get view() { return screen.view; },
    set view(next) { screen.view = next; },
    fire: (kind) => { (listeners.get(kind) ?? []).forEach((act) => { act(); }); },
    maps: {
      load: (done) => { done(); },
      Map: mapOn(screen),
      LatLng: Point,
      LatLngBounds: Bounds,
      CustomOverlay: overlayOn(screen),
      Polyline: lineOn(screen),
      ZoomControl: class {},
      ControlPosition: { RIGHT: 1 },
      event: {
        addListener: (_, kind, act) => { listeners.set(kind, [...(listeners.get(kind) ?? []), act]); },
      },
    },
  };
}
