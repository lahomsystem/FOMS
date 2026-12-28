/** 자동 배치 · 빈 시트 · 그림 그리기 코드를 옛 스크립트와 새 모듈로 한 벌씩 꺼내, 같은 자료를 넣어 견주는 도구. */

import { vi } from 'vitest';
import type * as arrange from '../../../frontend/drawing_wizard/part/arrange';
import type * as layout from '../../../frontend/drawing_wizard/part/layout';
import type * as groups from '../../../frontend/drawing_wizard/part/layout-groups';
import type { LayoutPicture } from '../../../frontend/drawing_wizard/part/layout-groups';
import type * as pack from '../../../frontend/drawing_wizard/part/pack';
import type * as split from '../../../frontend/drawing_wizard/part/split';
import type * as textsize from '../../../frontend/drawing_wizard/part/textsize';
import type * as blank from '../../../frontend/drawing_wizard/sheet/blank';
import type * as ids from '../../../frontend/drawing_wizard/sheet/ids';
import type * as smooth from '../../../frontend/drawing_wizard/image/smooth';
import type * as zoomSharp from '../../../frontend/drawing_wizard/image/zoom-sharp';
import type { Box } from '../../../frontend/drawing_wizard/core/types';
import { hung, runOldFile, same, type Side } from '../drawing_detail/document';
import { LABELS, type Dice } from './part-kit';

export interface Kit {
  arrange: typeof arrange;
  blank: typeof blank;
  groups: typeof groups.groups;
  ids: typeof ids;
  layout: typeof layout;
  /** 옛것은 `layout` 과 한 묶음이었다. */
  limits: { MIN_TEXT: number; PHOTO_MIN: number };
  pack: typeof pack;
  smooth: typeof smooth;
  split: typeof split;
  textsize: typeof textsize;
  zoomSharp: typeof zoomSharp;
}

const OLD_FILES = ['part-pack', 'part-layout', 'part-split', 'part-arrange', 'part-textsize', 'blank-sheet', 'sheet-ids', 'image-smooth', 'zoom-sharp'];
const NAMES = ['FomsPartPack', 'FomsPartLayout', 'FomsPartSplit', 'FomsPartArrange', 'FomsPartTextSize', 'FomsBlankSheet', 'FomsSheetIds',
  'FomsImageSmooth', 'FomsZoomSharp'];

function oldKit(): Kit {
  OLD_FILES.forEach((name) => runOldFile(`drawing/${name}`));
  const [pack, layout, split, arrange, textsize, blank, ids, smooth, zoomSharp] = NAMES.map((name) => hung[name]);
  return { pack, layout, limits: layout, split, arrange, textsize, blank, ids, smooth, zoomSharp, groups: (layout as { groups: unknown }).groups } as Kit;
}

/** 문서를 새로 연 것처럼 모듈을 처음부터 다시 읽는다. */
async function newKit(): Promise<Kit> {
  vi.resetModules();
  return {
    arrange: await import('../../../frontend/drawing_wizard/part/arrange'),
    blank: await import('../../../frontend/drawing_wizard/sheet/blank'),
    groups: (await import('../../../frontend/drawing_wizard/part/layout-groups')).groups,
    ids: await import('../../../frontend/drawing_wizard/sheet/ids'),
    layout: await import('../../../frontend/drawing_wizard/part/layout'),
    limits: await import('../../../frontend/drawing_wizard/part/layout-context'),
    pack: await import('../../../frontend/drawing_wizard/part/pack'),
    smooth: await import('../../../frontend/drawing_wizard/image/smooth'),
    split: await import('../../../frontend/drawing_wizard/part/split'),
    textsize: await import('../../../frontend/drawing_wizard/part/textsize'),
    zoomSharp: await import('../../../frontend/drawing_wizard/image/zoom-sharp'),
  };
}

/** 한 장면을 옛것과 새것으로 돌려 답이 같은지 본다. `before` 는 스크립트를 읽기 전에 할 일이다. */
export function sameLayout<T>(scene: (kit: Kit) => T | Promise<T>, before: () => void = () => undefined): Promise<T> {
  return same(NAMES, async (side: Side) => {
    before();
    return scene(side === '옛' ? oldKit() : await newKit());
  });
}

/** 시트의 놓는 칸. */
export const AREA = { x0: 48, y0: 103, x1: 1430, y1: 860 };

export function anyBox(roll: Dice, wide = 400, high = 300): Box {
  return { x: roll.upTo(1400), y: roll.upTo(850), w: 5 + roll.upTo(wide), h: 5 + roll.upTo(high) };
}

/** 크기가 같은 짝 · 크기만 조금 다른 것 · 이름을 모르는 것이 섞인 그림들. */
export function anyPictures(roll: Dice, most: number): LayoutPicture[] {
  const sizes = Array.from({ length: 4 }, () => [200 + roll.upTo(1600), 200 + roll.upTo(1200)] as const);
  const labels = roll.next() < 0.5 ? LABELS : LABELS.slice(0, 4).concat('미분류', '사진');
  const readable = roll.next() < 0.8;
  return Array.from({ length: 1 + roll.upTo(most) }, (_, n) => {
    const [nw, nh] = roll.next() < 0.7 ? roll.pick(sizes) : [30 + roll.upTo(3000), 30 + roll.upTo(2000)];
    const one: LayoutPicture = { id: `p${n}`, nw: nw + roll.pick([0, 0, 3, 30]), nh: nh + roll.pick([0, 0, 2, 25]) };
    if (roll.next() < 0.95) one.label = roll.pick(labels);
    if (roll.next() < 0.8) one.order = roll.upTo(most);
    if (readable && roll.next() < 0.8) one.tx = roll.pick([0, 9, 14, 20, 26, 40]);
    return one;
  });
}
