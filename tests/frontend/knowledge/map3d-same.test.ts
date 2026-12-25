/** 뇌 보기 3D 의 새 모듈이 옛 스크립트와 같은 숫자 · 속성 값을 내는지 견준다. 옛 코드를 지울 때 함께 지운다. */
import { resolve } from 'node:path';
import { beforeAll, describe, expect, it } from 'vitest';

import * as core from '../../../frontend/knowledge/map3d/core';
import * as labels from '../../../frontend/knowledge/map3d/labels';
import * as layout from '../../../frontend/knowledge/map3d/layout';
import * as nodes from '../../../frontend/knowledge/map3d/nodes';
import * as shell from '../../../frontend/knowledge/map3d/shell';
import type { Three } from '../../../frontend/knowledge/map3d/three-types';
import type { Link, Named, PointRow, Projected } from '../../../frontend/knowledge/map3d/types';
import { oldFunctions, Picker } from './old-screen';

type Fn = (...given: unknown[]) => unknown;
type Old = Record<string, Fn>;

let oldCore: Old;
let oldLayout: Old;
let oldShell: Old;
let oldNodes: Old;
let oldLabels: Old;
let three: Three;

beforeAll(async () => {
  oldCore = oldFunctions('FOMS_BRAIN3D_CORE', 'brain3d-core.js');
  oldLayout = oldFunctions('FOMS_BRAIN3D_LAYOUT', 'brain3d-layout.js');
  oldShell = oldFunctions('FOMS_BRAIN3D_SHELL', 'brain3d-shell.js');
  oldNodes = oldFunctions('FOMS_BRAIN3D_NODES', 'brain3d-nodes.js');
  oldLabels = oldFunctions('FOMS_BRAIN3D_LABELS', 'brain3d-labels.js');
  const path = resolve('static/vendor/three-0.187.0/three.module.js');
  three = (await import(/* @vite-ignore */ path)) as unknown as Three;
});

const TYPES = ['brand', 'spec', 'price_rule', 'drawing_rule', 'owner_decision', 'conflict', 'question', 'template',
  'image_read_rule', 'bom_rule', 'case', 'photo_observation', 'product_line', 'nope'];
const LAYERS = ['common', 'cs', 'drawing', 'production', ''];
const KINDS = ['applies_to', 'supersedes', 'nope'];
const DISPLAY = {
  types: { product_line: { color: '#1d4ed8' }, spec: { color: '#0f0' } },
  links: { applies_to: { color: '#2563eb' } },
} as unknown as Parameters<typeof core.pointColor>[2];

function items(count: number, seed: number): PointRow[] {
  const pick = new Picker(seed);
  return Array.from({ length: count }, (_, i) => ({
    key: `${pick.one(LAYERS)}/${pick.one(TYPES)}/${i}`, type: pick.one(TYPES), flags: pick.number(8), usage: pick.number(30),
  }));
}

/** three 물체 하나를 값만 남긴 모양으로 바꾼다. */
function shape(thing: unknown): unknown {
  if (ArrayBuffer.isView(thing)) return Array.from(thing as unknown as ArrayLike<number>);
  if (Array.isArray(thing)) return thing.map(shape);
  if (!thing || typeof thing !== 'object') return thing;
  const out: Record<string, unknown> = {};
  const source = thing as Record<string, unknown>;
  const skip = ['uuid', 'id', 'parent', 'source', 'version', '_listeners', 'boundingSphere', 'boundingBox'];
  for (const name of Object.keys(source)) {
    if (!skip.includes(name) && typeof source[name] !== 'function') out[name] = shape(source[name]);
  }
  return out;
}

