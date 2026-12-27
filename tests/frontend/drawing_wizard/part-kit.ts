/** 그림 종류 코드를 옛 스크립트와 새 모듈로 한 벌씩 꺼내, 같은 자료를 넣어 견주는 도구. */

import { vi } from 'vitest';
import type * as ai from '../../../frontend/drawing_wizard/part/ai';
import type * as spot from '../../../frontend/drawing_wizard/part/badge-spot';
import type * as text from '../../../frontend/drawing_wizard/part/badge-text';
import type * as badges from '../../../frontend/drawing_wizard/part/badges';
import type * as memory from '../../../frontend/drawing_wizard/part/memory';
import type * as pair from '../../../frontend/drawing_wizard/part/pair';
import type * as status from '../../../frontend/drawing_wizard/part/status';
import type { ImageObject, Part, PartLabel, Sheet, SheetObject } from '../../../frontend/drawing_wizard/core/types';
import { hung, runOldFile, same, type Side } from '../drawing_detail/document';

export interface Kit {
  ai: typeof ai;
  badges: typeof badges;
  memory: typeof memory;
  pair: typeof pair;
  spot: typeof spot;
  status: typeof status;
  text: typeof text;
}

const OLD_FILES = ['ai', 'memory', 'pair', 'badge-spot', 'status', 'badges'];
const NAMES = ['FomsPartAI', 'FomsPartMemory', 'FomsPartPair', 'FomsPartBadgeSpot', 'FomsPartStatus', 'FomsPartBadges', 'ort'];

export const LABELS: PartLabel[] = ['정면·내부', '정면·도어', '입체·내부', '입체·도어', '평면·상판', '서랍 단면', '부품 상세', '사진', '그림 아님',
  '탑뷰', '사이드뷰', '미분류'];

function oldKit(): Kit {
  OLD_FILES.forEach((name) => runOldFile(`drawing/part-${name}`));
  return { ai: hung.FomsPartAI, badges: hung.FomsPartBadges, memory: hung.FomsPartMemory, pair: hung.FomsPartPair,
    spot: hung.FomsPartBadgeSpot, status: hung.FomsPartStatus, text: hung.FomsPartBadges } as Kit;
}

/** 문서를 새로 연 것처럼 모듈을 처음부터 다시 읽는다. */
async function newKit(): Promise<Kit> {
  vi.resetModules();
  return {
    ai: await import('../../../frontend/drawing_wizard/part/ai'),
    badges: await import('../../../frontend/drawing_wizard/part/badges'),
    memory: await import('../../../frontend/drawing_wizard/part/memory'),
    pair: await import('../../../frontend/drawing_wizard/part/pair'),
    spot: await import('../../../frontend/drawing_wizard/part/badge-spot'),
    status: await import('../../../frontend/drawing_wizard/part/status'),
    text: await import('../../../frontend/drawing_wizard/part/badge-text'),
  };
}

/** 한 장면을 옛것과 새것으로 돌려 답이 같은지 본다. `before` 는 스크립트를 읽기 전에 할 일이다. */
export function sameParts<T>(scene: (kit: Kit) => T | Promise<T>, before: () => void = () => undefined): Promise<T> {
  return same(NAMES, async (side: Side) => {
    before();
    return scene(side === '옛' ? oldKit() : await newKit());
  });
}

/** 언제 돌려도 같은 차례로 나오는 무작위 수. */
export function dice(seed: number): { next(): number; pick<T>(from: readonly T[]): T; upTo(n: number): number } {
  let now = seed;
  const next = (): number => {
    now = (now * 1103515245 + 12345) % 2147483648;
    return now / 2147483648;
  };
  return { next, pick: (from) => from[Math.floor(next() * from.length)]!, upTo: (n) => Math.floor(next() * n) };
}

export type Dice = ReturnType<typeof dice>;

export function anyPart(roll: Dice): Part | undefined {
  if (roll.next() < 0.1) return undefined;
  const part: Part = { label: roll.pick(LABELS), src: roll.pick(['ai', 'user']) };
  if (roll.next() < 0.8) part.ai = roll.pick(LABELS);
  if (roll.next() < 0.8) part.conf = roll.upTo(1001) / 1000;
  if (roll.next() < 0.7) part.head = roll.pick(['h0', 'h1', 'h1.m']);
  return part;
}

export function picture(id: string, more: Partial<ImageObject> = {}): ImageObject {
  return { id, type: 'image', x: 0, y: 0, w: 100, h: 80, rotation: 0, key: `orders/7/drawing_wizard/assets/${id}.png`,
    natural_w: 100, natural_h: 80, ...more };
}

export function sheetOf(...objects: SheetObject[]): Sheet {
  return { id: 's1', name: '1', form: { checks: {}, layout: { cols: [], addr: 0, rows: [], top: 0 }, cell_font: 12 }, objects };
}

/** 불러온 그림. 점은 `pixel(몇째 점, 색)` 이 정한다. */
export function loadedPicture(w: number, h: number, pixel: (at: number, color: number) => number = () => 255): HTMLImageElement {
  const img = document.createElement('img');
  Object.defineProperties(img, { naturalWidth: { value: w }, naturalHeight: { value: h } });
  pixels.set(img, pixel);
  return img;
}

const pixels = new WeakMap<object, (at: number, color: number) => number>();

/** canvas 를 흉내 낸다. 크기 · 붓 설정 · 그린 자리를 부른 차례대로 적는다. */
export function fakeCanvas(): unknown[] {
  const log: unknown[] = [];
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation(function (this: HTMLCanvasElement, ...asked: unknown[]) {
    let drawn: object = {};
    log.push(['판', this.width, this.height, ...asked]);
    const brush = {
      fillRect: (...at: number[]) => { log.push(['칠한다', ...at]); },
      drawImage: (img: object, ...at: number[]) => { drawn = img; log.push(['그린다', ...at]); },
      getImageData: (x: number, y: number, w: number, h: number) => {
        const pixel = pixels.get(drawn);
        log.push(['읽는다', x, y, w, h]);
        if (!pixel) throw new Error('다른 출처의 그림');
        return { data: Uint8ClampedArray.from({ length: w * h * 4 }, (_, k) => pixel(k >> 2, k % 4)) };
      },
    };
    return new Proxy(brush, {
      set: (_, name, value) => { log.push([String(name), value]); return true; },
    }) as unknown as CanvasRenderingContext2D;
  } as HTMLCanvasElement['getContext']);
  return log;
}
