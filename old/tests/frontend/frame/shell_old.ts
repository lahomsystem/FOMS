/** 옛 셸을 그대로 돌려 안쪽 함수를 꺼내고, 새 코드와 같은 일을 시켜 적힌 것을 견준다. */
import { expect, onTestFinished, vi } from 'vitest';
import oldText from '../../../static/js/runtime/erp-shell.js?raw';
import { clear, put, trackListeners, type Page } from './head_old_and_new';

/** 옛 파일이 숨겨 둔 것을 새 코드와 같은 이름으로 꺼낸다. */
const OPEN = `
  window.__old = {
    PRIMARY_NAV_PATHS, FRAGMENT_READY_PATHS, FRESH_TTL_PATHS, PRODUCTION_HOME_PATH, SHELL_FRAGMENT_PARAM, PREFETCH_ALLOW_PATHS,
    pathOnly, shellUrl, stripShellMarkers, isFragmentReadyPath, isSubordinateShellFragmentPath, isShellFragmentSwapUrl,
    isFragmentCacheable, getCacheKey, canonicalFromFetchResponse, productionIsWorkScreen, freshRefreshPaths,
    nowTs, backgroundWaitMs, abortBackgroundFetches, noteUserNav,
    cachePut, cacheGet, invalidateFragmentCache, invalidatePrimaryNavFragmentCache, invalidateFreshTtlSurfaces,
    cacheRow: function (key) { return fragmentHtmlCache[key]; },
    dropCacheRow: function (key) { delete fragmentHtmlCache[key]; },
    loadSeedIndex, readSeed, scheduleSeedPersist, afterNextPaint, saveDataRequested, afterLoad, whenIdle,
    ensureShellMainWrap, beginShellNavigationPending, setShellFragmentLoading,
    traffic: {
      get pendingNav() { return pendingNav; }, set pendingNav(v) { pendingNav = v; },
      get lastSwapDoneAt() { return lastSwapDoneAt; }, set lastSwapDoneAt(v) { lastSwapDoneAt = v; },
      get lastUserNavTs() { return lastUserNavTs; }, set lastUserNavTs(v) { lastUserNavTs = v; },
      get backgroundControllers() { return backgroundControllers; }
    }
  };
`;

function oldShell(): Page {
  const text = oldText.replace(/\r\n/g, '\n');
  const end = text.lastIndexOf('})();');
  new Function(text.slice(0, end) + OPEN + text.slice(end))();
  const page = window as unknown as Page;
  const shell = page.__old as Page;
  delete page.__old;
  delete page.FOMS_ERP_SHELL;
  return shell;
}

async function newShell(): Promise<Page> {
  vi.resetModules();
  const parts = [
    await import('../../../frontend/frame/shell/addresses'), await import('../../../frontend/frame/shell/who'),
    await import('../../../frontend/frame/shell/traffic'), await import('../../../frontend/frame/shell/cache'),
    await import('../../../frontend/frame/shell/seeds'), await import('../../../frontend/frame/shell/idle'),
    await import('../../../frontend/frame/shell/loading'),
  ];
  return Object.assign({}, ...parts) as Page;
}

export type Note = (...line: unknown[]) => void;
/** 셸을 싣고 나서 할 일. */
export type Scene = (shell: Page, note: Note) => void;

/** 문서가 읽는 중이면 옛 셸이 첫 화면을 미리 받지 않아, 시험이 시킨 일만 남는다. */
export const setReadyState = (state: DocumentReadyState): void => put(document, 'readyState', () => state);

async function play(load: () => Page | Promise<Page>, scene: Scene, prepare: () => void): Promise<unknown[][]> {
  clear([]);
  vi.unstubAllGlobals();
  vi.setSystemTime(new Date('2026-12-01T00:00:00Z'));
  sessionStorage.clear();
  trackListeners(document);
  trackListeners(window);
  window.history.replaceState(null, '', '/elsewhere');
  setReadyState('loading');
  const log: unknown[][] = [];
  const note: Note = (...line) => { log.push(structuredClone(line)); };
  vi.spyOn(console, 'warn').mockImplementation((...words) => note('경고', ...words.map((word) => (word instanceof Error ? word.name : word))));
  prepare();
  const shell = await load();
  log.length = 0; // 싣는 동안 적힌 것은 옛 셸의 다른 부분이 한 일이다.
  scene(shell, note);
  return log;
}

/** 새것이 적은 것을 돌려준다. */
export async function sameShell(scene: Scene, prepare: () => void = () => {}): Promise<unknown[][]> {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'Date', 'performance', 'requestAnimationFrame'] });
  onTestFinished(() => { clear([]); vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });
  const old = await play(oldShell, scene, prepare);
  const now = await play(newShell, scene, prepare);
  expect(now).toEqual(old);
  return now;
}