describe('계산', () => {
  it('씨앗 · 부위 · 색 · 밝기 계산이 옛것과 같다', () => {
    const pick = new Picker(3);
    for (let i = 0; i < 300; i++) {
      const type = pick.one(TYPES), layer = pick.one(LAYERS), flags = pick.number(8), key = `${layer}/${type}/${i}`;
      const usage = pick.number(50) - 5, most = pick.number(50);
      expect(core.hashKey(key)).toBe(oldCore.hashKey!(key));
      expect(core.randomForKey(key)()).toBe((oldCore.randomForKey!(key) as Fn)());
      expect(core.regionOf(type, layer)).toBe(oldCore.regionOf!(type, layer));
      expect(core.pointColor(type, flags, DISPLAY)).toEqual(oldCore.pointColor!(type, flags, DISPLAY));
      expect(core.linkColor(pick.one(KINDS), DISPLAY)).toHaveLength(3);
      expect(core.glow(usage, most, flags)).toBe(oldCore.glow!(usage, most, flags));
      const around = { status: pick.one(['draft', 'retired', 'active']), stale: pick.number(2) === 1 };
      expect(core.flagsOf(around)).toBe(oldCore.flagsOf!(around));
    }
    for (const kind of KINDS) expect(core.linkColor(kind, DISPLAY)).toEqual(oldCore.linkColor!(kind, DISPLAY));
    for (const hex of ['#1d4ed8', '#0f0', 'abc', '', 'zzzzzz', null]) expect(core.hexRgb(hex)).toEqual(oldCore.hexRgb!(hex));
    const answer = { types: ['spec', 'case'], rows: [['a/1', 1, 4, 3], ['b', 9, 0, 0]] };
    expect(core.decodePoints(answer)).toEqual(oldCore.decodePoints!(answer));
    expect(core.decodePoints()).toEqual(oldCore.decodePoints!(undefined));
  });

  it('점 자리 · 줄 곡선 · 주름 잡음이 옛것과 같다', () => {
    const list = items(600, 11);
    const pos = layout.layoutAll(list);
    expect(pos).toEqual(oldLayout.layoutAll!(list));
    const pick = new Picker(5);
    for (let i = 0; i < 300; i++) {
      const a = pick.number(600), b = pick.number(600), t = pick.number(101) / 100;
      expect(layout.curvePoint(pos, a, b, t)).toEqual(oldLayout.curvePoint!(pos, a, b, t));
      const at = [pick.number(900) / 100 - 4.5, pick.number(900) / 100 - 4.5, pick.number(900) / 100 - 4.5] as const;
      expect(layout.noise3(...at)).toBe(oldLayout.noise3!(...at));
    }
  });
});

describe('그리는 물체', () => {
  it('껍데기의 점 · 법선 · 재질이 옛것과 같다', () => {
    const icosphere = oldShell.icosphere!(3);
    expect(shell.icosphere(3)).toEqual(icosphere);
    const mine = shell.create(three, { level: 4 });
    const theirs = oldShell.create!(three, oldLayout, { level: 4 }) as ReturnType<typeof shell.create>;
    expect(shape(mine.group)).toEqual(shape(theirs.group));
    for (const dim of [true, false]) {
      mine.setDim(dim);
      theirs.setDim(dim);
      expect(shape(mine.group)).toEqual(shape(theirs.group));
    }
    mine.dispose();
  });

  it('점 · 고른 줄 · 빛 흐름의 속성 값이 옛것과 같다', () => {
    const list = items(40, 23);
    const pos = layout.layoutAll(list);
    const made = [new (three as unknown as { Scene: new () => unknown }).Scene(),
      new (three as unknown as { Scene: new () => unknown }).Scene()];
    const opts = { items: list, pos: pos, display: DISPLAY };
    const mine = nodes.create(three, made[0] as Parameters<typeof nodes.create>[1], opts);
    const theirs = oldNodes.create!(three, { layout: oldLayout, core: oldCore }, made[1], opts) as nodes.Nodes;
    const same = (): void => {
      expect(shape(made[0])).toEqual(shape(made[1]));
      expect(mine.flowing()).toBe(theirs.flowing());
    };
    same();
    const links: Link[] = [{ from: 1, to: 4, kind: 'applies_to' }, { from: 1, to: 7, kind: 'nope' }];
    const moves: Array<[number, number[], Link[], boolean]> = [
      [1, [4, 7], links, true], [2, [], [], true], [1, [4, 7], links, false], [1, [4, 7], links, true], [-1, [], [], false]];
    for (const move of moves) {
      mine.select(...move);
      theirs.select(...move);
      same();
      for (const t of [0, 0.4, 3.7]) {
        mine.update(t);
        theirs.update(t);
        same();
      }
    }
    mine.dispose();
    theirs.dispose();
    same();
  });
});

describe('이름표', () => {
  it('이름표 마크업 · 자리가 옛것과 같다', () => {
    const svgs = [0, 1].map(() => document.body.appendChild(document.createElementNS('http://www.w3.org/2000/svg', 'svg')));
    const mine = labels.create(svgs[0]!);
    const theirs = oldLabels.create!(svgs[1]!) as labels.Labels;
    const pick = new Picker(41);
    const named = (i: number): Named => ({ idx: i, name: '홍길동 사양 '.repeat(1 + pick.number(3)), type: pick.one(TYPES) });
    for (let round = 0; round < 40; round++) {
      const sel = round % 7 === 6 ? null : named(0);
      const around = Array.from({ length: pick.number(50) }, (_, i) => named(i + 1));
      mine.set(sel, around);
      theirs.set(sel, around);
      const spots = Array.from({ length: 60 }, (): Projected | null => (pick.number(9) === 0 ? null
        : { x: pick.number(300), y: pick.number(200), depth: pick.number(100) / 100 }));
      mine.update((idx) => spots[idx]!);
      theirs.update((idx) => spots[idx]!);
      expect(svgs[0]!.innerHTML).toBe(svgs[1]!.innerHTML);
      expect(mine.count()).toBe(theirs.count());
    }
    mine.clear();
    expect(svgs[0]!.children).toHaveLength(0);
  });
});
