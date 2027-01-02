/** 도면 견주기 칸의 글자 크기. */
import { readFileSync } from 'node:fs';
import { expect, it } from 'vitest';

const read = (name: string): string => readFileSync(`frontend/drawing_base/css/${name}.css`, 'utf8').replace(/\r\n/gu, '\n');
const panel = read('transfer-compare');

it('글자 크기에 곱하는 값을 창과 화면 가득 견줘 보기에 정해 두고, PC 에서는 1.25배로 키운다', () => {
  expect(panel).toContain('.dc-dialog,\n.dz {\n    --dc-fs: var(--foms-fs, 1);\n}');
  expect(panel).toMatch(/@media \(min-width: 1200px\) and \(pointer: fine\) \{\s*\.dc-dialog,\s*\.dz \{\s*--dc-fs: calc\(1\.25 \* var\(--foms-fs, 1\)\);/u);
});

it('견주기 칸의 글자는 모두 그 값을 곱한다', () => {
  const sizes = [panel, read('transfer-compare-zoom')].flatMap((css) => css.match(/font-size:[^;]+;/gu) ?? []);
  expect(sizes.length).toBeGreaterThan(5);
  expect(sizes.filter((size) => !size.includes('var(--dc-fs, 1)'))).toEqual([]);
});
