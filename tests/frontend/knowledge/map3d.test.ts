/** 뇌 보기 3D 의 계산 — 자리 · 부위 · 숨김 조건 · 색. 옛 node 시험(test_brain3d_js.py)에서 옮겼다. */
import { describe, expect, it } from 'vitest';

import * as core from '../../../frontend/knowledge/map3d/core';
import * as layout from '../../../frontend/knowledge/map3d/layout';

const DISPLAY = {
  types: { product_line: { color: '#1d4ed8' } },
  links: { applies_to: { color: '#2563eb' } },
} as unknown as Parameters<typeof core.pointColor>[2];

const round4 = (values: ArrayLike<number>): string[] => Array.from(values, (v) => v.toFixed(4));

describe('점 자리', () => {
  it('같은 키는 돌릴 때마다 같은 자리에 놓인다', () => {
    const list = ['common/shipping', 'common/install', 'cs/answer/03']
      .map((key) => ({ key: key, type: 'price_rule', layer: 'common' }));
    const first = round4(layout.layoutAll(list));
    expect(round4(layout.layoutAll(list))).toEqual(first);
    expect(round4(list.flatMap((item) => layout.positionFor(item)))).toEqual(first);
    expect(new Set(first).size).toBeGreaterThan(3);
  });

  it('유형과 층에 맞는 부위를 정하고 점을 그 부위에 놓는다', () => {
    const pairs: Array<[string, string]> = [['brand', 'common'], ['spec', 'common'], ['price_rule', 'common'],
      ['owner_decision', 'common'], ['conflict', 'cs'], ['question', 'drawing'], ['template', 'cs'],
      ['image_read_rule', 'cs'], ['bom_rule', 'drawing'], ['case', 'drawing'], ['photo_observation', 'cs'],
      ['nope', 'production'], ['nope', 'cs'], ['nope', '']];
    expect(pairs.map(([type, layer]) => core.regionOf(type, layer))).toEqual(['base', 'base', 'frontal', 'frontal',
      'frontal', 'frontal', 'temporal', 'temporal', 'occipital', 'hippo', 'hippo', 'motor', 'temporal', 'base']);
    const points = (type: string) => Array.from({ length: 40 }, (_, i) =>
      layout.positionFor({ key: `${type}/${i}`, type: type, layer: 'common' }));
    for (const [x, y, z] of points('price_rule')) expect(z, `${x} ${y}`).toBeGreaterThan(0.25);
    for (const [, , z] of points('drawing_rule')) expect(z).toBeLessThan(-0.45);
    for (const [x] of points('template')) expect(Math.abs(x)).toBeGreaterThan(0.45);
    for (const [x, y] of points('case')) {
      expect(Math.abs(x)).toBeLessThan(0.45);
      expect(y).toBeLessThan(0.15);
    }
    const base = points('spec');
    for (const [x, , z] of base) {
      expect(Math.abs(x)).toBeLessThanOrEqual(0.37);
      expect(Math.abs(z)).toBeLessThanOrEqual(0.56);
    }
    const centre = base.filter(([x, y, z]) => (x / 0.36) ** 2 + ((y + 0.06) / 0.25) ** 2 + ((z - 0.03) / 0.52) ** 2 < 0.09);
    expect(centre.length).toBeLessThanOrEqual(2);
  });
});

describe('숨김 조건', () => {
  const names = [
    'ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver)',
    'llvmpipe (LLVM 15.0.7, 256 bits)', 'Microsoft Basic Render Driver', 'Software Rasterizer', 'Mesa OffScreen',
    'ANGLE (NVIDIA, NVIDIA GeForce GTX 1660 SUPER Direct3D11 vs_5_0 ps_5_0, D3D11)',
    'ANGLE (Intel, Intel(R) UHD Graphics 630 Direct3D11 vs_5_0 ps_5_0, D3D11)', 'Apple M2', ''];

  it('소프트웨어 그리기와 휴대폰에서는 3D 탭을 숨긴다', () => {
    expect(names.map(core.isSoftwareRenderer)).toEqual([true, true, true, true, true, false, false, false, false]);
    const show = [
      core.canShow3d({ width: 1600, webgl: true, renderer: names[5], hover: true }),
      core.canShow3d({ width: 390, webgl: true }),
      core.canShow3d({ width: 1024, coarse: true, hover: false, webgl: true }),
      core.canShow3d({ width: 1600, webgl: false, renderer: '' }),
      core.canShow3d({ width: 1600, webgl: true, renderer: names[0], hover: true })];
    expect(show).toEqual([{ show: true, reason: null }, { show: false, reason: 'phone' }, { show: false, reason: 'phone' },
      { show: false, reason: 'no_webgl' }, { show: false, reason: 'software' }]);
  });
});

describe('색 · 밝기 · 점 답', () => {
  it('상태에 따라 색과 밝기를 바꾸고 점 답을 푼다', () => {
    const base = core.hexRgb('#1d4ed8');
    expect(core.pointColor('product_line', 0, DISPLAY)).toEqual(base.map((v) => v + (1 - v) * 0.42));
    expect(core.pointColor('product_line', core.FLAG_STALE, DISPLAY)).toEqual(core.hexRgb('#fb923c'));
    expect(core.pointColor('product_line', core.FLAG_RETIRED | core.FLAG_STALE, DISPLAY)).toEqual(core.hexRgb('#9ca3af'));
    expect([core.glow(0, 0, 0), core.glow(9, 9, 0), core.glow(9, 9, core.FLAG_RETIRED)]).toEqual([0, 1, 0.1]);
    expect(core.flagsOf({ status: 'draft', stale: true })).toBe(5);
    expect(core.linkColor('applies_to', DISPLAY)).toHaveLength(3);
    expect(core.decodePoints({ types: ['spec', 'case'], rows: [['a/1', 1, 4, 3], ['b', 9, 0, 0]] })).toEqual([
      { key: 'a/1', type: 'case', flags: 4, usage: 3 }, { key: 'b', type: '', flags: 0, usage: 0 }]);
  });
});
