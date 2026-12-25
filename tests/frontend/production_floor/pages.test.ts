/** 견줄 화면마다 옛 스크립트가 오류 없이 돌고, 두 번 돌려도 똑같은지 본다. 이것이 흔들리면 다른 견주기를 믿을 수 없다. */
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { play } from './home-screen';

const PAGES = Object.keys(JSON.parse(readFileSync('tests/frontend/production_floor/pages/scripts.json', 'utf8')) as Record<string, string[]>);

describe('견줄 화면', () => {
  it.each(PAGES)('%s 화면은 몇 번을 돌려도 똑같다', async (page) => {
    const scene = { page, swap: {}, steps: [] };
    const first = await play('old', scene);
    const again = await play('old', scene);
    expect(first.log.filter(([kind]) => kind === 'error')).toEqual([]);
    expect(again).toEqual(first);
  });
});
