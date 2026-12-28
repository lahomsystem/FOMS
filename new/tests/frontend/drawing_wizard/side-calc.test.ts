/** 자재표 계산 칸을 열고 닫을 때 도면의 배율과 제품 목록이 옛것과 같이 바뀌는지 본다. */
import { test, vi } from 'vitest';
import { drawing, sameInBoth } from './both-wizards';
import { beforeMinds, click, openMinds, watchAll } from './side-kit';

const CALC = 'dws-btn-calc', LIST = 'dws-products-toggle';

/** 창의 폭과 도면 자리의 폭을 정한다. 목록을 접으면 도면 자리가 180 넓어진다. */
function widths(inner: number, canvas: number): void {
  vi.spyOn(window, 'innerWidth', 'get').mockReturnValue(inner);
  Object.defineProperty(document.getElementById('dws-canvas'), 'clientWidth', { configurable: true, get: () => canvas + (document.getElementById('dws-products')!.classList.contains('dws-products-collapsed') ? 180 : 0) });
  Object.defineProperty(document.getElementById('dws-canvas'), 'clientHeight', { configurable: true, value: 3000 });
}

test('화면 폭과 그사이 한 일이 무엇이든 옛것과 같은 배율로 열리고 되돌아온다', async () => {
  const rooms = [[1920, 1400], [1680, 1100], [1366, 800], [900, 700], [901, 700], [2560, 2000]] as const;
  await sameInBoth({ ui: 'v1', loaded: { ...drawing([]).loaded, products: [{ index: 0, name: '붙박이장', spec: 'W2400', price: 1 }] } }, async (hands) => {
    await openMinds(hands);
    const wait = (): void => { vi.advanceTimersByTime(200); };
    const zoomNow = (): unknown => hands.get('zoom');
    const between: (() => void)[] = [() => undefined, () => { hands.call('setZoom', 0.5); }, () => { click(LIST); }, () => { click(LIST); click(LIST); }];
    return watchAll(hands, rooms.flatMap(([inner, canvas]) => between.flatMap((act) => [true, false].flatMap((waits) => [
      () => { widths(inner, canvas); hands.call('setZoom', 1); document.getElementById('dws-products')!.classList.remove('dws-products-collapsed'); click(CALC); return zoomNow(); },
      () => { if (waits) wait(); act(); return zoomNow(); }, () => { click(CALC); return zoomNow(); }, () => { wait(); return zoomNow(); },
    ]))).concat([
      () => { widths(1366, 800); click(LIST); click(CALC); wait(); return zoomNow(); }, () => { click(CALC); return zoomNow(); },
      () => { hands.state.sheets[0]!.product_index = 0; click(CALC); return zoomNow(); }, () => { hands.state.sheets.length = 0; hands.call('rebuildAnno'); return zoomNow(); },
    ]));
  }, beforeMinds);
}, 300000);

test('계산 칸이 없으면 옛것처럼 단추를 숨기고, 단추가 없어도 화면이 열린다', async () => {
  await sameInBoth(drawing([]), async (hands) => {
    await openMinds(hands);
    return watchAll(hands, [() => document.getElementById(CALC)!.hidden]);
  }, async () => { await beforeMinds(); document.getElementById('dws-calc')!.remove(); });
  await sameInBoth(drawing([]), async (hands) => {
    await openMinds(hands);
    return watchAll(hands, [() => document.getElementById('dws-calc')!.hidden]);
  }, async () => { await beforeMinds(); document.getElementById(CALC)!.remove(); });
});
