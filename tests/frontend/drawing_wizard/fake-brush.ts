/** happy-dom 에 없는 2d 붓과 그림 불러오기를 흉내 낸다. */
import { vi } from 'vitest';

export interface Brush {
  /** 붓이 받은 일. `fillText("가나",0,20)` 처럼 부른 차례대로 적힌다. */
  drawn: string[];
  /** `getImageData` 가 돌려줄 점. 처음에는 모두 투명하다. */
  pixels: (x: number, y: number, width: number, height: number) => Uint8ClampedArray;
  /** 불러온 그림의 크기. 주소를 보고 정한다. */
  sizeOf: (src: string) => { width: number; height: number };
  /** 참을 돌려주면 그 주소의 그림은 불러오지 못한다. */
  broken: (src: string) => boolean;
}

/** 한글 · 한자처럼 넓은 글자는 글자 크기만큼, 나머지는 반만큼 폭을 차지한다. */
function widthOf(text: string, font: string): number {
  const size = Number(/([\d.]+)px/.exec(font)?.[1] ?? 10);
  return Array.from(text).reduce((sum, letter) => sum + (letter > '\u1100' ? size : size / 2), 0);
}

const shown = (value: unknown): string => (typeof value === 'object' && value ? value.constructor.name : JSON.stringify(value) ?? 'undefined');

type Values = Record<string | symbol, unknown>;

/** 읽은 적 없는 이름은 부르면 적어 두기만 하는 함수다. */
function fakeContext(canvas: HTMLCanvasElement, brush: Brush): unknown {
  const values: Values = {
    canvas,
    font: '10px sans-serif',
    measureText: (text: string) => ({ width: widthOf(text, String(values.font)), actualBoundingBoxAscent: 0, actualBoundingBoxDescent: 0 }),
    getImageData: (x: number, y: number, width: number, height: number) => ({ width, height, data: brush.pixels(x, y, width, height) }),
    createImageData: (width: number, height: number) => ({ width, height, data: new Uint8ClampedArray(width * height * 4) }),
  };
  return new Proxy(values, {
    get: (known, name) => {
      if (name in known || typeof name === 'symbol') return known[name];
      return (...args: unknown[]) => { brush.drawn.push(`${name}(${args.map(shown).join(',')})`); return {}; };
    },
    set: (known, name, value) => {
      known[name] = value;
      if (name === 'fillStyle' || name === 'strokeStyle' || name === 'globalAlpha') brush.drawn.push(`${name}=${shown(value)}`);
      return true;
    },
  });
}

function fakeCanvas(brush: Brush): void {
  const made = new WeakMap<HTMLCanvasElement, unknown>();
  const canvas = HTMLCanvasElement.prototype;
  vi.spyOn(canvas, 'getContext').mockImplementation(function (this: HTMLCanvasElement) {
    if (!made.has(this)) made.set(this, fakeContext(this, brush));
    return made.get(this) as null;
  });
  vi.spyOn(canvas, 'toDataURL').mockImplementation(function (this: HTMLCanvasElement, type = 'image/png') {
    return `data:${type};base64,${btoa(`${this.width}x${this.height}`)}`;
  });
  vi.spyOn(canvas, 'toBlob').mockImplementation(function (this: HTMLCanvasElement, done: BlobCallback, type = 'image/png') {
    const blob = new Blob([`${this.width}x${this.height}`], { type });
    void Promise.resolve().then(() => { done(blob); });
  });
}

/** 그림은 주소를 받은 바로 다음에 다 불러온 것으로 한다. */
function fakeImages(brush: Brush): () => void {
  const image = HTMLImageElement.prototype;
  const names = ['src', 'complete', 'naturalWidth', 'naturalHeight'] as const;
  const before = names.map((name) => Object.getOwnPropertyDescriptor(image, name)!);
  const loaded = new WeakSet<HTMLImageElement>();
  const side = (key: 'width' | 'height') => ({
    configurable: true,
    get(this: HTMLImageElement) { return loaded.has(this) ? brush.sizeOf(this.src)[key] : 0; },
  });
  Object.defineProperty(image, 'src', {
    configurable: true,
    get(this: HTMLImageElement) { return this.getAttribute('src') ?? ''; },
    set(this: HTMLImageElement, src: string) {
      this.setAttribute('src', src);
      loaded.delete(this);
      void Promise.resolve().then(() => {
        if (this.getAttribute('src') !== src) return;
        if (!brush.broken(src)) loaded.add(this);
        this.dispatchEvent(new Event(brush.broken(src) ? 'error' : 'load'));
      });
    },
  });
  Object.defineProperty(image, 'complete', { configurable: true, get(this: HTMLImageElement) { return !this.getAttribute('src') || loaded.has(this); } });
  Object.defineProperty(image, 'naturalWidth', side('width'));
  Object.defineProperty(image, 'naturalHeight', side('height'));
  return () => { names.forEach((name, index) => { Object.defineProperty(image, name, before[index]!); }); };
}

/** 붓과 그림을 흉내로 바꾼다. 돌려준 `leave` 를 부르면 그림이 되돌아온다(붓은 `vi.restoreAllMocks` 가 되돌린다). */
export function giveBrush(): { brush: Brush; leave(): void } {
  const brush: Brush = {
    drawn: [],
    pixels: (_x, _y, width, height) => new Uint8ClampedArray(width * height * 4),
    sizeOf: () => ({ width: 400, height: 300 }),
    broken: () => false,
  };
  fakeCanvas(brush);
  return { brush, leave: fakeImages(brush) };
}
