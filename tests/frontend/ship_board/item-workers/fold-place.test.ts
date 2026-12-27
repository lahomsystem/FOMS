/** 태블릿에서 접힌 줄을 펼치고 접기, 이름판을 누른 칸 옆에 두기. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Watch } from '../watched';
import type { Row } from './scenes';
import { SAVE, act, cellOf, checkedIn, lastCall, nameOf, pcTable, phone, saved, single, tablet, textIn, useWorkerScreens, whoIn } from './scenes';

const run = useWorkerScreens();
const rows: Row[] = [['a', '붙박이장 <흰색>', 8.5, ['김철수']], ['b', '화장대', 0, ['김철수']]];

describe('접힌 줄', () => {
  const FOLDED = '<b>14.5</b>';

  it('시공자 칸을 누르면 품목 줄로 펼치고 첫 품목의 판을 연다', async () => {
    const seen = await run(tablet(rows), (watch) => watch.press('[data-ship-worker-cell]'));
    expect(checkedIn(seen.html)).toEqual([0, 1]);
    expect(textIn(seen.html, '.foms-tablet-shipgrid__product')).toBe('붙박이장 <흰색>화장대');
    expect(textIn(seen.html, '.foms-tablet-shipgrid__spec')).toBe('8.5-');
    expect(seen.html).toContain('위와 같음 · 이 품목만 바꾸기');
    expect(seen.html).toContain('foms-tablet-shipgrid__row is-items');
  });

  it('바꾼 것 없이 닫으면 처음 모습으로 접는다', async () => {
    const seen = await run(tablet(rows), async (watch) => {
      await watch.press('[data-ship-worker-cell]');
      await watch.press(act('close'));
    });
    expect(seen.html).toContain(FOLDED);
    expect(seen.html).not.toContain('is-items');
    expect(seen.html).toBe(seen.steps[0]);
  });

  it('저장한 것이 있으면 펼친 채로 두고 다시 받는다', async () => {
    const seen = await run(tablet(rows), async (watch) => {
      await watch.press('[data-ship-worker-cell]');
      await watch.press(nameOf('이영희'));
      await watch.press(act('close'));
    }, (server) => server.on(SAVE, () => saved({ a: ['김철수', '이영희'], b: ['김철수', '이영희'] })));
    expect(seen.html).toContain('is-items');
    expect(whoIn(seen.html)).toEqual([['김철수', '이영희'], ['김철수', '이영희']]);
    expect(lastCall(seen)).toEqual(['reload']);
  });

  it('제품 이름을 누르면 판 없이 펼치고, 다시 누르면 접는다', async () => {
    const seen = await run(tablet(rows), async (watch) => {
      await watch.press('[data-ship-expand]');
      await watch.press('[data-ship-collapse]');
    });
    expect(seen.steps[1]).toContain('is-items');
    expect(seen.steps[1]).not.toContain('foms-ship-names');
    expect(seen.html).toBe(seen.steps[0]);
  });

  it('펼친 뒤 화면이 바뀌어 줄이 사라졌으면 건드리지 않는다', async () => {
    const seen = await run(tablet(rows), async (watch) => {
      await watch.press('[data-ship-worker-cell]');
      await watch.step(() => {
        watch.find('tr').remove();
        document.dispatchEvent(new Event('foms:erp-shell-fragment-swapped'));
      });
    });
    expect(seen.html).not.toMatch(/foms-ship-names|is-items/);
  });

  it.each([
    ['품목이 하나면', tablet(rows.slice(0, 1))],
    ['규격 칸이 없으면', tablet(rows).replace('foms-tablet-shipgrid__spec', '')],
    ['태블릿 표가 아니면', tablet(rows).replace('foms-tablet-shipgrid-wrap', '')],
  ])('%s 펼치지 않는다', async (_, markup) => {
    const seen = await run(markup, (watch) => watch.press('[data-ship-worker-cell]'));
    expect(seen.html).toContain('foms-ship-names');
    expect(seen.html).not.toContain('is-items');
  });
});

describe('판 자리', () => {
  const sizes = { offsetWidth: 300, offsetHeight: 400 };

  beforeEach(() => {
    for (const [name, size] of Object.entries(sizes)) vi.spyOn(HTMLElement.prototype, name as 'offsetWidth', 'get').mockReturnValue(size);
    Object.assign(window, { innerWidth: 1000, innerHeight: 800 });
    Object.assign(document.documentElement, { scrollLeft: 5, scrollTop: 50 });
  });
  afterEach(() => {
    Object.assign(document.documentElement, { scrollLeft: 0, scrollTop: 0 });
    document.documentElement.removeAttribute('data-foms-ui-zoom');
    Reflect.deleteProperty(window, 'fomsUiZoom');
  });

  const openAt = (left: number, top: number, zoom = 1) => async (watch: Watch): Promise<void> => {
    if (zoom !== 1) {
      document.documentElement.setAttribute('data-foms-ui-zoom', String(zoom));
      Object.assign(window, { fomsUiZoom: () => zoom });
    }
    const cell = watch.find('[data-ship-worker-cell]');
    vi.spyOn(cell, 'getBoundingClientRect').mockReturnValue(new DOMRect(left, top, 100, 40));
    await watch.press('[data-ship-worker-cell]');
  };

  it.each([
    ['칸 왼쪽에 둔다', 500, 200, 1, 'left: 193px; top: 226px;'],
    ['왼쪽이 모자라면 오른쪽에 둔다', 100, 200, 1, 'left: 217px; top: 226px;'],
    ['오른쪽도 모자라면 화면 안으로 당긴다', 300, 200, 1, 'left: 417px; top: 226px;'],
    ['화면 아래로 넘치면 위로 올린다', 500, 700, 1, 'left: 193px; top: 442px;'],
    ['화면 위로 넘치면 아래로 내린다', 500, 10, 1, 'left: 193px; top: 58px;'],
    ['화면을 두 배로 키웠으면 나눈 값을 적는다', 700, 100, 2, 'left: 46.5px; top: 29px;'],
  ])('판을 놓는 자리: %s', async (_, left, top, zoom, style) => {
    const seen = await run(single(['김철수']), openAt(left, top, zoom));
    expect(seen.html).toContain(`style="${style}"`);
  });

  it('화면을 굴리거나 크기를 바꾸면 따라 옮긴다', async () => {
    const seen = await run(pcTable(rows), async (watch) => {
      await openAt(500, 200)(watch);
      vi.spyOn(watch.find(cellOf(0)), 'getBoundingClientRect').mockReturnValue(new DOMRect(500, 100, 100, 40));
      await watch.step(() => window.dispatchEvent(new Event('resize')));
    });
    expect(seen.html).toContain('style="left: 193px; top: 126px;"');
  });

  it('휴대폰에서는 자리를 정하지 않는다', async () => {
    const seen = await run(phone(rows), openAt(500, 200));
    expect(seen.html).toContain('foms-ship-names is-sheet');
    expect(seen.html).not.toContain('style=');
  });
});
