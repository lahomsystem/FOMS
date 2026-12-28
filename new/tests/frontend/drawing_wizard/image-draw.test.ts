/** 줄인 그림을 곱게 그리기와 배율에 맞춘 해상도가 옛 스크립트와 같은지 본다. */

import { describe, expect, test, vi } from 'vitest';
import { sameLayout } from './layout-kit';
import { fakeCanvas, loadedPicture } from './part-kit';

const CHROME = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36';
const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/141.0 Mobile/15E148 Safari/604.1';
const SAFARI = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15';

interface Drawn { attrs: { image?: { width: number } } }

describe('줄여 그리기', () => {
  /** 그릴 때 무엇을 어떤 필터로 그렸는지 적는 가짜 그림판. */
  function board(userAgent: string): unknown[] {
    const log: unknown[] = [];
    vi.spyOn(window.navigator, 'userAgent', 'get').mockReturnValue(userAgent);
    vi.stubGlobal('Konva', { Image: { prototype: { _sceneFunc(this: Drawn & { broken?: boolean }, ctx: { _context: { imageSmoothingQuality: string } }) {
      log.push([this.attrs.image && [this.attrs.image.width, (this.attrs.image as HTMLImageElement).naturalWidth], ctx._context.imageSmoothingQuality]);
      if (this.broken) throw new Error('그리다 멈춤');
    } } } });
    return log;
  }

  test.each([['고운 필터가 있는 브라우저', CHROME, true], ['아이폰의 크롬', IPHONE, false], ['사파리', SAFARI, false]])('%s', async (_, agent, high) => {
    let log: unknown[] = [];
    const seen = await sameLayout(({ smooth }) => {
      const made = fakeCanvas(), big = loadedPicture(1696, 1223), long = loadedPicture(3000, 5), empty = loadedPicture(0, 0), after: unknown[] = [];
      const draw = (image: HTMLImageElement | undefined, w: number, h: number, matrix: number[] | null, broken = false): void => {
        const raw = { imageSmoothingQuality: 'low', ...(matrix && { getTransform: () => ({ a: matrix[0], b: matrix[1], c: matrix[2], d: matrix[3] }) }) };
        const shape = { attrs: { image }, width: () => w, height: () => h, broken } as unknown as Konva.Shape;
        try { smooth.sceneFunc({ _context: raw } as unknown as Konva.Context, shape); } catch (error) { after.push(String(error)); }
        after.push([shape.attrs.image === image, raw.imageSmoothingQuality]);
      };
      const plain = [1, 0, 0, 1];
      draw(big, 715, 515, plain); draw(big, 300, 216, plain); draw(big, 715, 515, [2.25, 0, 0, 2.25]); draw(big, 300, 216, [0, 1, -1, 0]);
      draw(big, 100, 700, plain); draw(big, 848, 600, plain); draw(big, 847, 600, plain); draw(big, 90, 60, null); draw(big, 0, 0, plain);
      draw(long, 10, 1, plain); draw(empty, 10, 10, plain); draw(undefined, 10, 10, plain); draw(big, 300, 216, plain, true);
      return { after, made, log, enabled: smooth.enabled, step: smooth.STEP, level: [5000, 848, 1].map((w) => { const { w: lw, h: lh } = smooth.levelFor(big, w); return [lw, lh]; }) };
    }, () => { log = board(agent); });
    expect(seen.enabled).toBe(high);
    expect(seen.log.slice(0, 2)).toEqual([[[848, undefined], high ? 'high' : 'low'], [[424, undefined], high ? 'high' : 'low']]);
    expect(seen.after[seen.after.length - 1]).toEqual([true, 'low']);
  });
});

describe('배율에 맞춘 해상도', () => {
  function screen(modern: boolean): { asked: string[]; move(dpr: number): void } {
    const lists: { heard: (() => void)[] }[] = [], asked: string[] = [];
    vi.useFakeTimers();
    vi.stubGlobal('devicePixelRatio', 1);
    vi.stubGlobal('matchMedia', (query: string) => {
      const list = { heard: [] as (() => void)[] }, add = (fn: () => void): void => { list.heard.push(fn); };
      const drop = (fn: () => void): void => { list.heard = list.heard.filter((one) => one !== fn); };
      asked.push(query);
      lists.push(list);
      return modern ? { addEventListener: (_: string, fn: () => void) => add(fn), removeEventListener: (_: string, fn: () => void) => drop(fn) }
        : { addListener: add, removeListener: drop };
    });
    return { asked, move(dpr) { vi.stubGlobal('devicePixelRatio', dpr); lists.flatMap(({ heard }) => heard).forEach((fn) => fn()); } };
  }

  function stage(log: unknown[]): Konva.Stage {
    const canvas = (name: string, start: number) => ({ ratio: start, getPixelRatio() { return this.ratio; },
      setPixelRatio(ratio: number) { this.ratio = ratio; log.push([name, ratio]); } });
    const layers = ['아래', '위'].map((name, n) => { const cv = canvas(name, 1 + n); return { getCanvas: () => cv, draw: () => log.push([name, '그린다']) }; });
    return { bufferCanvas: canvas('버퍼', 1), getLayers: () => layers } as unknown as Konva.Stage;
  }

  test.each([['요즘 브라우저', true], ['옛 브라우저', false]])('%s 에서 배율과 모니터를 따라간다', async (_, modern) => {
    let eye = screen(modern);
    const { log, asked } = await sameLayout(({ zoomSharp }) => {
      const seen: unknown[] = [], sharp = zoomSharp.attach(stage(seen));
      const wait = (ms: number): void => { vi.advanceTimersByTime(ms); seen.push(`${ms} 뒤`); };
      [0.6, 1.2, 1.5, 2].forEach((zoom) => sharp.zoom(zoom));
      wait(149); wait(1);
      sharp.zoom(4); wait(150);
      sharp.zoom(1); wait(100); sharp.zoom(1); wait(100); wait(50);
      eye.move(2); wait(150); eye.move(1.5); wait(150);
      sharp.zoom(2); sharp.apply(); wait(150);
      return { log: seen, asked: eye.asked };
    }, () => { eye = screen(modern); });
    expect(asked).toEqual(['(resolution: 1dppx)', '(resolution: 2dppx)', '(resolution: 1.5dppx)']);
    expect(log.slice(0, 5)).toEqual(['149 뒤', ['버퍼', 2], ['아래', 2], ['아래', '그린다'], '1 뒤']);
  });

  test('해상도 셈과, 모니터가 바뀌는지 알 수 없는 브라우저', async () => {
    const [targets] = await sameLayout(({ zoomSharp }) => {
      vi.stubGlobal('matchMedia', undefined);
      zoomSharp.attach(stage([]));
      return [[[1.1, 1], [0.5, 2], [1, 3.5], [2, 3.5], [1.5, 1.25], [2, 0], [NaN, NaN]].map(([zoom, dpr]) => zoomSharp.target(zoom!, dpr!)), [zoomSharp.CAP, zoomSharp.WAIT]];
    });
    expect(targets).toEqual([1.25, 2, 3.5, 3.5, 2, 2, 1]);
  });
});
